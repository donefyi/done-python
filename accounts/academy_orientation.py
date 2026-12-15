"""Read the learner's CI orientation and induction session lists."""

import re
from datetime import datetime, timedelta, timezone as utc
from urllib.parse import parse_qs, unquote, urlencode, urlsplit

from django.core.files.storage import default_storage
from django.db.models import Q
from django.urls import reverse
from django.utils import timezone
from django.utils.html import strip_tags

from legacydb import models
from .academy_home_labels import plain_text
from .academy_url_ids import encode_id


LEGACY_ORIENTATION_URL = "https://done.fyi/app/orientation"
VIDEO_EXTENSIONS = (".mp4", ".webm", ".ogg")


def session_rows(user, location_id, track, program_id, links, content, states, program_field, *, approved_only=True):
    linked = links.objects.filter(**{program_field: program_id})
    if location_id is not None:
        available = models.AssignSessionsByLocations.objects.filter(
            location_id=location_id, type=track,
        ).values("session_id")
        linked = linked.filter(sess_id__in=available)
    ranked_sessions = {}
    for session_id, rank in linked.order_by("rank", "pk").values_list("sess_id", "rank"):
        ranked_sessions.setdefault(session_id, rank)
    session_ids = list(ranked_sessions)
    sessions = content.objects.filter(pk__in=session_ids, deleted=0)
    if approved_only:
        sessions = sessions.filter(admin_verify=1)
    sessions = sessions.in_bulk()
    progress = {}
    for state in states.objects.filter(
        user_id=user.pk, session_id__in=sessions, **{program_field: program_id},
    ).order_by("-pk"):
        progress.setdefault(state.session_id, state)

    rows = [
        {**session_row(str(session_id), sessions[session_id].title, progress.get(session_id), sessions[session_id],
                       completion_states=(1, 2) if track == "accreditation" else (1,)),
         "program_id": program_id}
        for session_id in session_ids if session_id in sessions
    ]
    if track in {"orientation", "program", "advance", "accreditation"} and rows:
        headings = iter(models.ProgramSubHeading.objects.filter(
            program_id=program_id, type=track, rank__isnull=False,
        ).order_by("rank", "pk").values_list("rank", "title"))
        heading = next(headings, None)
        for row in rows:
            titles = []
            while heading is not None and heading[0] <= ranked_sessions[int(row["key"])]:
                title = plain_text(heading[1])
                if title:
                    titles.append(title)
                heading = next(headings, None)
            row["section_headings"] = titles
    return rows


def session_row(key, title, state, content=None, *, completion_states=(1,)):
    end_date = getattr(state, "end_date", None) if content else getattr(state, "date", None)
    return {
        "key": key, "title": plain_text(title), "content": content,
        "complete": getattr(state, "success", 0) in completion_states if content else bool(getattr(state, "success", 0)),
        "flagged": getattr(state, "flagit", 0) == 2,
        "reviewed": getattr(state, "reviewd", 0),
        "date": datetime.fromtimestamp(end_date, tz=utc.utc) if end_date else None,
    }


def sequence(rows, track):
    flagged = any(row["flagged"] for row in rows)
    blocked = False
    for row in rows:
        row["locked"] = track != "onboarding" and not row["flagged"] and (flagged or blocked)
        key = row["key"]
        params = {"track": track, "session": key if key in {"ex1", "ex2"} else encode_id("session", key, track)}
        if track == "onboarding":
            params["checklist"] = encode_id("checklist", row["program_id"], track)
        row["url"] = reverse("done_ui_orientation") + "?" + urlencode(params)
        if not row["complete"]:
            blocked = True
    complete = sum(row["complete"] for row in rows)
    return {
        "rows": rows, "complete": complete,
        "progress": round(100 * complete / len(rows)) if rows else 0,
        "next": next((row for row in rows if not row["locked"] and (row["flagged"] or not row["complete"])), None),
    }


def onboarding_programs(program_id, brand_id):
    ids = models.AssignOnboardingPrograms.objects.filter(
        program_id__regex=rf"(^|,)\s*{int(program_id)}\s*(,|$)",
    ).values("onboarding_program_id")
    return models.OnboardingPrograms.objects.filter(pk__in=ids, brand_id=brand_id, active=1, deleted=0)


def load_onboarding(user, brand_id, location_id=None):
    enrollment = models.UsersProgramsState.objects.filter(
        user_id=user.pk, program_id__in=models.DepartmentPrograms.objects.filter(active=1, deleted=0).values("pk"),
    ).order_by("-start_date", "-pk").first()
    if enrollment is None:
        return {"onboarding": [], "program": {"id": None}, "orientation": {"id": None}}
    program_id = enrollment.program_id
    bootcamp_id = models.DepartmentPrograms.objects.filter(pk=program_id).values_list("bootcamp_id", flat=True).first()
    checklists = []
    for checklist in onboarding_programs(program_id, brand_id).order_by("pk"):
        ids = list(dict.fromkeys(models.AssignOnboardingSessions.objects.filter(
            program_id=checklist.pk,
        ).order_by("rank", "pk").values_list("session_id", flat=True)))
        sessions = models.OnboardingChecklistSessions.objects.filter(pk__in=ids, active=1, deleted=0)
        if location_id is not None:
            sessions = sessions.filter(Q(location_id__isnull=True) | Q(location_id__in=(0, location_id)))
        sessions = sessions.in_bulk()
        states = {}
        for state in models.UsersOnboardingSessionsState.objects.filter(
            user_id=user.pk, program_id=checklist.pk, session_id__in=sessions,
        ).order_by("-pk"):
            states.setdefault(state.session_id, state)
        rows = []
        for session_id in ids:
            if session_id not in sessions:
                continue
            session = sessions[session_id]
            row = session_row(str(session_id), session.title, states.get(session_id), session)
            due_date = (
                session.created_at + timedelta(days=session.days)
                if session.created_at and session.days is not None else None
            )
            rows.append({
                **row, "program_id": checklist.pk, "brand_id": brand_id,
                "pending_verification": row["complete"] and row["reviewed"] == 1,
                "due_date": due_date,
            })
        if rows:
            checklists.append({
                **sequence(rows, "onboarding"), "id": checklist.pk, "name": "Onboarding Checklist",
                "title": plain_text(checklist.title), "description": plain_text(checklist.description),
                "verified_count": sum(
                    row["complete"] and not row["pending_verification"] and not row["flagged"]
                    for row in rows
                ),
            })
    return {"onboarding": checklists, "program": {"id": program_id}, "orientation": {"id": bootcamp_id}}


def add_exams(rows, user_id, program, field, first_model, final_model):
    if not rows:
        return
    state = {"user_id": user_id, field: program.pk}
    if str(program.exam1) == "1":
        first = first_model.objects.filter(**state).order_by("-pk").first()
        rows.insert((len(rows) + 1) // 2, {**session_row("ex1", "First Exam", first), "program_id": program.pk})
    final = final_model.objects.filter(**state).order_by("-pk").first()
    rows.append({**session_row("ex2", "Final Exam", final), "program_id": program.pk})


def load_learning(user, brand_id, location_id):
    if user.user_type == 12 and user.ori_prog_session != 1:
        return {}
    brand_bootcamps = models.BootcampData.objects.filter(brand_id=brand_id, active=1, deleted=0)
    programs = models.DepartmentPrograms.objects.filter(
        active=1, deleted=0, bootcamp_id__in=brand_bootcamps.values("pk"),
    )
    enrollment = models.UsersProgramsState.objects.filter(
        user_id=user.pk, program_id__in=programs.values("pk"),
    ).order_by("-start_date", "-pk").first()
    if enrollment is None:
        return {}

    program = programs.get(pk=enrollment.program_id)
    bootcamp = brand_bootcamps.get(pk=program.bootcamp_id)
    orientation = session_rows(
        user, location_id, "orientation", bootcamp.pk,
        models.BootcampLinkedSessions, models.BootcampSessions, models.UsersBootcampsSessionsState, "bootcamp_id",
    )
    add_exams(orientation, user.pk, bootcamp, "bootcamp_id", models.UsersBootcampsEx1, models.UsersBootcampsEx2)
    induction = session_rows(
        user, location_id, "program", program.pk,
        models.LinkedSessions, models.ProgramSessions, models.UsersProgramsSessionsState, "program_id",
    )
    add_exams(induction, user.pk, program, "program_id", models.UsersProgramsEx1, models.UsersProgramsEx2)
    return {
        "orientation": {
            **sequence(orientation, "orientation"),
            "name": "Orientation", "title": plain_text(bootcamp.title),
            "description": plain_text(bootcamp.description),
            "id": bootcamp.pk,
        },
        "program": {
            **sequence(induction, "program"),
            "name": "Induction program", "title": strip_tags(program.program_name),
            "description": strip_tags(program.description or ""),
            "id": program.pk,
        },
    }


def media_url(value):
    value = (value or "").strip()
    try:
        parsed = urlsplit(value)
    except ValueError:
        return ""
    if parsed.scheme == "https" and parsed.hostname and not parsed.username:
        return value
    if parsed.scheme or parsed.netloc or not re.fullmatch(r"[\w .()/-]+", value):
        return ""
    if value.startswith("/") or ".." in value.split("/"):
        return ""
    return default_storage.url(value)


def video_url(value):
    value = (value or "").strip()
    if re.match(r"^(?:www\.)?done\.fyi/", value, re.IGNORECASE):
        value = "https://" + value
    try:
        parsed = urlsplit(value)
    except ValueError:
        return ""

    if (
        parsed.scheme in ("", "http", "https")
        and parsed.hostname in (None, "done.fyi", "www.done.fyi")
        and not parsed.username
        and parsed.path.lstrip("/").startswith("app/assets/videos/")
    ):
        filename = unquote(parsed.path.rsplit("/", 1)[-1])
        if re.fullmatch(r"[^/\\\x00-\x1f\x7f]+", filename) and filename.lower().endswith(VIDEO_EXTENSIONS):
            return default_storage.url(filename)
        return ""
    return media_url(value)


def youtube_video_id(value):
    url = urlsplit(value)
    youtube_id = ""
    if url.hostname == "youtu.be":
        youtube_id = url.path.strip("/").split("/")[0]
    elif url.hostname in {"youtube.com", "www.youtube.com", "m.youtube.com", "www.youtube-nocookie.com"}:
        youtube_id = parse_qs(url.query).get("v", [""])[0]
        if not youtube_id and url.path.startswith(("/embed/", "/shorts/")):
            youtube_id = url.path.split("/")[2]
    return youtube_id if re.fullmatch(r"[\w-]{11}", youtube_id, flags=re.ASCII) else ""


def player_content(session):
    content = session["content"]
    if content is None:
        return {}

    video = video_url(content.video_link)
    url = urlsplit(video)
    return {
        "description": plain_text(re.sub(r"<br\b[^>]*>|</(?:p|div|li)\s*>", "\n",
                                         content.description or "", flags=re.I)),
        "learning_objects": plain_text(re.sub(r"<br\b[^>]*>", "\n", content.learning_objects or "", flags=re.I)),
        "video": video,
        "youtube": youtube_video_id(video),
        "inline_video": url.path.lower().endswith(VIDEO_EXTENSIONS),
        "audio": media_url(content.audio_link),
        "documents": list(dict.fromkeys(filter(None, (
            media_url(content.pdf_link), media_url(content.pdf_link1),
            media_url(content.pdf_link2), media_url(content.pdf_link3),
        )))),
        "needs_assessment": bool(content.quiz or content.questions or content.verification_type == 2),
        "has_quiz": content.verification_type == 1,
        "live_verification": content.verification_type == 2,
    }
