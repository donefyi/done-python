"""Location-scoped publishing for How It Works guides."""

from uuid import uuid4

from django.core.files.storage import default_storage
from django.db import transaction
from django.db.models import Count
from django.shortcuts import get_object_or_404
from django.urls import reverse
from legacydb.models import BrandDepartments, HowItWorksGuide, HowItWorksSection, HowItWorksStep

from .academy_departments_settings import departments_at, numeric_id
from .academy_home_labels import plain_text
from .academy_orientation import video_url
from .academy_template_settings import video_upload


SECTION_FIELDS = ("name", "timeLabel", "by", "steps", "notes")


def guides_at(location_id):
    return HowItWorksGuide.objects.filter(location_id=location_id).order_by("-updated_at", "-pk")


def department_labels(guides):
    return {pk: plain_text(name) for pk, name in BrandDepartments.objects.filter(
        pk__in={guide.department_id for guide in guides},
    ).values_list("pk", "dep_name")}


def sections_for(guide):
    return [
        {"name": section.name, "timeLabel": section.time_label or "", "by": section.responsible_by or "",
         "notes": section.notes or "", "steps": [step.instruction for step in section.steps.all()]}
        for section in guide.sections.all()
    ]


def payload(guide, departments):
    return {
        "id": str(guide.pk), "title": guide.title, "dept": departments.get(guide.department_id, ""),
        "tag": guide.guide_type, "icon": "⚙️" if guide.guide_type == "Machine" else "🧽",
        "lastUpdate": guide.updated_at.strftime("%b %Y"), "sections": sections_for(guide),
        "video": video_url(guide.video_path), "ppe": guide.ppe, "materials": guide.materials,
    }


def published_guides(location_id):
    guides = list(guides_at(location_id).filter(status="published").prefetch_related("sections__steps"))
    departments = department_labels(guides)
    return [payload(guide, departments) for guide in guides]


def context(actor, brand, location, query, guide_id, notice):
    guides = guides_at(location["id"])
    guide = get_object_or_404(guides.prefetch_related("sections__steps"), pk=numeric_id(guide_id)) if guide_id else None
    if query:
        guides = guides.filter(title__icontains=query)
    rows = list(guides.annotate(section_count=Count("sections")))
    labels = department_labels(rows + ([guide] if guide else []))
    for row in rows:
        row.department_name = labels.get(row.department_id, "")
    departments = {pk: plain_text(name) for pk, name in departments_at(actor, brand, location).order_by(
        "dep_name", "pk",
    ).values_list("pk", "dep_name")}
    if guide and guide.department_id not in departments:
        departments[guide.department_id] = labels.get(guide.department_id) or f"Department {guide.department_id}"
    sections = [{**section, "steps_text": "\n".join(section["steps"])}
                for section in sections_for(guide)] if guide else [{}]
    return {
        "panel_url": reverse("done_ui_settings_panel", args=["hiwbuilder"]),
        "guides": rows, "guide": guide, "sections": sections, "departments": departments.items(),
        "query": query, "notice": notice,
    }


def save(actor, brand, location, post, files):
    action = post.get("action")
    if action not in {"create", "edit", "delete"}:
        raise ValueError("Choose a guide action.")
    location_id = location["id"]
    new_video = ""
    storage = default_storage
    try:
        with transaction.atomic():
            guide = (HowItWorksGuide(location_id=location_id) if action == "create" else
                     get_object_or_404(guides_at(location_id).select_for_update(), pk=numeric_id(post.get("guide"))))
            if action == "delete":
                guide.delete()
                return None, "Guide deleted."
            title, department, kind, ppe, materials = (
                post.get(key, "").strip() for key in ("title", "department", "kind", "ppe", "materials")
            )
            if not title or len(title) > 255 or max(len(ppe), len(materials)) > 500 or kind not in {"Machine", "Task"}:
                raise ValueError("Enter a guide title and type within the field limits.")
            department_id = numeric_id(department)
            if department_id != guide.department_id and not departments_at(actor, brand, location).filter(pk=department_id).exists():
                raise ValueError("Choose a department from this location.")
            columns = [post.getlist("section_" + key) for key in SECTION_FIELDS]
            if len({len(column) for column in columns}) != 1 or not 1 <= len(columns[0]) <= 30:
                raise ValueError("Include between 1 and 30 complete sections.")
            sections = []
            for values in zip(*columns):
                row = dict(zip(SECTION_FIELDS, (value.strip() for value in values)))
                steps = [line.strip() for line in row["steps"].splitlines() if line.strip()]
                if not row["name"] or not steps or any(len(row[key]) > limit for key, limit in (
                    ("name", 255), ("timeLabel", 100), ("by", 150),
                )) or max(
                    len(row["notes"]), len(row["steps"]),
                ) > 6000:
                    raise ValueError("Give each section a name and at least one step within the field limits.")
                sections.append({**row, "steps": steps})
            uploaded = video_upload(files.get("guide_video"))
            if uploaded:
                file, extension, _ = uploaded
                new_video = storage.save(f"how-it-works/{location_id}/{uuid4().hex}.{extension}", file)
                guide.video_path = new_video
            elif post.get("remove_video") == "yes":
                guide.video_path = None
            guide.title, guide.department_id, guide.guide_type = title, department_id, kind
            guide.ppe, guide.materials = ppe, materials
            if action == "create":
                guide.created_by = actor.pk
            guide.save()
            if sections != sections_for(guide):
                guide.sections.all().delete()
                for order, row in enumerate(sections, start=1):
                    section = guide.sections.create(sort_order=order, name=row["name"], time_label=row["timeLabel"],
                                                    responsible_by=row["by"], notes=row["notes"])
                    HowItWorksStep.objects.bulk_create([
                        HowItWorksStep(section=section, sort_order=step_order, instruction=step)
                        for step_order, step in enumerate(row["steps"], start=1)
                    ])
    except Exception:
        if new_video:
            storage.delete(new_video)
        raise
    return str(guide.pk), "Guide published." if action == "create" else "Guide updated."
