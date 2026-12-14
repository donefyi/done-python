"""Manage CI Orientation Sessions and their location assignments."""

import json
import os
from html import escape
from pathlib import PurePosixPath
from urllib.error import URLError
from urllib.parse import urlencode, urlsplit
from urllib.request import Request, urlopen
from uuid import uuid4

from botocore.exceptions import BotoCoreError, ClientError
from django.core.files.storage import default_storage
from django.db import transaction
from django.db.models import Max, Q
from django.shortcuts import get_object_or_404
from django.urls import reverse
from django.utils import timezone

from legacydb import models

from . import academy_orientation_settings as programs
from .academy_handbook_settings import validated_files
from .academy_home_labels import plain_text
from .academy_mvv import content_lines
from .academy_settings import can_list_users
from .academy_template_settings import video_upload
from .academy_url_ids import decode_id, encode_id


SCOPE = "orientation-sessions-settings"


def allowed(user):
    routes = {"orientations", "orientations/list_all_sessions", "bootcamps", "bootcamps/list_all_sessions"}
    return bool(user.account_id and (can_list_users(user) or any(
        url.strip("/").casefold().removeprefix("app/") in routes
        for url in models.RequestPermissions.objects.filter(role_id=user.user_type, permission=1).values_list("url", flat=True)
    )))


def panel_url(**params):
    url = reverse("done_ui_settings_panel", args=["orientsessions"])
    return f"{url}?{urlencode(params)}" if params else url


def sessions_at(brand_id, location_id):
    assignments = models.AssignSessionsByLocations.objects.filter(location_id=location_id, type="orientation")
    return models.BootcampSessions.objects.filter(brand_id=brand_id, deleted=0, pk__in=assignments.values("session_id"))


def context(brand_id, location_id, params, token=None, tab=""):
    sessions = sessions_at(brand_id, location_id)
    current = get_object_or_404(sessions, pk=decode_id("session", token, SCOPE)) if token else None
    catalog = list(programs.programs_at(location_id).order_by("title", "pk"))
    query, active, program_filter = params.get("q", "").strip()[:100], params.get("active", ""), params.get("program_filter", "")
    if query:
        sessions = sessions.filter(Q(title__icontains=query) | Q(ref__icontains=query))
    if active in {"0", "1"}:
        sessions = sessions.filter(active=int(active))
    if program_filter and any(str(program.pk) == program_filter for program in catalog):
        links = models.BootcampLinkedSessions.objects.filter(bootcamp_id=program_filter)
        sessions = sessions.filter(pk__in=links.values("sess_id"))
    filters = {"q": query, "active": active, "program_filter": program_filter}
    rows = list(sessions.order_by("-pk"))
    for row in rows:
        row.token = encode_id("session", row.pk, SCOPE)
        row.display_title = plain_text(row.title)
        row.edit_url = panel_url(**filters, session=row.token, tab="edit")
        row.questions_url = panel_url(**filters, session=row.token, tab="questions")
    for program in catalog:
        program.display_title = plain_text(program.title)
    questions = []
    if current and tab == "questions":
        if current.verification_type == 2:
            questions = [(plain_text(row.question), plain_text(row.answer)) for row in
                         models.LiveVerificationQuestion.objects.filter(session_id=current.pk, type="orientation").order_by("pk")]
        else:
            questions = [(plain_text(row.question_text), "") for row in
                         models.BootcampQuestions.objects.filter(session_id=current.pk).order_by("pk")]
    return {**filters, "sessions": rows, "catalog": catalog, "current": current, "token": token,
            "tab": tab, "panel_url": panel_url(), "questions": questions,
            "title": plain_text(current.title) if current else "",
            "description": "\n".join(content_lines(current.description)) if current else "",
            "objectives": "\n".join(content_lines(current.learning_objects)) if current else ""}


def html_text(value):
    return escape(value).replace("\r\n", "\n").replace("\n", "<br>")


def save(actor, brand_id, location_id, post, uploads):
    stored = []
    try:
        with transaction.atomic():
            return save_locked(actor, brand_id, location_id, post, uploads, stored)
    except Exception:
        for key in stored:
            try:
                default_storage.delete(key)
            except (BotoCoreError, ClientError, OSError):
                pass
        raise


def save_locked(actor, brand_id, location_id, post, uploads, stored):
    action, token = post.get("action"), post.get("session")
    if action not in {"create", "edit", "activate", "deactivate", "delete", "question", "approve"}:
        raise ValueError("Choose a session action.")
    location = models.Locations.objects.select_for_update().only("admin_verification").get(pk=location_id)
    current = get_object_or_404(sessions_at(brand_id, location_id).select_for_update(),
                               pk=decode_id("session", token, SCOPE)) if action != "create" else None
    if action == "question":
        add_question(actor, current, post)
        return token, "questions", "Question added."
    if action == "approve":
        if actor.user_type != 13:
            raise ValueError("Only administrators can approve sessions.")
        current.admin_verify = 1
        current.save(update_fields=["admin_verify"])
        return None, "", "Session approved."
    if action in {"activate", "deactivate", "delete"}:
        current.active = int(action == "activate")
        current.deleted = int(action == "delete")
        current.save(update_fields=["active", "deleted"])
        if action == "delete":
            models.Logs.objects.create(users_id=actor.pk, reftable="bootcamp_sessions", refid=current.pk,
                                       action="Session deleted", date_time=timezone.now(), status=1, atype=0, data="")
        return None, "", {"activate": "Session activated.", "deactivate": "Session deactivated.", "delete": "Session deleted."}[action]

    title, description, objectives, reference = (post.get(field, "").strip() for field in ("title", "description", "objectives", "ref"))
    duration, verification = post.get("times", "").strip(), post.get("verification")
    if not title or not description or len(title) > 250 or len(reference) > 250 or verification not in {"1", "2"}:
        raise ValueError("Enter a title, description, and assessment type.")
    if not duration or len(duration) > 255:
        raise ValueError("Enter a session duration, such as 30 mins.")
    if any(len(html_text(value).encode("utf-8")) > 65535 for value in (description, objectives)):
        raise ValueError("Shorten the description or learning objectives.")
    program_id = post.get("program", "") if current is None else ""
    program = get_object_or_404(programs.programs_at(location_id).select_for_update(),
                                pk=decode_id("program", program_id, SCOPE)) if program_id else None
    now = timezone.now()
    fields = dict(title=escape(title), description=html_text(description), learning_objects=html_text(objectives), ref=reference,
                  times=duration, verification_type=int(verification), show_answers_on_fail=int(post.get("show_answers") == "yes"),
                  intro_video_check=int(post.get("intro") == "yes"), outro_video_check=int(post.get("outro") == "yes"))
    if current:
        for field, value in (("description", description), ("learning_objects", objectives)):
            if value.replace("\r\n", "\n") == "\n".join(content_lines(getattr(current, field))):
                fields.pop(field)
    video_link = post.get("video_link", "").strip()
    video = video_upload(uploads.get("video"))
    if video and video_link:
        raise ValueError("Choose an uploaded video or a video link.")
    if video_link:
        base = urlsplit(video_link)
        if base.scheme != "https" or not base.hostname or base.username or len(video_link) > 250:
            raise ValueError("Enter a valid HTTPS video link of up to 250 characters.")
        fields["video_link"] = video_link
    if video:
        upload, suffix, _ = video
        stored.append(default_storage.save(f"orientation_{uuid4().hex}.{suffix}", upload))
        fields["video_link"] = stored[-1]
    if post.get("remove_video") == "yes" and "video_link" not in fields:
        fields["video_link"] = ""
    for field in ("pdf_link", "pdf_link1", "pdf_link2", "pdf_link3", "audio_link"):
        upload = uploads.get(field)
        if not upload:
            continue
        suffix = PurePosixPath(upload.name).suffix.lower()
        if field == "audio_link":
            header = upload.read(12)
            upload.seek(0)
            valid = ((suffix == ".ogg" and header.startswith(b"OggS")) or
                     (suffix == ".wav" and header.startswith(b"RIFF") and header[8:12] == b"WAVE") or
                     (suffix == ".mp3" and (header.startswith(b"ID3") or len(header) > 1 and header[0] == 255 and header[1] & 224 == 224)))
            if not valid or upload.size > 50 * 1024 * 1024:
                raise ValueError("Choose a WAV, MP3, or OGG audio file under 50 MB.")
        else:
            if suffix not in ({".pdf"} if field == "pdf_link3" else {".pdf", ".jpg", ".jpeg", ".png"}):
                raise ValueError("Choose a PDF or image attachment. Slides require a PDF.")
            validated_files([upload], "pdf" if suffix == ".pdf" else "image")
        stored.append(default_storage.save(f"orientation_{uuid4().hex}{suffix}", upload))
        fields[field] = stored[-1]
    if current:
        models.BootcampSessions.objects.filter(pk=current.pk).update(updated_at=now, **fields)
        save_galleries(current.pk, brand_id, location_id, fields)
        return token, "edit", "Session updated."
    current = models.BootcampSessions.objects.create(
        brand_id=brand_id, location_id=location_id, account_id=actor.account_id, user_id=actor.pk,
        active=1, deleted=0, step_nb=0,
        admin_verify=int(actor.user_type == 13 or location.admin_verification == 0), is_corporate=0, is_edit=0,
        is_video_subtitle=0, created_at=now, **fields,
    )
    models.AssignSessionsByLocations.objects.create(
        session_id=current.pk, location_id=location_id, type="orientation", created_at=now,
    )
    save_galleries(current.pk, brand_id, location_id, fields)
    if program:
        links = models.BootcampLinkedSessions.objects.filter(bootcamp_id=program.pk)
        ranks = [links.aggregate(last=Max("rank"))["last"], programs.sections(program).aggregate(last=Max("rank"))["last"]]
        links.create(bootcamp_id=program.pk, sess_id=current.pk, rank=max(-1 if rank is None else rank for rank in ranks) + 1)
        programs.seed_session_states(program.pk, [current.pk])
    return encode_id("session", current.pk, SCOPE), "questions", "Session created."


def save_galleries(session_id, brand_id, location_id, fields):
    scope = {"session_id": session_id, "type": "orientation"}
    defaults = {"brand_id": brand_id, "location_id": location_id, "title": fields["title"]}
    videos = models.VideoGallery.objects.filter(**scope)
    documents = models.DocumentGallery.objects.filter(**scope)
    if "video_link" in fields:
        if fields["video_link"]:
            changes = {**defaults, "video_link": fields["video_link"]}
            if not videos.update(**changes):
                videos.create(**scope, **changes)
        else:
            videos.delete()
    else:
        videos.update(title=fields["title"])
    pdfs = {key: fields[key] for key in ("pdf_link", "pdf_link1", "pdf_link2", "pdf_link3") if key in fields}
    if pdfs:
        changes = {**defaults, **pdfs}
        if not documents.update(**changes):
            documents.create(**scope, **changes)
    else:
        documents.update(title=fields["title"])


def add_question(actor, session, post):
    text = post.get("question", "").strip()
    if not text or len(text) > 2000:
        raise ValueError("Enter a question of up to 2,000 characters.")
    if session.verification_type == 2:
        answer = post.get("expected", "").strip()
        weight = post.get("weight", "")
        if len(answer) > 2000 or weight not in {"1", "2", "3", "4", "5"}:
            raise ValueError("Choose a weight from 1 to 5 and keep the expected answer under 2,000 characters.")
        models.LiveVerificationQuestion.objects.create(
            session_id=session.pk, type="orientation", question=escape(text), answer=escape(answer),
            rating=int(weight), created=timezone.now(),
        )
        return
    choices = [value.strip() for value in post.getlist("answer")]
    correct = post.get("correct", "")
    if len(choices) != 4 or any(not value or len(value) > 500 for value in choices) or correct not in {"0", "1", "2", "3"}:
        raise ValueError("Enter four answers and mark the correct answer.")
    question = models.BootcampQuestions.objects.create(
        session_id=session.pk, question_text=escape(text), qtype=1, media_type="", includes="",
        times="00:30", user_id=str(actor.pk), is_true_false="",
    )
    models.BootcampQuestionsAnswers.objects.bulk_create([
        models.BootcampQuestionsAnswers(question_id=question.pk, answer_text=escape(value), user_id=actor.pk,
                                      answer_validity=int(str(index) == correct), deleted=0)
        for index, value in enumerate(choices)
    ])


def generate_draft(prompt):
    key = os.environ.get("ANTHROPIC_API_KEY")
    if not key:
        raise RuntimeError("AI Assist is unavailable because the server API key is missing.")
    if not prompt or len(prompt) > 8000:
        raise ValueError("Describe what the session should cover in up to 8,000 characters.")
    request = Request("https://api.anthropic.com/v1/messages", data=json.dumps({
        "model": os.environ.get("ANTHROPIC_MODEL", "claude-sonnet-4-6"), "max_tokens": 1800,
        "system": "Draft a hospitality orientation lesson. Return a JSON object with title, objective, narrative, and keyPoints.",
        "messages": [{"role": "user", "content": prompt}],
    }).encode(), headers={"x-api-key": key, "anthropic-version": "2023-06-01", "Content-Type": "application/json"})
    try:
        with urlopen(request, timeout=30) as response:
            return json.load(response)
    except (URLError, OSError, ValueError) as error:
        raise RuntimeError("AI Assist could not generate a draft. Try again shortly.") from error
