"""Location-specific Mission, Vision & Values content and learner records."""

import re
from html import escape, unescape

from django.db import transaction
from django.db.models import Q
from django.utils import timezone
from django.utils.html import strip_tags

from legacydb import models

from .academy_quiz import question_pool, written_answer_matches


def content_lines(value):
    markup = re.sub(r"<br\b[^>]*>|</(?:p|div|li|h[1-6])\s*>", "\n", value or "", flags=re.I)
    return [line.strip() for line in unescape(strip_tags(markup)).splitlines() if line.strip()]


VALUE_ROW = re.compile(r"<p>\s*<strong>(.*?)</strong>\s*<br\s*/?>\s*(.*?)</p>", re.I | re.S)


def section_kind(title):
    words = set(re.findall(r"[a-z]+", " ".join(content_lines(title)).casefold()))
    kinds = words & {"mission", "vision", "values"}
    if len(kinds) == 1:
        return kinds.pop()
    if words & {"purpose", "aspiration", "aspirations"}:
        return "mission" if "purpose" in words else "vision"
    return "custom"


def value_cards(description):
    matches = list(VALUE_ROW.finditer(description or ""))
    if matches and not VALUE_ROW.sub("", description).strip():
        return [{"title": " ".join(content_lines(row[1])), "description": "\n".join(content_lines(row[2]))}
                for row in matches]
    return [{"title": line, "description": ""} for line in content_lines(description)]


def local_templates(location_id):
    return models.Visions.objects.filter(location_id=location_id).order_by("pk")


def load_content(brand_id, location_id):
    assignments = models.HandbookAssignments.objects.filter(type="mvv").filter(
        Q(assign_type="location", type_id=location_id) | Q(assign_type="brand", type_id=brand_id),
    )
    templates = models.Visions.objects.all()
    template = (
        local_templates(location_id).first()
        or templates.filter(pk__in=assignments.filter(assign_type="location").values("handbook_id")).order_by("pk").first()
        or templates.filter(pk__in=assignments.filter(assign_type="brand").values("handbook_id")).order_by("pk").first()
    )
    if template:
        sections = []
        has_content = False
        for entry in models.VisionContent.objects.filter(vision_id=template.pk).order_by("pk"):
            has_content = True
            lines = content_lines(entry.description)
            if lines:
                label = " ".join(content_lines(entry.title))
                kind = section_kind(label)
                sections.append({"label": label, "editor_key": kind, "text": "\n".join(lines),
                                 "values": value_cards(entry.description) if kind == "values" else []})
        if has_content:
            return template, sections
    sections = []
    for model, label in ((models.BrandVision, "Vision"), (models.BrandMission, "Mission"), (models.BrandValues, "Values")):
        entry = model.objects.filter(brand_id=brand_id).order_by("-pk").first()
        lines = content_lines(entry.content) if entry else []
        if lines:
            sections.append({
                "label": entry.title or label,
                "editor_key": label.casefold(),
                "values": value_cards(entry.content) if model is models.BrandValues else [],
                "text": "\n".join(lines),
            })
    return template, sections


def editor_content(sections):
    return {
        "mission": "\n\n".join(section["text"] for section in sections
                              if section.get("editor_key", section["label"].strip().casefold()) == "mission"),
        "vision": "\n\n".join(section["text"] for section in sections
                             if section.get("editor_key", section["label"].strip().casefold()) == "vision"),
        "values": [
            value for section in sections
            for value in (
                [{"title": section["label"], "description": section["text"]}]
                if section.get("editor_key") == "custom" else section["values"]
            )
        ],
    }


@transaction.atomic
def save_content(brand_id, location_id, data):
    titles = data.getlist("value_title")
    descriptions = data.getlist("value_description")
    if len(titles) != len(descriptions):
        raise ValueError("Each value must have a title field and a description field.")
    values = []
    for title, description in zip(titles, descriptions):
        title, description = title.strip(), description.strip()
        if not title and not description:
            continue
        if not title or len(title) > 250 or len(description) > 2000:
            raise ValueError("Enter a title of up to 250 characters and a description of up to 2,000 characters for each value.")
        values.append({"title": title, "description": description})
    text = {key: data.get(key, "").strip() for key in ("mission", "vision")}
    if any(len(value) > 10000 for value in text.values()):
        raise ValueError("Mission and vision must each be 10,000 characters or fewer.")

    def markup(value):
        return escape(value).replace("\r\n", "\n").replace("\n", "<br>")

    edits = {
        "mission": ({"mission"}, "Mission", text["mission"], markup(text["mission"])),
        "vision": ({"vision"}, "Vision", text["vision"], markup(text["vision"])),
        "values": ({"values", "custom"}, "Values", values, "".join(
            f'<p><strong>{markup(value["title"])}</strong><br>{markup(value["description"])}</p>'
            for value in values
        )),
    }
    if any(len(description.encode("utf-8")) > 65535 for _, _, _, description in edits.values()):
        raise ValueError("One section exceeds the storage limit. Shorten its text and try again.")
    models.Locations.objects.select_for_update().only("pk").get(pk=location_id)
    template, current_sections = load_content(brand_id, location_id)
    current = editor_content(current_sections)
    local = local_templates(location_id).select_for_update().first()
    if local is None:
        local = models.Visions.objects.create(
            brand_id=brand_id, location_id=location_id,
            heading=template.heading if template else "Mission, Vision & Values",
            image=template.image if template else "", font_color=template.font_color if template else "",
            background_color=template.background_color if template else "",
            show_answers_on_fail=template.show_answers_on_fail if template else 0,
        )
        if template:
            models.VisionContent.objects.bulk_create([
                models.VisionContent(vision_id=local.pk, title=row.title, description=row.description)
                for row in models.VisionContent.objects.filter(vision_id=template.pk).order_by("pk")
            ])

    content = models.VisionContent.objects.filter(vision_id=local.pk)
    rows = list(content.order_by("pk"))
    for key, (labels, title, value, description) in edits.items():
        matches = [row.pk for row in rows if section_kind(row.title) in labels]
        if not matches:
            content.create(vision_id=local.pk, title=title, description=description)
        elif value != current[key]:
            changes = {"description": description}
            if key == "values":
                changes["title"] = title
            content.filter(pk=matches[0]).update(**changes)
            content.filter(pk__in=matches[1:]).delete()


@transaction.atomic
def accept(user_id, location_id, template):
    user = models.Users.objects.select_for_update().get(pk=user_id)
    if user.mdone == 1:
        return
    now = timezone.now()
    user.mdone, user.mdoned = 1, now
    user.save(update_fields=("mdone", "mdoned"))
    if template:
        models.UsersMissionAcceptHisotry.objects.create(
            user_id=user_id, location_id=location_id, mission_vision_id=template.pk,
            createddate=int(now.timestamp()),
        )


def quiz_definition(brand_id, questions):
    config = models.ExamsConfig.objects.filter(brand_id=brand_id).order_by("pk").values(
        "mission_min_question", "mission_min_marks",
    ).first()
    if not config or not config["mission_min_question"] or not config["mission_min_marks"] or questions.filter(qtype=5).exists():
        return None
    return question_pool(questions, models.MissionVisionQuestionAnswers,
                         config["mission_min_question"], config["mission_min_marks"])


@transaction.atomic
def record_quiz(user_id, location_id, definition, result, answers):
    models.Users.objects.select_for_update().only("pk").get(pk=user_id)
    state = models.UsersMissionQuizState.objects.filter(
        user_id=user_id, location_id=location_id,
    ).order_by("-pk").first()
    if state and state.success == 1 and not state.retake and state.flagit != 2:
        return {"passed": True, "score": state.score, "wrong": []}
    now = timezone.now()
    timestamp = int(now.timestamp())
    if state is None:
        state = models.UsersMissionQuizState(user_id=user_id, location_id=location_id, attempts=0,
                                             success=0, start_date=timestamp, createddate=timestamp)
    history = models.MissionQuizHistory.objects.create(
        user_id=user_id, location_id=location_id, created=now, quiz_type="Retake" if state.retake else "regular",
        score=result["score"], status="completed" if result["passed"] else "failed",
    )
    pool, _, _ = definition
    for question_id, responses in answers.items():
        question = pool[question_id]
        joined = ",".join(responses)
        correct = (written_answer_matches(question["expected"], responses[0]) if question.get("written")
                   else set(responses) == question["correct"])
        models.UsersMissionQuestionAnswers.objects.create(
            mission_quiz_history_id=history.pk, question_id=question_id, answer_id=joined[:250],
        )
        latest = models.MissionQuizAnswers.objects.filter(user_id=user_id, location_id=location_id, question=question_id)
        latest.delete()
        models.MissionQuizAnswers.objects.create(
            user_id=user_id, location_id=location_id, question=question_id, answer=joined[:500],
            point=int(correct), createddate=timestamp, updateddate=timestamp,
        )
    state.attempts += 1
    state.pending = int(not result["passed"])
    state.score = result["score"]
    state.updateddate = timestamp
    if result["passed"]:
        state.success = state.reviewd = 1
        state.end_date = timestamp
        state.flagit = state.retake = state.flagtime = 0
    state.save()
    return result
