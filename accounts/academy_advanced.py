"""Advanced Program assignments, session availability and learner notes."""

from datetime import timedelta
from decimal import Decimal, InvalidOperation
from urllib.parse import urlencode

from django.db import transaction
from django.urls import reverse
from django.utils import timezone
from django.utils.html import strip_tags

from legacydb import models

from .academy_orientation import session_rows
from .academy_url_ids import encode_id


def advanced_url(**params):
    url = reverse("done_ui_advanced")
    return f"{url}?{urlencode({kind: encode_id(kind, value) for kind, value in params.items()})}" if params else url


def duration_minutes(rows):
    total = Decimal(0)
    for row in rows:
        try:
            minutes = Decimal(row["content"].times or "0")
        except InvalidOperation:
            continue
        if minutes.is_finite() and minutes > 0:
            total += minutes
    return format(total.normalize(), "f")


def load_advanced(user, brand_id, location_id):
    assigned = models.AssignByLocations.objects.filter(location_id=location_id, type="advance_program")
    available = models.AdvanceProgData.objects.filter(
        pk__in=assigned.values("program_id"), active=1, deleted=0,
    ).order_by("rank", "pk")
    programs = []
    today = timezone.localdate()
    for program in available.filter(users__regex=rf"(^|,)\s*{int(user.pk)}\s*(,|$)"):
        rows = session_rows(
            user, location_id, "advance", program.pk, models.AdvanceLinkedSessions, models.AdvanceSessions,
            models.AdvanceProgress, "bootcamp_id", approved_only=False,
        )
        release = program.issue_date and (
            timezone.localtime(program.issue_date).date() if timezone.is_aware(program.issue_date)
            else program.issue_date.date()
        )
        locked = bool(program.is_lock and release and today < release + timedelta(days=program.lock_duration or 0))
        previous = None
        for row in rows:
            row.update(url=advanced_url(program=program.pk, session=row["key"]), brand_id=brand_id,
                       location_id=location_id)
            row["pending_verification"] = row["complete"] and row["content"].verification_type == 2 and row["reviewed"] == 1
            row["locked"] = locked or bool(
                program.is_lock and not program.session_unlock and not row["complete"] and previous
                and (not previous["complete"] or previous["flagged"] or previous["pending_verification"] or (
                    previous["date"] and today < timezone.localtime(previous["date"]).date()
                    + timedelta(days=program.interval_per_session or 0)
                )),
            )
            previous = row
        completed = sum(row["complete"] and not row["pending_verification"] and not row["flagged"] for row in rows)
        title = strip_tags(program.title)
        programs.append({
            "id": program.pk, "title": title, "name": title, "url": advanced_url(program=program.pk),
            "description": strip_tags(program.description), "rows": rows, "complete": completed,
            "duration": duration_minutes(rows),
            "progress": round(100 * completed / len(rows)) if rows else 0, "locked": locked,
            "next": next((row for row in rows if not row["locked"] and (not row["complete"] or row["flagged"])), None),
        })
    enrollment = models.UsersProgramsState.objects.filter(user_id=user.pk).order_by("-start_date", "-pk").first()
    program_id = enrollment.program_id if enrollment else None
    bootcamp_id = models.DepartmentPrograms.objects.filter(pk=program_id).values_list(
        "bootcamp_id", flat=True,
    ).first() if program_id else None
    sale = available.filter(for_sale=1).exclude(pk__in=[program["id"] for program in programs])
    return {
        "advanced": programs, "sale": sale, "program": {"id": program_id}, "orientation": {"id": bootcamp_id},
        "completed_programs": sum(program["progress"] == 100 for program in programs),
        "average_progress": round(sum(program["progress"] for program in programs) / len(programs)) if programs else 0,
        "next_program": next((program for program in programs if program["next"]), None),
    }


def notes_for(user_id, session, note_type="Advance"):
    return models.MyNotes.objects.filter(
        users_id=user_id, session_id=session["key"], session_type=note_type, program_id=session["program_id"],
    ).exclude(status=0).order_by("-pk")


@transaction.atomic
def save_note(user_id, session, description, note_type="Advance"):
    models.Users.objects.select_for_update().only("pk").get(pk=user_id)
    note = notes_for(user_id, session, note_type).first()
    if note is None:
        if description:
            models.MyNotes.objects.create(
                users_id=user_id, session_id=session["key"], session_type=note_type, program_id=session["program_id"],
                sesssion_title=session["title"][:255], description=description, status=1, created=timezone.now(),
            )
    else:
        note.description = description
        note.save(update_fields=["description"])
