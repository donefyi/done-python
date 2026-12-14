"""Upload Central orientation programs backed by the shared CI tables."""

from html import escape
from urllib.parse import urlencode

from django.db import transaction
from django.shortcuts import get_object_or_404
from django.urls import reverse
from django.utils import timezone

from legacydb import models

from . import academy_settings
from .academy_home_labels import plain_text
from .academy_mvv import content_lines
from .academy_url_ids import decode_id, encode_id


SCOPE = "orientation-settings"


def can_manage(user):
    routes = {"orientations", "orientations/list_orientations", "bootcamps", "bootcamps/list_bootcamps"}
    grants = models.RequestPermissions.objects.filter(role_id=user.user_type, permission=1)
    return bool(user.account_id and (academy_settings.can_list_users(user) or any(
        url.strip("/").casefold().removeprefix("app/") in routes
        for url in grants.values_list("url", flat=True)
    )))


def panel_url(**params):
    url = reverse("done_ui_settings_panel", args=["orientprograms"])
    return f"{url}?{urlencode(params)}" if params else url


def programs_at(location_id):
    assigned = models.AssignByLocations.objects.filter(location_id=location_id, type="orientation_program")
    return models.BootcampData.objects.filter(pk__in=assigned.values("program_id"), deleted=0)


def eligible_sessions(brand_id, location_id):
    assigned = models.AssignSessionsByLocations.objects.filter(location_id=location_id, type="orientation")
    return models.BootcampSessions.objects.filter(
        pk__in=assigned.values("session_id"), brand_id=brand_id, deleted=0, admin_verify=1,
    )


def sections(program):
    return models.ProgramSubHeading.objects.filter(program_id=program.pk, type="orientation")


def context(brand, location, actor, query, token=None, tab="edit"):
    programs = programs_at(location["id"])
    program = get_object_or_404(programs, pk=decode_id("program", token, SCOPE)) if token else None
    output = {"query": query, "program": program, "program_token": token, "tab": tab, "panel_url": panel_url()}
    if program and tab == "sessions":
        linked = list(models.BootcampLinkedSessions.objects.filter(bootcamp_id=program.pk).order_by("rank", "pk"))
        catalog = eligible_sessions(brand["id"], location["id"])
        linked_titles = dict(models.BootcampSessions.objects.filter(
            pk__in={link.sess_id for link in linked},
        ).values_list("pk", "title"))
        ranks = {}
        for link in linked:
            ranks.setdefault(link.sess_id, link.rank)
        entries = [(rank, "session", session_id, plain_text(linked_titles.get(session_id)) or "Unavailable session")
                   for session_id, rank in ranks.items()]
        entries.extend((heading.rank or 0, "heading", plain_text(heading.title), "")
                       for heading in sections(program).order_by("pk"))
        output["entries"] = sorted(entries, key=lambda entry: entry[0])
        output["catalog"] = [(pk, plain_text(title)) for pk, title in
                             catalog.order_by("step_nb", "pk").values_list("pk", "title")]
    if program:
        output["title"] = plain_text(program.title)
        output["description"] = "\n".join(content_lines(program.description))
    if query:
        programs = programs.filter(title__icontains=query)
    rows = list(programs.order_by("-pk"))
    accounts = dict(models.Accounts.objects.filter(pk__in={row.account_id or actor.account_id for row in rows}).values_list("pk", "company"))
    active_sessions = models.BootcampSessions.objects.filter(deleted=0, admin_verify=1)
    links = models.BootcampLinkedSessions.objects.filter(bootcamp_id__in=[row.pk for row in rows], sess_id__in=active_sessions.values("pk"))
    counts = {}
    for program_id, session_id in links.values_list("bootcamp_id", "sess_id"):
        counts.setdefault(program_id, set()).add(session_id)
    for row in rows:
        row.token = encode_id("program", row.pk, SCOPE)
        row.display_title = plain_text(row.title)
        row.account_name = accounts.get(row.account_id or actor.account_id, "")
        row.session_count = len(counts.get(row.pk, ()))
        row.edit_url = panel_url(program=row.token, q=query)
        row.sessions_url = panel_url(program=row.token, tab="sessions", q=query)
    return {**output, "programs": rows}


def save_sessions(program, brand_id, location_id, post):
    kinds, values = post.getlist("entry_kind"), post.getlist("entry_value")
    if len(kinds) != len(values):
        raise ValueError("The session order is incomplete. Reload and try again.")
    links = models.BootcampLinkedSessions.objects.filter(bootcamp_id=program.pk)
    existing = set(links.values_list("sess_id", flat=True))
    chosen, headings = {}, []
    for rank, (kind, value) in enumerate(zip(kinds, values)):
        value = value.strip()
        if kind == "heading" and value and len(value) <= 250:
            headings.append(models.ProgramSubHeading(program_id=program.pk, type="orientation", title=escape(value), rank=rank))
        elif kind == "session" and value.isascii() and value.isdecimal() and 0 < int(value) < 2**31:
            session_id = int(value)
            if session_id in chosen:
                raise ValueError("Each session can appear only once.")
            chosen[session_id] = rank
        else:
            raise ValueError("Choose a valid session or enter a heading of up to 250 characters.")
    added = set(chosen) - existing
    eligible = eligible_sessions(brand_id, location_id)
    if eligible.filter(pk__in=added).count() != len(added):
        raise ValueError("A selected session is no longer available at this location.")
    links.exclude(sess_id__in=chosen).delete()
    for session_id, rank in chosen.items():
        if session_id in added:
            links.create(bootcamp_id=program.pk, sess_id=session_id, rank=rank)
        else:
            links.filter(sess_id=session_id).update(rank=rank)
    sections(program).delete()
    models.ProgramSubHeading.objects.bulk_create(headings)
    if added:
        seed_session_states(program.pk, added)


def seed_session_states(program_id, session_ids):
    states = models.UsersBootcampsSessionsState.objects.filter(bootcamp_id=program_id)
    users = list(states.order_by().values_list("user_id", flat=True).distinct())
    for session_id in session_ids:
        present = set(states.filter(session_id=session_id).values_list("user_id", flat=True))
        models.UsersBootcampsSessionsState.objects.bulk_create([
            models.UsersBootcampsSessionsState(
                bootcamp_id=program_id, user_id=user_id, session_id=session_id, success=0, start_date=0, end_date=0,
                attempts=0, score=0, pending=0, reviewd=0, userstamp="0", userstampr="0", flagtime=0, by_app=0,
            ) for user_id in users if user_id not in present
        ], batch_size=500)


@transaction.atomic
def save(actor, brand_id, location_id, post):
    action = post.get("action")
    if action not in {"create", "edit", "activate", "deactivate", "delete", "sessions"}:
        raise ValueError("Choose an orientation program action.")
    token = post.get("program")
    models.Locations.objects.select_for_update().only("pk").get(pk=location_id)
    program = None
    if action != "create":
        program = get_object_or_404(programs_at(location_id).select_for_update(), pk=decode_id("program", token, SCOPE))
    if action in {"create", "edit"}:
        title, description = post.get("title", "").strip(), post.get("description", "").strip()
        exam = post.get("exam")
        encoded_title = escape(title)
        encoded_description = escape(description).replace("\r\n", "\n").replace("\n", "<br>")
        if not title or len(encoded_title) > 64 or not description or len(encoded_description.encode("utf-8")) > 65535 or exam not in {"0", "1"}:
            raise ValueError("Enter a title of up to 64 characters, a description, and an Exam 1 option.")
        changes = {"title": encoded_title, "description": encoded_description, "exam1": int(exam)}
        if program:
            if description.replace("\r\n", "\n") == "\n".join(content_lines(program.description)):
                changes.pop("description")
            models.BootcampData.objects.filter(pk=program.pk).update(**changes)
            return token, "edit", "Orientation program updated."
        program = models.BootcampData.objects.create(
            brand_id=brand_id, location_id=location_id, user_id=actor.pk, account_id=actor.account_id,
            active=1, deleted=0, needed_experience=0, is_corporate=0, **changes,
        )
        models.AssignByLocations.objects.create(
            program_id=program.pk, location_id=location_id, type="orientation_program", created_at=timezone.now(),
        )
        return encode_id("program", program.pk, SCOPE), "sessions", "Orientation program created."
    if action == "sessions":
        save_sessions(program, brand_id, location_id, post)
        return token, "sessions", "Session order saved."
    if action == "delete":
        linked = models.DepartmentPrograms.objects.filter(bootcamp_id=program.pk, deleted=0)
        assigned = models.UsersProgramsState.objects.filter(program_id__in=linked.values("pk"))
        if models.Users.objects.filter(pk__in=assigned.values("user_id"), active=1).exists():
            raise ValueError("This orientation is assigned to active employees. Reassign their programs before deleting it.")
        program.deleted = 1
        program.active = 0
        program.save(update_fields=["deleted", "active"])
        models.Logs.objects.create(users_id=actor.pk, reftable="bootcamp_data", refid=program.pk, action="Bootcamp Delete",
                                   date_time=timezone.now(), status=1, atype=0, data="")
        return None, "edit", "Orientation program deleted."
    program.active = int(action == "activate")
    program.save(update_fields=["active"])
    return None, "edit", "Orientation program activated." if program.active else "Orientation program deactivated."
