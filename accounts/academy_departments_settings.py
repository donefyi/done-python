"""Upload Central department and induction program management."""

from collections import defaultdict
import json
from html import escape
from urllib.parse import urlencode

from django.db import transaction
from django.db.models import Count, Q
from django.shortcuts import get_object_or_404
from django.urls import reverse
from django.utils import timezone

from legacydb import models

from . import academy_orientation_sessions_settings, academy_orientation_settings, academy_settings
from .academy_dashboard import read_json
from .academy_home_labels import plain_text
from .academy_mvv import content_lines


def allowed(user):
    routes = {"departments", "departments/list_brand_departments", "departments/manage_programs"}
    return bool(user.account_id and (academy_settings.can_list_users(user) or any(
        url.strip("/").casefold().removeprefix("app/") in routes
        for url in models.RequestPermissions.objects.filter(role_id=user.user_type, permission=1).values_list("url", flat=True)
    )))


def panel_url(**query):
    url = reverse("done_ui_settings_panel", args=["deptprograms"])
    return f"{url}?{urlencode(query)}" if query else url


def departments_at(actor, brand, location):
    links = models.AssignByLocations.objects.filter(location_id=location["id"], type="departments")
    return models.BrandDepartments.objects.filter(deleted=0, account_id__in=(0, actor.account_id)).filter(
        Q(pk__in=links.values("program_id")) | Q(location_id=location["id"], brand_id=brand["id"]),
    )


def department_programs(ids):
    links = models.LinkedProgram.objects.filter(dep_id__in=ids)
    return models.DepartmentPrograms.objects.filter(deleted=0).filter(
        Q(dep_id__in=ids) | Q(pk__in=links.values("program_id")),
    )


def program_session_catalog(brand_id, location_id):
    assigned = models.AssignSessionsByLocations.objects.filter(location_id=location_id, type="program")
    return models.ProgramSessions.objects.filter(
        brand_id=brand_id, deleted=0, admin_verify=1, pk__in=assigned.values("session_id"),
    )


def numeric_id(value):
    if not value or not value.isascii() or not value.isdecimal() or len(value) > 10:
        raise ValueError("Choose an item from this location.")
    return int(value)


def context(actor, brand, location, data):
    departments = departments_at(actor, brand, location)
    choices = list(departments.order_by("dep_name", "pk"))
    dep_id = data.get("department")
    department = get_object_or_404(departments, pk=numeric_id(dep_id)) if dep_id else None
    expanded = data.get("view") == "programs"
    query = data.get("q", "").strip()[:100]
    users = academy_settings.scoped_users(actor, brand, location).filter(active=1)
    users_by_dept = dict(users.order_by().values("dep_id").annotate(total=Count("pk")).values_list("dep_id", "total"))
    heads = defaultdict(list)
    for dep, first, last in users.filter(user_type=10).values_list("dep_id", "first_name", "last_name"):
        heads[dep].append(" ".join(filter(None, (first, last))))
    ids = {row.pk for row in choices}
    items = list(department_programs(ids).order_by("step_nb", "program_name", "pk"))
    program_departments = defaultdict(set)
    item_ids = {item.pk for item in items}
    for program_id, department_id in models.LinkedProgram.objects.filter(
        dep_id__in=ids, program_id__in=item_ids,
    ).values_list("program_id", "dep_id"):
        program_departments[program_id].add(department_id)
    by_department = defaultdict(list)
    for item in items:
        item.display_name = plain_text(item.program_name)
        if item.dep_id in ids:
            program_departments[item.pk].add(item.dep_id)
        for identifier in program_departments[item.pk]:
            by_department[identifier].append((item.display_name, panel_url(department=identifier, program=item.pk, modal="job")))
    for row in choices:
        row.display_name = plain_text(row.dep_name)
        row.program_links = by_department[row.pk]
        row.program_count = len(row.program_links)
        row.heads = ", ".join(filter(None, heads[row.pk]))
        row.user_count = users_by_dept.get(row.pk, 0)
        row.url = panel_url(department=row.pk)
    visible = [row for row in choices if not query or query.casefold() in row.display_name.casefold()]
    edit_program = None
    job_program = session_program = None
    job = {}
    session_manager = {}
    orientations = []
    if department:
        enrollment = models.UsersProgramsState.objects.filter(user_id__in=users.values("pk"), program_id__in=item_ids)
        user_names = {pk: " ".join(filter(None, (first, last))) for pk, first, last in
                      users.values_list("pk", "first_name", "last_name")}
        enrolled = defaultdict(list)
        for program_id, user_id in enrollment.order_by("user_id").values_list("program_id", "user_id").distinct():
            enrolled[program_id].append(user_names[user_id])
        sessions = models.LinkedSessions.objects.filter(
            program_id__in=item_ids, sess_id__in=models.ProgramSessions.objects.filter(deleted=0).values("pk"),
        )
        session_counts = dict(sessions.order_by().values("program_id").annotate(total=Count("sess_id", distinct=True)).values_list("program_id", "total"))
        names_orientation = dict(models.BootcampData.objects.filter(pk__in={item.bootcamp_id for item in items},
                                                                    deleted=0).values_list("pk", "title"))
        creators = {pk: " ".join(filter(None, (first, last))) for pk, first, last in models.Users.objects.filter(
            account_id=actor.account_id, pk__in={item.creator_id for item in items},
        ).values_list("pk", "first_name", "last_name")}
        listing = []
        selected = data.get("program")
        for item in items:
            parents = sorted(program_departments[item.pk])
            item.department_id = department.pk
            if item.department_id not in parents:
                continue
            item.display_name = plain_text(item.program_name)
            if query and query.casefold() not in item.display_name.casefold():
                continue
            item.orientation_name = plain_text(names_orientation.get(item.bootcamp_id))
            item.creator_name = creators.get(item.creator_id, "")
            item.user_names = ", ".join(filter(None, enrolled[item.pk]))
            item.session_count = session_counts.get(item.pk, 0)
            item.edit_url = panel_url(department=item.department_id, program=item.pk)
            item.job_url = panel_url(department=item.department_id, program=item.pk, modal="job")
            item.sessions_url = panel_url(department=item.department_id, program=item.pk, modal="sessions")
            item.has_job = bool(item.msg_desc or item.description)
            item.exam_enabled = item.exam1 == "1"
            listing.append(item)
        if selected:
            edit_program = get_object_or_404(department_programs([department.pk]), pk=numeric_id(selected))
            edit_program.display_name = plain_text(edit_program.program_name)
            edit_program.display_description = "\n".join(content_lines(edit_program.description))
            if data.get("modal") == "job":
                job_program, edit_program = edit_program, None
                job = job_fields(job_program)
            if data.get("modal") == "sessions":
                session_program, edit_program = edit_program, None
                session_manager = session_manager_context(session_program, brand["id"], location["id"])
                session_manager["users"] = enrolled[session_program.pk]
                session_manager["job_url"] = panel_url(department=department.pk, program=session_program.pk, modal="job")
                session_manager["back_url"] = panel_url(department=department.pk)
        orientations = list(academy_orientation_settings.programs_at(location["id"]).filter(brand_id=brand["id"]).order_by("title"))
        if edit_program and edit_program.bootcamp_id and all(row.pk != edit_program.bootcamp_id for row in orientations):
            current = models.BootcampData.objects.filter(pk=edit_program.bootcamp_id, brand_id=brand["id"], deleted=0).first()
            if current:
                orientations.append(current)
        for orientation in orientations:
            orientation.display_title = plain_text(orientation.title)
        available_orientation_ids = {orientation.pk for orientation in orientations}
        for item in listing:
            item.orientation_available = item.bootcamp_id in available_orientation_ids
        items = listing
    return {"panel_url": panel_url(), "department": department, "departments": visible, "department_choices": choices,
            "department_name": plain_text(department.dep_name) if department else "",
            "active_programs": [item for item in items if item.active], "inactive_programs": [item for item in items if not item.active],
            "edit_program": edit_program, "orientations": orientations, "query": query, "expanded": expanded,
            "job_program": job_program, "job": job, "session_program": session_program, "session_manager": session_manager}


def assignment_session_catalog(brand_id, location_id, settings):
    if settings == academy_orientation_sessions_settings.PROGRAM:
        return program_session_catalog(brand_id, location_id)
    return academy_orientation_sessions_settings.sessions_at(brand_id, location_id, settings)


def session_manager_context(program, brand_id, location_id, *, settings=academy_orientation_sessions_settings.PROGRAM):
    catalog = assignment_session_catalog(brand_id, location_id, settings)
    catalog_order = "rank" if settings == academy_orientation_sessions_settings.ACCREDITATION else "step_nb"
    links = settings.links.objects.filter(**{settings.link_field: program.pk}).order_by("rank", "pk")
    ranks = {}
    for session_id, rank in links.values_list("sess_id", "rank"):
        ranks.setdefault(session_id, rank)
    titles = dict(settings.sessions.objects.filter(pk__in=ranks).values_list("pk", "title"))
    entries = [
        {"kind": "session", "value": pk, "title": plain_text(titles.get(pk)) or "Unavailable session", "rank": rank}
        for pk, rank in ranks.items()
    ]
    entries.extend(
        {"kind": "heading", "value": plain_text(title), "rank": rank or 0}
        for title, rank in models.ProgramSubHeading.objects.filter(
            program_id=program.pk, type=settings.track,
        ).order_by("pk").values_list("title", "rank")
    )
    return {
        "catalog": [(pk, plain_text(title)) for pk, title in catalog.order_by(catalog_order, "pk").values_list("pk", "title")],
        "entries": sorted(entries, key=lambda entry: entry["rank"]),
        "count": len(ranks),
        "has_job": settings != academy_orientation_sessions_settings.PROGRAM or bool(program.msg_desc or program.description),
    }


def save_program_sessions(program, brand_id, location_id, data, *, settings=academy_orientation_sessions_settings.PROGRAM):
    department_program = settings == academy_orientation_sessions_settings.PROGRAM
    kinds, values = data.getlist("entry_kind"), data.getlist("entry_value")
    if len(kinds) != len(values):
        raise ValueError("The session list is incomplete. Reopen the program and try again.")
    link_fields = {settings.link_field: program.pk}
    links = settings.links.objects.filter(**link_fields)
    existing = set(links.values_list("sess_id", flat=True))
    ranked, headings = {}, []
    for rank, (kind, value) in enumerate(zip(kinds, values)):
        if kind == "session":
            pk = numeric_id(value)
            if pk in ranked:
                raise ValueError("Each session can appear only once.")
            ranked[pk] = rank
        elif kind == "heading" and 1 <= len(value.strip()) <= 250:
            headings.append(models.ProgramSubHeading(
                title=escape(value.strip()), program_id=program.pk, type=settings.track, rank=rank,
            ))
        else:
            raise ValueError("Enter a section heading of up to 250 characters.")
    added = set(ranked) - existing
    if added and department_program and not (program.msg_desc or program.description):
        raise ValueError("Save the program’s job description before adding sessions.")
    catalog = assignment_session_catalog(brand_id, location_id, settings)
    if catalog.filter(pk__in=added).count() != len(added):
        raise ValueError("Some sessions are no longer available at this location.")
    links.exclude(sess_id__in=ranked).delete()
    for pk, rank in ranked.items():
        if pk in added:
            links.create(sess_id=pk, rank=rank, **link_fields)
        else:
            links.filter(sess_id=pk).update(rank=rank)
    models.ProgramSubHeading.objects.filter(program_id=program.pk, type=settings.track).delete()
    models.ProgramSubHeading.objects.bulk_create(headings)
    if added and department_program:
        seed_program_states(program.pk, added)


def seed_program_states(program_id, added):
    states = models.UsersProgramsSessionsState.objects.filter(program_id=program_id)
    users = set(states.order_by().values_list("user_id", flat=True).distinct())
    for pk in added:
        present = set(states.filter(session_id=pk).values_list("user_id", flat=True))
        models.UsersProgramsSessionsState.objects.bulk_create([
            models.UsersProgramsSessionsState(
                program_id=program_id, session_id=pk, user_id=user_id, success=0,
                start_date=0, end_date=0, attempts=0, score=0, pending=0, reviewd=0,
                userstamp="0", userstampr="0", flagtime=0, by_app=0,
            ) for user_id in users - present
        ], batch_size=500)


PERIODS = ("daily", "weekly", "monthly", "quarterly")


def job_fields(program):
    value = read_json(program.msg_desc, dict)
    activities = value.get("activities_of_this_job")
    activities = activities if isinstance(activities, dict) else {}
    qualities = value.get("qualities_of_the_person_in_this_position")
    return {
        "title": value.get("job_title") or plain_text(program.program_name),
        "reports_to": value.get("reports_to"), "works_with": value.get("works_with"),
        "quote": value.get("job_summary"),
        "qualities": ", ".join(item for item in qualities if isinstance(item, str)) if isinstance(qualities, list) else "",
        "description": "\n".join(content_lines(program.description) or (content_lines(program.msg_desc) if not value else [])),
        "periods": [(period.title(), period, "\n".join(item for item in activities.get(f"{period}_activities", [])
                   if isinstance(item, str))) if isinstance(activities.get(f"{period}_activities"), list)
                    else (period.title(), period, "") for period in PERIODS],
    }


def draft_job(prompt):
    return academy_orientation_sessions_settings.generate_draft(
        prompt, system="Draft a hospitality job description. Return only the requested JSON.", max_tokens=2500,
    )


def create_department(actor, brand_id, location_ids, name):
    department = models.BrandDepartments.objects.create(
        dep_name=escape(name), user_id=actor.pk, account_id=actor.account_id, brand_id=brand_id,
        location_id=location_ids[0], active=1, deleted=0, is_corporate=0,
    )
    models.AssignByLocations.objects.bulk_create([
        models.AssignByLocations(program_id=department.pk, location_id=location_id, type="departments", created_at=timezone.now())
        for location_id in location_ids
    ])
    return department


def name_field(data, limit):
    name = data.get("name", "").strip()
    if not name or len(escape(name)) > limit:
        raise ValueError(f"Enter a name of up to {limit} characters.")
    return name


def log_change(actor, table, pk, action):
    models.Logs.objects.create(users_id=actor.pk, reftable=table, refid=pk, action=action,
                               date_time=timezone.now(), status=1, atype=0, data="")


def merge(actor, brand_id, location_id, departments, data):
    ids = {numeric_id(data.get(field)) for field in ("source", "target")}
    name = name_field(data, 250)
    sources = list(departments.filter(pk__in=ids, brand_id=brand_id, is_corporate=0))
    if len(sources) != 2:
        raise ValueError("Choose two different local departments from this brand.")
    users = models.Users.objects.filter(dep_id__in=ids)
    if users.exclude(account_id=actor.account_id).exists():
        raise ValueError("These departments include users from another account.")
    links = models.LinkedProgram.objects.filter(dep_id__in=ids)
    evaluations = defaultdict(set)
    for program_id, evaluation_id in links.values_list("program_id", "assign_evaluation_id"):
        if evaluation_id:
            evaluations[program_id].add(evaluation_id)
    if any(len(values) > 1 for values in evaluations.values()):
        raise ValueError("These departments share a program with conflicting evaluation assignments.")
    locations = [location_id, *sorted(set(models.AssignByLocations.objects.filter(
        type="departments", program_id__in=ids,
    ).exclude(location_id=location_id).values_list("location_id", flat=True)))]
    merged = create_department(actor, brand_id, locations, name)
    kept = set()
    for link in links.order_by("-assign_evaluation_id", "pk"):
        if link.program_id in kept:
            link.delete()
        else:
            link.dep_id = merged.pk
            link.save(update_fields=["dep_id"])
            kept.add(link.program_id)
    models.DepartmentPrograms.objects.filter(dep_id__in=ids).update(dep_id=merged.pk)
    models.AssignOnboardingPrograms.objects.filter(dep_id__in=ids).update(dep_id=merged.pk)
    users.update(dep_id=merged.pk)
    departments.filter(pk__in=ids).update(deleted=1, active=0)
    log_change(actor, "brand_departments", merged.pk, "Departments merged")


@transaction.atomic
def save(actor, brand, location, data):
    action = data.get("action")
    models.BrandsData.objects.select_for_update().only("pk").get(pk=brand["id"])
    departments = departments_at(actor, brand, location)
    if action == "create_department":
        create_department(actor, brand["id"], [location["id"]], name_field(data, 250))
        return {}, "Department created."
    if action == "merge":
        merge(actor, brand["id"], location["id"], departments, data)
        return {}, "Departments merged."
    department = get_object_or_404(departments.select_for_update(), pk=numeric_id(data.get("department")))
    if action == "department_status":
        department.active = int(not department.active)
        department.save(update_fields=["active"])
        return {}, "Department status saved."
    if action == "delete_department":
        if models.Users.objects.filter(dep_id=department.pk).exists() or department_programs([department.pk]).exists():
            raise ValueError("Move the department’s users and programs before deleting it.")
        department.deleted = 1
        department.save(update_fields=["deleted"])
        log_change(actor, "brand_departments", department.pk, "Department Deleted")
        return {}, "Department deleted."
    if action not in {"create_program", "edit_program", "program_status", "delete_program", "program_inline", "save_job", "save_sessions"}:
        raise ValueError("Choose a department or program action.")
    selected = {"department": str(department.pk)}
    program = None if action == "create_program" else get_object_or_404(
        department_programs([department.pk]).select_for_update(), pk=numeric_id(data.get("program")),
    )
    if action == "save_sessions":
        save_program_sessions(program, brand["id"], location["id"], data)
        return {**selected, "program": str(program.pk), "modal": "sessions"}, "Program sessions saved."
    if action == "program_status":
        program.active = int(not program.active)
        program.save(update_fields=["active"])
        return selected, "Program status saved."
    if action == "delete_program":
        enrolled = models.UsersProgramsState.objects.filter(program_id=program.pk)
        if models.Users.objects.filter(active=1, pk__in=enrolled.values("user_id")).exists():
            raise ValueError("Reassign active employees before deleting this program.")
        program.deleted = 1
        program.save(update_fields=["deleted"])
        models.LinkedProgram.objects.filter(program_id=program.pk).update(assign_evaluation_id=0)
        log_change(actor, "department_programs", program.pk, "Program Deleted")
        return selected, "Program deleted."
    if action == "save_job":
        value = read_json(program.msg_desc, dict)
        for key, field in (("job_title", "job_title"), ("reports_to", "reports_to"), ("works_with", "works_with"),
                           ("job_summary", "quote")):
            text = data.get(field, "").strip()
            if len(text) > 250 or (key == "job_title" and not text):
                raise ValueError("Enter a job title and keep each short field within 250 characters.")
            value[key] = text
        activities = value.get("activities_of_this_job")
        activities = activities if isinstance(activities, dict) else {}
        for period in PERIODS:
            activities[f"{period}_activities"] = [line.strip() for line in data.get(period, "").splitlines() if line.strip()]
        value["activities_of_this_job"] = activities
        value["qualities_of_the_person_in_this_position"] = [part.strip() for part in data.get("qualities", "").split(",") if part.strip()]
        description = escape(data.get("description", "").strip()).replace("\r\n", "\n").replace("\n", "<br>")
        serialized = json.dumps(value, ensure_ascii=False)
        if any(len(text.encode("utf-8")) > 65535 for text in (description, serialized)):
            raise ValueError("Shorten the job description before saving.")
        models.DepartmentPrograms.objects.filter(pk=program.pk).update(msg_desc=serialized, description=description)
        return selected, "Job description saved."
    if action == "program_inline":
        field = data.get("field")
        if field == "orientation":
            value = data.get("orientation", "")
            identifier = numeric_id(value) if value else None
            if identifier is not None:
                get_object_or_404(academy_orientation_settings.programs_at(location["id"]).filter(brand_id=brand["id"]), pk=identifier)
            changes = {"bootcamp_id": identifier}
        elif field == "exam":
            changes = {"exam1": "0" if program.exam1 == "1" else "1"}
        elif field == "days":
            value = data.get("experience", "")
            if not value.isascii() or not value.isdecimal() or len(value) > 4:
                raise ValueError("Enter a valid number of days for the program.")
            changes = {"experience": int(value)}
        else:
            raise ValueError("Choose a program setting.")
        models.DepartmentPrograms.objects.filter(pk=program.pk).update(**changes)
        return selected, "Program setting saved."
    name = escape(name_field(data, 64))
    raw = data.get("orientation", "")
    orientation_id = numeric_id(raw) if raw else None
    if orientation_id and orientation_id != getattr(program, "bootcamp_id", None):
        get_object_or_404(academy_orientation_settings.programs_at(location["id"]).filter(brand_id=brand["id"]),
                          pk=orientation_id)
    experience = data.get("experience", "0")
    if not experience.isascii() or not experience.isdecimal() or len(experience) > 4:
        raise ValueError("Enter a valid number of days for the program.")
    description = data.get("description", "").strip()
    if len(description) > 10000:
        raise ValueError("Keep the program description under 10,000 characters.")
    values = {"program_name": name, "bootcamp_id": orientation_id,
              "experience": int(experience), "exam1": "1" if data.get("exam") == "yes" else "0"}
    if program is None or description.replace("\r\n", "\n") != "\n".join(content_lines(program.description)):
        values["description"] = escape(description).replace("\r\n", "\n").replace("\n", "<br>")
    if program:
        models.DepartmentPrograms.objects.filter(pk=program.pk).update(**values)
        return selected, "Program saved."
    program = models.DepartmentPrograms.objects.create(
        dep_id=department.pk, creator_id=actor.pk, user_id=actor.pk, active=1, deleted=0, **values,
    )
    models.LinkedProgram.objects.create(dep_id=department.pk, program_id=program.pk)
    return selected, "Program created."
