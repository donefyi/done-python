import json
from collections import defaultdict
from datetime import date, datetime, time
from html import escape
from uuid import uuid4

from django.core.files.storage import default_storage
from django.core.paginator import Paginator
from django.db import connections, transaction
from django.db.models import Count, Q
from django.shortcuts import get_object_or_404
from django.utils import timezone

from legacydb import models

from . import academy_orientation_sessions_settings as training
from .academy_birthday import location_zone
from .academy_certification import LEGACY_APP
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
            "sources": sources, "quizzes": list(quiz_catalog(actor).order_by("title", "pk").values_list("pk", "title"))}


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
            image="", media_type="0", includes="", times="", user_id=str(actor.pk), is_true_false="0",
        )
        models.EventQuestionsAnswers.objects.bulk_create([
            models.EventQuestionsAnswers(question_id=item.pk, user_id=actor.pk, deleted=0,
                                         answer_text=escape(option.option_text), answer_validity=int(index == row.correct_option))
            for index, option in enumerate(choices)
        ])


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
        department = get_object_or_404(departments_at(actor, brand, location), pk=numeric_id(data.get("department")))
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
        if data.get(key):
            quiz = get_object_or_404(quiz_catalog(actor), pk=numeric_id(data[key]))
            assessments[kind] = quiz
    if len(uploads) > 3:
        raise ValueError("Attach up to three PDFs.")
    for upload in uploads:
        validated_files([upload], "pdf")
        stored.append(default_storage.save(f"live_training_{uuid4().hex}.pdf", upload))
    info = {"description": description, "location_type": data.get("location_type", ""),
            "pdf_files": stored, "recording": mode, "ai_generated": data.get("ai_generated") == "1"}
    event = models.Shedule.objects.create(
        sub_event_id=0, title=title, location=place, happen=starts, sender=actor.pk,
        reciver=",".join(map(str, sorted(attendees | {actor.pk}))), created=timezone.now(),
        sid=0, stype="custom", duration=DURATIONS[duration], location_id=location["id"], brand_id=brand["id"],
        deleted=0, active=1, reminder_check=0, show_answers_on_fail=0, start_code="on",
        end_code="on" if "signout" in data else "off", other_info=json.dumps(info),
        feedback_check="NO" if 3 in assessments else "YES", passing_grade=100, re_use=0, group_name="",
    )
    for kind, quiz in assessments.items():
        copy_assessment(quiz, event, actor, kind)
    return event


def session_rows(entries, zone):
    entries = list(entries)
    assessments = defaultdict(set)
    for event, kind in models.EventQuestions.objects.filter(event_id__in={row.sub_event_id or row.pk for row in entries}).values_list(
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
                                                           if kind in assessments[row.sub_event_id or row.pk]]})
    return output


def details(entries, identifier, actor, zone, manager):
    event = get_object_or_404(entries, pk=numeric_id(identifier))
    result = session_rows([event], zone)[0]
    info = read_json(event.other_info, dict)
    files = info.get("pdf_files")
    recording = info.get("recording")
    recording = recording if isinstance(recording, str) and recording in RECORDING_MODES else "off"
    result.update(description=plain_text(info.get("description") if isinstance(info.get("description"), str) else ""),
                  attachments=[url for item in files if isinstance(item, str) and (url := wiki_media_url(item))]
                  if isinstance(files, list) else [],
                  recording=recording, canRecord=event.sender == actor.pk and recording != "off",
                  legacyUrl=f"{LEGACY_APP}hr/view_event/{event.pk}" if manager else "")
    return result


def calendar(actor, location, entries, zone, month):
    now = timezone.now()
    today = timezone.localdate(now, zone)
    first = date.fromisoformat(month + "-01") if month else today.replace(day=1)
    next_month = date(first.year + (first.month == 12), first.month % 12 + 1, 1)
    start, end = [timezone.make_aware(datetime.combine(day, time.min), zone) for day in (first, next_month)]
    events = session_rows(entries.filter(happen__gte=start, happen__lt=end).order_by("happen", "pk"), zone)
    briefings = models.DailyBriefying.objects.filter(location_id=location["id"], status=1, created__gte=start, created__lt=end)
    events.extend({"date": timezone.localtime(created, zone).date().isoformat(), "type": "briefing", "title": "Daily Briefing"}
                  for created in briefings.values_list("created", flat=True))
    events.extend({"date": timezone.localtime(created, zone).date().isoformat(), "type": "quiz", "title": plain_text(title)}
                  for created, title in quiz_catalog(actor).filter(created_at__gte=start, created_at__lt=end)
                  .values_list("created_at", "title"))
    return {"today": today.isoformat(), "events": events, "upcoming": session_rows(
        entries.filter(active=1, happen__gte=now).order_by("happen", "pk")[:8], zone,
    )}


def list_query(entries, params):
    search = params.get("q", "").strip()[:100]
    if search:
        entries = entries.filter(Q(title__icontains=search) | Q(location__icontains=search))
    if params.get("filter") == "ai":
        entries = entries.filter(other_info__regex=r'"ai_generated"\s*:\s*true')
    return entries.order_by("-happen", "-pk")


def list_page(entries, zone, params):
    page = Paginator(list_query(entries, params), 25).get_page(params.get("page"))
    return {"rows": session_rows(page.object_list, zone), "page": page.number, "pages": page.paginator.num_pages}
