from django.core.paginator import Paginator
from django.db import connections, transaction
from django.db.models import CharField, F, Q, Value
from django.shortcuts import get_object_or_404
from django.utils import timezone

from legacydb import models

from .academy_departments_settings import numeric_id
from .academy_settings import DELETED_USER
from .models import UserLoginLog


PANELS = {
    "activitylog": ("Activity Log", "Recorded account activity, most recent first."),
    "loginlog": ("Login Log", "Recorded Academy and CodeIgniter sign-in sessions for this account."),
    "deleteditems": ("Deleted Items", "Recorded deletions and recoverable users for this account."),
}


def allowed(actor):
    return bool(actor.account_id and actor.user_type == 13)


def account_users(actor):
    return models.Users.objects.filter(account_id=actor.account_id).exclude(user_type=0)


def audit_entries(actor):
    return models.Logs.objects.filter(users_id__in=account_users(actor).values("pk"))


def deletions(actor):
    return audit_entries(actor).filter(status=1, action__icontains="delete")


def names(users, ids):
    return {pk: " ".join(filter(None, (first, last))).strip() or username or f"User {pk}"
            for pk, first, last, username in users.filter(pk__in=ids).values_list("pk", "first_name", "last_name", "username")}


def login_entries(users):
    ci = models.UsersLogs.objects.filter(user_id__in=users.values("pk")).annotate(
        signed_in=F("createdon"), signed_out=F("logoutdate"), address=F("ip_address"),
        source=Value("CodeIgniter", output_field=CharField()),
    ).order_by().values("signed_in", "signed_out", "user_id", "address", "source", "pk")
    academy = UserLoginLog.objects.filter(user_id__in=users.values("pk")).annotate(
        signed_in=F("login_at"), signed_out=F("logout_at"), address=F("ip_address"),
        source=Value("Academy", output_field=CharField()),
    ).order_by().values("signed_in", "signed_out", "user_id", "address", "source", "pk")
    if UserLoginLog._meta.db_table in connections[academy.db].introspection.table_names():
        return ci.union(academy, all=True).order_by("-signed_in", "source", "-pk")
    return ci.order_by("-signed_in", "-pk")


def context(actor, panel, params):
    users = account_users(actor)
    query = params.get("q", "").strip()[:100]
    matches = users.filter(Q(first_name__icontains=query) | Q(last_name__icontains=query) | Q(username__icontains=query)) if query else users
    if panel == "loginlog":
        page = Paginator(login_entries(matches), 25).get_page(params.get("page"))
        labels = names(users, {row["user_id"] for row in page})
        rows = [(row["signed_in"], labels.get(row["user_id"], "—"), row["signed_out"], row["address"], row["source"])
                for row in page]
    else:
        entries = deletions(actor) if panel == "deleteditems" else audit_entries(actor)
        if query:
            entries = entries.filter(Q(users_id__in=matches.values("pk")) | Q(action__icontains=query) |
                                     Q(reftable__icontains=query) |
                                     Q(reftable="users", refid__in=matches.values("pk")))
        page = Paginator(entries.order_by("-date_time", "-pk"), 25).get_page(params.get("page"))
        page_rows = list(page)
        targets = {row.refid for row in page_rows if row.reftable == "users"}
        labels = names(users, {row.users_id for row in page_rows} | targets)
        restorable = set(users.filter(pk__in=targets, active=0).exclude(user_type=13).values_list("pk", flat=True))
        rows = [(row.date_time, labels.get(row.users_id, "—"), row.action, row.reftable,
                 labels.get(row.refid, f"#{row.refid}") if row.reftable == "users" else f"#{row.refid}",
                 row.pk if row.action == DELETED_USER and row.reftable == "users" and row.refid in restorable else None)
                for row in page_rows]
    title, description = PANELS[panel]
    return {"panel": panel, "title": title, "description": description, "page": page, "rows": rows, "query": query}


@transaction.atomic
def restore_user(actor, identifier):
    entry = get_object_or_404(deletions(actor), pk=numeric_id(identifier), action=DELETED_USER, reftable="users")
    user = get_object_or_404(account_users(actor).select_for_update().exclude(user_type=13), pk=entry.refid, active=0)
    # Keep the user deactivated and retain the original audit events.
    changed = deletions(actor).filter(action=DELETED_USER, reftable="users", refid=user.pk).update(status=0)
    if changed:
        models.Logs.objects.create(users_id=actor.pk, reftable="users", refid=user.pk,
                                   action="User restored to directory", date_time=timezone.now(),
                                   status=1, atype=0, data="")
