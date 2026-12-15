"""Manage Advanced Programs and their ordered sessions in the shared CI tables."""

from html import escape
from urllib.parse import urlencode

from django.db import transaction
from django.shortcuts import get_object_or_404
from django.urls import reverse
from django.utils import timezone

from legacydb import models

from .academy_home_labels import plain_text
from .academy_departments_settings import save_program_sessions, session_manager_context
from .academy_mvv import content_lines
from .academy_orientation_sessions_settings import ADVANCED, session_description_html
from .academy_settings import scoped_users
from .academy_url_ids import decode_id, encode_id


SCOPE = "advanced-program-settings"


def panel_url(**params):
    url = reverse("done_ui_settings_panel", args=["advprograms"])
    return f"{url}?{urlencode(params)}" if params else url


def assignments():
    return models.AssignByLocations.objects.filter(type="advance_program")


def programs_at(brand_id, location_id):
    return models.AdvanceProgData.objects.filter(
        brand_id=brand_id, deleted=0,
        pk__in=assignments().filter(location_id=location_id).values("program_id"),
    )


def context(brand_id, location_id, query, token=None, tab=None, *, actor):
    programs = list(programs_at(brand_id, location_id).order_by("rank", "pk"))
    current = None
    if token:
        pk = decode_id("program", token, SCOPE)
        current = get_object_or_404(programs_at(brand_id, location_id), pk=pk)
    links = {}
    for program_id, session_id in models.AdvanceLinkedSessions.objects.filter(
        bootcamp_id__in=[program.pk for program in programs],
    ).order_by("rank", "pk").values_list("bootcamp_id", "sess_id"):
        links.setdefault(program_id, {}).setdefault(session_id, None)
    shared = set(assignments().filter(program_id__in=[program.pk for program in programs]).exclude(
        location_id=location_id,
    ).values_list("program_id", flat=True))
    for program in programs:
        program.display_title = plain_text(program.title)
        program.token = encode_id("program", program.pk, SCOPE)
        program.sessions_url = panel_url(q=query, program=program.token, tab="sessions")
        program.edit_url = panel_url(q=query, program=program.token, tab="edit")
        program.session_count = len(links.get(program.pk, ()))
        program.shared = program.pk in shared or bool(program.is_corporate)
        program.certificate = str(program.certificate_required or "").casefold() in {"yes", "1"}
    manager = None
    shared_program = current and (current.pk in shared or current.is_corporate)
    if current and tab == "sessions":
        from .academy_employee import member_ids

        manager = session_manager_context(current, brand_id, location_id, settings=ADVANCED)
        manager["back_url"] = panel_url(q=query)
        user_ids = [value for value in member_ids(current.users)
                    if value.isascii() and value.isdecimal() and len(value) <= 10]
        manager["users"] = [" ".join(filter(None, name)) for name in scoped_users(
            actor, {"id": brand_id}, {"id": location_id},
        ).filter(active=1, pk__in=user_ids).order_by("first_name", "last_name", "pk").values_list(
            "first_name", "last_name",
        )]
        current.display_name = plain_text(current.title)
    grade = models.ExamsConfig.objects.filter(brand_id=brand_id).order_by("pk").values_list(
        "adv_session_min", flat=True,
    ).first()
    active_programs, deactivated_programs = [], []
    for row in programs:
        if query.casefold() in row.display_title.casefold():
            (active_programs if row.active else deactivated_programs).append(row)
    return {
        "program_groups": (("Active", active_programs), ("Deactivated", deactivated_programs)),
        "program": current, "program_token": token, "tab": tab, "query": query,
        "panel_url": panel_url(), "return_url": panel_url(q=query), "create_url": panel_url(q=query, tab="create"),
        "grade": grade, "session_manager": manager, "session_program": current, "advanced_session_manager": True,
        "shared_program": shared_program,
        "description_html": session_description_html(current.description) if current else "",
        "title": plain_text(current.title) if current else "",
        "certificate": not current or str(current.certificate_required or "").casefold() in {"yes", "1"},
    }


@transaction.atomic
def save(actor, brand_id, location_id, post):
    action = post.get("action")
    if action not in {"create", "edit", "activate", "deactivate", "delete", "sessions"}:
        raise ValueError("Choose an Advanced Program action.")
    models.Locations.objects.select_for_update().only("pk").get(pk=location_id)
    token = post.get("program")
    program = None
    if action != "create":
        program = get_object_or_404(programs_at(brand_id, location_id).select_for_update(),
                                    pk=decode_id("program", token, SCOPE))
        if program.is_corporate or assignments().filter(program_id=program.pk).exclude(location_id=location_id).exists():
            raise ValueError("This program is shared and cannot be changed from this location.")
    if action in {"create", "edit"}:
        title = escape(post.get("title", "").strip())
        description = session_description_html(post.get("description_html", ""))
        if not title or len(title) > 255 or not content_lines(description) or len(description.encode("utf-8")) > 65535:
            raise ValueError("Enter a program title and description within the field limits.")
        certificate = post.get("certificate") == "yes"
        cert_value = ("1" if certificate else "0") if program and program.certificate_required in {"0", "1"} else (
            "yes" if certificate else "no"
        )
        changes = {"title": title, "description": description, "certificate_required": cert_value}
        if program:
            if description == session_description_html(program.description):
                changes.pop("description")
            models.AdvanceProgData.objects.filter(pk=program.pk).update(**changes)
            return token, "edit", "Advanced Program updated."
        program = models.AdvanceProgData.objects.create(
            brand_id=brand_id, location_id=location_id, account_id=actor.account_id, user_id=actor.pk,
            active=1, deleted=0, users="", ausers="", uads="", jobsec=0, for_sale=0, prog_price=0,
            show_ads=0, quiz_type=0, rank=0, is_corporate=0, is_lock=0, session_unlock=0, **changes,
        )
        assignments().create(program_id=program.pk, location_id=location_id, created_at=timezone.now())
        return encode_id("program", program.pk, SCOPE), "sessions", "Advanced Program created."
    if action == "sessions":
        save_program_sessions(program, brand_id, location_id, post, settings=ADVANCED)
        return token, "sessions", "Session order saved."
    if action == "delete":
        models.AdvanceProgData.objects.filter(pk=program.pk).update(deleted=1)
        return None, None, "Advanced Program deleted."
    models.AdvanceProgData.objects.filter(pk=program.pk).update(active=int(action == "activate"))
    return None, None, "Advanced Program status updated."
