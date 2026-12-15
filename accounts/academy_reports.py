"""Read-only reports from the Academy's existing learner and activity records."""

from collections import defaultdict
from datetime import datetime, time, timedelta, timezone as utc
from urllib.parse import urlencode

from django.core.paginator import Paginator
from django.db.models import Avg, Count, OuterRef, Q, Subquery
from django.urls import reverse
from django.utils import timezone

from legacydb import models

from . import academy_feed
from .academy_dashboard import read_json, snapshot_counts
from .academy_departments_settings import departments_at, numeric_id
from .academy_home_labels import plain_text
from .academy_settings import can_list_users, scoped_users


TABS = {
    "command": "Command Center", "users": "Users", "certification": "Certification",
    "mgmt": "Management Performance", "consolidated": "Consolidated Management Report",
    "communication": "Communication",
}
PERIODS = {7: "Last 7 days", 30: "Last 30 days", 90: "Last 90 days"}
MANAGEMENT_ROLES = {5, 7, 9, 10, 13, 15}
DEPARTMENT_ROLES = {9, 10}


def allowed(user):
    return bool(user.account_id and (can_list_users(user) or models.RequestPermissions.objects.filter(
        role_id=user.user_type, permission=1, url__in=("app/reports", "reports"),
    ).exists()))


def report_url(**params):
    url = reverse("done_ui_settings_panel", args=["reports"])
    return f"{url}?{urlencode(params)}" if params else url


def display_date(timestamp):
    if not timestamp:
        return "—"
    try:
        value = datetime.fromtimestamp(timestamp, utc.utc)
    except (ValueError, OverflowError, OSError):
        return "—"
    return timezone.localtime(value).strftime("%d %b %Y")


def percent(numerator, denominator):
    return f"{round(100 * numerator / denominator)}%" if denominator else "—"


def average(values):
    return f"{sum(values) / len(values):.1f}%" if values else "—"


def employee_rows(users, departments, with_email):
    active_programs = models.DepartmentPrograms.objects.filter(active=1, deleted=0)
    current_program = models.UsersProgramsState.objects.filter(
        user_id=OuterRef("pk"), program_id__in=active_programs.values("pk"),
    ).order_by("-start_date", "-pk").values("program_id")[:1]
    people = list(users.annotate(report_program=Subquery(current_program)).values(
        "pk", "first_name", "last_name", "username", "email", "user_type", "dep_id",
        "active", "last_login", "report_program",
    ))
    roles = dict(models.UsersTypes.objects.filter(pk__in={row["user_type"] for row in people}).values_list("pk", "type_name"))
    programs = dict(active_programs.filter(pk__in={row["report_program"] for row in people}).values_list("pk", "program_name"))
    for row in people:
        row["name"] = " ".join(filter(None, (row["first_name"], row["last_name"]))) or row["username"] or "Unnamed employee"
        row["department"] = departments.get(row["dep_id"], "Unassigned")
        row["program"] = plain_text(programs.get(row["report_program"])) or "—"
        row["role"] = roles.get(row["user_type"], "—")
        row["email"] = (row["email"] or "—") if with_email else "—"
    return people


def training_records(people):
    current = {person["pk"]: person["report_program"] for person in people}
    snapshots, evaluations = {}, {}
    for user_id, program_id, detail in models.UsersProgress.objects.filter(user_id__in=current).order_by(
        "-updated_at", "-pk",
    ).values_list("user_id", "program_id", "progress_detail").iterator():
        if program_id == current[user_id] and user_id not in snapshots:
            snapshots[user_id] = snapshot_counts(read_json(detail, dict))
    for user_id, program_id, issued, reviewed in models.UserEvaluation.objects.filter(
        user_id__in=current, stage=1,
    ).order_by().values_list("user_id", "program_id", "certdate", "evaldatem").iterator():
        if program_id != current[user_id]:
            continue
        old = evaluations.get(user_id, (0, 0))
        evaluations[user_id] = (max(old[0], issued or 0), max(old[1], reviewed or 0))
    return snapshots, evaluations


def quiz_activity(people, start, today):
    return {
        row["user_id"]: row for row in models.SessionQuizHistory.objects.filter(
            user_id__in=[person["pk"] for person in people], created__range=(start, today),
            status__in=("completed", "failed"),
        ).values("user_id").annotate(total=Count("pk"), passed=Count("pk", filter=Q(status="completed")), score=Avg("score"))
    }


def communication_rows(actor, brand, location, people, start, today):
    names = {row["pk"]: row for row in people}
    scope = academy_feed.audience(actor, brand, location)
    start_at = timezone.make_aware(datetime.combine(start, time.min))
    end_at = timezone.make_aware(datetime.combine(today + timedelta(days=1), time.min))
    posts = models.Posts.objects.filter(
        account_id=actor.account_id, deleted=0, user_id__in=names, created_at__gte=start_at, created_at__lt=end_at,
    ).order_by("-created_at", "-pk").only("pk", "user_id", "type", "meta", "assign_detail", "created_at")
    rows = []
    for post in posts.iterator():
        audience = read_json(post.assign_detail, dict)
        if audience.get("users") or not academy_feed.visible(post, scope):
            continue
        meta = read_json(post.meta, dict)
        kind = academy_feed.post_kind(post, meta)
        if kind in {"dm", "commendation"}:
            continue
        author = names[post.user_id]
        rows.append((timezone.localtime(post.created_at).strftime("%d %b %Y %H:%M"), author["name"],
                     author["department"], academy_feed.LABELS.get(kind, kind.title())))
    return ("Date", "Author", "Department", "Feed activity"), rows


def report(actor, brand, location, params, *, export=False):
    tab = params.get("tab", "command")
    if tab not in TABS:
        tab = "command"
    query = params.get("q", "").strip()[:100]
    days = int(params["days"]) if params.get("days") in {"7", "30", "90"} else 30
    available = departments_at(actor, brand, location)
    users = scoped_users(actor, brand, location)
    if actor.user_type in DEPARTMENT_ROLES:
        available = available.filter(pk=actor.dep_id)
        users = users.filter(dep_id=actor.dep_id) if actor.dep_id else users.none()
    departments = {pk: plain_text(name) for pk, name in available.values_list("pk", "dep_name")}
    department = numeric_id(params["department"]) if params.get("department") else None
    if department is not None and department not in departments:
        raise ValueError("Choose a department at this location.")
    if department is not None:
        users = users.filter(dep_id=department)
    if query:
        users = users.filter(Q(first_name__icontains=query) | Q(last_name__icontains=query)
                             | Q(username__icontains=query))
    people = employee_rows(users.order_by("first_name", "last_name", "pk"), departments, can_list_users(actor))
    today = timezone.localdate()
    start = today - timedelta(days=days - 1)
    state = {"tab": tab, "days": days, **({"q": query} if query else {}),
             **({"department": department} if department else {})}
    metrics = []
    if tab == "users":
        headers = ("Employee", "Email", "Role", "Department", "Program", "Last login", "Status")
        rows = [(row["name"], row["email"], row["role"], row["department"], row["program"],
                 display_date(row["last_login"]), "Active" if row["active"] else "Deactivated") for row in people]
    elif tab == "communication":
        headers, rows = communication_rows(actor, brand, location, people, start, today)
        metrics = [("Visible feed posts", len(rows))]
    else:
        active = [row for row in people if row["active"]]
        snapshots, evaluations = training_records(active)
        quizzes = quiz_activity(active, start, today) if tab != "certification" else {}
        if tab == "certification":
            headers = ("Employee", "Department", "Program", "Orientation", "Self evaluation", "Manager evaluation", "Certificate issued")
            rows = []
            for row in active:
                pk = row["pk"]
                progress = snapshots.get(pk, {}).get("orientation")
                issued, reviewed = evaluations.get(pk, (0, 0))
                rows.append((row["name"], row["department"], row["program"],
                             f"{progress[2]}%" if progress and progress[0] else "—",
                             "Submitted" if pk in evaluations else "—", display_date(reviewed), display_date(issued)))
        elif tab == "mgmt":
            headers = ("Employee", "Role", "Department", "Quiz attempts", "Pass rate", "Average quiz score")
            rows = []
            for row in active:
                if row["user_type"] not in MANAGEMENT_ROLES:
                    continue
                activity = quizzes.get(row["pk"], {})
                count = activity.get("total", 0)
                score = activity.get("score")
                rows.append((row["name"], row["role"], row["department"], count,
                             percent(activity.get("passed", 0), count), f"{score:.1f}%" if score is not None else "—"))
        else:
            groups = defaultdict(list)
            for row in active:
                groups[row["department"]].append(row)
            headers = ("Department", "Active users", "Certificates issued", "Orientation progress", "Quiz attempts", "Quiz pass rate")
            rows = []
            for name, members in sorted(groups.items(), key=lambda pair: pair[0].casefold()):
                ids = [row["pk"] for row in members]
                activity = [quizzes[pk] for pk in ids if pk in quizzes]
                attempted = sum(row["total"] for row in activity)
                progress = [snapshots[pk]["orientation"][2] for pk in ids
                            if pk in snapshots and snapshots[pk]["orientation"][0] > 0]
                rows.append((name, len(members), sum(bool(evaluations.get(pk, (0,))[0]) for pk in ids),
                             average(progress), attempted, percent(sum(row["passed"] for row in activity), attempted)))
            attempts = sum(row["total"] for row in quizzes.values())
            metrics = [("Active users", len(active)), ("Departments represented", len(groups)),
                       ("Certificates issued", sum(bool(value[0]) for value in evaluations.values())),
                       ("Quiz attempts", attempts), ("Quiz pass rate", percent(sum(row["passed"] for row in quizzes.values()), attempts))]
    page = None if export else Paginator(rows, 25).get_page(params.get("page"))
    return {
        "tab": tab, "report_title": TABS[tab], "tabs": [(key, label, report_url(**{**state, "tab": key}))
                                                       for key, label in TABS.items()],
        "panel_url": report_url(), "query": query, "days": days, "periods": PERIODS.items(),
        "department": department, "departments": departments.items(), "today": today,
        "metrics": metrics, "headers": headers, "rows": rows if export else page, "page": page,
        "export_url": report_url(**state, export="csv"),
        "previous_url": report_url(**state, page=page.previous_page_number()) if page and page.has_previous() else "",
        "next_url": report_url(**state, page=page.next_page_number()) if page and page.has_next() else "",
    }
