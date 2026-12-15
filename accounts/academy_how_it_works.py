"""Location-scoped publishing for How It Works guides."""

from uuid import uuid4

from django.db import transaction
from django.shortcuts import get_object_or_404
from django.urls import reverse

from .academy_departments_settings import departments_at, numeric_id
from .academy_home_labels import plain_text
from .academy_template_settings import video_upload
from .models import HowItWorksGuide


SECTION_FIELDS = ("name", "timeLabel", "by", "steps", "notes")


def guides_at(location_id):
    return HowItWorksGuide.objects.filter(location_id=location_id).order_by("-updated_at", "-pk")


def department_names(actor, brand, location):
    return sorted({plain_text(name) for name in departments_at(actor, brand, location).values_list("dep_name", flat=True)} - {""},
                  key=str.casefold)


def payload(guide):
    return {
        "id": str(guide.pk), "title": guide.title, "dept": guide.department,
        "tag": guide.kind, "icon": "⚙️" if guide.kind == "Machine" else "🧽",
        "lastUpdate": guide.updated_at.strftime("%b %Y"), "sections": guide.sections,
        "video": guide.video.url if guide.video else "", "ppe": guide.ppe, "materials": guide.materials,
    }


def context(actor, brand, location, query, guide_id, notice):
    guides = guides_at(location["id"])
    guide = get_object_or_404(guides, pk=numeric_id(guide_id)) if guide_id else None
    if query:
        guides = guides.filter(title__icontains=query)
    departments = department_names(actor, brand, location)
    if guide and guide.department and guide.department not in departments:
        departments.append(guide.department)
    sections = [{**section, "steps_text": "\n".join(section["steps"])} for section in guide.sections] if guide else [{}]
    return {
        "panel_url": reverse("done_ui_settings_panel", args=["hiwbuilder"]),
        "guides": list(guides), "guide": guide, "sections": sections, "departments": departments,
        "query": query, "notice": notice,
    }


def save(actor, brand, location, post, files):
    action = post.get("action")
    if action not in {"create", "edit", "delete"}:
        raise ValueError("Choose a guide action.")
    location_id = location["id"]
    new_video = ""
    storage = HowItWorksGuide._meta.get_field("video").storage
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
            if not title or len(title) > 250 or max(len(ppe), len(materials)) > 500 or kind not in {"Machine", "Task"}:
                raise ValueError("Enter a guide title and type within the field limits.")
            if department and department != guide.department and department not in department_names(actor, brand, location):
                raise ValueError("Choose a department from this location.")
            columns = [post.getlist("section_" + key) for key in SECTION_FIELDS]
            if len({len(column) for column in columns}) != 1 or not 1 <= len(columns[0]) <= 30:
                raise ValueError("Include between 1 and 30 complete sections.")
            sections = []
            for values in zip(*columns):
                row = dict(zip(SECTION_FIELDS, (value.strip() for value in values)))
                steps = [line.strip() for line in row["steps"].splitlines() if line.strip()]
                if not row["name"] or not steps or any(len(row[key]) > 250 for key in ("name", "timeLabel", "by")) or max(
                    len(row["notes"]), len(row["steps"]),
                ) > 6000:
                    raise ValueError("Give each section a name and at least one step within the field limits.")
                sections.append({**row, "steps": steps})
            uploaded = video_upload(files.get("guide_video"))
            if uploaded:
                file, extension, _ = uploaded
                new_video = storage.save(f"how-it-works/{location_id}/{uuid4().hex}.{extension}", file)
                guide.video = new_video
            elif post.get("remove_video") == "yes":
                guide.video = ""
            guide.title, guide.department, guide.kind = title, department, kind
            guide.sections, guide.ppe, guide.materials = sections, ppe, materials
            guide.save()
    except Exception:
        if new_video:
            storage.delete(new_video)
        raise
    return str(guide.pk), "Guide published." if action == "create" else "Guide updated."
