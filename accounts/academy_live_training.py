import json
import logging
from collections import defaultdict
from contextlib import contextmanager
from datetime import date, datetime, time
from html import escape
from secrets import token_hex
from uuid import uuid4

from django import forms
from django.core import signing
from django.core.files.storage import default_storage
from django.core.paginator import Paginator
from django.db import DatabaseError, connections, transaction
from django.db.models import Count, Q
from django.shortcuts import get_object_or_404
from django.urls import reverse
from django.utils import timezone
from django.utils.crypto import constant_time_compare, salted_hmac

from legacydb import models

from . import academy_orientation_sessions_settings as training
from .academy_birthday import location_zone
from .academy_dashboard import read_json
from .academy_departments_settings import departments_at, numeric_id
from .academy_handbook_settings import validated_files
from .academy_home_labels import plain_text
from .academy_settings import can_list_users, scoped_users
from .academy_wiki import wiki_media_url


ASSESSMENTS = (("pre", 2, "Pre-course assessment"), ("live", 1, "Live quiz"), ("post", 3, "Post-course assessment"))
DURATIONS = {"30 minutes": "00:30", "45 minutes": "00:45", "1 hour": "01:00", "2 hours": "02:00"}
RECORDING_MODES = {"off", "audio", "video", "both"}
SOURCE_TRACKS = (training.ORIENTATION, training.PROGRAM, training.ADVANCED)


def can_schedule(actor):
    return can_list_users(actor) or models.RequestPermissions.objects.filter(
        role_id=actor.user_type, permission=1, url__in=("app/hr/create_events", "hr/create_events"),
    ).exists()


def sessions(actor, brand, location, manager):
    query = models.Shedule.objects.filter(brand_id=brand["id"], location_id=location["id"], deleted=0)
    if manager:
        return query
    return query.filter(active=1).filter(Q(sender=actor.pk) | Q(reciver__regex=rf"(^|,)\s*{int(actor.pk)}\s*(,|$)"))


def quiz_catalog(actor):
    quizzes = models.InstantQuiz.objects.filter(created_by=actor.pk)
    tables = connections[quizzes.db].introspection.table_names()
    required = {model._meta.db_table for model in (models.InstantQuiz, models.InstantQuizQuestion, models.InstantQuizOption)}
    return quizzes if required.issubset(tables) else quizzes.none()


def instant_library(actor):
    quizzes = quiz_catalog(actor).order_by("-created_at", "-pk")[:50]
    return {"quizzes": [
        {"id": str(quiz.pk), "title": quiz.title, "createdAt": quiz.created_at.isoformat(),
         "url": reverse("done_ui_instant_play", args=[quiz.public_token]),
         "questions": [{} for _ in range(models.InstantQuizQuestion.objects.filter(quiz_id=quiz.pk).count())]}
        for quiz in quizzes if quiz.public_token
    ]}


@transaction.atomic
def create_instant_quiz(actor, data, files=None, stored=None):
    try:
        draft = json.loads(data.get("quiz", ""))
        title = draft["title"].strip()
        questions = draft["questions"]
        if not 1 <= len(title) <= 255 or not 1 <= len(questions) <= 30:
            raise ValueError
        clean = []
        for question in questions:
            prompt = question["text"].strip()
            options = [option.strip() for option in question["options"]]
            correct = question["correct"]
            if (not 1 <= len(prompt) <= 5000 or not 2 <= len(options) <= 6
                    or any(not 1 <= len(option) <= 1000 for option in options)
                    or type(correct) is not int or not 0 <= correct < len(options)):
                raise ValueError
            clean.append((prompt, options, correct))
    except (KeyError, TypeError, AttributeError, ValueError) as error:
        raise ValueError("Enter a title and complete all questions and answer options.") from error
    quiz = models.InstantQuiz.objects.create(title=title, public_token=token_hex(16),
                                             created_by=actor.pk, created_at=timezone.now())
    for order, (prompt, options, correct) in enumerate(clean):
        image_path = None
        if files and (image := files.get(f"image_{order}")):
            if image.size > 5 * 1024 * 1024:
                raise ValueError("Keep quiz images under 5 MB.")
            extension, upload = validated_files([image], "image")[0]
            image_path = default_storage.save(f"instant_quiz_{uuid4().hex}{extension}", upload)
            if stored is not None:
                stored.append(image_path)
        question = models.InstantQuizQuestion.objects.create(quiz_id=quiz.pk, sort_order=order,
                                                              question_text=prompt, correct_option=correct,
                                                              image_path=image_path)
        models.InstantQuizOption.objects.bulk_create([
            models.InstantQuizOption(question_id=question.pk, sort_order=index, option_text=option)
            for index, option in enumerate(options)
        ])
    return {"id": str(quiz.pk), "url": reverse("done_ui_instant_play", args=[quiz.public_token])}


def instant_questions(quiz):
    questions = models.InstantQuizQuestion.objects.filter(quiz_id=quiz.pk).order_by("sort_order", "pk")
    options = defaultdict(list)
    rows = models.InstantQuizOption.objects.filter(question_id__in=questions.values("pk")).order_by("sort_order", "pk")
    for option in rows:
        options[option.question_id].append(option.option_text)
    return [(row, options[row.pk]) for row in questions if 0 <= row.correct_option < len(options[row.pk])]


def reusable_questions(actor, brand, location):
    events = sessions(actor, brand, location, manager=True)
    playable = models.EventQuestionsAnswers.objects.filter(deleted=0).values("question_id").annotate(
        total=Count("pk"), correct=Count("pk", filter=Q(answer_validity=1)),
    ).filter(total__gte=2, correct=1)
    return models.EventQuestions.objects.filter(
        event_id__in=events.values("pk"), question_type__in=[kind for _, kind, _ in ASSESSMENTS],
        pk__in=playable.values("question_id"),
    ).exclude(qtype=5)


def assessment_sources(actor, brand, location):
    keys = {kind: key for key, kind, _ in ASSESSMENTS}
    choices = {key: [] for key in keys.values()}
    sources = reusable_questions(actor, brand, location).values_list("event_id", "question_type").distinct()
    titles = dict(sessions(actor, brand, location, manager=True).values_list("pk", "title"))
    for event_id, kind in sources.order_by("-event_id"):
        title = plain_text(titles.get(event_id) or "").strip()
        if title:
            choices[keys[kind]].append((f"training:{event_id}", title))
    return choices


def catalogue(actor, brand, location):
    users = scoped_users(actor, brand, location).filter(active=1)
    people = [(pk, " ".join(filter(None, (first, last))).strip() or username or f"User {pk}")
              for pk, first, last, username in users.order_by("first_name", "last_name", "pk").values_list(
                  "pk", "first_name", "last_name", "username")]
    departments = list(departments_at(actor, brand, location).order_by("dep_name").values_list("pk", "dep_name"))
    groups = models.UsersGroups.objects.filter(user_id__in=users.values("pk")).order_by().values(
        "group_id", "group__name",
    ).annotate(total=Count("user_id", distinct=True)).order_by("group__name")
    sources = []
    for track in SOURCE_TRACKS:
        choices = training.sessions_at(brand["id"], location["id"], track).filter(active=1).order_by("title", "pk")
        sources.extend((f"{track.track}:{pk}", plain_text(title), plain_text(description))
                       for pk, title, description in choices.values_list("pk", "title", "description").iterator())
    return {"people": people, "departments": departments,
            "groups": [(row["group_id"], f"{row['group__name']} ({row['total']})") for row in groups],
            "sources": sources, "assessmentSources": assessment_sources(actor, brand, location)}


def copy_training_question(source, event, actor, kind):
    answers = list(models.EventQuestionsAnswers.objects.filter(question_id=source.pk, deleted=0).order_by("pk"))
    if len(answers) < 2 or sum(answer.answer_validity == 1 for answer in answers) != 1:
        raise ValueError("This question is no longer available. Choose another live training.")
    item = models.EventQuestions.objects.create(
        event_id=event.pk, question_type=kind, user_id=str(actor.pk), question_text=source.question_text,
        qtype=source.qtype, image=source.image, media_type=source.media_type, includes=source.includes,
        times=source.times, is_true_false=source.is_true_false,
    )
    models.EventQuestionsAnswers.objects.bulk_create([
        models.EventQuestionsAnswers(question_id=item.pk, user_id=actor.pk, deleted=0,
                                     answer_text=answer.answer_text, answer_validity=answer.answer_validity)
        for answer in answers
    ])


def copy_assessment(quiz, event, actor, kind):
    questions = list(models.InstantQuizQuestion.objects.filter(quiz_id=quiz.pk).order_by("sort_order", "pk"))
    if not questions:
        raise ValueError("Choose an Instant Quiz with questions.")
    options = defaultdict(list)
    for option in models.InstantQuizOption.objects.filter(question_id__in=[row.pk for row in questions]).order_by("sort_order", "pk"):
        options[option.question_id].append(option)
    for row in questions:
        choices = options[row.pk]
        if len(choices) < 2 or not 0 <= row.correct_option < len(choices):
            raise ValueError("One of the selected Instant Quizzes has incomplete answer options.")
        item = models.EventQuestions.objects.create(
            event_id=event.pk, question_type=kind, qtype=1, question_text=escape(row.question_text),
            image=row.image_path or "", media_type="0", includes="", times="", user_id=str(actor.pk), is_true_false="0",
        )
        models.EventQuestionsAnswers.objects.bulk_create([
            models.EventQuestionsAnswers(question_id=item.pk, user_id=actor.pk, deleted=0,
                                         answer_text=escape(option.option_text), answer_validity=int(index == row.correct_option))
            for index, option in enumerate(choices)
        ])


@transaction.atomic
def create_group(actor, brand, location, data):
    name = data.get("name", "").strip()
    selected = {numeric_id(value) for value in data.getlist("individual")}
    people = scoped_users(actor, brand, location).filter(active=1, pk__in=selected)
    if not 1 <= len(name) <= 20 or not selected:
        raise ValueError("Enter a group name of up to 20 characters and choose its members.")
    if set(people.values_list("pk", flat=True)) != selected:
        raise ValueError("Choose members from this Academy location.")
    group = models.Groups.objects.create(name=name, description="")
    models.UsersGroups.objects.bulk_create([
        models.UsersGroups(group=group, user_id=member) for member in selected
    ])
    return group.pk


def send_inbox_notification(actor, recipients, subject, summary):
    recipients = sorted(set(recipients) - {actor.pk})
    if not recipients:
        return
    link = reverse("done_ui") + "#livetraining"
    message = models.Messagess.objects.create(
        sender=actor.pk, recivers=",".join(map(str, recipients)), subject=subject[:255],
        content=f'<p>{escape(summary)}</p><p><a href="{escape(link, quote=True)}">Open Live Training</a></p>',
        comment="", isdraft=0, created=timezone.now(), parent_id=0, attech="", trash=0, is_idea=0, is_done=0,
    )
    models.Mreciver.objects.bulk_create([
        models.Mreciver(messageid=message.pk, reciver=person, isread=0, trash=0, archive=0)
        for person in recipients
    ])


@transaction.atomic
def publish_briefing(actor, brand, location, data, files, stored):
    day = data.get("date")
    zone = location_zone(location.get("timezone"))
    starts = timezone.make_aware(datetime.combine(date.fromisoformat(day), time.min), zone) if day else timezone.now()
    if day and starts <= timezone.now():
        raise ValueError("Choose a future date or publish now.")
    people = scoped_users(actor, brand, location).filter(active=1)
    star = numeric_id(data["star"]) if data.get("star") else None
    if star and not people.filter(pk=star).exists():
        raise ValueError("Choose a star from this Academy location.")
    selected = {numeric_id(value) for value in data.getlist("individual")}
    if selected:
        people = people.filter(pk__in=selected)
        if set(people.values_list("pk", flat=True)) != selected:
            raise ValueError("Choose briefing recipients from this Academy location.")
    bookings = int(data["bookings"]) if data.get("bookings") else None
    if bookings is not None and not 0 <= bookings <= 1000000:
        raise ValueError("Enter a valid number of bookings.")
    attachment = files.get("attachment")
    pdf = recording = None
    if attachment:
        validated_files([attachment], "pdf")
        pdf = default_storage.save(f"live_briefing_{uuid4().hex}.pdf", attachment)
        stored.append(pdf)
    audio = files.get("audio")
    if audio:
        extension = recording_extension(audio)
        recording = default_storage.save(f"live_briefing_{uuid4().hex}.{extension}", audio)
        stored.append(recording)
    notes = data.get("notes", "").strip()
    company_info = data.get("file_note", "").strip()
    if len(notes) > 10000 or len(company_info) > 5000:
        raise ValueError("Shorten the briefing notes.")
    items = [(kind, name.strip()) for field, kind in (("special", "SPECIALS"), ("missing", "MISSING"))
             for name in data.getlist(field) if name.strip()]
    vips = json.loads(data.get("vips", "[]"))
    if not isinstance(vips, list) or len(vips) > 50 or len(items) > 100 or any(
        not isinstance(row, dict) or any(not isinstance(value, str) for value in row.values()) for row in vips
    ):
        raise ValueError("Check the briefing items and guest details.")
    briefing = models.DailyBriefying.objects.create(
        bookings=bookings, booking_check=int(bookings is not None), star_of_the_day=star,
        star_of_the_day_check=int(bool(star)), briefing_point=escape(notes), briefing_point_check=int(bool(notes)),
        company_info=escape(company_info), company_info_check=int(bool(company_info)),
        special_upsell_check=int(any(kind == "SPECIALS" for kind, _ in items)),
        missing_item_check=int(any(kind == "MISSING" for kind, _ in items)), vip_check=int(bool(vips)),
        pdf_file=pdf, recording_note=recording, location_id=location["id"], user_id=actor.pk,
        status=1, created=starts,
    )
    models.DailyBriefingOtherItem.objects.bulk_create([
        models.DailyBriefingOtherItem(briefing_id=briefing.pk, name=name[:500], type=kind, created=timezone.now())
        for kind, name in items
    ])
    models.DailyBriefingVips.objects.bulk_create([
        models.DailyBriefingVips(briefing_id=briefing.pk, vip=row.get("name", "")[:500], image="",
                                t_no=row.get("tno", "")[:250], pax=row.get("pax", "")[:250],
                                special_comment=row.get("comment", "")[:500])
        for row in vips
    ])
    recipients = list(people.values_list("pk", flat=True))
    models.DailyBriefingUserStatus.objects.bulk_create([
        models.DailyBriefingUserStatus(briefing_id=briefing.pk, user_id=identifier, status=0, created=timezone.now())
        for identifier in recipients
    ])
    if not day:
        send_inbox_notification(actor, recipients, "Daily Briefing", "A new Daily Briefing is available.")
    return briefing.pk


def briefing_list(actor, location, zone, manager):
    rows = models.DailyBriefying.objects.filter(location_id=location["id"], status=1, created__isnull=False)
    if not manager:
        audience = models.DailyBriefingUserStatus.objects.filter(user_id=actor.pk).values("briefing_id")
        rows = rows.filter(created__lte=timezone.now()).filter(Q(pk__in=audience) | Q(user_id=actor.pk))
    rows = list(rows.order_by("-created", "-pk")[:25])
    row_ids = [row.pk for row in rows]
    details = defaultdict(list)
    stars = {
        pk: " ".join(filter(None, (first, last))) or username
        for pk, first, last, username in models.Users.objects.filter(
            pk__in={row.star_of_the_day for row in rows if row.star_of_the_day},
        ).values_list("pk", "first_name", "last_name", "username")
    }
    for item in models.DailyBriefingOtherItem.objects.filter(briefing_id__in=row_ids):
        label = {"SPECIALS": "Special", "MISSING": "Missing", "LIMITED": "Limited"}.get(item.type, "Item")
        details[item.briefing_id].append(f"{label} · {item.name}")
    for guest in models.DailyBriefingVips.objects.filter(briefing_id__in=row_ids):
        details[guest.briefing_id].append(" · ".join(filter(None, (
            guest.vip, f"Table {guest.t_no}" if guest.t_no else "", f"{guest.pax} guests" if guest.pax else "",
            guest.special_comment,
        ))))
    return {"briefings": [
        {"date": timezone.localtime(row.created, zone).date().isoformat(), "title": "Daily Briefing",
         "notes": plain_text(row.briefing_point or ""), "bookings": row.bookings,
         "details": details[row.pk] + ([f"{row.bookings} bookings"] if row.bookings is not None else [])
         + ([plain_text(row.company_info)] if row.company_info else [])
         + ([f"Star of the day · {stars[row.star_of_the_day]}"] if row.star_of_the_day in stars else []),
         "attachment": wiki_media_url(row.pdf_file) if row.pdf_file else "",
         "audio": wiki_media_url(row.recording_note) if row.recording_note else "",
         "scheduled": row.created > timezone.now()}
        for row in rows
    ]}


def recording_extension(upload):
    if upload.size > 100 * 1024 * 1024:
        raise ValueError("Keep each recording under 100 MB.")
    signature = upload.read(12)
    upload.seek(0)
    if signature.startswith(b"\x1a\x45\xdf\xa3"):
        return "webm"
    if signature[4:8] == b"ftyp":
        return "mp4"
    if signature.startswith(b"OggS"):
        return "ogg"
    raise ValueError("The recording must be a WebM, Ogg, or MP4 file.")


@transaction.atomic
def save_recording(entries, actor, data, files, stored):
    event = get_object_or_404(entries.select_for_update(), pk=numeric_id(data.get("session")), sender=actor.pk, active=1)
    info = read_json(event.other_info, dict)
    mode = info.get("recording", "off")
    allowed = {"audio", "video"} if mode == "both" else {mode}
    recordings = []
    for kind in ("audio", "video"):
        upload = files.get(kind)
        if upload is None:
            continue
        if kind not in allowed:
            raise ValueError("Use this session's recording mode.")
        extension = recording_extension(upload)
        key = default_storage.save(f"live_recording_{uuid4().hex}.{extension}", upload)
        stored.append(key)
        recordings.append({"kind": kind, "key": key})
    if not recordings:
        raise ValueError("Record audio or video first.")
    info["recordings"] = (info.get("recordings") or []) + recordings
    event.other_info = json.dumps(info)
    event.save(update_fields=["other_info"])


QR_SALT = "live-training-attendance"


def session_questions(event):
    return models.EventQuestions.objects.filter(event_id__in={event.pk, event.sub_event_id or event.pk})


def has_assessment(event, kind):
    return session_questions(event).filter(question_type=kind).exists()


def qr_links(event):
    links = []
    for phase, enabled in (("in", event.start_code == "on"), ("live", has_assessment(event, 1)),
                           ("out", event.end_code == "on")):
        if enabled:
            token = signing.dumps([event.pk, event.brand_id, event.location_id, phase], salt=QR_SALT)
            links.append({"phase": phase, "url": reverse("done_ui_live_attendance", args=[token])})
    return links


def guest_resume_code(guest):
    value = f"{guest.event_id}:{guest.pk}:{guest.login_time.isoformat()}"
    proof = salted_hmac("live-guest-resume", value, algorithm="sha256").hexdigest()[:16]
    return f"{guest.pk}-{proof}"


def returning_guest(event_id, guest_id=None, code=None):
    if code is not None:
        guest_id = code.partition("-")[0]
    if not str(guest_id).isascii() or not str(guest_id).isdecimal() or len(str(guest_id)) > 10:
        return None
    guest = models.EventAttendanceNonUser.objects.only("event_id", "login_time", "logout_time").filter(
        event_id=event_id, pk=guest_id, login_time__isnull=False).first()
    if code is not None and (not guest or guest.logout_time or not constant_time_compare(code, guest_resume_code(guest))):
        return None
    return guest


class GuestCheckInForm(forms.Form):
    name = forms.CharField(label="Full name", max_length=200, widget=forms.TextInput(attrs={"autocomplete": "name"}))
    email = forms.EmailField(max_length=254, widget=forms.EmailInput(attrs={"autocomplete": "email"}))


@transaction.atomic
def scan_session(entries, actor, identifier, phase, data=None, *, guest_id=None):
    if data is not None:
        entries = entries.select_for_update()
    event = get_object_or_404(entries.only("title", "start_code", "end_code", "sub_event_id"), pk=identifier)
    state = {"event": event, "phase": phase, "score": None}
    kind = {"in": 2, "live": 1, "out": 3}.get(phase)
    if not kind or (phase == "in" and event.start_code != "on") or (phase == "out" and event.end_code != "on"):
        return dict(state, notice="This QR code is unavailable.")
    guest = actor is None
    if guest:
        attendance = models.EventAttendanceNonUser.objects.filter(event_id=event.pk, pk=guest_id).first() if guest_id else None
        if attendance and attendance.logout_time:
            return dict(state, notice="You are already checked out.")
        if attendance is None and phase != "in":
            return dict(state, notice="Scan the check-in code first using this browser.")
        actor = attendance
    if phase != "live":
        if not guest:
            attendance = models.EventAttendance.objects.filter(event_id=event.pk, user_id=actor.pk).order_by("-pk").first()
        if attendance and attendance.logout_time:
            return dict(state, notice="You are already checked out.")
        if phase == "in" and attendance:
            return dict(state, notice="You are already checked in.")
        if phase == "out" and not attendance:
            return dict(state, notice="Check in before checking out.")

    if phase == "live" or has_assessment(event, kind):
        try:
            state["questions"] = event_assessment(event, kind)
        except ValueError:
            return dict(state, notice="This quiz is unavailable. Please contact your trainer.")
    elif phase == "out":
        state["rating"] = True
    if guest and phase == "in":
        form = GuestCheckInForm(data)
        state["guest_form"] = form
        if not form.is_valid():
            return state
        email = form.cleaned_data["email"]
        if models.EventAttendanceNonUser.objects.filter(event_id=event.pk, email__iexact=email).exists():
            form.add_error("email", "This email is already registered. Use the browser you checked in with or contact the trainer.")
            return state
    if data is None:
        return state
    try:
        with transaction.atomic():
            if guest and phase == "in":
                first, _, last = form.cleaned_data["name"].partition(" ")
                actor = models.EventAttendanceNonUser.objects.create(
                    event_id=event.pk, first_name=first, last_name=last.strip(), email=email, login_time=timezone.now())
            if state.get("questions"):
                state["score"] = submit_assessment(event, actor, kind, state["questions"], data, guest=guest)
            elif state.get("rating") and data.get("skip") != "1":
                save_feedback(event, actor, data, guest=guest)
    except ValueError as error:
        return dict(state, error=str(error))
    if phase == "in":
        if guest:
            state["guest_id"] = actor.pk
        else:
            models.EventAttendance.objects.create(event_id=event.pk, user_id=actor.pk, login_time=timezone.now())
        state["notice"] = "You are checked in."
    elif phase == "out":
        attendance.logout_time = timezone.now()
        attendance.save(update_fields=["logout_time"])
        state["notice"] = "You are checked out."
    return state


def insert_session(**values):
    # CI installations differ in optional guest, QR colour and AI columns.
    # Only insert the supplied fields, keeping Django's datetime conversion.
    from .create_views import _insert

    db = connections[models.Shedule.objects.db]
    meta = models.Shedule._meta
    columns = {}
    for name, value in values.items():
        field = meta.get_field(name)
        columns[field.column] = field.get_db_prep_save(value, db)
    with db.cursor() as cursor:
        identifier = _insert(cursor, meta.db_table, columns)
    return models.Shedule.objects.only("pk").get(pk=identifier)


@transaction.atomic
def schedule(actor, brand, location, data, uploads, stored):
    title = data.get("title", "").strip()
    description = data.get("description", "").strip()
    place = data.get("location", "").strip()
    duration = data.get("duration")
    mode = data.get("recording", "off")
    if not title or len(title) > 255 or len(place) > 255 or len(description) > 5000 or duration not in DURATIONS:
        raise ValueError("Enter a title and a valid duration. Keep the location and description within their limits.")
    if mode not in RECORDING_MODES:
        raise ValueError("Choose a recording mode.")
    try:
        day, clock = date.fromisoformat(data.get("date", "")), time.fromisoformat(data.get("time", ""))
    except ValueError as error:
        raise ValueError("Choose a valid date and start time.") from error
    if clock.tzinfo or clock.second or clock.microsecond:
        raise ValueError("Choose a local start time.")
    zone = location_zone(location.get("timezone"))
    starts = timezone.make_aware(datetime.combine(day, clock), zone)
    if starts <= timezone.now():
        raise ValueError("Choose a start time in the future.")
    people = scoped_users(actor, brand, location).filter(active=1)
    audience = data.get("audience")
    if audience == "Department":
        department = get_object_or_404(departments_at(actor, brand, location).only("pk"), pk=numeric_id(data.get("department")))
        people = people.filter(dep_id=department.pk)
    elif audience == "Group":
        group = numeric_id(data.get("group"))
        people = people.filter(pk__in=models.UsersGroups.objects.filter(group_id=group).values("user_id"))
    elif audience == "Individual":
        selected = {numeric_id(value) for value in data.getlist("individual")}
        people = people.filter(pk__in=selected)
        if set(people.values_list("pk", flat=True)) != selected:
            raise ValueError("Select attendees who belong to this Academy location.")
    elif audience != "Everyone":
        raise ValueError("Choose an audience.")
    attendees = set(people.values_list("pk", flat=True))
    if not attendees:
        raise ValueError("Choose an audience with at least one attendee.")
    assessments = {}
    for key, kind, _ in ASSESSMENTS:
        if data.get(key, "").startswith("training:"):
            source_id = numeric_id(data[key].split(":", 1)[1])
            questions = reusable_questions(actor, brand, location).filter(event_id=source_id, question_type=kind)
            assessments[kind] = list(questions.order_by("pk"))
            if not assessments[kind]:
                raise ValueError("This assessment is no longer available. Choose another live training.")
        elif data.get(key):
            quiz = get_object_or_404(quiz_catalog(actor), pk=numeric_id(data[key]))
            assessments[kind] = quiz
    if len(uploads) > 3:
        raise ValueError("Attach up to three PDFs.")
    for upload in uploads:
        validated_files([upload], "pdf")
        stored.append(default_storage.save(f"live_training_{uuid4().hex}.pdf", upload))
    info = {"description": description, "location_type": data.get("location_type", ""),
            "pdf_files": stored, "recording": mode, "ai_generated": data.get("ai_generated") == "1"}
    event = insert_session(
        sub_event_id=0, title=title, location=place, happen=starts, sender=actor.pk,
        reciver=",".join(map(str, sorted(attendees | {actor.pk}))), created=timezone.now(),
        sid=0, stype="custom", duration=DURATIONS[duration], location_id=location["id"], brand_id=brand["id"],
        deleted=0, active=1, reminder_check=0, show_answers_on_fail=0, start_code="on",
        end_code="on" if "signout" in data else "off", other_info=json.dumps(info),
        feedback_check="NO" if 3 in assessments else "YES", passing_grade=100, re_use=0, group_name="",
    )
    for kind, quiz in assessments.items():
        if isinstance(quiz, list):
            for question in quiz:
                copy_training_question(question, event, actor, kind)
        else:
            copy_assessment(quiz, event, actor, kind)
    try:
        with transaction.atomic():
            send_inbox_notification(actor, attendees, f"Live Training invitation · {title}",
                                    f"You’re invited to {title} on {day:%d %b %Y} at {clock:%H:%M}.")
    except DatabaseError:
        logging.getLogger(__name__).exception("Invitation delivery failed for session %s", event.pk)
        event.invitation_warning = "Session scheduled, but inbox invitations could not be delivered."
    return event


def session_rows(entries, zone):
    entries = list(entries)
    assessments = defaultdict(set)
    ids = {key for row in entries for key in (row.pk, row.sub_event_id) if key}
    for event, kind in models.EventQuestions.objects.filter(event_id__in=ids).values_list(
        "event_id", "question_type",
    ).distinct():
        assessments[event].add(kind)
    output = []
    for row in entries:
        local = timezone.localtime(row.happen, zone)
        meta = read_json(row.other_info, dict)
        output.append({"id": row.pk, "title": plain_text(row.title), "date": local.date().isoformat(),
                       "time": local.strftime("%H:%M"), "location": row.location, "duration": row.duration or "",
                       "locationType": meta.get("location_type"), "aiGenerated": bool(meta.get("ai_generated")),
                       "type": "session", "assessments": [label for _, kind, label in ASSESSMENTS
                                                           if kind in assessments[row.pk] or kind in assessments[row.sub_event_id]]})
    return output


def attempt_answers(event, attempts):
    questions = session_questions(event)
    prompts = dict(questions.values_list("pk", "question_text"))
    options = models.EventQuestionsAnswers.objects.filter(question_id__in=questions.values("pk"))
    choices = {(qid, str(pk)): plain_text(text) for qid, pk, text in options.values_list("question_id", "pk", "answer_text")}
    answers = defaultdict(list)
    rows = models.UsersEventQuestionAnswers.objects.filter(event_quiz_history_id__in=attempts.values("pk")).order_by("pk")
    for attempt, qid, raw in rows.values_list("event_quiz_history_id", "question_id", "answer_id"):
        if qid not in prompts:
            continue
        ids = (raw or "").strip("[]").split(",")
        selected = [choices.get((qid, value.strip(' "'))) for value in ids]
        answer = ", ".join(selected) if all(selected) else plain_text(raw)
        answers[attempt].append({"question": plain_text(prompts[qid]), "answer": answer})
    return answers


def attendance_report(event, zone, unavailable):
    invited = {int(value) for value in (event.reciver or "").split(",")
               if value.strip().isdecimal() and len(value.strip()) <= 10} - {event.sender}
    visits = {row.user_id: row for row in models.EventAttendance.objects.filter(event_id=event.pk).order_by("pk")}
    responses = dict(models.ScheduleStatus.objects.filter(schedule_id=event.pk).order_by("pk").values_list("user_id", "status"))
    names, emails = {}, {}
    users = models.Users.objects.filter(pk__in=invited | set(visits) | {event.sender})
    for pk, first, last, username, email in users.values_list("pk", "first_name", "last_name", "username", "email"):
        names[pk] = " ".join(filter(None, (first, last))).strip() or username
        emails[pk] = email
    feedback = {(row.type, row.user_id): {"rating": row.rating, "comment": plain_text(row.comment)}
                for row in models.EventFeedback.objects.filter(event_id=event.pk).order_by("pk")}

    def stamp(value):
        return timezone.localtime(value, zone).strftime("%d %b %Y, %H:%M:%S") if value else ""

    history = defaultdict(list)
    scores = {}
    with optional_detail(event, unavailable, "Quiz scores"):
        states = models.UsersEventQuizState.objects.filter(event_id=event.pk, score__gte=0).order_by("pk")
        for guest, user, score in states.values_list("is_guest", "user_id", "score"):
            scores[("outsider" if guest else "insider", user)] = score
    with optional_detail(event, unavailable, "Quiz history"):
        attempts = models.EventQuizHistory.objects.filter(event_id=event.pk).order_by("-created", "-pk")
        answers = {}
        if attempts:
            with optional_detail(event, unavailable, "Quiz answers"):
                answers = attempt_answers(event, attempts)
        for attempt in attempts:
            key = ("outsider" if attempt.is_guest else "insider", attempt.user_id)
            history[key].append({"kind": attempt.question_type, "score": attempt.score, "date": stamp(attempt.created),
                                 "status": attempt.status, "type": attempt.quiz_type, "answers": answers.get(attempt.pk, [])})

    def participant(name, role, response, visit, key):
        seconds = None
        if visit and visit.login_time and visit.logout_time:
            seconds = max(0, int((visit.logout_time - visit.login_time).total_seconds()))
        return {"name": name, "role": role, "response": {0: "Pending", 1: "Accepted", 2: "Declined"}.get(response, ""),
                "email": (visit.email if visit else name) if role == "Guest" else emails.get(key[1]),
                "invited": response is not None if role == "Guest" else key[1] in invited,
                "seconds": seconds, "history": history.get(key, []), "quizScore": scores.get(key),
                "arrival": stamp(visit.login_time) if visit else "", "departure": stamp(visit.logout_time) if visit else "",
                "feedback": feedback.get(key)}

    rows = [participant(names.get(pk) or f"User {pk}", "Trainer" if pk == event.sender else "Staff",
                        responses.get(pk, 0 if pk in invited else None), visits.get(pk), ("insider", pk))
            for pk in invited | set(visits)]
    guests = {email.strip().lower(): status for email, status in models.GuestInvitation.objects.filter(
        event_id=event.pk).values_list("email", "status")}
    for guest in models.EventAttendanceNonUser.objects.filter(event_id=event.pk):
        name = " ".join(filter(None, (guest.first_name, guest.last_name))).strip() or guest.email or "Guest"
        rows.append(participant(name, "Guest", guests.pop((guest.email or "").strip().lower(), None),
                                guest, ("outsider", guest.pk)))
    rows.extend(participant(email, "Guest", status, None, None) for email, status in guests.items())
    rows.sort(key=lambda row: (not row["arrival"], row["name"].casefold()))
    return {"trainer": names.get(event.sender), "participants": rows}


@transaction.atomic
def edit_session(entries, data, zone, actor):
    event = get_object_or_404(entries.select_for_update().only(
        "active", "duration", "title", "location", "happen", "other_info", "sub_event_id", "brand_id", "location_id"
    ), pk=numeric_id(data.get("session")))
    if not event.active:
        raise ValueError("Archived sessions are read-only.")
    title, place = data.get("title", "").strip(), data.get("location", "").strip()
    duration = data.get("duration", "").strip()
    if not title or len(title) > 255 or len(place) > 255:
        raise ValueError("Enter a title and keep the title and location within 255 characters.")
    if duration != (event.duration or "").strip():
        parts = duration.replace(" ", "").split(":")
        if (len(parts) != 2 or any(not part.isdecimal() or len(part) > 2 for part in parts)
                or int(parts[1]) >= 60 or not any(map(int, parts))):
            raise ValueError("Enter the duration as hours and minutes, such as 01:30.")
        event.duration = f"{int(parts[0]):02}:{int(parts[1]):02}"
    try:
        local = datetime.strptime(f"{data.get('date')} {data.get('time')}", "%Y-%m-%d %H:%M")
    except ValueError as error:
        raise ValueError("Enter a valid date and start time.") from error
    if local != timezone.localtime(event.happen, zone).replace(tzinfo=None, second=0, microsecond=0):
        event.happen = timezone.make_aware(local, zone)
    event.title, event.location = title, place
    fields = ["title", "location", "duration", "happen"]
    for key, kind, label in ASSESSMENTS:
        source = data.get(key, "")
        if not source:
            continue
        if not source.startswith("training:"):
            raise ValueError("Select a live training title.")
        source_id = numeric_id(source.split(":", 1)[1])
        if source_id in (event.pk, event.sub_event_id):
            raise ValueError("Choose a different live training.")
        questions = reusable_questions(actor, {"id": event.brand_id}, {"id": event.location_id}).filter(
            event_id=source_id, question_type=kind).order_by("pk")
        existing = set(session_questions(event).filter(question_type=kind).values_list("question_text", "image"))
        added = 0
        for question in questions:
            if (question.question_text, question.image) in existing:
                continue
            copy_training_question(question, event, actor, kind)
            added += 1
        if not added:
            raise ValueError(f"{label}: no new questions available from that training. Choose another title.")
        if kind == 3:
            event.feedback_check = "NO"
            fields.append("feedback_check")
    if "description" in data:
        description = data["description"].strip()
        info = read_json(event.other_info, dict)
        if len(description) > 5000 or (event.other_info and not info and event.other_info.strip() != "{}"):
            raise ValueError("Cannot update this description. Check its length or edit it in CodeIgniter.")
        info["description"] = description
        event.other_info = json.dumps(info)
        fields.append("other_info")
    event.save(update_fields=fields)


@contextmanager
def optional_detail(event, unavailable, label):
    try:
        with transaction.atomic(using=event._state.db):
            yield
    except DatabaseError:
        logging.getLogger(__name__).exception("Cannot load %s for session %s", label, event.pk)
        unavailable.append(label)


def details(entries, identifier, actor, zone, manager):
    event = get_object_or_404(entries.only(
        "sub_event_id", "title", "location", "happen", "duration", "other_info",
        "active", "sender", "reciver", "brand_id", "location_id",
    ), pk=numeric_id(identifier))
    result = session_rows([event], zone)[0]
    unavailable = []
    result.update(active=bool(event.active), unavailable=unavailable)
    if manager:
        result.update(participants=[], trainer="", group="", passingGrade=None, editTitle=event.title)
        if event.active:
            with optional_detail(event, unavailable, "Assessment sources"):
                sources = assessment_sources(actor, {"id": event.brand_id}, {"id": event.location_id})
                excluded = {f"training:{event.pk}", f"training:{event.sub_event_id}"}
                result["assessmentSources"] = {key: [row for row in rows if row[0] not in excluded]
                                               for key, rows in sources.items()}
        with optional_detail(event, unavailable, "Attendance"):
            result.update(attendance_report(event, zone, unavailable))
        with optional_detail(event, unavailable, "Training type"):
            result["trainingType"] = {"bootcamp": "Orientation", "program": "Program", "advance": "Advanced",
                                      "apointuser": "Appointment", "custom": "Custom"}.get(event.stype, event.stype)
        with optional_detail(event, unavailable, "Document revision"):
            doc = models.DocumentCode.objects.filter(event_id=event.pk).order_by("-pk").first()
            if doc:
                author = models.Users.objects.filter(pk=doc.revised_by).values_list("first_name", "last_name").first()
                result["revision"] = {"code": doc.doucment_code, "number": doc.revision_number,
                                      "date": timezone.localtime(doc.revision_at, zone).date().isoformat() if doc.revision_at else "",
                                      "author": " ".join(filter(None, author or ()))}
        with optional_detail(event, unavailable, "Session settings"):
            result["group"], result["passingGrade"] = entries.values_list("group_name", "passing_grade").get(pk=event.pk)
    info = read_json(event.other_info, dict)
    files = info.get("pdf_files")
    recording = info.get("recording")
    recording = recording if isinstance(recording, str) and recording in RECORDING_MODES else "off"
    assessment_links = [
        {"label": label, "url": reverse("done_ui_live_assessment", args=[event.pk, kind])}
        for _, kind, label in ASSESSMENTS if label in result["assessments"]
    ]
    attendance = rsvp = None
    codes = []
    with optional_detail(event, unavailable, "Check-in status"):
        attendance = models.EventAttendance.objects.filter(event_id=event.pk, user_id=actor.pk).only("logout_time").order_by("-pk").first()
    if event.active:
        with optional_detail(event, unavailable, "Invitation status"):
            rsvp = models.ScheduleStatus.objects.filter(schedule_id=event.pk, user_id=actor.pk).only("status").order_by("-pk").first()
        if event.sender == actor.pk:
            with optional_detail(event, unavailable, "Attendance codes"):
                codes = qr_links(event)
    recordings = info.get("recordings")
    recordings = recordings if isinstance(recordings, list) else []
    result.update(description=plain_text(info.get("description") if isinstance(info.get("description"), str) else ""),
                  attachments=[url for item in files if isinstance(item, str) and (url := wiki_media_url(item))]
                  if isinstance(files, list) else [],
                  recording=recording, canRecord=event.sender == actor.pk and recording != "off",
                  recordings=[{"kind": item["kind"], "url": url} for item in recordings
                              if isinstance(item, dict) and item.get("kind") in ("audio", "video")
                              and isinstance(item.get("key"), str) and (url := wiki_media_url(item["key"]))],
                  attendanceCodes=codes,
                  assessmentLinks=assessment_links,
                  attendanceStatus=("Checked out" if attendance.logout_time else "Checked in") if attendance else "",
                  canRespond=event.sender != actor.pk and event.active == 1 and str(actor.pk) in {
                      member.strip() for member in (event.reciver or "").split(",")
                  },
                  rsvp=rsvp.status if rsvp else None)
    if not event.active:
        result.update(canRecord=False, attendanceCodes=[], assessmentLinks=[])
    return result


@transaction.atomic
def respond_to_session(entries, actor, data):
    event = get_object_or_404(entries.select_for_update(), pk=numeric_id(data.get("session")))
    now = timezone.now()
    if data["action"] == "rsvp":
        response = data.get("response")
        if response not in {"1", "2"} or event.sender == actor.pk:
            raise ValueError("Choose whether you will attend this session.")
        status = models.ScheduleStatus.objects.filter(schedule_id=event.pk, user_id=actor.pk).order_by("-pk").first()
        if status is None:
            status = models.ScheduleStatus(schedule_id=event.pk, user_id=actor.pk)
        status.status, status.date = int(response), now
        status.accepted_date = now if response == "1" else None
        status.declined_date = now if response == "2" else None
        status.save()
        return
    if ((event.feedback_check or "").upper() != "YES"
            or has_assessment(event, 3)
            or not models.EventAttendance.objects.filter(event_id=event.pk, user_id=actor.pk).exists()):
        raise ValueError("Feedback is available to attendees when there is no post-course assessment.")
    save_feedback(event, actor, data)


def save_feedback(event, actor, data, *, guest=False):
    rating, comment = data.get("rating"), data.get("comment", "").strip()
    if rating not in {"1", "2", "3", "4", "5"} or len(comment) > 2000:
        raise ValueError("Choose a rating from one to five and enter up to 2,000 characters.")
    types = ("outsider",) if guest else ("insider", "user")
    feedback = models.EventFeedback.objects.filter(event_id=event.pk, user_id=actor.pk, type__in=types).order_by("-pk").first()
    if feedback is None:
        feedback = models.EventFeedback(event_id=event.pk, user_id=actor.pk)
    feedback.type = types[0]
    feedback.rating, feedback.comment, feedback.date = int(rating), escape(comment), timezone.now()
    feedback.save()


def event_assessment(event, kind):
    rows = session_questions(event).filter(question_type=kind).order_by("pk")
    options = defaultdict(list)
    for option in models.EventQuestionsAnswers.objects.filter(question_id__in=rows.values("pk"), deleted=0).order_by("pk"):
        options[option.question_id].append(option)
    questions = [(row, options[row.pk]) for row in rows]
    if not questions or any(len(choices) < 2 or sum(choice.answer_validity == 1 for choice in choices) != 1
                            for _, choices in questions):
        raise ValueError("This assessment uses the original CI player.")
    return questions


@transaction.atomic
def submit_assessment(event, actor, kind, questions, data, *, guest=False):
    answers = []
    for question, options in questions:
        selected = next((option for option in options if str(option.pk) == data.get(f"question_{question.pk}")), None)
        if selected is None:
            raise ValueError("Choose an answer for every question.")
        answers.append((question.pk, selected))
    score = round(sum(option.answer_validity == 1 for _, option in answers) * 100 / len(answers))
    history = models.EventQuizHistory.objects.create(
        event_id=event.pk, user_id=actor.pk, quiz_type="regular", question_type=kind, is_guest=int(guest),
        score=score, status="completed" if score >= (event.passing_grade or 100) else "failed", created=timezone.now(),
    )
    models.UsersEventQuestionAnswers.objects.bulk_create([
        models.UsersEventQuestionAnswers(event_quiz_history_id=history.pk, question_id=question, answer_id=str(option.pk))
        for question, option in answers
    ])
    return score


def calendar_sessions(entries, zone):
    return [
        {"id": pk, "type": "session", "title": plain_text(title), "location": place,
         "date": local.date().isoformat(), "time": local.strftime("%H:%M")}
        for pk, title, place, happen in entries.values_list("pk", "title", "location", "happen")
        if happen and (local := timezone.localtime(happen, zone))
    ]


def calendar_birthdays(actor, brand, location, first, next_month):
    members = models.UsersBrands.objects.filter(brand_id=brand["id"], active=1)
    users = scoped_users(actor, brand, location).filter(
        active=1, pk__in=members.values("user_id"), dob__month=first.month,
        dob__day__range=(1, (next_month - first).days),
    ).order_by("first_name", "last_name", "pk")
    for dob, given, family in users.values_list("dob", "first_name", "last_name"):
        name = " ".join(filter(None, (given, family))).strip() or "Team member"
        yield {"date": first.replace(day=dob.day).isoformat(), "type": "birthday", "title": f"🎂 {name}’s birthday"}


def calendar(actor, brand, location, entries, zone, month, manager=False):
    now = timezone.now()
    today = timezone.localdate(now, zone)
    first = date.fromisoformat(month + "-01") if month else today.replace(day=1)
    next_month = date(first.year + (first.month == 12), first.month % 12 + 1, 1)
    start, end = [timezone.make_aware(datetime.combine(day, time.min), zone) for day in (first, next_month)]
    events = calendar_sessions(entries.filter(happen__gte=start, happen__lt=end).order_by("happen", "pk"), zone)
    upcoming = calendar_sessions(entries.filter(active=1, happen__gte=now).order_by("happen", "pk")[:8], zone)
    recent = [] if upcoming else calendar_sessions(entries.filter(happen__lt=now).order_by("-happen", "-pk")[:8], zone)
    unavailable = []
    try:
        events.extend(calendar_birthdays(actor, brand, location, first, next_month))
    except DatabaseError:
        logging.getLogger(__name__).exception("Calendar birthdays failed for location %s", location["id"])
        unavailable.append("Birthdays")
    briefings = models.DailyBriefying.objects.filter(location_id=location["id"], status=1, created__gte=start, created__lt=end)
    if not manager:
        audience = models.DailyBriefingUserStatus.objects.filter(user_id=actor.pk).values("briefing_id")
        briefings = briefings.filter(created__lte=now).filter(Q(pk__in=audience) | Q(user_id=actor.pk))
    try:
        events.extend({"date": timezone.localtime(created, zone).date().isoformat(), "type": "briefing", "title": "Daily Briefing"}
                      for created in briefings.values_list("created", flat=True))
    except DatabaseError:
        logging.getLogger(__name__).exception("Calendar briefings failed for location %s", location["id"])
        unavailable.append("Daily Briefing")
    try:
        events.extend({"date": timezone.localtime(created, zone).date().isoformat(), "type": "quiz", "title": plain_text(title)}
                      for created, title in quiz_catalog(actor).filter(created_at__gte=start, created_at__lt=end)
                      .values_list("created_at", "title"))
    except DatabaseError:
        logging.getLogger(__name__).exception("Calendar quizzes failed for location %s", location["id"])
        unavailable.append("Instant Quiz")
    return {"today": today.isoformat(), "events": events, "upcoming": upcoming, "recent": recent,
            "unavailable": unavailable}


def list_query(entries, params):
    search = params.get("q", "").strip()[:100]
    if search:
        entries = entries.filter(Q(title__icontains=search) | Q(location__icontains=search))
    if params.get("filter") == "ai":
        entries = entries.filter(other_info__regex=r'"ai_generated"\s*:\s*true')
    return entries.only("id", "sub_event_id", "title", "location", "happen", "duration", "other_info").order_by("-happen", "-pk")


def list_page(entries, zone, params):
    page = Paginator(list_query(entries, params), 25).get_page(params.get("page"))
    return {"rows": session_rows(page.object_list, zone), "page": page.number, "pages": page.paginator.num_pages}
