"""Users assigned to the selected Academy brand and location."""

from datetime import datetime, timezone as utc

from django import forms
from django.core.paginator import Paginator
from django.db import IntegrityError, transaction
from django.db.models import Count, Exists, OuterRef, Q, Subquery, Value
from django.db.models.functions import Concat
from django.shortcuts import get_object_or_404
from django.utils import timezone

from legacydb.models import (
    AssignByLocations, BrandDepartments, BrandsData, DepartmentPrograms, LinkedProgram, Logs,
    UserLocations, Users, UsersBrands, UsersProgramsState, UsersTypes,
)

from .academy_url_ids import decode_id, encode_id


DELETED_USER = "academy_users_list_delete"
USER_SCOPE = "academy-settings-users"


class UserDetailsForm(forms.Form):
    first_name = forms.CharField(max_length=500)
    last_name = forms.CharField(max_length=50, required=False)
    email = forms.EmailField(max_length=100)
    phone = forms.CharField(max_length=250, required=False)


def can_list_users(user):
    return bool(user.account_id and (
        user.user_type in {7, 13} or UsersTypes.objects.filter(pk=user.user_type).filter(
            Q(is_admin=1) | Q(is_god=1),
        ).exists()
    ))


def scoped_users(actor, brand, location):
    location_users = UserLocations.objects.filter(location_id=location["id"]).values("user_id")
    brand_users = UsersBrands.objects.filter(brand_id=brand["id"]).values("user_id")
    deleted = Logs.objects.filter(reftable="users", refid=OuterRef("pk"), action=DELETED_USER, status=1)
    return Users.objects.filter(
        account_id=actor.account_id, pk__in=location_users, active__in=(0, 1),
    ).filter(pk__in=brand_users).exclude(user_type=0).filter(~Exists(deleted))


def manageable_users(users, actor):
    if actor.user_type == 13:
        return users
    protected = UsersTypes.objects.filter(Q(is_admin=1) | Q(is_god=1)).values("pk")
    return users.exclude(Q(user_type=13) | Q(user_type__in=protected))


def action_user(users, actor, token):
    return get_object_or_404(manageable_users(users, actor), pk=decode_id("user", token, USER_SCOPE))


@transaction.atomic
def update_user(users, actor, data):
    user = action_user(users.select_for_update(), actor, data.get("user"))
    action = data.get("action")
    if action == "edit":
        form = UserDetailsForm(data)
        if not form.is_valid():
            raise ValueError(next(iter(form.errors.values()))[0])
        details = form.cleaned_data
        email = details["email"].lower()
        if Users.objects.exclude(pk=user.pk).filter(Q(email__iexact=email) | Q(username__iexact=email)).exists():
            raise ValueError("That email address is already in use.")
        for key, value in details.items():
            setattr(user, key, value)
        user.email = email
        try:
            user.save(update_fields=list(details))
        except IntegrityError as error:
            raise ValueError("That email address is already in use.") from error
        return "User details saved."

    if user.pk == actor.pk:
        raise ValueError("You cannot change the status of your own account.")
    if action == "activate":
        if user.active == 0 and (user.password or "").startswith("!"):
            raise ValueError("This user still needs to complete password setup.")
        user.active = 1
        user.deactive_on = None
        user.save(update_fields=["active", "deactive_on"])
        return "User activated."
    if action not in {"deactivate", "delete"}:
        raise ValueError("Unknown user action.")

    user.active = 0
    user.deactive_on = user.deactive_on or timezone.now()
    fields = ["active", "deactive_on"]
    if action == "delete":
        if (user.password or "").startswith("!"):
            user.password = "!academy-deleted"
            fields.append("password")
        Logs.objects.create(
            users_id=actor.pk, reftable="users", refid=user.pk, action=DELETED_USER,
            date_time=timezone.now(), status=1, atype=0, data="",
        )
    user.save(update_fields=fields)
    return "User deleted from the directory." if action == "delete" else "User deactivated."


def user_list(actor, brand, location, params, *, users=None):
    labels = dict(UsersTypes.objects.values_list("pk", "type_name"))
    if users is None:
        users = scoped_users(actor, brand, location)

    tabs = (
        ("admin", "Admin", Q(active=1, user_type=13)),
        ("active", "Active", Q(active=1) & ~Q(user_type=13)),
        ("deactivated", "Deactivated", Q(active=0)),
    )
    tab = params.get("status", "admin")
    filters = {key: condition for key, _, condition in tabs}
    if tab not in filters:
        tab = "admin"
    # An aggregate named "active" shadows Users.active in later filters.
    counts = users.aggregate(**{f"{key}_count": Count("pk", filter=condition) for key, _, condition in tabs})
    results = users.filter(filters[tab])
    query = params.get("q", "").strip()[:150]
    if query:
        results = results.annotate(full_name=Concat("first_name", Value(" "), "last_name")).filter(
            Q(full_name__icontains=query) | Q(email__icontains=query) | Q(username__icontains=query),
        )
    # Legacy provisioning can leave the department's account field unset.
    # The owning brand or location still identifies which account it belongs to.
    account_brands = BrandsData.objects.filter(account_id=actor.account_id).values("pk")
    location_departments = AssignByLocations.objects.filter(
        location_id=location["id"], type="departments",
    ).values("program_id")
    legacy_department = (Q(account_id=0) | Q(account_id__isnull=True)) & (
        Q(brand_id__in=account_brands) |
        ((Q(brand_id=0) | Q(brand_id__isnull=True)) & Q(pk__in=location_departments))
    )
    scoped_departments = BrandDepartments.objects.filter(Q(account_id=actor.account_id) | legacy_department)
    department_ids = scoped_departments.values("pk")
    program_links = LinkedProgram.objects.filter(dep_id__in=department_ids)
    scoped_programs = DepartmentPrograms.objects.filter(
        Q(dep_id__in=department_ids) | Q(pk__in=program_links.values("program_id")),
    )
    latest_program = UsersProgramsState.objects.filter(
        user_id=OuterRef("pk"), program_id__in=scoped_programs.values("pk"),
    ).order_by("-start_date", "-pk")
    results = results.annotate(program_id=Subquery(latest_program.values("program_id")[:1])).order_by(
        "first_name", "last_name", "pk",
    ).values("pk", "first_name", "last_name", "username", "email", "user_type", "dep_id", "program_id", "last_login", "active")
    page = Paginator(results, 25).get_page(params.get("page"))
    rows = list(page)
    programs = scoped_programs.in_bulk({row["program_id"] for row in rows if row["program_id"]})
    linked_departments = {}
    for program_id, dep_id in program_links.filter(program_id__in=programs).values_list("program_id", "dep_id"):
        linked_departments.setdefault(program_id, set()).add(dep_id)
    lookup_ids = {row["dep_id"] for row in rows if row["dep_id"]}
    lookup_ids.update(program.dep_id for program in programs.values() if program.dep_id)
    for linked_ids in linked_departments.values():
        lookup_ids.update(linked_ids)
    departments = scoped_departments.in_bulk(lookup_ids)
    editable = set(manageable_users(users, actor).filter(pk__in=[row["pk"] for row in rows]).values_list("pk", flat=True))
    for row in rows:
        name = " ".join(filter(None, (row["first_name"], row["last_name"])))
        row["name"] = name or row["username"] or row["email"] or "Unnamed user"
        row["initials"] = "".join(part[0] for part in row["name"].split()[:2]).upper()
        row["role"] = labels.get(row["user_type"], "")
        department = departments.get(row["dep_id"])
        program = programs.get(row["program_id"])
        if department is None and program:
            department = departments.get(program.dep_id)
            linked_ids = linked_departments.get(program.pk, set())
            if department is None and len(linked_ids) == 1:
                department = departments.get(next(iter(linked_ids)))
        row["department"] = department.dep_name if department else ""
        row["program"] = program.program_name if program else ""
        row["last_seen"] = datetime.fromtimestamp(row["last_login"], tz=utc.utc) if row["last_login"] else None
        if row["pk"] in editable:
            row["action_id"] = encode_id("user", row["pk"], USER_SCOPE)
            row["can_change_status"] = row["pk"] != actor.pk
    return {
        "users": rows, "location": location["name"], "user_page": page, "user_query": query, "user_status": tab,
        "user_tabs": [{"key": key, "label": label, "count": counts[f"{key}_count"]} for key, label, _ in tabs],
    }
