from collections import defaultdict
from datetime import datetime, time

from django.core.exceptions import ValidationError
from django.core.validators import validate_email
from django.db import transaction
from django.shortcuts import get_object_or_404
from django.urls import reverse
from django.utils import timezone
from django.utils.dateparse import parse_date

from legacydb import models

from .academy_departments_settings import department_programs, departments_at, numeric_id
from .academy_feed import names_for
from .academy_home_labels import plain_text


TABS = {
    "routing": "Routing & Controls", "email": "Email Permissions", "ethnic": "Ethnic Groups",
    "evaluations": "Evaluations", "custom": "Custom & On-Demand",
}
ROLES = (5, 7, 10, 9, 6, 12, 15)
QUESTIONS = (
    ("iknowmyjob", "I know what to do in my job", True),
    ("work_love", "How much do you love what you do?", True),
    ("idea", "My great idea", False),
    ("ambition", "In the future I can be", False),
    ("ability", "I am able to do my job and get it right", True),
    ("do", "I do my job", True),
    ("speciality", "Special things I did recently", False),
    ("buy", "Things we can do to make work better", False),
    ("trust", "You can trust me", True),
    ("fun", "How much fun is your work?", True),
)


def routing_settings(actor, location):
    return models.EvalSettings.objects.filter(userid=actor.account_id, location_id=location["id"]).order_by("pk")


def email_roles(location):
    saved = dict(models.ComposeEmailCheck.objects.filter(location_id=location["id"]).order_by("pk").values_list("user_type_id", "status"))
    labels = dict(models.UsersTypes.objects.filter(pk__in=ROLES).values_list("pk", "type_name"))
    return [(pk, labels[pk], saved.get(pk, "on" if pk == 7 else "off") == "on") for pk in ROLES if pk in labels]


def evaluation_scope(location):
    return models.CustomEvaluation.objects.filter(location_id=location["id"])


def assignment_options(actor, brand, location):
    departments = dict(departments_at(actor, brand, location).order_by("dep_name").values_list("pk", "dep_name"))
    programs = department_programs(departments).filter(active=1)
    links = set(models.LinkedProgram.objects.filter(dep_id__in=departments, program_id__in=programs.values("pk"))
                .values_list("dep_id", "program_id"))
    options = {}
    for pk, name, own_department in programs.order_by("program_name", "pk").values_list("pk", "program_name", "dep_id"):
        for department, label in departments.items():
            if department == own_department or (department, pk) in links:
                options[f"{department}_{pk}"] = (department, pk, label, plain_text(name))
    return options


def assignments(evaluation):
    if evaluation.type == "normal":
        return set(models.LinkedProgram.objects.filter(assign_evaluation_id=evaluation.pk).values_list("dep_id", "program_id"))
    return {(row.dep_id, int(value)) for row in models.AssignEvaluationOnDemand.objects.filter(evaluation_id=evaluation.pk)
            for value in row.program_ids.split(",") if value.strip().isascii() and value.strip().isdecimal()}


def question_rows(evaluation):
    return [(key, getattr(evaluation, key + "_title", "") or label, manager,
             getattr(evaluation, key + "_manager_check", "") == "on") for key, label, manager in QUESTIONS]


def context(actor, brand, location, tab, selected):
    panel_url = reverse("done_ui_settings_panel", args=["hr"])
    data = {"tab": tab, "tabs": TABS, "panel_url": panel_url}
    if tab == "routing":
        data["routing"] = routing_settings(actor, location).first()
        data["include_admin"] = models.Locations.objects.filter(pk=location["id"], is_admin_in_reports=1).exists()
    elif tab == "email":
        data["roles"] = email_roles(location)
    elif tab == "ethnic":
        data["groups"] = models.Ethnic.objects.filter(brand_id__in=(0, brand["id"])).order_by("pk")
    elif tab == "evaluations":
        data["questions"] = question_rows(evaluation_scope(location).filter(type="default").order_by("pk").first())
    else:
        evaluations = list(evaluation_scope(location).filter(type__in=("normal", "on_demand")).order_by("evaluation_title", "pk"))
        options = assignment_options(actor, brand, location)
        creators = names_for([row.user_id for row in evaluations])
        grouped = {"normal": [], "on_demand": []}
        for row in evaluations:
            pairs = assignments(row)
            linked = [option for option in options.values() if option[:2] in pairs]
            grouped[row.type].append((row.pk, plain_text(row.evaluation_title),
                                      ", ".join(dict.fromkeys(option[2] for option in linked)),
                                      ", ".join(dict.fromkeys(option[3] for option in linked)),
                                      creators.get(row.user_id)))
        data["evaluation_lists"] = [("Custom evaluations", grouped["normal"]), ("Evaluation on demand", grouped["on_demand"])]
        if selected:
            evaluation = None if selected == "new" else get_object_or_404(evaluation_scope(location).filter(
                type__in=("normal", "on_demand")), pk=numeric_id(selected))
            pairs = assignments(evaluation) if evaluation else set()
            data.update(editor=True, evaluation=evaluation, questions=question_rows(evaluation),
                        program_options=[(key, label, name, (dep, pk) in pairs)
                                         for key, (dep, pk, label, name) in options.items()])
    return data


def email_list(value, limit):
    addresses = [item.strip() for item in value.split(",") if item.strip()]
    normalized = ", ".join(dict.fromkeys(addresses))
    if len(normalized) > limit:
        raise ValueError("The email list is too long.")
    try:
        for address in addresses:
            validate_email(address)
    except ValidationError as error:
        raise ValueError("Enter valid email addresses separated by commas.") from error
    return normalized


@transaction.atomic
def save(actor, brand, location, tab, post):
    location_row = models.Locations.objects.select_for_update().get(pk=location["id"])
    now = timezone.now()
    if tab == "routing":
        gm_name = post.get("gm_name", "").strip()
        if len(gm_name) > 255:
            raise ValueError("The GM name is too long.")
        updates = dict(gm_email=email_list(post.get("gm_email", ""), 255),
                       hr_email=email_list(post.get("hr_email", ""), 2000), gm_name=gm_name)
        updates.update({key: int(key in post) for key in ("manager_evaluation", "advanced_required", "product_required")})
        if not routing_settings(actor, location).update(**updates):
            models.EvalSettings.objects.create(userid=actor.account_id, location_id=location["id"], created_at=now, **updates)
        location_row.is_admin_in_reports = int("is_admin_in_reports" in post)
        location_row.save(update_fields=["is_admin_in_reports"])
    elif tab == "email":
        for role, _, _ in email_roles(location):
            query = models.ComposeEmailCheck.objects.filter(location_id=location["id"], user_type_id=role)
            status = "on" if f"email_{role}" in post else "off"
            if not query.update(status=status):
                models.ComposeEmailCheck.objects.create(location_id=location["id"], user_type_id=role, status=status, created_at=now)
    elif tab == "ethnic":
        for row in models.Ethnic.objects.filter(brand_id=brand["id"]):
            key = f"ethnic_{row.pk}"
            if key in post:
                name = post[key].strip()
                if not name or len(name) > 250:
                    raise ValueError("Enter a name of up to 250 characters for each ethnic group.")
                row.ethnic_name = name
                row.status = int(f"enabled_{row.pk}" in post and post.get("disable") != str(row.pk))
                row.save(update_fields=["ethnic_name", "status"])
        for name in post.getlist("new_group"):
            name = name.strip()
            if len(name) > 250:
                raise ValueError("Enter a name of up to 250 characters for each ethnic group.")
            if name:
                models.Ethnic.objects.create(brand_id=brand["id"], user_id=actor.pk, ethnic_name=name, status=1)
    else:
        save_evaluation(actor, brand, location, tab, post, now)


def save_evaluation(actor, brand, location, tab, post, now):
    scope = evaluation_scope(location)
    if tab == "evaluations":
        row = scope.filter(type="default").order_by("pk").first()
        kind, title = "default", "custom"
    else:
        row = get_object_or_404(scope.filter(type__in=("normal", "on_demand")), pk=numeric_id(post["evaluation"])) if post.get("evaluation") else None
        if post.get("action") == "delete":
            if not row:
                raise ValueError("Choose an evaluation to delete.")
            if (assignments(row) or models.UserEvaluationOnDemand.objects.filter(evaluation_id=row.pk).exists()
                    or models.UserEvaluation.objects.filter(evalid=row.pk).exists()):
                raise ValueError("Remove the evaluation assignments before deleting it. Evaluations with responses are retained.")
            row.delete()
            return
        kind = row.type if row else post.get("type")
        title = post.get("evaluation_title", "").strip()
        if kind not in {"normal", "on_demand"} or not title or len(title) > 250:
            raise ValueError("Enter an evaluation title and select a type.")
    updates = {"evaluation_title": title, "type": kind}
    for key, _, manager in QUESTIONS:
        label = post.get(key + "_title", "").strip()
        if not label or len(label) > 2000:
            raise ValueError("Enter text for every evaluation question.")
        updates[key + "_title"] = label
        if manager:
            updates[key + "_manager_check"] = "on" if key + "_manager_check" in post else "off"
    if kind in {"normal", "on_demand"}:
        options = assignment_options(actor, brand, location)
        selected = set(post.getlist("programs"))
        if selected.difference(options):
            raise ValueError("Select programs assigned to this location.")
        pairs = {options[key][:2] for key in selected}
        current = assignments(row) if row else set()
        if current.difference(option[:2] for option in options.values()):
            raise ValueError("This evaluation has assignments outside the available programs.")
        if kind == "on_demand":
            value = post.get("valid_up_to", "")
            date = parse_date(value) if value else None
            if value and not date:
                raise ValueError("Enter a valid end date.")
            updates["valid_up_to"] = timezone.make_aware(datetime.combine(date, time.min)) if date else None
    if row:
        scope.filter(pk=row.pk).update(**updates)
    else:
        row = scope.create(location_id=location["id"], user_id=actor.pk, created_at=now, **updates)
    if kind == "normal":
        for department, program in current - pairs:
            models.LinkedProgram.objects.filter(dep_id=department, program_id=program, assign_evaluation_id=row.pk).update(assign_evaluation_id=None)
        for department, program in pairs - current:
            links = models.LinkedProgram.objects.filter(dep_id=department, program_id=program)
            if links.exclude(assign_evaluation_id__isnull=True).exclude(assign_evaluation_id=0).exists():
                raise ValueError("A selected program already has another custom evaluation.")
            if not links.update(assign_evaluation_id=row.pk):
                models.LinkedProgram.objects.create(dep_id=department, program_id=program, assign_evaluation_id=row.pk)
    elif kind == "on_demand":
        grouped = defaultdict(list)
        for department, program in sorted(pairs):
            grouped[department].append(str(program))
        links = models.AssignEvaluationOnDemand.objects.filter(evaluation_id=row.pk)
        links.exclude(dep_id__in=grouped).delete()
        for department, programs in grouped.items():
            program_ids = ",".join(programs)
            if not links.filter(dep_id=department).update(program_ids=program_ids):
                links.create(evaluation_id=row.pk, dep_id=department, program_ids=program_ids)
