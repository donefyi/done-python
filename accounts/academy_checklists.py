"""Operational checklist runs shared with the CodeIgniter checklist runner."""

import json
from collections import defaultdict
from datetime import datetime, time, timedelta
from math import isfinite
from urllib.parse import urlencode
from uuid import uuid4

from django.core.files.storage import default_storage
from django.core.paginator import Paginator
from django.db import transaction
from django.db.models import Count, Exists, OuterRef, Q, Sum
from django.http import Http404
from django.urls import reverse
from django.utils import timezone
from PIL import Image, UnidentifiedImageError

from legacydb.models import (
    AssignByLocations, BrandDepartments, CkAlert, CkInstance, CkItem, CkResponse, CkTemplate,
    DepartmentPrograms, LinkedProgram, UserLocations, Users, UsersProgramsState,
)

from .academy_dashboard import read_json
from .academy_job_description import latest_program
from .academy_quiz import QuizVideoError, video_answer_extension
from .academy_url_ids import decode_id, encode_id


REVIEW_ROLES = {7, 13, 15}
CLOSED = {"completed", "missed"}
PERIODS = {"daily": 0, "weekly": 6, "monthly": 29}
SCOPE = "checklists"
DAYS = ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun")
ITEM_TYPES = ("checkbox", "yesno", "text", "photo", "video", "qr")
SHIFTS = ("opening", "interim", "closing")
CRITICAL_RULES = (("", "None"), ("always", "Always flag"), ("yes", "Flag if not Yes"),
                  ("no", "Flag if not No"), ("range", "Flag outside range"))


def departments_at(user, location_id):
    assignments = AssignByLocations.objects.filter(location_id=location_id, type="departments")
    departments = BrandDepartments.objects.filter(deleted=0).filter(
        Q(pk__in=assignments.values("program_id")) | Q(location_id=location_id, account_id__in=(0, user.account_id)),
    )
    if user.user_type in {9, 10}:
        departments = departments.filter(pk=user.dep_id)
    return departments.order_by("step_nb", "dep_name", "pk")


def owned_templates(user, location_id):
    return CkTemplate.objects.filter(location_id=location_id, created_by=user.pk)


@transaction.atomic
def manage(request, location_id, *, department=None):
    user = request.user
    if user.user_type not in REVIEW_ROLES:
        raise PermissionError("You cannot manage checklists.")
    action = request.POST.get("action")
    template = None
    if action in {"toggle", "edit"}:
        template = owned_templates(user, location_id).select_for_update().filter(
            pk=decode_id("template", request.POST.get("template"), SCOPE),
        ).first()
        if not template:
            raise Http404
        if department and str(template.department) != str(department.pk):
            raise Http404
    if action == "toggle":
        template.active = request.POST.get("active") == "1"
        template.updated_at = timezone.now()
        template.save(update_fields=["active", "updated_at"])
        return
    if template and CkInstance.objects.filter(template=template).exists():
        raise ValueError("This template has runs. Duplicate it to preserve its history.")
    name = request.POST.get("name", "").strip()
    kind = request.POST.get("type")
    days = set(request.POST.getlist("day"))
    labels = request.POST.getlist("label")
    types = request.POST.getlist("item_type")
    required = request.POST.getlist("required")
    helpers = request.POST.getlist("helper")
    modes = request.POST.getlist("critical")
    ranges_min = request.POST.getlist("range_min")
    ranges_max = request.POST.getlist("range_max")
    columns = (types, required, helpers, modes, ranges_min, ranges_max)
    try:
        due = time.fromisoformat(request.POST.get("due_time", ""))
        reminder = int(request.POST.get("remind_mins", "0"))
    except ValueError as error:
        raise ValueError("Enter a valid due time and reminder.") from error
    if (not name or len(name) > 255 or kind not in SHIFTS
            or not days or not days.issubset(DAYS) or due.tzinfo is not None or not 0 <= reminder <= 1440
            or not 1 <= len(labels) <= 200 or any(len(column) != len(labels) for column in columns)):
        raise ValueError("Complete the checklist name, schedule, and at least one item.")
    department_id = decode_id("department", request.POST.get("department"), SCOPE)
    if department and str(department.pk) != str(department_id):
        raise ValueError("Create the checklist in the selected department.")
    if not departments_at(user, location_id).filter(pk=department_id).exists():
        raise ValueError("Choose a department assigned to this location.")
    links = LinkedProgram.objects.filter(dep_id=department_id)
    program = DepartmentPrograms.objects.filter(
        Q(dep_id=department_id) | Q(pk__in=links.values("program_id")),
        pk=decode_id("program", request.POST.get("program"), SCOPE),
        active=1, deleted=0,
    ).first()
    if not program:
        raise ValueError("Choose a program from the selected department.")
    items = []
    for position, (label, item_type, needed, helper, mode, minimum, maximum) in enumerate(zip(labels, *columns)):
        label = label.strip()
        if not label or len(label) > 500 or item_type not in ITEM_TYPES:
            raise ValueError("Enter a name and type for every checklist item.")
        config = {}
        if mode in {"yes", "no"} and item_type == "yesno":
            config = {"mode": "yesno", "safe": mode}
        elif mode == "range" and item_type == "text":
            try:
                low, high = float(minimum), float(maximum)
                if not low <= high or not all(map(isfinite, (low, high))):
                    raise ValueError
            except ValueError as error:
                raise ValueError(f"Enter a valid range for {label}.") from error
            config = {"mode": "range", "min": low, "max": high}
        elif mode not in {"", "always"}:
            raise ValueError(f"Choose a compatible critical rule for {label}.")
        attachments = [kind for kind in ("photo", "video", "qr")
                       if kind in request.POST.getlist(f"attachments_{position}")]
        items.append(CkItem(position=position, label=label, type=item_type, required=needed == "1",
                            critical=bool(mode), helper=helper[:20000], config_json=json.dumps(config),
                            attachments_json=json.dumps(attachments)))
    now = timezone.now()
    fields = dict(
        name=name, department=department_id, type=kind, role_name=str(program.pk),
        program_id=program.pk, location_id=location_id, due_time=due,
        days_json=json.dumps([day for day in DAYS if day in days]), remind_mins=reminder,
        updated_at=now,
    )
    if template:
        CkTemplate.objects.filter(pk=template.pk).update(**fields)
        CkItem.objects.filter(template=template).delete()
    else:
        template = CkTemplate.objects.create(**fields, active=True, created_by=user.pk, created_at=now)
    for item in items:
        item.template = template
    CkItem.objects.bulk_create(items)
    today = timezone.localdate()
    if template.active and DAYS[today.weekday()] in days:
        assignees = Users.objects.filter(
            account_id=user.account_id, active=1,
            pk__in=UsersProgramsState.objects.filter(program_id=program.pk).values("user_id"),
        ).filter(pk__in=UserLocations.objects.filter(location_id=location_id).values("user_id"))
        CkInstance.objects.bulk_create([
            CkInstance(template=template, business_date=today, assigned_user_id=assignee.pk,
                       **run_defaults(assignee, today, due, now))
            for assignee in assignees.only("first_name", "last_name", "username")
        ])


def run_defaults(user, today, due_time, now):
    return {
        "status": "pending", "created_at": now,
        "assigned_name": " ".join(filter(None, (user.first_name, user.last_name))) or user.username,
        "due_at": timezone.make_aware(datetime.combine(today, due_time)),
    }


def generate_runs(user, location_id, today):
    program = latest_program(user.pk)
    if not program:
        return
    templates = CkTemplate.objects.filter(location_id=location_id, program_id=program.pk, active=True)
    weekday = DAYS[today.weekday()]
    with transaction.atomic():
        Users.objects.select_for_update().only("pk").get(pk=user.pk)
        for template in templates:
            if not template.due_time or weekday not in read_json(template.days_json, list):
                continue
            CkInstance.objects.get_or_create(
                assigned_user_id=user.pk, business_date=today, template_id=template.pk,
                defaults=run_defaults(user, today, template.due_time, timezone.now()),
            )


def visible_runs(user, location_id):
    audience = Q(assigned_user_id=user.pk)
    if user.user_type in REVIEW_ROLES:
        audience |= Q(template__created_by=user.pk)
    return CkInstance.objects.filter(audience, template__location_id=location_id).select_related("template")


def describe(run):
    run.token = encode_id("run", run.pk, SCOPE)
    run.display_status = "overdue" if run.status == "pending" and run.due_at < timezone.now() else run.status
    return run


def evidence_url(value):
    if isinstance(value, str) and value.startswith("uploads/checklists/") and "/" not in value.removeprefix("uploads/checklists/"):
        return "https://done.fyi/app/" + value
    if isinstance(value, str) and value.startswith("checklists/") and "/" not in value.removeprefix("checklists/"):
        return default_storage.url(value)
    return ""


def page(request, location_id, *, params=None, department=None):
    params = request.GET if params is None else params
    today = timezone.localdate()
    period = params.get("period", "daily")
    if period not in PERIODS:
        period = "daily"
    tab = params.get("tab", "today")
    if tab not in {"reports", "create"} or request.user.user_type not in REVIEW_ROLES:
        tab = "today"
    if tab == "create":
        owned = owned_templates(request.user, location_id)
        if department:
            owned = owned.filter(department=str(department.pk))
        templates = list(owned.annotate(has_runs=Exists(CkInstance.objects.filter(template_id=OuterRef("pk")))).order_by("-pk"))
        counts = {row["template_id"]: row for row in CkItem.objects.filter(template__in=owned).values("template_id")
                  .annotate(total=Count("pk"), critical=Count("pk", filter=Q(critical=True)))}
        departments = list(departments_at(request.user, location_id))
        department_tokens = {department.pk: encode_id("department", department.pk, SCOPE) for department in departments}
        department_names = {str(department.pk): department.dep_name for department in departments}
        for department in departments:
            department.token = department_tokens[department.pk]
        for template in templates:
            template.token = encode_id("template", template.pk, SCOPE)
            template.department_name = department_names.get(str(template.department), template.department)
            template.days = read_json(template.days_json, list)
            template.counts = counts.get(template.pk, {"total": 0, "critical": 0})
        token = params.get("edit") or params.get("duplicate")
        source = None
        preset_items = []
        editing = bool(params.get("edit"))
        if token:
            source = owned.filter(pk=decode_id("template", token, SCOPE)).first()
            if not source:
                raise Http404
            source.token = token
            source.days = read_json(source.days_json, list)
            for item in CkItem.objects.filter(template=source).order_by("position", "pk"):
                config = read_json(item.config_json, dict)
                item.rule = (config.get("safe", "yes") if config.get("mode") == "yesno"
                             else config.get("mode", "always")) if item.critical else ""
                item.minimum, item.maximum = config.get("min"), config.get("max")
                item.attachments = read_json(item.attachments_json, list)
                preset_items.append(item)
        program_links = set(LinkedProgram.objects.filter(dep_id__in=department_tokens)
                            .values_list("dep_id", "program_id"))
        program_links.update(DepartmentPrograms.objects.filter(dep_id__in=department_tokens, active=1, deleted=0)
                             .values_list("dep_id", "pk"))
        active_programs = DepartmentPrograms.objects.filter(active=1, deleted=0).in_bulk(
            {program_id for _, program_id in program_links},
        )
        programs = [
            {"pk": program_id, "program_name": active_programs[program_id].program_name,
             "token": encode_id("program", program_id, SCOPE), "department_token": department_tokens[department_id],
             "selected": bool(source and source.program_id == program_id and str(source.department) == str(department_id))}
            for department_id, program_id in program_links if program_id in active_programs
        ]
        programs.sort(key=lambda program: (program["program_name"].casefold(), program["pk"]))
        program_names = {str(program["pk"]): program["program_name"] for program in programs}
        for template in templates:
            template.program_name = program_names.get(str(template.program_id))
        reminders = {0: "No reminder", 10: "10 minutes", 15: "15 minutes", 30: "30 minutes", 60: "1 hour"}
        if source and source.remind_mins is not None:
            reminders.setdefault(source.remind_mins, f"{source.remind_mins} minutes")
        if department:
            department.token = department_tokens[department.pk]
        return {"tab": tab, "templates": templates, "programs": programs, "days": DAYS, "shifts": SHIFTS,
                "item_types": ITEM_TYPES, "critical_rules": CRITICAL_RULES,
                "building": bool(source or "new" in params), "departments": departments,
                "reminders": sorted(reminders.items()),
                "attachment_types": (("photo", "Photo"), ("video", "Micro-video"), ("qr", "QR")),
                "source": source, "editing": editing, "preset_items": preset_items}
    runs = visible_runs(request.user, location_id)
    if department:
        runs = runs.filter(template__department=str(department.pk))
    token = params.get("run")
    if token:
        run = runs.filter(pk=decode_id("run", token, SCOPE)).first()
        if not run:
            raise Http404
        answers = {answer.item_id: answer for answer in CkResponse.objects.filter(instance=run)}
        items = list(CkItem.objects.filter(template_id=run.template_id).order_by("position", "pk"))
        for item in items:
            item.attachments = read_json(item.attachments_json, list)
            item.answer = answers.get(item.pk)
            if item.answer:
                try:
                    item.value = json.loads(item.answer.value_json)
                except (TypeError, ValueError):
                    item.value = item.answer.value_json
                if item.type in {"photo", "video"} and isinstance(item.value, str):
                    item.media_url = evidence_url(item.value)
                item.evidence = [
                    {"kind": kind, "url": evidence_url(value) if kind in {"photo", "video"} else "", "value": value}
                    for kind, value in read_json(item.answer.media_json, dict).items()
                    if kind in {"photo", "video", "qr"} and isinstance(value, str)
                ]
        return {"run": describe(run), "items": items, "tab": tab, "period": period,
                "editable": run.assigned_user_id == request.user.pk and run.template.active and run.status not in CLOSED,
                "reviewable": request.user.user_type in REVIEW_ROLES and
                run.template.created_by == request.user.pk and run.status == "completed"}
    if tab == "today":
        runs = runs.filter(assigned_user_id=request.user.pk, business_date=today)
    else:
        runs = runs.filter(business_date__range=(today - timedelta(days=PERIODS[period]), today))
    rows = [describe(run) for run in runs.order_by("-business_date", "due_at", "pk")]
    if tab == "today":
        counts = {row["template_id"]: row["total"] for row in CkItem.objects.filter(
            template_id__in={run.template_id for run in rows},
        ).values("template_id").annotate(total=Count("pk"))}
        for run in rows:
            run.item_count = counts.get(run.template_id, 0)
    completed = sum(run.status == "completed" for run in rows)
    durations = [(run.completed_at - run.started_at).total_seconds() for run in rows
                 if run.status == "completed" and run.started_at and run.completed_at
                 and run.completed_at >= run.started_at]
    summary = {
        "runs": len(rows),
        "rate": round(100 * completed / len(rows)) if rows else 0,
        "minutes": sum(durations) / (60 * len(durations)) if durations else 0,
        "missed": sum(run.display_status in {"missed", "overdue"} for run in rows),
        "flagged": sum(run.flag_count or 0 for run in rows),
    }
    return {"runs": rows, "summary": summary, "tab": tab, "period": period, "periods": PERIODS}


def settings_url(panel="checklistsdepts", **params):
    url = reverse("done_ui_settings_panel", args=[panel])
    return f"{url}?{urlencode(params)}" if params else url


def settings_department(user, location_id, token):
    if not token:
        return None
    department = departments_at(user, location_id).filter(pk=decode_id("department", token, SCOPE)).first()
    if department is None:
        raise Http404
    department.token = encode_id("department", department.pk, SCOPE)
    return department


def settings_context(request, location_id, panel, params, department):
    user = request.user
    token = department.token if department else ""
    panel_url = settings_url(panel)
    context = {
        "panel_id": panel, "panel_url": panel_url, "department": department,
        "department_url": settings_url(department=token) if department else settings_url(),
        "query": params.get("q", "").strip()[:100],
    }
    if panel == "checklistsreports":
        report = page(request, location_id, params={"tab": "reports", "period": params.get("period")}, department=department)
        departments = list(departments_at(user, location_id))
        names = {str(row.pk): row.dep_name for row in departments}
        breakdown = defaultdict(lambda: {"runs": 0, "completed": 0, "flags": 0})
        for run in report["runs"]:
            run.department_name = names.get(run.template.department, run.template.department)
            row = breakdown[run.template.department]
            row["runs"] += 1
            row["completed"] += int(run.status == "completed")
            row["flags"] += run.flag_count or 0
        for row in departments:
            row.token = encode_id("department", row.pk, SCOPE)
            row.report_url = settings_url(panel, period=report["period"], department=row.token)
            row.report = breakdown[str(row.pk)]
        runs_page = Paginator(report["runs"], 25).get_page(params.get("page"))
        report["runs"] = runs_page
        report_filter = {"period": report["period"], **({"department": token} if token else {})}
        context.update(checklists=report, departments=departments, report_links=[
            (period, settings_url(panel, **{**report_filter, "period": period}))
            for period in PERIODS
        ], previous_url=settings_url(panel, **report_filter, page=runs_page.previous_page_number()) if runs_page.has_previous() else "",
            next_url=settings_url(panel, **report_filter, page=runs_page.next_page_number()) if runs_page.has_next() else "")
    elif department:
        if any(key in params for key in ("new", "edit", "duplicate")):
            context["checklists"] = page(request, location_id, params={**params, "tab": "create"}, department=department)
        else:
            templates = CkTemplate.objects.filter(location_id=location_id, department=str(department.pk))
            item_counts = dict(CkItem.objects.filter(template__in=templates).values("template_id")
                               .annotate(total=Count("pk")).values_list("template_id", "total"))
            templates = list(templates.annotate(
                has_runs=Exists(CkInstance.objects.filter(template_id=OuterRef("pk"))),
            ).order_by("-active", "name", "pk"))
            program_names = dict(DepartmentPrograms.objects.filter(pk__in=[row.program_id for row in templates])
                                 .values_list("pk", "program_name"))
            for row in templates:
                row.token = encode_id("template", row.pk, SCOPE)
                row.program_name = program_names.get(row.program_id, row.role_name)
                row.item_count = item_counts.get(row.pk, 0)
                row.can_manage = row.created_by == user.pk
            context["templates"] = templates
            context["report_url"] = settings_url("checklistsreports", department=token, period="weekly")
    else:
        departments = list(departments_at(user, location_id).filter(dep_name__icontains=context["query"]))
        ids = [str(row.pk) for row in departments]
        totals = {row["department"]: row for row in CkTemplate.objects.filter(location_id=location_id, department__in=ids)
                  .values("department").annotate(total=Count("pk"), active_count=Count("pk", filter=Q(active=True)))}
        today = timezone.localdate()
        flags = dict(visible_runs(user, location_id).filter(
            template__department__in=ids, business_date__range=(today - timedelta(days=6), today), flag_count__gt=0,
        ).values("template__department").annotate(total=Sum("flag_count")).values_list("template__department", "total"))
        for row in departments:
            key = str(row.pk)
            row.checklist_count = totals.get(key, {}).get("total", 0)
            row.active_count = totals.get(key, {}).get("active_count", 0)
            row.flags = flags.get(key, 0)
            row.manage_url = settings_url(department=encode_id("department", row.pk, SCOPE))
        context["departments"] = departments
    return context


def upload_extension(upload, kind, label):
    try:
        if upload.size > 15 * 1024 * 1024:
            raise ValueError
        if kind == "video":
            return video_answer_extension(upload)
        with Image.open(upload) as photo:
            extension = {"JPEG": ".jpg", "PNG": ".png", "WEBP": ".webp"}.get(photo.format)
            photo.verify()
        upload.seek(0)
        if not extension:
            raise ValueError
        return extension
    except (ValueError, QuizVideoError, OSError, UnidentifiedImageError, Image.DecompressionBombError) as error:
        raise ValueError(f"Choose a valid {kind} up to 15 MB for {label}.") from error


def response_values(request, items):
    for item in items:
        field = f"item_{item.pk}"
        value = request.POST.get(field, "").strip()
        config = read_json(item.config_json, dict)
        uploaded = request.FILES.get(field)
        extension = ""
        if item.type == "checkbox":
            value = True if value == "yes" else None
        elif item.type == "yesno" and value not in {"yes", "no"}:
            value = None
        elif item.type in {"photo", "video"}:
            value = None
            if uploaded:
                extension = upload_extension(uploaded, item.type, item.label)
        if not value and not extension:
            if item.required:
                raise ValueError(f"Complete {item.label} before submitting.")
            continue
        flagged = bool(item.critical)
        if flagged and config.get("mode") == "yesno":
            flagged = value != config.get("safe", "yes")
        elif flagged and config.get("mode") == "range":
            try:
                flagged = not float(config["min"]) <= float(value) <= float(config["max"])
            except (ValueError, TypeError, KeyError):
                flagged = True
        media = {}
        for kind in read_json(getattr(item, "attachments_json", ""), list):
            attachment_field = f"attachment_{item.pk}_{kind}"
            if kind == "qr":
                qr = request.POST.get(attachment_field, "").strip()
                if not qr:
                    raise ValueError(f"Scan or enter the QR code for {item.label}.")
                media[kind] = qr
            elif kind in {"photo", "video"}:
                file = request.FILES.get(attachment_field)
                if not file:
                    raise ValueError(f"Attach a {kind} for {item.label}.")
                media[kind] = (file, upload_extension(file, kind, item.label))
        yield item, value, flagged, uploaded if extension else None, extension, request.POST.get(f"comment_{item.pk}", "")[:20000], media


@transaction.atomic
def act(request, location_id):
    user = request.user
    run_id = decode_id("run", request.POST.get("run"), SCOPE)
    run = visible_runs(user, location_id).select_for_update().filter(pk=run_id).first()
    if not run:
        raise Http404
    action = request.POST.get("action")
    if action == "review" and user.user_type in REVIEW_ROLES and run.template.created_by == user.pk and run.status == "completed":
        run.manager_comment = request.POST.get("comment", "")[:20000]
        run.save(update_fields=["manager_comment"])
        return run
    if run.assigned_user_id != user.pk or not run.template.active or run.status in CLOSED:
        raise PermissionError("This checklist is read-only.")
    now = timezone.now()
    if action == "start":
        if run.status in {"pending", "overdue"}:
            run.status, run.started_at = "progress", now
            run.save(update_fields=["status", "started_at"])
        return run
    if action != "submit":
        raise ValueError("Unknown checklist action.")
    responses = list(response_values(request, CkItem.objects.filter(template_id=run.template_id)))
    flags = 0
    for item, value, flagged, upload, extension, comment, media in responses:
        if upload:
            value = default_storage.save(f"checklists/{uuid4().hex}{extension}", upload)
        for kind, attachment in media.items():
            if kind != "qr":
                file, suffix = attachment
                media[kind] = default_storage.save(f"checklists/{uuid4().hex}{suffix}", file)
        CkResponse.objects.create(instance=run, item=item, value_json=json.dumps(value),
                                  comment=comment, media_json=json.dumps(media or ([value] if upload else [])), flagged=flagged,
                                  created_at=now, updated_at=now)
        if flagged:
            flags += 1
            CkAlert.objects.create(instance=run, item=item, kind="critical",
                                   message=f"{item.label} requires review", created_at=now)
    run.status, run.completed_at, run.flag_count = "completed", now, flags
    run.started_at = run.started_at or now
    run.completed_by, run.completed_by_name = user.pk, run.assigned_name
    run.save(update_fields=["status", "started_at", "completed_at", "flag_count", "completed_by", "completed_by_name"])
    return run
