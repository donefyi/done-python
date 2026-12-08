"""Accreditation programs assigned to a learner in CodeIgniter."""

from urllib.parse import urlencode

from django.urls import reverse
from django.utils.html import strip_tags

from legacydb import models

from .academy_orientation import sequence, session_rows
from .academy_url_ids import encode_id


def accreditation_url(**params):
    url = reverse("done_ui_accreditation")
    encoded = {kind: encode_id(kind, value, "accreditation") for kind, value in params.items()}
    return f"{url}?{urlencode(encoded)}" if encoded else url


def load_accreditation(user, brand_id, location_id):
    enrollment = models.UsersProgramsState.objects.filter(user_id=user.pk).order_by("-start_date", "-pk").first()
    program_id = enrollment.program_id if enrollment else None
    bootcamp_id = models.DepartmentPrograms.objects.filter(pk=program_id).values_list(
        "bootcamp_id", flat=True,
    ).first() if program_id else None
    programs = []
    if program_id is not None:
        linked = models.AccreditationProgram.objects.filter(prog_id=program_id).values("accred_id")
        assigned = models.AccreditationUserDetail.objects.filter(user_id=user.pk).values("accreditation_id")
        for accreditation in models.Accreditation.objects.filter(
            pk__in=linked, deleted=0,
        ).filter(pk__in=assigned).order_by("pk"):
            rows = session_rows(
                user, None, "accreditation", accreditation.pk, models.AccreditationLinkedSessions,
                models.AccreditationSessions, models.UsersAccreditationSessionsState,
                "accreditation_id", approved_only=False,
            )
            track = sequence(rows, "accreditation")
            for row in rows:
                row.update(
                    url=accreditation_url(program=accreditation.pk, session=row["key"]),
                    brand_id=brand_id, location_id=location_id,
                    pending_verification=row["complete"] and row["content"].verification_type == 2 and row["reviewed"] == 1,
                )
            complete = sum(row["complete"] and not row["flagged"] and not row["pending_verification"] for row in rows)
            title = strip_tags(accreditation.program_name)
            programs.append({
                **track, "id": accreditation.pk, "name": title, "title": title,
                "url": accreditation_url(program=accreditation.pk), "complete": complete,
                "progress": round(100 * complete / len(rows)) if rows else 0,
            })
    return {
        "accreditation": programs, "program": {"id": program_id}, "orientation": {"id": bootcamp_id},
        "completed_programs": sum(program["progress"] == 100 for program in programs),
        "average_progress": round(sum(program["progress"] for program in programs) / len(programs)) if programs else 0,
        "next_program": next((program for program in programs if program["next"]), None),
    }
