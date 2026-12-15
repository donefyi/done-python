"""Upload Central administration for the shared accreditation tables."""

from html import escape
from urllib.parse import urlencode

from django.db import transaction
from django.db.models import Count, Q
from django.shortcuts import get_object_or_404
from django.urls import reverse
from django.utils import timezone

from legacydb import models

from .academy_departments_settings import (
    department_programs, departments_at, numeric_id, save_program_sessions, session_manager_context,
)
from .academy_home_labels import plain_text
from .academy_orientation_sessions_settings import ACCREDITATION
from .academy_url_ids import decode_id, encode_id


SCOPE = "accreditation-settings"


def panel_url(**params):
    url = reverse("done_ui_settings_panel", args=["accreditation"])
    return f"{url}?{urlencode(params)}" if params else url


def accreditations_at(brand_id, location_id, *, writable=False):
    catalog = models.Accreditation.objects.filter(brand_id=brand_id, deleted=0)
    if writable:
        return catalog.filter(location_id=location_id, is_corporate=0)
    return catalog.filter(Q(location_id=location_id) | Q(location_id=0) | Q(location_id__isnull=True))


def assignment_options(actor, brand, location):
    departments = departments_at(actor, brand, location)
    return departments, department_programs(departments.values("pk"))


def enabled(value):
    return str(value or "").casefold() in {"yes", "1", "true"}


def context(actor, brand, location, query, token, tab):
    catalog = accreditations_at(brand["id"], location["id"])
    current = get_object_or_404(catalog, pk=decode_id("accreditation", token, SCOPE)) if token else None
    rows = list(catalog.order_by("program_name", "pk"))
    counts = dict(models.AccreditationLinkedSessions.objects.filter(accreditation_id__in=[row.pk for row in rows])
                  .values("accreditation_id").annotate(total=Count("sess_id", distinct=True))
                  .values_list("accreditation_id", "total"))
    for row in rows:
        row.display_name = plain_text(row.program_name)
        row.display_body = plain_text(row.accreditation_body)
        row.token = encode_id("accreditation", row.pk, SCOPE)
        row.sessions_url = panel_url(q=query, accreditation=row.token, tab="sessions")
        row.edit_url = panel_url(q=query, accreditation=row.token, tab="edit")
        row.session_count = counts.get(row.pk, 0)
        row.shared = row.is_corporate or row.location_id != location["id"]
    manager = None
    departments, programs = assignment_options(actor, brand, location)
    selected_departments, selected_programs = set(), set()
    if current:
        current.display_name = plain_text(current.program_name)
        current.display_body = plain_text(current.accreditation_body)
        if tab == "sessions":
            manager = session_manager_context(current, brand["id"], location["id"], settings=ACCREDITATION)
            manager["back_url"] = panel_url(q=query)
        elif tab == "edit":
            selected_departments = set(models.AccreditationDepartment.objects.filter(
                accred_id=current.pk,
            ).values_list("dep_id", flat=True))
            selected_programs = set(models.AccreditationProgram.objects.filter(
                accred_id=current.pk,
            ).values_list("prog_id", flat=True))
    grade = models.ExamsConfig.objects.filter(brand_id=brand["id"]).order_by("pk").values_list(
        "accreditation_min_score", flat=True,
    ).first()
    department_choices = [(pk, plain_text(name), pk in selected_departments)
                          for pk, name in departments.order_by("dep_name", "pk").values_list("pk", "dep_name")]
    program_choices = [(pk, plain_text(name), pk in selected_programs)
                       for pk, name in programs.order_by("program_name", "pk").values_list("pk", "program_name")]
    return {
        "panel_url": panel_url(), "return_url": panel_url(q=query), "create_url": panel_url(q=query, tab="create"),
        "rows": [row for row in rows if query.casefold() in f"{row.display_name} {row.display_body}".casefold()],
        "query": query, "current": current, "token": token, "tab": tab, "grade": grade,
        "departments": department_choices, "programs": program_choices,
        "department_count": sum(selected for _, _, selected in department_choices),
        "program_count": sum(selected for _, _, selected in program_choices),
        "legally": current and enabled(current.legally),
        "certificate": current and enabled(current.certificate_required),
        "session_manager": manager, "session_program": current, "accreditation_session_manager": True,
        "shared_program": current and (current.is_corporate or current.location_id != location["id"]),
    }


def sync_links(model, field, accreditation_id, available, requested):
    ids = {numeric_id(value) for value in requested}
    if available.filter(pk__in=ids).count() != len(ids):
        raise ValueError("Choose departments and programs from this location.")
    links = model.objects.filter(accred_id=accreditation_id)
    existing = set(links.values_list(field, flat=True))
    links.filter(**{f"{field}__in": available.values("pk")}).exclude(**{f"{field}__in": ids}).delete()
    model.objects.bulk_create([model(accred_id=accreditation_id, **{field: pk}) for pk in ids - existing])


@transaction.atomic
def save(actor, brand, location, post):
    action, token = post.get("action"), post.get("accreditation")
    if action not in {"create", "edit", "delete", "sessions"}:
        raise ValueError("Choose an accreditation action.")
    models.Locations.objects.select_for_update().only("pk").get(pk=location["id"])
    current = None
    if action != "create":
        writable = accreditations_at(brand["id"], location["id"], writable=True).filter(account_id=actor.account_id)
        current = get_object_or_404(writable.select_for_update(), pk=decode_id("accreditation", token, SCOPE))
    if action == "sessions":
        save_program_sessions(current, brand["id"], location["id"], post, settings=ACCREDITATION)
        return token, "sessions", "Session order saved."
    if action == "delete":
        current.deleted = 1
        current.save(update_fields=["deleted"])
        return None, None, "Accreditation deleted."
    title, body = (escape(post.get(key, "").strip()) for key in ("title", "body"))
    validity, reminder = (post.get(key, "").strip() for key in ("validity", "reminder"))
    if not title or len(title) > 250 or not body or len(body) > 250:
        raise ValueError("Enter an accreditation name and accrediting body of up to 250 characters each.")
    if any(not value.isascii() or not value.isdecimal() or len(value) > 4 for value in (validity, reminder)) or not int(validity):
        raise ValueError("Enter a positive validity in months and a reminder of zero days or more.")
    fields = dict(program_name=title, accreditation_body=body, validity_month=validity, remainder=reminder,
                  legally="yes" if post.get("legally") == "yes" else "no",
                  certificate_required="yes" if post.get("certificate") == "yes" else "no")
    if current:
        models.Accreditation.objects.filter(pk=current.pk).update(**fields)
    else:
        current = models.Accreditation.objects.create(
            brand_id=brand["id"], location_id=location["id"], account_id=actor.account_id,
            is_corporate=0, deleted=0, created_at=timezone.now(), **fields,
        )
    departments, programs = assignment_options(actor, brand, location)
    sync_links(models.AccreditationDepartment, "dep_id", current.pk, departments, post.getlist("departments"))
    sync_links(models.AccreditationProgram, "prog_id", current.pk, programs, post.getlist("programs"))
    return encode_id("accreditation", current.pk, SCOPE), "sessions", "Accreditation saved."
