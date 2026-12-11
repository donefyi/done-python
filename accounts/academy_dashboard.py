"""Read the legacy progress snapshot and apply the CodeIgniter Home rules."""

import json
from datetime import timedelta
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP

from django.db.models.functions import TruncDate
from django.utils import timezone
from legacydb import models

from .academy_home_labels import EDITABLE, location_labels, plain_text


# Order from Programs::all_courses, with incomplete required courses promoted.
COURSES = {
    "orientation": ("Orientation", "Meet the founder", "🎯", "training", "orient"),
    "onboarding": ("Onboarding Checklist", "Get started in your role", "📋", "training", "onboarding"),
    "program": ("Induction Program", "Learn your role", "🏛", "training", "orient"),
    "product": ("Products", "Learn about your products", "🍽", "training", "menu"),
    "advance": ("Advanced Programs", "Continue your training", "📚", "training", "advanced"),
    "accreditation": ("Accreditation", "Work toward accreditation", "◎", "training", "accreditation"),
    "mvv": ("MVV", "Mission, Vision & Values", "💎", "training", "vision"),
    "handbook": ("Handbook", "Employee Handbook", "📖", "training", "handbook"),
    "franchise": ("Franchise Manuals", "Read and accept the assigned files", "🗂", "training", "franchise"),
    "job": ("Job Description", "Read & Accept", "🧭", "jobdesc", ""),
}
REQUIRED = {"handbook", "mvv", "job"}
SNAPSHOT_KEYS = {
    "orientation": ("orientation_total_sessions", "orientation_success_sessions", "orientation_percentage"),
    "onboarding": ("onboarding_total_sessions", "onboarding_success_sessions", "onboarding_percentage"),
    "program": ("program_total_sessions", "program_success_sessions", "program_percentage"),
    "product": ("product_total_section", None, "product_percentage"),
    "advance": ("advance_total_sessions", "advance_total_success", "advance_percentage"),
    "accreditation": ("accreditation_total_sessions", "accreditation_success_sessions", "accreditation_percentage"),
}


def numeric(value):
    try:
        amount = Decimal(str(value))
    except InvalidOperation:
        return Decimal(0)
    return amount if amount.is_finite() else Decimal(0)


def rounded(value, places=0):
    return value.quantize(Decimal(1).scaleb(-places), rounding=ROUND_HALF_UP)


def read_json(value, expected_type):
    try:
        result = json.loads(value or "null")
    except (ValueError, TypeError):
        result = None
    return result if isinstance(result, expected_type) else expected_type()


def progress_percent(completed, total):
    return rounded(Decimal(completed) * 100 / total, 2) if total else Decimal(0)


def franchise_folder_visible(users, user_id):
    return users in (None, "") or users.strip() == "[]" or str(user_id) in read_json(users, list)


def snapshot_counts(snapshot):
    counts = {}
    for key, (total_key, success_key, percentage_key) in SNAPSHOT_KEYS.items():
        total = int(numeric(snapshot.get(total_key)))
        percentage = numeric(snapshot.get(percentage_key))
        completed = (
            int(numeric(snapshot.get(success_key)))
            if success_key else int(rounded(total * percentage / 100))
        )
        counts[key] = (total, max(0, completed), min(Decimal(100), max(Decimal(0), percentage)))
    return counts


def manual_counts(user, brand_id, location_id):
    # The CI Home view uses these user flags even when no acceptance history exists.
    counts = {
        "mvv": (1, int(user.mdone == 1), Decimal(100 if user.mdone == 1 else 0)),
        "job": (1, int(user.rdone == 1), Decimal(100 if user.rdone == 1 else 0)),
    }
    handbook = models.CompanyHandbook.objects.filter(
        brand_id=brand_id, location_id=location_id,
    ).order_by("pk").values("id", "status", "users").first()
    if not handbook:
        return counts, False

    handbook_menu_visible = handbook["status"] == "YES"
    if handbook_menu_visible:
        files = list(models.CompanyHandbookFiles.objects.filter(
            handbook_id=handbook["id"], type="handbook",
        ).order_by("pk").values_list("pk", flat=True))
        if files:
            acceptances = models.UsersHandbookStatus.objects.filter(
                user_id=user.pk, handbook_file_id__in=files, status=1,
            ).values("handbook_file_id").distinct().count()
            completed = int(acceptances == len(files))
            counts["handbook"] = (1, completed, Decimal(completed * 100))

    if str(user.pk) in {str(value) for value in read_json(handbook["users"], list)}:
        folder_ids = [
            folder_id for folder_id, users in models.Folders.objects.filter(
                location_id=location_id,
            ).values_list("pk", "users")
            if franchise_folder_visible(users, user.pk)
        ]
        files = models.Files.objects.filter(
            folder_id__in=folder_ids, is_read_accept=1, deleted=0,
        )
        statuses = models.UserFranchiseFileStatus.objects.filter(user_id=user.pk, file_id__in=files.values("pk"))
        total = files.exclude(pk__in=statuses.values("file_id")).count() + statuses.count()
        completed = statuses.filter(status=1).count()
        counts["franchise"] = (total, completed, progress_percent(completed, total))
    return counts, handbook_menu_visible


def course_cards(labels, counts):
    required_pending = any(
        key in REQUIRED and total > 0 and completed < total
        for key, (total, completed, _) in counts.items()
    )
    cards = []
    for key, (default_title, default_description, icon, view, tab) in COURSES.items():
        total, completed, pct = counts.get(key, (0, 0, Decimal(0)))
        if total <= 0:
            continue
        status = "done" if pct >= 100 else "progress" if pct > 0 else "not_started"
        count_status = "done" if completed >= total else "progress" if completed else "not_started"
        title_field, subtitle_field = EDITABLE[key]
        custom_description = plain_text(labels.get(subtitle_field))
        description = custom_description or default_description
        if key == "franchise" and not custom_description:
            pending = max(0, total - completed)
            description = f"{pending} file{'s' if pending != 1 else ''} to read and accept"
        cards.append({
            "key": key,
            "title": plain_text(labels.get(title_field)) or default_title,
            "description": description,
            "icon": icon, "view": view, "tab": tab,
            "percentage": float(pct), "status": status, "count_status": count_status,
            "total": total, "completed": completed,
            "status_label": {"done": "Complete", "progress": "In progress", "not_started": "Not started"}[status],
            "locked": required_pending and key not in REQUIRED,
        })

    def priority(card):
        if card["key"] not in REQUIRED:
            return 1
        return 2 if card["count_status"] == "done" else 0

    return sorted(cards, key=priority)


def current_streak(user_id):
    # The legacy streak counts distinct login dates and allows a one-day gap at the start.
    today = timezone.localdate()
    dates = models.UsersLogs.objects.filter(
        user_id=user_id,
    ).annotate(day=TruncDate("createdon")).order_by("-day").values_list("day", flat=True).distinct()
    expected = today
    streak = 0
    for day in dates.iterator():
        if not streak and day == today - timedelta(days=1):
            expected = day
        if day != expected:
            break
        streak += 1
        expected = day - timedelta(days=1)
    return streak


def load_dashboard(user, brand_id, location_id):
    from .academy_flags import flagged_courses

    snapshot = models.UsersProgress.objects.filter(user_id=user.pk).order_by("pk").values_list(
        "progress_detail", flat=True,
    ).first()
    counts = snapshot_counts(read_json(snapshot, dict))
    manual_progress, handbook_menu_visible = manual_counts(user, brand_id, location_id)
    counts.update(manual_progress)
    flags = flagged_courses(user, brand_id, location_id)
    for key in flags:
        if counts.get(key, (0,))[0] <= 0:
            counts[key] = (1, 0, Decimal(0))
    labels = location_labels(brand_id, location_id)
    courses = course_cards(labels, counts)
    for course in courses:
        flag = flags.get(course["key"])
        if flag:
            course.update(flagged=True, flag_url=flag["url"], flag_title=flag["title"])

    overall_units = [(total, done) for key, (total, done, _) in counts.items() if key != "franchise" and total > 0]
    overall = progress_percent(sum(done for _, done in overall_units), sum(total for total, _ in overall_units))
    unread = models.Mreciver.objects.filter(
        reciver=user.pk, isread=0, trash=0, archive=0,
        messageid__in=models.Messagess.objects.filter(isdraft=0, is_idea=0, trash=0).values("pk"),
    ).values("messageid").distinct().count()
    upcoming = models.Shedule.objects.filter(
        location_id=location_id, brand_id=brand_id, happen__gte=timezone.now(), active=1, deleted=0,
        reciver__regex=rf"(^|,)\s*{int(user.pk)}\s*(,|$)",
    ).count()
    return {
        "courses": courses,
        "handbook_menu_visible": handbook_menu_visible,
        "total": len(courses),
        "completed": sum(item["count_status"] == "done" for item in courses),
        "overdue": 0,  # The CI Home summary has no overdue status and displays zero.
        "in_progress": sum(item["count_status"] == "progress" for item in courses),
        "not_started": sum(item["count_status"] == "not_started" for item in courses),
        "overall": float(overall),
        "next_course": next((item for item in courses if not item["locked"] and item["status"] != "done"), None),
        "streak": current_streak(user.pk),
        "unread": unread,
        "upcoming": upcoming,
    }
