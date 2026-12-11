"""Users assigned to the selected Academy brand and location."""

from datetime import datetime, timezone

from django.core.paginator import Paginator
from django.db.models import Count, OuterRef, Q, Subquery, Value
from django.db.models.functions import Concat

from legacydb.models import (
    BrandDepartments, DepartmentPrograms, UserLocations, Users, UsersBrands, UsersProgramsState, UsersTypes,
)


def can_list_users(user):
    return bool(user.account_id and (
        user.user_type in {7, 13} or UsersTypes.objects.filter(pk=user.user_type).filter(
            Q(is_admin=1) | Q(is_god=1),
        ).exists()
    ))


def user_list(actor, brand, location, params):
    roles = list(UsersTypes.objects.order_by("ord", "pk").values("id", "type_name", "is_admin", "is_god"))
    labels = {role["id"]: role["type_name"] for role in roles}
    admin_ids = {13, *(role["id"] for role in roles if role["is_admin"] or role["is_god"])}
    location_users = UserLocations.objects.filter(location_id=location["id"]).values("user_id")
    brand_users = UsersBrands.objects.filter(brand_id=brand["id"]).values("user_id")
    users = Users.objects.filter(
        account_id=actor.account_id, pk__in=location_users, active__in=(0, 1),
    ).filter(pk__in=brand_users).exclude(user_type=0)

    tabs = (
        ("admin", "Admin", Q(active=1, user_type__in=admin_ids)),
        ("active", "Active", Q(active=1)),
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
    latest_program = UsersProgramsState.objects.filter(user_id=OuterRef("pk")).order_by("-start_date", "-pk")
    results = results.annotate(program_id=Subquery(latest_program.values("program_id")[:1])).order_by(
        "first_name", "last_name", "pk",
    ).values("first_name", "last_name", "username", "email", "user_type", "dep_id", "program_id", "last_login")
    page = Paginator(results, 25).get_page(params.get("page"))
    rows = list(page)
    departments = BrandDepartments.objects.filter(account_id=actor.account_id, brand_id=brand["id"]).in_bulk(
        {row["dep_id"] for row in rows if row["dep_id"]},
    )
    programs = DepartmentPrograms.objects.in_bulk({row["program_id"] for row in rows if row["program_id"]})
    for row in rows:
        name = " ".join(filter(None, (row["first_name"], row["last_name"])))
        row["name"] = name or row["username"] or row["email"] or "Unnamed user"
        row["initials"] = "".join(part[0] for part in row["name"].split()[:2]).upper()
        row["role"] = labels.get(row["user_type"], "")
        department = departments.get(row["dep_id"])
        program = programs.get(row["program_id"])
        row["department"] = department.dep_name if department else ""
        row["program"] = program.program_name if program and department else ""
        row["last_seen"] = datetime.fromtimestamp(row["last_login"], tz=timezone.utc) if row["last_login"] else None
    return {
        "users": rows, "location": location["name"], "user_page": page, "user_query": query, "user_status": tab,
        "user_tabs": [{"key": key, "label": label, "count": counts[f"{key}_count"]} for key, label, _ in tabs],
    }
