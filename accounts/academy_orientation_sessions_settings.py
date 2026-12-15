"""Manage CI Orientation Sessions and their location assignments."""

import json
import os
from dataclasses import dataclass
from html import escape
from html.parser import HTMLParser
from pathlib import PurePosixPath
from urllib.error import URLError
from urllib.parse import urlencode, urlsplit
from urllib.request import Request, urlopen
from uuid import uuid4

from botocore.exceptions import BotoCoreError, ClientError
from django.core.files.storage import default_storage
from django.core.paginator import Paginator
from django.db import transaction
from django.db.models import Count, Max, Q, Sum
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
QUESTION_TYPES = {"single": ("Multiple choice", 1), "multiple": ("Multiple answers", 3),
                  "tf": ("True / False", 4), "yn": ("Yes / No", 4), "text": ("Text", 2)}


@dataclass(frozen=True)
class SessionSettings:
    track: str
    panel: str
    label: str
    scope: str
    sessions: type
    links: type
    link_field: str
    questions: tuple
    view_type: int | None
    minimum_field: str


ORIENTATION = SessionSettings(
    "orientation", "orientsessions", "Orientation Sessions", SCOPE, models.BootcampSessions,
    models.BootcampLinkedSessions, "bootcamp_id", (models.BootcampQuestions, models.BootcampQuestionsAnswers),
    1, "session_min_questions",
)
PROGRAM = SessionSettings(
    "program", "programsessions", "Program Sessions", "program-sessions-settings", models.ProgramSessions,
    models.LinkedSessions, "program_id", (models.SessionsQuestions, models.SessionsQuestionsAnswers),
    2, "prog_session_min_questions",
)


ADVANCED = SessionSettings(
    "advance", "advsessions", "Advanced Program Sessions", "advanced-sessions-settings", models.AdvanceSessions,
    models.AdvanceLinkedSessions, "bootcamp_id", (models.BootcampQuestionsAdv, models.BootcampQuestionsAnswersAdv),
    3, "adv_session_min_questions",
)
ACCREDITATION = SessionSettings(
    "accreditation", "accredsessions", "Accreditation Sessions", "accreditation-sessions-settings",
    models.AccreditationSessions, models.AccreditationLinkedSessions, "accreditation_id",
    (models.AccreditationQuestions, models.AccreditationQuestionsAnswers), None, "accreditation_min_question",
)
SESSION_PANELS = {settings.panel: settings for settings in (ORIENTATION, PROGRAM, ADVANCED, ACCREDITATION)}


def allowed(user, settings=ORIENTATION):
    routes = {
        "program": {"departments", "departments/list_all_sessions"},
        "orientation": {"orientations", "orientations/list_all_sessions", "bootcamps", "bootcamps/list_all_sessions"},
        "advance": {"advance", "advance/list_all_sessions"},
        "accreditation": {"accreditation", "accreditation/list_all_sessions"},
    }[settings.track]
    return bool(user.account_id and (can_list_users(user) or any(
        url.strip("/").casefold().removeprefix("app/") in routes
        for url in models.RequestPermissions.objects.filter(role_id=user.user_type, permission=1).values_list("url", flat=True)
    )))


def panel_url(settings=ORIENTATION, **params):
    url = reverse("done_ui_settings_panel", args=[settings.panel])
    return f"{url}?{urlencode(params)}" if params else url


def sessions_at(brand_id, location_id, settings=ORIENTATION):
    assignments = models.AssignSessionsByLocations.objects.filter(location_id=location_id, type=settings.track)
    scope = Q(pk__in=assignments.values("session_id"))
    if settings == ACCREDITATION:
        scope |= Q(location_id=location_id)
    return settings.sessions.objects.filter(scope, brand_id=brand_id, deleted=0)


def program_catalog(actor, brand, location):
    from .academy_departments_settings import department_programs, departments_at

    departments = departments_at(actor, brand, location).order_by("dep_name", "pk")
    return departments, department_programs(departments.values("pk"))


def linked_program_catalog(brand_id, location_id, settings, *, writable=False):
    if settings == ACCREDITATION:
        from .academy_accreditation_settings import accreditations_at

        return accreditations_at(brand_id, location_id, writable=writable)
    if settings == ADVANCED:
        from .academy_advanced_settings import assignments, programs_at

        catalog = programs_at(brand_id, location_id)
        if writable:
            shared = assignments().exclude(location_id=location_id).values("program_id")
            catalog = catalog.filter(is_corporate=0).exclude(pk__in=shared)
        return catalog
    return programs.programs_at(location_id)


def context(brand_id, location_id, params, token=None, tab="", *, settings=ORIENTATION, actor=None, export=False):
    sessions = sessions_at(brand_id, location_id, settings)
    current = get_object_or_404(sessions, pk=decode_id("session", token, settings.scope)) if token else None
    question_model, answer_model = settings.questions
    department_options = []
    program_departments = {}
    assignable_programs = None
    if settings == PROGRAM:
        from .academy_departments_settings import department_programs

        departments, available = program_catalog(actor, {"id": brand_id}, {"id": location_id})
        department_options = [(row.pk, plain_text(row.dep_name)) for row in departments]
        names = dict(department_options)
        catalog = list(available.order_by("program_name", "pk"))
        for row in catalog:
            row.display_title = plain_text(row.program_name)
            program_departments[row.pk] = {names[row.dep_id]} if row.dep_id in names else set()
        for program_id, dep_id in models.LinkedProgram.objects.filter(
            dep_id__in=names, program_id__in=program_departments,
        ).values_list("program_id", "dep_id"):
            program_departments[program_id].add(names[dep_id])
        for row in catalog:
            groups = ", ".join(sorted(program_departments[row.pk]))
            if groups:
                row.display_title = f"{groups} / {row.display_title}"
    else:
        title_field = "program_name" if settings == ACCREDITATION else "title"
        catalog = list(linked_program_catalog(brand_id, location_id, settings).order_by(title_field, "pk"))
        for row in catalog:
            row.display_title = plain_text(getattr(row, title_field))
        if settings in (ADVANCED, ACCREDITATION):
            writable_ids = set(linked_program_catalog(brand_id, location_id, settings, writable=True).values_list("pk", flat=True))
            assignable_programs = [row for row in catalog if row.pk in writable_ids]
    query, active, program_filter = params.get("q", "").strip()[:100], params.get("active", ""), params.get("program_filter", "")
    if query:
        sessions = sessions.filter(Q(title__icontains=query) | Q(ref__icontains=query))
    if settings == PROGRAM and any(str(pk) == program_filter for pk, _ in department_options):
        links = settings.links.objects.filter(program_id__in=department_programs([int(program_filter)]).values("pk"))
        sessions = sessions.filter(pk__in=links.values("sess_id"))
    elif settings != PROGRAM and any(str(program.pk) == program_filter for program in catalog):
        links = settings.links.objects.filter(**{settings.link_field: program_filter})
        sessions = sessions.filter(pk__in=links.values("sess_id"))
    filters = {"q": query, "active": active, "program_filter": program_filter}
    all_count = sessions.count()
    active_count = sessions.filter(active=1).count()
    status_tabs = [
        ("", "All", all_count),
        ("1", "Active", active_count),
        ("0", "Inactive", all_count - active_count),
    ]
    if active in {"0", "1"}:
        sessions = sessions.filter(active=int(active))
    sessions = sessions.order_by("-pk")
    session_page = None if export else Paginator(sessions, 25).get_page(params.get("page"))
    rows = list(sessions if session_page is None else session_page.object_list)
    page_filters = filters if session_page is None else {**filters, "page": session_page.number}
    previous_url = next_url = None
    if session_page and session_page.has_previous():
        previous_url = panel_url(settings, **{**filters, "page": session_page.previous_page_number()})
    if session_page and session_page.has_next():
        next_url = panel_url(settings, **{**filters, "page": session_page.next_page_number()})
    ids = [row.pk for row in rows]
    counts = dict(question_model.objects.filter(session_id__in=ids).order_by()
                  .values("session_id").annotate(total=Count("pk")).values_list("session_id", "total"))
    views = dict(models.SessionVideoViews.objects.filter(session_id__in=ids, type=settings.view_type).order_by()
                 .values("session_id").annotate(total=Sum("count")).values_list("session_id", "total")) if settings.view_type else {}
    program_names = {program.pk: program.display_title for program in catalog}
    linked_names = {}
    for session_id, program_id in settings.links.objects.filter(
        sess_id__in=ids, **{f"{settings.link_field}__in": program_names},
    ).order_by(settings.link_field).values_list("sess_id", settings.link_field).distinct():
        labels = sorted(program_departments.get(program_id, ())) or [program_names[program_id]]
        linked_names.setdefault(session_id, []).extend(labels)
    for row in rows:
        row.token = encode_id("session", row.pk, settings.scope)
        row.display_title = plain_text(row.title)
        row.edit_url = panel_url(settings, **page_filters, session=row.token, tab="edit")
        row.questions_url = panel_url(settings, **page_filters, session=row.token, tab="questions")
        row.program_names = ", ".join(dict.fromkeys(linked_names.get(row.pk, ())))
        row.question_count = counts.get(row.pk, 0)
        row.views = views.get(row.pk, 0) if settings.view_type else "—"
    questions = []
    minimum = 0
    if current and tab == "questions":
        if current.verification_type == 2:
            questions = [(plain_text(row.question), plain_text(row.answer)) for row in
                         models.LiveVerificationQuestion.objects.filter(session_id=current.pk, type=settings.track).order_by("pk")]
        else:
            rows_q = list(question_model.objects.filter(session_id=current.pk).order_by("pk"))
            answers = {}
            for answer in answer_model.objects.filter(
                question_id__in=[row.pk for row in rows_q], deleted=0,
            ).order_by("pk"):
                answers.setdefault(answer.question_id, []).append(answer)
            labels = {1: "Multiple choice", 2: "Text", 3: "Multiple answers", 4: "True / False or Yes / No", 5: "Video response"}
            questions = [{
                "id": row.pk, "text": plain_text(row.question_text), "type": labels.get(row.qtype, "Question"),
                "answer": plain_text(row.includes) if row.qtype == 2 else ", ".join(
                    plain_text(item.answer_text) for item in answers.get(row.pk, ()) if item.answer_validity == 1
                ),
                "choices": [plain_text(item.answer_text) for item in answers.get(row.pk, ())],
            } for row in rows_q]
            for row, question in zip(rows_q, questions):
                items = answers.get(row.pk, ())
                question["options"] = [{"text": plain_text(item.answer_text), "correct": item.answer_validity == 1}
                                       for item in items]
                kind = {1: "single", 2: "text", 3: "multiple"}.get(row.qtype)
                if row.qtype == 4:
                    kind = "yn" if {option["text"].casefold() for option in question["options"]} == {"yes", "no"} else "tf"
                if kind:
                    question["edit"] = {
                        "id": row.pk, "question": question["text"], "type": kind,
                        "minutes": row.times, "expected": plain_text(row.includes),
                        "options": question["options"],
                    }
            minimum = models.ExamsConfig.objects.filter(brand_id=brand_id).order_by("pk").values_list(
                settings.minimum_field, flat=True,
            ).first() or 7
    return {**filters, "sessions": rows, "catalog": catalog, "current": current, "token": token,
            "assignable_programs": catalog if assignable_programs is None else assignable_programs,
            "status_tabs": [(label, count, value == active, panel_url(settings, **{**filters, "active": value}))
                            for value, label, count in status_tabs],
            "export_url": panel_url(settings, **filters, export="csv"),
            "tab": tab, "panel_url": panel_url(settings), "questions": questions,
            "panel_id": settings.panel, "session_page_label": settings.label,
            "program_sessions_panel": settings == PROGRAM, "department_options": department_options,
            "session_action_icons": settings in (ADVANCED, ACCREDITATION),
            "objectives_maxlength": 250 if settings == ACCREDITATION else None,
            "session_program_label": {"orientation": "Orientation program", "program": "Department / Program",
                                      "advance": "Advanced program", "accreditation": "Accreditation"}[settings.track],
            "remaining_questions": max(0, minimum - len(questions)), "minimum_questions": minimum,
            "session_page": session_page, "previous_url": previous_url, "next_url": next_url,
            "return_url": panel_url(settings, **page_filters),
            "create_url": panel_url(settings, **page_filters, tab="create"),
            "title": plain_text(current.title) if current else "",
            "description_html": session_description_html(current.description) if current else "",
            "objectives": "\n".join(content_lines(current.learning_objects)) if current else ""}


def html_text(value):
    return escape(value).replace("\r\n", "\n").replace("\n", "<br>")


class SessionDescriptionParser(HTMLParser):
    """Keep editor formatting without allowing attributes or embedded content."""

    tags = {"b", "strong", "i", "em", "u", "p", "div", "br", "ul", "ol", "li"}

    def __init__(self):
        super().__init__()
        self.parts = []
        self.open_tags = []

    def handle_starttag(self, tag, attrs):
        if tag in self.tags:
            self.parts.append(f"<{tag}>")
            if tag != "br":
                self.open_tags.append(tag)

    def handle_endtag(self, tag):
        if tag in self.open_tags:
            while self.open_tags:
                opened = self.open_tags.pop()
                self.parts.append(f"</{opened}>")
                if opened == tag:
                    break

    def handle_data(self, data):
        if not self.cdata_elem:
            self.parts.append(escape(data))


def session_description_html(value):
    parser = SessionDescriptionParser()
    parser.feed(value or "")
    parser.close()
    return "".join(parser.parts + [f"</{tag}>" for tag in reversed(parser.open_tags)])


def save(actor, brand_id, location_id, post, uploads, settings=ORIENTATION):
    stored = []
    try:
        with transaction.atomic():
            return save_locked(actor, brand_id, location_id, post, uploads, stored, settings)
    except Exception:
        cleanup_uploads(stored)
        raise


def cleanup_uploads(stored):
    for key in stored:
        try:
            default_storage.delete(key)
        except (BotoCoreError, ClientError, OSError):
            pass


def save_locked(actor, brand_id, location_id, post, uploads, stored, settings=ORIENTATION):
    action, token = post.get("action"), post.get("session")
    if action not in {"create", "edit", "activate", "deactivate", "delete", "question", "question_edit", "approve",
                      "bulk_deactivate", "bulk_delete", "question_delete", "question_batch"}:
        raise ValueError("Choose a session action.")
    location = models.Locations.objects.select_for_update().only("admin_verification").get(pk=location_id)
    question_model, answer_model = settings.questions
    available = sessions_at(brand_id, location_id, settings)
    if action in {"bulk_deactivate", "bulk_delete"}:
        tokens = set(filter(None, post.get("selected_sessions", "").split(",")))
        if not tokens:
            raise ValueError("Select at least one session.")
        ids = {decode_id("session", value, settings.scope) for value in tokens}
        targets = available.filter(pk__in=ids, is_corporate=0)
        records = list(targets.select_for_update().values_list("pk", flat=True))
        if len(records) != len(ids):
            raise ValueError("Some selected sessions are no longer available for bulk changes.")
        if action == "bulk_delete":
            targets.update(active=0, deleted=1)
            now = timezone.now()
            models.Logs.objects.bulk_create([
                models.Logs(users_id=actor.pk, reftable=settings.sessions._meta.db_table, refid=pk, action="Session deleted",
                            date_time=now, status=1, atype=0, data="") for pk in records
            ])
            return None, "", f"Deleted {len(records)} selected sessions."
        targets.update(active=0)
        return None, "", f"Deactivated {len(records)} selected sessions."
    current = get_object_or_404(available.select_for_update(),
                               pk=decode_id("session", token, settings.scope)) if action != "create" else None
    if action in {"question", "question_edit"}:
        question = None
        if action == "question_edit":
            question = get_object_or_404(question_model.objects.select_for_update(),
                                         session_id=current.pk, qtype__in=(1, 2, 3, 4),
                                         pk=decode_id("question", post.get("question_id"), settings.scope))
        add_question(actor, current, post, uploads, stored, question=question, tables=settings.questions, track=settings.track)
        return token, "questions", "Question updated." if question else "Question added."
    if action == "question_delete":
        question = get_object_or_404(question_model, session_id=current.pk,
                                     pk=decode_id("question", post.get("question_id"), settings.scope))
        answer_model.objects.filter(question_id=question.pk).update(deleted=1)
        question.delete()
        return token, "questions", "Question removed."
    if action == "question_batch":
        if current.verification_type == 2:
            raise ValueError("Open a quiz session to save generated questions.")
        drafts = post.get("drafts", "")
        if len(drafts) > 250000:
            raise ValueError("The draft is too large.")
        for draft in validate_drafts(json.loads(drafts)):
            save_quiz_question(actor, current, draft, tables=settings.questions)
        return token, "questions", "Generated questions saved."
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
            models.Logs.objects.create(users_id=actor.pk, reftable=settings.sessions._meta.db_table, refid=current.pk,
                                       action="Session deleted", date_time=timezone.now(), status=1, atype=0, data="")
        return None, "", {"activate": "Session activated.", "deactivate": "Session deactivated.", "delete": "Session deleted."}[action]

    title, description, objectives, reference = (post.get(field, "").strip() for field in ("title", "description", "objectives", "ref"))
    rich_description = post.get("description_html")
    description_html = html_text(description) if rich_description is None else session_description_html(rich_description)
    duration, verification = post.get("times", "").strip(), post.get("verification")
    if not title or not content_lines(description_html) or len(title) > 250 or len(reference) > 250 or verification not in {"1", "2"}:
        raise ValueError("Enter a title, description, and assessment type.")
    if not duration or len(duration) > (250 if settings == ACCREDITATION else 255):
        raise ValueError("Enter a session duration, such as 30 mins.")
    if any(len(markup.encode("utf-8")) > 65535 for markup in (description_html, html_text(objectives))):
        raise ValueError("Shorten the description or learning objectives.")
    objectives_markup = html_text(objectives)
    if settings == ACCREDITATION and len(objectives_markup) > 250:
        raise ValueError("Shorten the accreditation learning objectives to fit the 250-character field.")
    program_id = post.get("program", "") if current is None else ""
    program = None
    if program_id:
        catalog = (program_catalog(actor, {"id": brand_id}, {"id": location_id})[1]
                   if settings == PROGRAM else linked_program_catalog(brand_id, location_id, settings, writable=True))
        program = get_object_or_404(catalog.select_for_update(), pk=decode_id("program", program_id, settings.scope))
        if settings == PROGRAM and not (program.msg_desc or program.description):
            raise ValueError("Save the program’s job description before assigning sessions, or create the session without a program.")
    now = timezone.now()
    fields = dict(title=escape(title), description=description_html, learning_objects=objectives_markup, ref=reference,
                  times=duration, verification_type=int(verification), show_answers_on_fail=int(post.get("show_answers") == "yes"),
                  intro_video_check=int(post.get("intro") == "yes"), outro_video_check=int(post.get("outro") == "yes"))
    if current:
        if rich_description is not None:
            if description_html == session_description_html(current.description):
                fields.pop("description")
        elif description.replace("\r\n", "\n") == "\n".join(content_lines(current.description)):
            fields.pop("description")
        if objectives.replace("\r\n", "\n") == "\n".join(content_lines(current.learning_objects)):
            fields.pop("learning_objects")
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
        settings.sessions.objects.filter(pk=current.pk).update(updated_at=now, **fields)
        save_galleries(current.pk, brand_id, location_id, fields, settings.track)
        return token, "edit", "Session updated."
    if settings == PROGRAM:
        fields["type"] = 0
    if settings == ACCREDITATION:
        fields["rank"] = 0
    else:
        fields.update(step_nb=0, is_video_subtitle=0)
    current = settings.sessions.objects.create(
        brand_id=brand_id, location_id=location_id, account_id=actor.account_id, user_id=actor.pk,
        active=1, deleted=0,
        admin_verify=int(actor.user_type == 13 or location.admin_verification == 0), is_corporate=0, is_edit=0,
        created_at=now, **fields,
    )
    models.AssignSessionsByLocations.objects.create(
        session_id=current.pk, location_id=location_id, type=settings.track, created_at=now,
    )
    save_galleries(current.pk, brand_id, location_id, fields, settings.track)
    if program:
        link_data = {settings.link_field: program.pk}
        links = settings.links.objects.filter(**link_data)
        ranks = [links.aggregate(last=Max("rank"))["last"]]
        headings = models.ProgramSubHeading.objects.filter(program_id=program.pk, type=settings.track)
        ranks.append(headings.aggregate(last=Max("rank"))["last"])
        links.create(sess_id=current.pk, rank=max(-1 if rank is None else rank for rank in ranks) + 1, **link_data)
        if settings == PROGRAM:
            from .academy_departments_settings import seed_program_states

            seed_program_states(program.pk, [current.pk])
        elif settings == ORIENTATION:
            programs.seed_session_states(program.pk, [current.pk])
    return encode_id("session", current.pk, settings.scope), "questions", "Session created."


def save_galleries(session_id, brand_id, location_id, fields, track="orientation"):
    scope = {"session_id": session_id, "type": track}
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


def add_question(actor, session, post, uploads, stored, *, question=None, tables=None, track="orientation"):
    text = post.get("question", "").strip()
    if not text or len(text) > 2000:
        raise ValueError("Enter a question of up to 2,000 characters.")
    if session.verification_type == 2:
        answer = post.get("expected", "").strip()
        weight = post.get("weight", "")
        if len(answer) > 2000 or weight not in {"1", "2", "3", "4", "5"}:
            raise ValueError("Choose a weight from 1 to 5 and keep the expected answer under 2,000 characters.")
        models.LiveVerificationQuestion.objects.create(
            session_id=session.pk, type=track, question=escape(text), answer=escape(answer),
            rating=int(weight), created=timezone.now(),
        )
        return
    correct = post.getlist("correct")
    if any(not value.isascii() or not value.isdecimal() or len(value) > 2 for value in correct):
        raise ValueError("Choose valid correct answers.")
    draft = validate_drafts([{
        "question": text, "type": post.get("question_type", "single"), "minutes": post.get("minutes", "0.5"),
        "answers": post.getlist("answer"), "correct": [int(value) for value in correct], "expected": post.get("expected", ""),
    }])[0]
    upload = uploads.get("question_media")
    media_type = post.get("media_type", "")
    path = ""
    if upload:
        if media_type == "image":
            suffix, _ = validated_files([upload], "image")[0]
        elif media_type == "video":
            _, ext, _ = video_upload(upload)
            suffix = "." + ext
        else:
            raise ValueError("Choose an image or video media type.")
        stored.append(default_storage.save(f"orientation_question_{uuid4().hex}{suffix}", upload))
        path = stored[-1]
    save_quiz_question(actor, session, draft, path, {"image": "1", "video": "2"}.get(media_type, "") if path else "",
                       question=question, tables=tables)


def validate_drafts(drafts):
    if not isinstance(drafts, list) or not 1 <= len(drafts) <= 30:
        raise ValueError("Provide between 1 and 30 questions.")
    for draft in drafts:
        if not isinstance(draft, dict):
            raise ValueError("A question is incomplete.")
        kind, text = draft.get("type"), draft.get("question")
        if not isinstance(kind, str) or kind not in QUESTION_TYPES or not isinstance(text, str) or not 1 <= len(text.strip()) <= 2000:
            raise ValueError("Choose a question type and enter up to 2,000 characters of question text.")
        if str(draft.get("minutes", "0.5")) not in {"0.5", "1", "2", "5"}:
            raise ValueError("Choose a valid question time.")
        if kind == "text":
            expected = draft.get("expected")
            if not isinstance(expected, str) or not 1 <= len(expected.strip()) <= 255:
                raise ValueError("Enter an expected answer of up to 255 characters.")
            continue
        answers, correct = draft.get("answers"), draft.get("correct")
        if (not isinstance(answers, list) or not 2 <= len(answers) <= 12
                or any(not isinstance(answer, str) or not 1 <= len(answer.strip()) <= 500 for answer in answers)
                or not isinstance(correct, list) or not correct
                or any(type(index) is not int or not 0 <= index < len(answers) for index in correct)
                or (kind != "multiple" and len(correct) != 1)
                or (kind in {"tf", "yn"} and len(answers) != 2)):
            raise ValueError("Enter valid answer choices and mark the correct answer or answers.")
    return drafts


def save_quiz_question(actor, session, draft, path="", media_type="", *, question=None, tables=None):
    questions, choices = tables or (models.BootcampQuestions, models.BootcampQuestionsAnswers)
    kind = draft["type"]
    fields = dict(
        question_text=escape(draft["question"].strip()), qtype=QUESTION_TYPES[kind][1],
        includes=draft["expected"].strip() if kind == "text" else "",
        times=str(draft.get("minutes", "0.5")), user_id=str(actor.pk), is_true_false="1" if kind in {"tf", "yn"} else "0",
    )
    if question is None:
        question = questions.objects.create(session_id=session.pk, image=path or None, media_type=media_type, **fields)
    else:
        if path:
            fields.update(image=path, media_type=media_type)
        questions.objects.filter(pk=question.pk).update(**fields)
    answers = choices.objects.filter(question_id=question.pk, deleted=0)
    existing = list(answers.order_by("pk"))
    kept = []
    preserve_prefix = True
    for index, value in enumerate(draft["answers"] if kind != "text" else []):
        correct = int(index in draft["correct"])
        previous = existing[index] if index < len(existing) else None
        if preserve_prefix and previous and plain_text(previous.answer_text) == value.strip():
            answers.filter(pk=previous.pk).update(answer_validity=correct)
            kept.append(previous.pk)
        else:
            preserve_prefix = False
            answer = answers.create(question_id=question.pk, answer_text=escape(value.strip()), user_id=actor.pk,
                                    answer_validity=correct, deleted=0)
            kept.append(answer.pk)
    answers.exclude(pk__in=kept).update(deleted=1)


class IncompleteQuizError(RuntimeError):
    pass


def quiz_reply(result):
    for item in result.get("content", []):
        if item.get("type") == "tool_use" and item.get("name") == "submit_quiz":
            payload = item.get("input")
            return payload.get("questions") if isinstance(payload, dict) else None
    reply = "".join(item.get("text", "") for item in result.get("content", []) if item.get("type") == "text").strip()
    if reply.startswith("```"):
        _, _, reply = reply.partition("\n")
        reply = reply.removesuffix("```").strip()
    data = json.loads(reply)
    return data.get("questions") if isinstance(data, dict) else data


def generate_quiz(brand_id, location_id, params, settings=ORIENTATION):
    session = get_object_or_404(sessions_at(brand_id, location_id, settings).exclude(verification_type=2),
                                pk=decode_id("session", params.get("session"), settings.scope))
    return generate_session_quiz(session, params)


def generate_session_quiz(session, params):
    source = "\n".join(content_lines(session.description) + content_lines(session.learning_objects)).strip()
    if not source:
        raise ValueError("Add a description or learning objectives to the session before generating questions.")
    level, count, types = params.get("level"), params.get("count", ""), params.getlist("types")
    if level not in {"basic", "intermediate", "advanced"} or not count.isascii() or not count.isdecimal() or len(count) > 2:
        raise ValueError("Choose a level and a question count.")
    if not 1 <= int(count) <= 15 or not types or not set(types) <= QUESTION_TYPES.keys():
        raise ValueError("Choose question types and generate between 1 and 15 questions.")
    types = list(dict.fromkeys(types))
    planned = [types[index % len(types)] for index in range(int(count))]
    system = ("Write hospitality quiz questions using only the lesson as source material. "
              "Submit one question per requested slot. Use exact type codes. "
              "For multiple, provide four distinct options, at least two correct choices, and at least one incorrect choice. "
              "Explicitly ask the learner to select all that apply. Use zero-based correct indexes such as [0, 2]. "
              "For single, tf, and yn, provide exactly one correct index. Use exactly two answers for tf and yn. "
              "For text, supply an expected answer of at most 255 characters.")
    drafts = []
    seen = set()
    for _ in range(2):
        missing = planned.copy()
        for draft in drafts:
            missing.remove(draft["type"])
        prompt = f"Level: {level}. Return exactly {len(missing)} new questions. Type slots: {', '.join(missing)}."
        if drafts:
            prompt += "\nDo not repeat: " + "; ".join(draft["question"][:120] for draft in drafts)[:1200]
        tool = {
            "name": "submit_quiz",
            "description": "Return the requested quiz questions and answer keys.",
            "input_schema": {
                "type": "object",
                "required": ["questions"],
                "properties": {"questions": {"type": "array", "items": {
                    "type": "object",
                    "required": ["type", "question"],
                    "properties": {
                        "type": {"type": "string", "enum": list(dict.fromkeys(missing))},
                        "question": {"type": "string"},
                        "answers": {"type": "array", "items": {"type": "string"}},
                        "correct": {"type": "array", "items": {"type": "integer"}},
                        "expected": {"type": "string"},
                    },
                }}},
            },
        }
        result = generate_draft(f"{prompt}\nLesson:\n{source[:6000]}", system=system, max_tokens=5000, tool=tool)
        try:
            candidates = quiz_reply(result)
        except (ValueError, TypeError):
            continue
        if not isinstance(candidates, list):
            continue
        for candidate in candidates:
            try:
                draft = validate_drafts([candidate])[0]
            except ValueError:
                continue
            if draft["type"] == "multiple" and not 2 <= len(set(draft["correct"])) < len(draft["answers"]):
                continue
            question = " ".join(draft["question"].casefold().split())
            if draft["type"] in missing and question not in seen:
                missing.remove(draft["type"])
                seen.add(question)
                drafts.append(draft)
        if len(drafts) == int(count):
            return drafts
    raise IncompleteQuizError("AI could not produce all requested questions. Try fewer questions or a different mix of types.")


def generate_draft(prompt, *, system="Draft a hospitality orientation lesson. Return a JSON object with title, objective, narrative, and keyPoints.", max_tokens=1800, tool=None):
    key = os.environ.get("ANTHROPIC_API_KEY")
    if not key:
        raise RuntimeError("AI Assist is unavailable because the server API key is missing.")
    if not prompt or len(prompt) > 8000:
        raise ValueError("Describe what the session should cover in up to 8,000 characters.")
    payload = {
        "model": os.environ.get("ANTHROPIC_MODEL", "claude-sonnet-4-6"), "max_tokens": max_tokens,
        "system": system,
        "messages": [{"role": "user", "content": prompt}],
    }
    if tool:
        payload.update(tools=[tool], tool_choice={"type": "tool", "name": tool["name"]})
    request = Request("https://api.anthropic.com/v1/messages", data=json.dumps(payload).encode(),
                      headers={"x-api-key": key, "anthropic-version": "2023-06-01", "Content-Type": "application/json"})
    try:
        with urlopen(request, timeout=30) as response:
            return json.load(response)
    except (URLError, OSError, ValueError) as error:
        raise RuntimeError("AI Assist could not generate a draft. Try again shortly.") from error
