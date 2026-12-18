"""Read-only reports from the Academy's existing learner and activity records."""

from collections import defaultdict
from datetime import datetime, time, timedelta, timezone as utc
from io import BytesIO
import re
from urllib.parse import urlencode
from xml.etree.ElementTree import Element, SubElement, tostring
from zipfile import ZIP_DEFLATED, ZipFile

from django.core.paginator import Paginator
from django.db import connections, transaction
from django.db.models import Avg, BigIntegerField, Count, DurationField, ExpressionWrapper, F, FloatField, OuterRef, Q, Subquery, Sum
from django.db.models.functions import Cast, NullIf, TruncDate
from django.urls import reverse
from django.utils import timezone

from legacydb import models

from . import academy_feed, academy_hadachat, academy_onboarding_settings, academy_orientation_sessions_settings
from .academy_dashboard import read_json, snapshot_counts
from .academy_departments_settings import department_programs, departments_at, numeric_id
from .academy_home_labels import plain_text
from .academy_settings import can_list_users, scoped_users


TABS = {
    "command": "Command Center", "users": "Users", "certification": "Certification",
    "mgmt": "Management Performance", "consolidated": "Consolidated Management Report",
    "communication": "Communication",
}
PERIODS = {7: "Last 7 days", 30: "Last 30 days", 90: "Last 90 days"}
MANAGEMENT_ROLES = {5, 7, 9, 10, 13, 15}
DEPARTMENT_MANAGEMENT_ROLES = {7, 10, 15}
WEIGHTING_ROLES = {5, 7, 9, 10, 15}
MANAGEMENT_ACTIVITIES = {
    1: "Certified", 2: "Commendations", 3: "Ideas", 4: "Flags",
    5: "Had A Chat", 6: "Daily briefing", 7: "Live training", 8: "New sessions",
}
DEPARTMENT_ROLES = {9, 10}
TAB_ICONS = dict(command="⚡", users="♟", certification="🏅", mgmt="📊", consolidated="▣", communication="💬")
MANAGEMENT_TABS = (
    ("hierarchy", "Hierarchy Overview"), ("activity", "Instant Quiz"),
    ("weights", "Weighting Settings"), ("digest", "Email Digest"),
    ("contribution", "Contribution Value"),
)


def allowed(user):
    return bool(user.account_id and (can_list_users(user) or models.RequestPermissions.objects.filter(
        role_id=user.user_type, permission=1, url__in=("app/reports", "reports"),
    ).exists()))


def report_url(**params):
    url = reverse("done_ui_settings_panel", args=["reports"])
    return f"{url}?{urlencode(params)}" if params else url


def excel_report(headers, rows):
    workbook = BytesIO()
    sheet = Element("worksheet", xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main")
    data = SubElement(sheet, "sheetData")
    for values in (headers, *rows):
        row = SubElement(data, "row")
        for value in values:
            if isinstance(value, int):
                SubElement(SubElement(row, "c"), "v").text = str(value)
            else:
                cell = SubElement(SubElement(row, "c", t="inlineStr"), "is")
                SubElement(cell, "t").text = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f]", "", str(value))
    package = "http://schemas.openxmlformats.org/package/2006"
    document = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
    spreadsheet = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"
    content = "application/vnd.openxmlformats-officedocument.spreadsheetml"
    with ZipFile(workbook, "w", ZIP_DEFLATED) as archive:
        archive.writestr("[Content_Types].xml", f'<Types xmlns="{package}/content-types">'
                         '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
                         f'<Override PartName="/xl/workbook.xml" ContentType="{content}.sheet.main+xml"/>'
                         f'<Override PartName="/xl/worksheets/sheet1.xml" ContentType="{content}.worksheet+xml"/></Types>')
        archive.writestr("_rels/.rels", f'<Relationships xmlns="{package}/relationships">'
                         f'<Relationship Id="rId1" Type="{document}/officeDocument" Target="xl/workbook.xml"/></Relationships>')
        archive.writestr("xl/workbook.xml", f'<workbook xmlns="{spreadsheet}" xmlns:r="{document}">'
                         '<sheets><sheet name="Report" sheetId="1" r:id="rId1"/></sheets></workbook>')
        archive.writestr("xl/_rels/workbook.xml.rels", f'<Relationships xmlns="{package}/relationships">'
                         f'<Relationship Id="rId1" Type="{document}/worksheet" Target="worksheets/sheet1.xml"/></Relationships>')
        archive.writestr("xl/worksheets/sheet1.xml", tostring(sheet, encoding="utf-8", xml_declaration=True))
    workbook.seek(0)
    return workbook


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
        evaluations[user_id] = (max(old[0], issued or 0) if reviewed else old[0], max(old[1], reviewed or 0))
    return snapshots, evaluations


def quiz_activity(people, start, today):
    return {
        row["user_id"]: row for row in models.SessionQuizHistory.objects.filter(
            user_id__in=[person["pk"] for person in people], created__range=(start, today),
            status__in=("completed", "failed"),
        ).values("user_id").annotate(total=Count("pk"), passed=Count("pk", filter=Q(status="completed")),
                                     average_score=Avg("score"), scored=Count("score"))
    }


def instant_quiz_report(people, start, today):
    by_id = {person["pk"]: person for person in people}
    start_at = timezone.make_aware(datetime.combine(start, time.min))
    end_at = timezone.make_aware(datetime.combine(today + timedelta(days=1), time.min))
    quizzes = models.InstantQuiz.objects.all()
    attempts = models.InstantQuizAttempt.objects.filter(
        quiz_id__in=quizzes.values("pk"), employee_id__in=by_id,
        submitted_at__gte=start_at, submitted_at__lt=end_at,
    ).annotate(
        score_percent=ExpressionWrapper(100.0 * F("score") / NullIf(F("total"), 0), output_field=FloatField()),
    )
    tables = connections[attempts.db].introspection.table_names()
    if not {models.InstantQuiz._meta.db_table, models.InstantQuizAttempt._meta.db_table}.issubset(tables):
        return None, []
    perfect = Count("pk", filter=Q(total__gt=0, score=F("total")))
    totals = attempts.aggregate(plays=Count("pk"), mean_score=Avg("score_percent"), perfect=perfect)
    created = quizzes.filter(created_by__in=by_id, created_at__gte=start_at, created_at__lt=end_at).count()
    metrics = [
        ("Quizzes created by members", created),
        ("Times played", totals["plays"]),
        ("Average score", f"{totals['mean_score']:.1f}%" if totals["mean_score"] is not None else "—"),
        ("Perfect scores", totals["perfect"]),
    ]
    rows = []
    for entry in attempts.values("employee_id").annotate(
        plays=Count("pk"), mean_score=Avg("score_percent"), perfect=perfect,
    ).order_by("-mean_score", "-plays", "employee_id"):
        person = by_id[entry["employee_id"]]
        mean = entry["mean_score"]
        rows.append((person["name"], person["department"], entry["plays"], f"{mean:.1f}%" if mean is not None else "—",
                     entry["perfect"]))
    return metrics, rows


def digest_previews(people, today):
    month_start = today.replace(day=1)
    prior_end = month_start - timedelta(days=1)
    previews = []
    for title, start, end in (
        ("Month-to-date check-in", month_start, today),
        ("Previous month recap", prior_end.replace(day=1), prior_end),
    ):
        activity = quiz_activity(people, start, end)
        attempts = sum(row["total"] for row in activity.values())
        passed = sum(row["passed"] for row in activity.values())
        previews.append((title, start, end, attempts, passed, percent(passed, attempts)))
    return previews


def management_scores(people, evaluations, location_id, today):
    managers = {person["pk"]: person for person in people if person["user_type"] in MANAGEMENT_ROLES}
    if not managers:
        return {}, {}
    role_configs, user_configs = defaultdict(dict), defaultdict(dict)
    for model, key, ids, configs in (
        (models.ManagementUserTypeWeightage, "user_type_id", {person["user_type"] for person in managers.values()}, role_configs),
        (models.ManagementUserWeightage, "user_id", managers, user_configs),
    ):
        for row in model.objects.filter(location_id=location_id, **{f"{key}__in": ids}).order_by("pk"):
            configs[getattr(row, key)][row.activity_id] = row
    start = today.replace(day=1)
    next_month = (start + timedelta(days=32)).replace(day=1)
    start_at = timezone.make_aware(datetime.combine(start, time.min))
    end_at = timezone.make_aware(datetime.combine(next_month, time.min))
    actuals = defaultdict(lambda: defaultdict(int))
    totals, certified = defaultdict(int), defaultdict(int)
    for person in people:
        department = person["dep_id"]
        totals[department] += 1
        certified[department] += bool(evaluations.get(person["pk"], (0,))[0])
    for user_id, person in managers.items():
        department = person["dep_id"]
        actuals[user_id][1] = int(100 * certified[department] / totals[department] + .5)
    for activity, model, user_field, date_field, filters in (
        (2, models.ConCom, "sender", "sdate", {"ctype": "cm"}),
        (3, models.Messagess, "sender", "created", {"is_idea": 1}),
        (5, models.ConCom, "sender", "sdate", {"ctype": "co"}),
        (6, models.DailyBriefying, "user_id", "created", {"status": 1}),
        (7, models.Shedule, "sender", "created", {"active": 1, "deleted": 0}),
    ):
        filters.update({f"{user_field}__in": managers, f"{date_field}__gte": start_at, f"{date_field}__lt": end_at})
        counts = model.objects.filter(**filters).order_by().values(user_field).annotate(total=Count("pk"))
        for row in counts:
            actuals[row[user_field]][activity] = row["total"]
    prefixes = {str(user_id): user_id for user_id in managers}
    for stamp in models.FlagRescind.objects.filter(created__gte=start_at, created__lt=end_at).values_list("stamp", flat=True).iterator():
        user_id = prefixes.get(stamp.partition("###")[0])
        if user_id is not None:
            actuals[user_id][4] += 1
    scores, details = {}, {}
    for user_id, person in managers.items():
        configs = user_configs.get(user_id, role_configs.get(person["user_type"], {}))
        attainment = volume = 0
        targets = []
        for activity, config in sorted(configs.items()):
            if not config.enabled or activity not in MANAGEMENT_ACTIVITIES:
                continue
            # CI's source returns total_sessions, while its activity 8 lookup uses new_sessions.
            ratio = actuals[user_id][activity] / config.monthly_target if (config.monthly_target or 0) > 0 else 0
            weight = float(config.weight or 0)
            attainment += min(ratio, 1) * weight
            volume += ratio * weight
            rate = round(min(ratio, 1) * 100, 2)
            targets.append((MANAGEMENT_ACTIVITIES[activity], actuals[user_id][activity], config.monthly_target or 0,
                            rate, management_tier(rate)))
        scores[user_id] = (round(attainment, 2), round(volume, 2), sum(target[3] for target in targets) / len(targets) if targets else 0)
        details[user_id] = targets
    return scores, details


def management_tier(score):
    return "green" if score >= 100 else "amber" if score >= 80 else "red"


def management_login_stats(ids, since):
    duration = ExpressionWrapper(F("logoutdate") - F("createdon"), output_field=DurationField())
    rows = models.UsersLogs.objects.filter(
        user_id__in=ids, createdon__gte=since, logoutdate__gte=F("createdon"),
    ).values("user_id").annotate(logins=Count("pk"), elapsed=Cast(Sum(duration), BigIntegerField()))
    return {row["user_id"]: (row["logins"], duration_label((row["elapsed"] or 0) // 1_000_000)) for row in rows}


def contribution_rows(people, scores):
    participants = [person for person in people if person["user_type"] in DEPARTMENT_MANAGEMENT_ROLES]
    attainment_ranks = {person["pk"]: rank for rank, person in enumerate(
        sorted(participants, key=lambda person: -scores[person["pk"]][0]), 1,
    )}
    participants.sort(key=lambda person: -scores[person["pk"]][1])
    chart_max = max(100, *(scores[person["pk"]][1] for person in participants)) if participants else 100
    rows, points = [], []
    for rank, person in enumerate(participants, 1):
        attainment, volume, achievement = scores[person["pk"]]
        percentile = int(100 * (len(participants) - rank + 1) / len(participants) + .5)
        tier = "Elite" if volume >= 75 else "Solid" if volume >= 45 else "At risk"
        shift = attainment_ranks[person["pk"]] - rank
        rows.append((rank, person["name"], person["role"], person["department"], f"{attainment:.1f}%",
                     f"{volume:.1f}", f"{percentile}%", tier, f"{shift:+d}" if shift else "—"))
        points.append((person["name"], f"{achievement:.2f}", f"{100 - 100 * volume / chart_max:.2f}", volume, tier))
    return rows, points


def weighting_selection(actor, brand, location):
    roles = models.UsersTypes.objects.filter(pk__in=WEIGHTING_ROLES).order_by("type_name")
    users = scoped_users(actor, brand, location).filter(active=1, user_type__in=MANAGEMENT_ROLES).order_by(
        "first_name", "last_name", "pk",
    )
    options = {f"type_{pk}": label for pk, label in roles.values_list("pk", "type_name")}
    options.update({f"user_{pk}": " ".join(filter(None, (first, last))) or username or f"User {pk}"
                    for pk, first, last, username in users.values_list("pk", "first_name", "last_name", "username")})
    return options


def weighting_target(location, options, selected):
    if selected not in options:
        raise ValueError("Choose a role or user at this location.")
    kind, pk = selected.split("_", 1)
    model, key = (models.ManagementUserTypeWeightage, "user_type_id") if kind == "type" else (
        models.ManagementUserWeightage, "user_id",
    )
    return model, {"location_id": location["id"], key: int(pk)}


def weighting_editor(actor, brand, location, selected):
    options = weighting_selection(actor, brand, location)
    if not selected:
        return {"options": options, "selected": "", "activities": []}
    model, scope = weighting_target(location, options, selected)
    overrides = {row.activity_id: row for row in model.objects.filter(**scope).order_by("pk")}
    activities = []
    for activity in models.ManagementWeightageMaster.objects.order_by("sort_order", "pk"):
        current = overrides.get(activity.pk)
        activities.append({
            "id": activity.pk, "name": activity.activity_name, "description": activity.description,
            "target": (current.monthly_target if current else activity.target) or 0,
            "weight": (current.weight if current else activity.weight) or 0,
            "enabled": current.enabled if current else activity.enabled,
            "locked": current.locked if current else activity.locked,
        })
    return {"options": options, "selected": selected, "activities": activities}


@transaction.atomic
def save_weighting(actor, brand, location, post):
    selected = post.get("weighting", "")
    options = weighting_selection(actor, brand, location)
    model, scope = weighting_target(location, options, selected)
    models.Locations.objects.select_for_update().values_list("pk", flat=True).get(pk=location["id"])
    activities = list(models.ManagementWeightageMaster.objects.order_by("pk").values_list("pk", flat=True))
    if not activities:
        raise ValueError("No management activities are configured.")
    changes = {}
    for activity in activities:
        target = numeric_id(post.get(f"target_{activity}", ""))
        weight = numeric_id(post.get(f"weight_{activity}", ""))
        if target is None or not 0 <= target <= 2_147_483_647 or weight is None or not 0 <= weight <= 100:
            raise ValueError("Enter a non-negative target and a weight from 0 to 100 for each activity.")
        changes[activity] = (target, weight, int(f"enabled_{activity}" in post), int(f"locked_{activity}" in post))
    if sum(weight for _, weight, enabled, _ in changes.values() if enabled) != 100:
        raise ValueError("Enabled activity weights must total exactly 100%.")
    now = timezone.now()
    for activity, (target, weight, enabled, locked) in changes.items():
        values = {"monthly_target": target, "weight": weight, "enabled": enabled, "locked": locked, "updated_at": now}
        matching = model.objects.filter(**scope, activity_id=activity)
        if not matching.update(**values):
            model.objects.create(**scope, activity_id=activity, **values, created_at=now)
    return selected


def flagged_people(people):
    totals = defaultdict(int)
    ids = [person["pk"] for person in people]
    for model, item_field in (
        (models.UsersBootcampsSessionsState, "session_id"), (models.UsersProgramsSessionsState, "session_id"),
        (models.AdvanceProgress, "session_id"), (models.UsersMenuSectionState, "section_id"),
        (models.UsersMenuSectionDetailState, "section_id"),
    ):
        for row in model.objects.filter(user_id__in=ids, flagit=2).order_by().values("user_id").annotate(
            total=Count(item_field, distinct=True),
        ):
            totals[row["user_id"]] += row["total"]
    return [(person["name"], person["department"], totals[person["pk"]])
            for person in people if totals[person["pk"]]]


def login_rankings(people, start, today):
    members = {person["pk"]: person for person in people}
    start_at = timezone.make_aware(datetime.combine(start, time.min))
    end_at = timezone.make_aware(datetime.combine(today + timedelta(days=1), time.min))
    duration = ExpressionWrapper(F("logoutdate") - F("createdon"), output_field=DurationField())
    activity = models.UsersLogs.objects.filter(
        user_id__in=members, createdon__gte=start_at, createdon__lt=end_at, logoutdate__gte=F("createdon"),
    ).values("user_id").annotate(microseconds=Cast(Sum(duration), BigIntegerField())).order_by("-microseconds", "user_id")
    ranked = []
    departments = defaultdict(int)
    for row in activity:
        seconds = int(row["microseconds"] or 0) // 1_000_000
        if seconds <= 0:
            continue
        member = members[row["user_id"]]
        departments[member["department"]] += seconds
        if len(ranked) < 6:
            ranked.append((member["name"], member["department"], duration_label(seconds)))
    total = max(departments.values(), default=0)
    return ranked, [(name, duration_label(seconds), round(100 * seconds / total))
                    for name, seconds in sorted(departments.items(), key=lambda row: (-row[1], row[0]))[:6]]


def duration_label(seconds):
    return f"{seconds // 3600}h {seconds // 60 % 60}m"


def login_calendar(user_ids, today):
    first = today - timedelta(days=181)
    start = timezone.make_aware(datetime.combine(first, time.min))
    end = timezone.make_aware(datetime.combine(today + timedelta(days=1), time.min))
    daily = dict(models.UsersLogs.objects.filter(
        user_id__in=user_ids, createdon__gte=start, createdon__lt=end,
    ).annotate(day=TruncDate("createdon")).values("day").annotate(
        total=Count("pk"),
    ).order_by().values_list("day", "total"))
    peak = max(daily.values(), default=1)
    cells = []
    for weekday in range(7):
        for week in range(26):
            day = first + timedelta(days=week * 7 + weekday)
            count = daily.get(day, 0)
            cells.append((day, count, (count * 4 + peak - 1) // peak))
    return cells, [daily.get(today - timedelta(days=offset), 0) for offset in range(6, -1, -1)]


def sparkline_points(values):
    if len(values) < 2:
        return ""
    low, high = min(values), max(values)
    return " ".join(f"{i * 140 / (len(values) - 1):.1f},{24 - 20 * (value - low) / (high - low or 1):.1f}"
                    for i, value in enumerate(values))


def report_directory(state):
    def link(title, tab, **params):
        return title, report_url(**{**state, "tab": tab, **params})

    return [
        ("📊", "Management Performance", [link(title, "mgmt", mgmt_view=key) for key, title in MANAGEMENT_TABS]),
        ("♟", "Users", [link("Active users", "users")]),
        ("💬", "Communication", [link("Communication log", "communication")]),
        ("🏅", "Certification", [link("Uncertified users", "certification")]),
        ("▣", "Summary", [link("Consolidated Management Report", "consolidated")]),
    ]


def platform_inventory(brand, location, users, departments, today, active, quiz_attempts):
    session_settings = academy_orientation_sessions_settings
    catalogs = [session_settings.sessions_at(brand["id"], location["id"], kind)
                for kind in session_settings.SESSION_PANELS.values()]
    catalogs.append(academy_onboarding_settings.items_at(brand["id"], location["id"]))
    totals = defaultdict(int)
    month = timezone.make_aware(datetime.combine(today.replace(day=1), time.min))
    year = timezone.make_aware(datetime.combine(today.replace(month=1, day=1), time.min))
    media_fields = ("pdf_link", "pdf_link1", "pdf_link2", "pdf_link3", "audio_link")
    for catalog in catalogs:
        counts = catalog.aggregate(
            sessions=Count("pk"), added=Count("pk", filter=Q(created_at__gte=month)),
            videos=Count("video_link", filter=~Q(video_link="")),
            **{field: Count(field, filter=~Q(**{field: ""})) for field in media_fields},
        )
        for metric, count in counts.items():
            totals[metric] += count
    return [
        ("🏢", "Departments", len(departments), "", ""),
        ("🎓", "Programs", department_programs(departments).filter(active=1).count(), "", ""),
        ("▶", "Total sessions", totals["sessions"], "span2", totals["added"]),
        ("🎬", "Videos", totals["videos"], "", ""),
        ("📎", "Attachments", sum(totals[field] for field in media_fields), "", ""),
        ("📝", "Quiz attempts · selected period", quiz_attempts, "dark span2", ""),
        ("🟢", "Active learners", len(active), "", ""),
        ("🆕", f"New starters · {today:%b}", users.filter(start_date__gte=month, start_date__lte=timezone.now()).count(), "", ""),
        ("↗", f"Deactivated · {today.year}", users.filter(active=0, deactive_on__gte=year).count(), "", ""),
        ("📊", "Current program enrollments", sum(bool(row["report_program"]) for row in active), "", ""),
    ]


def command_overview(active, snapshots, evaluations, quizzes, today, start):
    ids = [row["pk"] for row in active]
    this_week = today - timedelta(days=6)
    week_start = timezone.make_aware(datetime.combine(this_week, time.min)).timestamp()
    issued = sum(bool(record[0]) for record in evaluations.values())
    issued_week = sum(record[0] >= week_start for record in evaluations.values())
    manager_pending = sum(not record[1] for record in evaluations.values())
    passed_today = models.SessionQuizHistory.objects.filter(
        user_id__in=ids, created=today, status="completed",
    ).count()
    passed_week = models.SessionQuizHistory.objects.filter(
        user_id__in=ids, created__range=(this_week, today), status="completed",
    ).count()
    flags = flagged_people(active)
    flagged = sum(row[2] for row in flags)
    idle_before = timezone.make_aware(datetime.combine(today - timedelta(days=30), time.min)).timestamp()
    inactive_logins = sum(0 < (row["last_login"] or 0) < idle_before for row in active)
    enrollment = sum(bool(row["report_program"]) for row in active)
    scored = sum(row["scored"] for row in quizzes.values())
    mean = sum((row["average_score"] or 0) * row["scored"] for row in quizzes.values()) / scored if scored else None
    orientation_done = sum(row["orientation"][0] > 0 and row["orientation"][2] >= 100 for row in snapshots.values())
    program_done = sum(row["program"][0] > 0 and row["program"][2] >= 100 for row in snapshots.values())
    reviewed = sum(bool(record[1]) for record in evaluations.values())
    stage_counts = [
        ("Enrolled", "Current program assigned", enrollment),
        ("Orientation complete", "All orientation sessions complete", orientation_done),
        ("Program complete", "All program sessions complete", program_done),
        ("Manager evaluated", "Manager evaluation recorded", reviewed),
        ("Certified", "Certificate issued", issued),
    ]
    ranked, department_activity = login_rankings(active, start, today)
    calendar, recent_logins = login_calendar(ids, today)
    daily_scores = models.SessionQuizHistory.objects.filter(
        user_id__in=ids, created__range=(this_week, today), score__isnull=False,
    ).values("created").annotate(daily_average=Avg("score")).order_by("created")
    return {
        "certification_rate": round(100 * issued / len(active)) if active else 0,
        "active_count": len(active), "average_score": f"{mean:.1f}%" if mean is not None else "—",
        "ticker": [(passed_today, "quizzes passed today"), (issued_week, "certificates issued in the last 7 days"),
                   (manager_pending, "awaiting manager evaluation"), (len(active), "active learners")],
        "operations": [
            ("red", "Needs Attention", flagged + inactive_logins, [("🚩", flagged, "Flagged sessions"), ("⚠", inactive_logins, "Last login over 30 days ago")]),
            ("amber", "In Progress", manager_pending, [("📝", manager_pending, "Self evaluations awaiting manager review")]),
            ("green", "Completed This Week", issued_week + passed_week, [("🏅", issued_week, "Certificates issued"), ("✓", passed_week, "Quizzes passed")]),
        ],
        "stages": [(label, detail, count, round(100 * count / len(active)) if active else 0)
                   for label, detail, count in stage_counts],
        "ranked": ranked, "department_activity": department_activity, "login_calendar": calendar,
        "login_sparkline": sparkline_points(recent_logins),
        "score_sparkline": sparkline_points([float(row["daily_average"]) for row in daily_scores]),
    }


def job_acceptances(people):
    by_id = {row["pk"]: row for row in people}
    history = models.JobDescriptionHistory.objects.filter(user_id__in=by_id, status=1).order_by("-created_at", "-pk")
    latest = [(by_id[row.user_id]["program"], by_id[row.user_id]["department"], by_id[row.user_id]["name"],
               timezone.localtime(row.created_at)) for row in history[:10]]
    return latest, history.count() if len(latest) == 10 else len(latest)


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
        rows.append((post.created_at, author["name"], author["department"], "Feed · " + academy_feed.LABELS.get(kind, kind.title())))
    location_members = models.UserLocations.objects.filter(location_id=location["id"]).values("user_id")
    chats = academy_hadachat.conversations(actor).filter(
        giver_user_id__in=names, recipient_user_id__in=location_members, conversation_date__range=(start, today),
    ).values_list("giver_user_id", "conversation_date")
    for author_id, date in chats:
        author = names[author_id]
        rows.append((timezone.make_aware(datetime.combine(date, time.min)), author["name"], author["department"], "Had A Chat"))
    commendations = models.ConCom.objects.filter(
        Q(sender=actor.pk) | Q(user_id=actor.pk), ctype="cm", rescind=0, sender__in=names, user_id__in=location_members,
        sdate__gte=start_at, sdate__lt=end_at,
    ).values_list("sender", "sdate")
    for author_id, timestamp in commendations:
        author = names[author_id]
        rows.append((timestamp, author["name"], author["department"], "Commendation"))
    rows.sort(key=lambda row: row[0], reverse=True)
    return ("Date", "Author", "Department", "Channel"), [
        (timezone.localtime(timestamp).strftime("%d %b %Y %H:%M"), name, department, channel)
        for timestamp, name, department, channel in rows
    ]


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
    mgmt_view = params.get("mgmt_view", "hierarchy")
    if mgmt_view not in dict(MANAGEMENT_TABS):
        mgmt_view = "hierarchy"
    if tab == "mgmt":
        state["mgmt_view"] = mgmt_view
    metrics = []
    extras = {}
    if tab == "users":
        headers = ("Employee", "Email", "Last login", "Type", "Department", "Program")
        rows = [(row["name"], row["email"], display_date(row["last_login"]), row["role"],
                 row["department"], row["program"]) for row in people if row["active"]]
    elif tab == "communication":
        headers, rows = communication_rows(actor, brand, location, people, start, today)
        metrics = [("Visible communications", len(rows))]
    else:
        active = [row for row in people if row["active"]]
        snapshots, evaluations = training_records(active)
        quizzes = quiz_activity(active, start, today) if tab == "command" else {}
        if tab == "certification":
            headers = ("Employee", "Department", "Program", "Orientation", "Verified certificate", "Self evaluation", "Manager evaluation")
            rows = []
            for row in active:
                pk = row["pk"]
                progress = snapshots.get(pk, {}).get("orientation")
                issued, reviewed = evaluations.get(pk, (0, 0))
                if issued:
                    continue
                rows.append((row["name"], row["department"], row["program"],
                             "Complete" if progress and progress[0] and progress[2] >= 100 else
                             "In progress" if progress and progress[2] > 0 else "Not complete",
                             "Pending" if reviewed else "Not verified", "Submitted" if pk in evaluations else "Not submitted",
                             "Complete" if reviewed else "Pending" if pk in evaluations else "Not complete"))
            if not export:
                acceptances, acceptance_count = job_acceptances(active)
                extras.update(flagged=flagged_people(active), acceptances=acceptances, acceptance_count=acceptance_count)
        elif tab == "mgmt":
            headers = ("Employee", "Role", "Department", "Attainment", "Contribution value")
            rows = []
            leadership = defaultdict(list)
            department_members = defaultdict(list)
            scores, targets = management_scores(active, evaluations, location["id"], today) if mgmt_view in {"hierarchy", "contribution"} else ({}, {})
            for row in active:
                department_members[row["department"]].append(row)
                if row["user_type"] not in MANAGEMENT_ROLES:
                    continue
                attainment, volume, _ = scores.get(row["pk"], (0, 0, 0))
                rows.append((row["name"], row["role"], row["department"], f"{attainment:.1f}%", f"{volume:.1f}"))
                if row["user_type"] in {5, 13}:
                    leadership[row["role"]].append(row["name"])
            extras["leadership"] = list(leadership.items())
            extras["department_hierarchy"] = []
            if mgmt_view == "hierarchy" and not export:
                month_start = timezone.make_aware(datetime.combine(today.replace(day=1), time.min))
                login_stats = management_login_stats(
                    [row["pk"] for row in active if row["user_type"] in DEPARTMENT_MANAGEMENT_ROLES], month_start,
                )
                for name, members in sorted(department_members.items()):
                    managers = []
                    for row in members:
                        if row["user_type"] not in DEPARTMENT_MANAGEMENT_ROLES:
                            continue
                        pk = row["pk"]
                        attainment = scores[pk][0]
                        logins, duration = login_stats.get(pk, (0, duration_label(0)))
                        managers.append({
                            "id": pk, "role": row["role"], "name": row["name"],
                            "attainment": attainment, "bar": round(min(attainment, 100)), "tier": management_tier(attainment),
                            "logins": logins, "duration": duration, "targets": targets[pk],
                        })
                    certified = sum(bool(evaluations.get(row["pk"], (0,))[0]) for row in members)
                    logged_in = sum((row["last_login"] or 0) >= month_start.timestamp() for row in members)
                    never = sum(not row["last_login"] for row in members)
                    extras["department_hierarchy"].append((name, managers, len(members), certified, len(members) - certified,
                                                            round(100 * certified / len(members)), logged_in, len(members) - logged_in, never))
            extras["mgmt_tabs"] = [(key, title, report_url(**{**state, "mgmt_view": key})) for key, title in MANAGEMENT_TABS]
            if mgmt_view == "activity":
                headers = ("Learner", "Department", "Times played", "Average score", "Perfect scores")
                extras["activity_metrics"], rows = instant_quiz_report(people, start, today)
            elif mgmt_view == "digest":
                headers = ("Digest", "From", "Through", "Quiz attempts", "Quizzes passed", "Pass rate")
                rows = digest_previews(people, today)
                extras["digest_previews"] = rows
            elif mgmt_view == "contribution":
                headers = ("CVI rank", "Team member", "Role", "Department", "Attainment", "Contribution value",
                           "Volume percentile", "Tier", "Rank shift")
                rows, extras["contribution_points"] = contribution_rows(active, scores)
            elif mgmt_view == "weights":
                if not export and can_list_users(actor):
                    extras["weighting_editor"] = weighting_editor(actor, brand, location, params.get("weighting", ""))
                activities = dict(models.ManagementWeightageMaster.objects.values_list("pk", "activity_name"))
                roles = dict(models.UsersTypes.objects.filter(pk__in=MANAGEMENT_ROLES).values_list("pk", "type_name"))
                headers = ("Role", "Activity", "Monthly target", "Weight", "Enabled")
                rows = [(roles.get(row.user_type_id, "—"), activities.get(row.activity_id) or "—",
                         row.monthly_target, row.weight, "Yes" if row.enabled else "No")
                        for row in models.ManagementUserTypeWeightage.objects.filter(
                            location_id=location["id"], user_type_id__in=roles if actor.user_type not in DEPARTMENT_ROLES else [actor.user_type],
                        ).order_by("user_type_id", "activity_id", "pk")]
                settings_by_role = defaultdict(list)
                totals_by_role = defaultdict(int)
                for role, activity, target, weight, enabled in rows:
                    settings_by_role[role].append((activity, target, weight, enabled))
                    if enabled == "Yes":
                        totals_by_role[role] += weight
                extras["weight_groups"] = [(role, settings, totals_by_role[role])
                                           for role, settings in settings_by_role.items()]
        elif tab == "consolidated":
            scores, _ = management_scores(active, evaluations, location["id"], today)
            groups = defaultdict(list)
            for person in active:
                groups[person["dep_id"]].append(person)
            headers = ("Department", "Users", "Certified", "Avg. attainment", "Contribution value")
            rows = []
            for members in sorted(groups.values(), key=lambda members: members[0]["department"].casefold()):
                certified = sum(bool(evaluations.get(person["pk"], (0,))[0]) for person in members)
                manager_scores = [scores[person["pk"]] for person in members
                                  if person["user_type"] in DEPARTMENT_MANAGEMENT_ROLES]
                attainment = average([score[0] for score in manager_scores])
                contribution = (f"{sum(score[1] for score in manager_scores) / len(manager_scores):.1f}"
                                if manager_scores else "—")
                rows.append((members[0]["department"], len(members), f"{certified}/{len(members)}",
                             attainment, contribution))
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
            if tab == "command" and not export:
                extras["command"] = command_overview(active, snapshots, evaluations, quizzes, today, start)
                extras["command"]["inventory"] = platform_inventory(
                    brand, location, users, departments, today, active, attempts,
                )
                extras["report_directory"] = report_directory(state)
    page_size = {"users": 5, "certification": 3}.get(tab, 25)
    page = None if export else Paginator(rows, page_size).get_page(params.get("page"))
    page_links = []
    if page and page.paginator.num_pages > 1:
        for number in page.paginator.get_elided_page_range(page.number, on_each_side=1, on_ends=1):
            url = report_url(**state, page=number) if isinstance(number, int) else ""
            page_links.append((number, url))
    return {
        "tab": tab, "report_title": TABS[tab], "tabs": [(key, TABS[key], TAB_ICONS[key], report_url(**{**state, "tab": key}))
                                                       for key in ("command", "users", "certification", "mgmt", "consolidated", "communication")],
        "panel_url": report_url(), "query": query, "days": days, "periods": PERIODS.items(),
        "department": department, "departments": departments.items(), "today": today,
        "metrics": metrics, "headers": headers, "rows": rows if export else page, "page": page, "mgmt_view": mgmt_view,
        "page_links": page_links,
        "export_url": report_url(**state, export="csv"),
        "excel_url": report_url(**state, export="xlsx"),
        "print_url": report_url(**state, export="print"),
        "previous_url": report_url(**state, page=page.previous_page_number()) if page and page.has_previous() else "",
        "next_url": report_url(**state, page=page.next_page_number()) if page and page.has_next() else "",
        **extras,
    }
