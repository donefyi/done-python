"""Session flags backed by the CI progress, flag history and message tables."""

from io import BytesIO
from uuid import uuid4

from django.core import signing
from django.core.files.base import ContentFile
from django.core.files.storage import default_storage
from django.db import transaction
from django.utils import timezone
from django.utils.dateparse import parse_date
from django.utils.html import escape, strip_tags
from PIL import Image, UnidentifiedImageError

from legacydb import models

from .academy_advanced import load_advanced
from .academy_certification import LEGACY_APP, legacy_id
from .academy_menu import menu_url
from .academy_orientation import load_learning
from .academy_quiz import new_session_state
from .academy_url_ids import decode_id, encode_id


ROLES = {7, 9, 10, 13, 15}
SCOPE = "session-flags"
REASONS = ("Missed steps", "Below standard", "Needs coaching", "Safety concern")
TRACKS = {
    "orientation": ("Orientation", models.UsersBootcampsSessionsState, "bootcamp_id", "session_id", "ORIENTATION"),
    "program": ("Program", models.UsersProgramsSessionsState, "program_id", "session_id", "PROGRAM"),
    "advanced": ("Advanced", models.AdvanceProgress, "bootcamp_id", "session_id", "ADVANCE"),
    "product": ("Product", models.UsersMenuSectionState, "menu_id", "section_id", "MENU_PRODUCT_SECTION"),
    "product_detail": ("Product detail", models.UsersMenuSectionDetailState, "menu_id", "section_id", "MENU_PRODUCT_DETAIL_SECTION"),
}


def learners(actor, location_id):
    members = models.UserLocations.objects.filter(location_id=location_id).values("user_id")
    rows = models.Users.objects.filter(account_id=actor.account_id, active=1, pk__in=members)
    if actor.user_type in {9, 10, 15}:
        if not actor.dep_id:
            return rows.none()
        rows = rows.filter(dep_id=actor.dep_id)
    return rows.exclude(pk=actor.pk).exclude(user_type=0).order_by("first_name", "last_name", "pk")


def person_name(person):
    return " ".join(filter(None, (person.first_name, person.last_name))) or person.username


def session_options(learner, brand_id, location_id, *, for_redo=False, selected_track=None):
    learning = load_learning(learner, brand_id, location_id) if selected_track in (None, "orientation", "program") else {}
    options = {}

    def add(track, parent, session, title, url, group=""):
        key = signing.Signer(salt=SCOPE).sign_object([track, int(parent), int(session)])
        options[key] = {"track": track, "parent": int(parent), "id": int(session), "title": strip_tags(title), "url": url,
                        "group": strip_tags(group), "group_token": encode_id(track, parent, SCOPE),
                        "label": TRACKS[track][0]}

    program = models.DepartmentPrograms.objects.filter(active=1)
    enrollment = models.UsersProgramsState.objects.filter(
        user_id=learner.pk, program_id__in=program.values("pk"),
    ).order_by("-start_date", "-pk").first() if selected_track in (None, "orientation", "program") else None
    if enrollment:
        program = program.get(pk=enrollment.program_id)
        for track, parent, links, content, legacy_route in (
            ("orientation", program.bootcamp_id, models.BootcampLinkedSessions, models.BootcampSessions, "bootcamp_session"),
            ("program", program.pk, models.LinkedSessions, models.ProgramSessions, "program_session"),
        ):
            if not parent or selected_track not in (None, track):
                continue
            _, state_model, parent_field, _, _ = TRACKS[track]
            scope = {parent_field: parent}
            progress = state_model.objects.filter(user_id=learner.pk, **scope).values("session_id")
            linked_ids = dict.fromkeys(links.objects.filter(
                sess_id__in=progress, **scope,
            ).order_by("rank", "pk").values_list("sess_id", flat=True))
            sessions = content.objects.filter(deleted=0).in_bulk(linked_ids)
            native_urls = {int(row["key"]): row["url"] for row in learning.get(track, {}).get("rows", [])
                           if row["content"] and row["program_id"] == parent}
            for session_id in linked_ids:
                if session_id in sessions:
                    fallback = f"{LEGACY_APP}programs/{legacy_route}/{legacy_id(session_id)}/{legacy_id(parent)}"
                    add(track, parent, session_id, sessions[session_id].title, native_urls.get(session_id, fallback))
    groups = load_advanced(learner, brand_id, location_id)["advanced"] if selected_track in (None, "advanced") else []
    for group in groups:
        for row in group["rows"]:
            add("advanced", group["id"], row["key"], row["title"], row["url"], group["title"])
    menus = models.RestMenu.objects.filter(brand_id=brand_id, location_id=location_id, archived=0)
    for kind, track in enumerate(("product", "product_detail"), start=1):
        if selected_track not in (None, track):
            continue
        state_model = TRACKS[track][1]
        progress = state_model.objects.filter(user_id=learner.pk, menu_id__in=menus.values("pk"))
        eligible = progress.filter(success=1) if not for_redo else progress.filter(flagit=2)
        menu_names = dict(menus.filter(pk__in=eligible.values("menu_id")).values_list("pk", "menu_name"))
        sections = models.MenuSections.objects.filter(menu_id__in=menu_names, archived=0).in_bulk()
        for menu_id, section_id in progress.filter(
            menu_id__in=menu_names, section_id__in=sections,
        ).order_by("menu_id", "section_id").values_list("menu_id", "section_id").distinct():
            section = sections[section_id]
            if section.menu_id == menu_id:
                add(track, menu_id, section_id, section.section_name,
                    menu_url(menu=menu_id, section=section_id, quiz=kind), menu_names[menu_id])
    return options


def flagged_courses(user, brand_id, location_id):
    flagged = {
        track: set(model.objects.filter(user_id=user.pk, flagit=2).values_list(parent, session))
        for track, (_, model, parent, session, _) in TRACKS.items()
    }
    if not any(flagged.values()):
        return {}
    courses = {}
    for option in session_options(user, brand_id, location_id, for_redo=True).values():
        track = option["track"]
        if (option["parent"], option["id"]) in flagged[track]:
            course = {"advanced": "advance", "product_detail": "product"}.get(track, track)
            courses.setdefault(course, option)
    return courses


def photo_content(photo):
    if not photo:
        return None
    try:
        if photo.size > 10 * 1024 * 1024:
            raise ValueError
        with Image.open(photo) as image:
            image.thumbnail((1800, 1800))
            output = BytesIO()
            image.convert("RGB").save(output, "JPEG", quality=85)
        return ContentFile(output.getvalue())
    except (UnidentifiedImageError, Image.DecompressionBombError, OSError, ValueError) as error:
        raise ValueError("Choose a valid image up to 10 MB.") from error


@transaction.atomic
def raise_flag(request, brand_id, location_id):
    actor = request.user
    token = request.POST.get("session", "")
    learner_ids = {decode_id("learner", value, SCOPE) for value in
                   [request.POST.get("learner"), *request.POST.getlist("additional")] if value}
    people = list(learners(actor, location_id).filter(pk__in=learner_ids).order_by("pk").select_for_update())
    if not people or len(people) != len(learner_ids):
        raise ValueError("Select eligible learners at this location.")
    options = [session_options(person, brand_id, location_id).get(token) for person in people]
    if not all(options):
        raise ValueError("Choose a session available to all selected learners.")
    option = options[0]
    reason = request.POST.get("reason")
    comment = request.POST.get("comment", "").strip()
    note = request.POST.get("message", "").strip()
    if reason not in REASONS or not comment or len(comment) > 800 or len(note) > 2000:
        raise ValueError("Choose a reason and enter a comment up to 800 characters.")
    date_value = request.POST.get("remind_date", "")
    reminder = parse_date(date_value) if date_value else None
    if date_value and (not reminder or reminder < timezone.localdate()):
        raise ValueError("Choose a reminder date on or after today.")
    photo = photo_content(request.FILES.get("photo"))
    track, parent, session_id = option["track"], option["parent"], option["id"]
    _, model, parent_field, session_field, reminder_type = TRACKS[track]
    states = list(model.objects.select_for_update().filter(
        user_id__in=learner_ids, **{parent_field: parent, session_field: session_id},
    ).order_by("user_id", "-pk"))
    latest = {}
    for state in states:
        latest.setdefault(state.user_id, state)
    if any(state.flagit == 2 for state in latest.values()):
        raise ValueError("A selected learner already has a flag for this session.")
    now = timezone.now()
    flagtime = int(now.timestamp())
    stamp = f"{actor.pk}###{flagtime}"
    values = {"flagit": 2, "flagtime": str(flagtime) if track == "advanced" else flagtime}
    if track != "advanced":
        values["userstamp"] = stamp
    model.objects.filter(pk__in=[state.pk for state in latest.values()]).update(**values)
    for person in people:
        if person.pk in latest:
            continue
        if track.startswith("product"):
            state = model(user_id=person.pk, menu_id=parent, section_id=session_id, start_date=flagtime,
                          attempts=0, by_app=0, userstampr="0")
        else:
            state = new_session_state("advance" if track == "advanced" else track, person.pk,
                                      {"key": session_id, "program_id": parent}, now)
        state.success = state.score = state.pending = state.reviewd = state.retake = 0
        for field, value in values.items():
            setattr(state, field, value)
        state.save()
    attachment = default_storage.save(f"flag_{uuid4().hex}.jpg", photo) if photo else ""
    url = request.build_absolute_uri(option["url"])
    description = f"{reason}: {comment}"
    for person in people:
        if track.startswith("product"):
            models.ProductFlagRescind.objects.create(
                users_id=person.pk, menu_id=parent, section_id=session_id, rescind="Flag marked",
                stamp=stamp, ftype="Marked", type=1 if track == "product" else 2, created=now,
            )
        else:
            models.FlagRescind.objects.create(session_id=session_id, users_id=person.pk, rescind="Flag marked",
                                              stamp=stamp, ftype="Marked", created=now)
        if reminder:
            models.FlagReminder.objects.create(session_state_id=session_id, user_id=person.pk,
                                               type=reminder_type, status=0, note=note or comment, date=reminder)
        message = models.Messagess.objects.create(
            sender=actor.pk, recivers=str(person.pk), subject="Session Flaged",
            content=f'<p>{escape(option["title"])}</p><p>{escape(description)}</p><p>{escape(note)}</p>'
                    f'<p><a href="{escape(url)}">Redo session</a></p>',
            comment=description, isdraft=0, created=now, parent_id=0, attech=attachment,
            trash=0, is_idea=0, is_done=0,
        )
        models.Mreciver.objects.create(messageid=message.pk, reciver=person.pk, isread=0, trash=0, archive=0)
    return len(people)
