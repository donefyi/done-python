"""Location-specific Mission, Vision & Values content and learner records."""

import re
from html import unescape

from django.db import transaction
from django.db.models import Q
from django.utils import timezone
from django.utils.html import strip_tags

from legacydb import models

from .academy_quiz import question_pool, written_answer_matches


def content_lines(value):
    markup = re.sub(r"<br\b[^>]*>|</(?:p|div|li|h[1-6])\s*>", "\n", value or "", flags=re.I)
    return [line.strip() for line in unescape(strip_tags(markup)).splitlines() if line.strip()]


def load_content(brand_id, location_id):
    assignments = models.HandbookAssignments.objects.filter(type="mvv").filter(
        Q(assign_type="location", type_id=location_id) | Q(assign_type="brand", type_id=brand_id),
    )
    templates = models.Visions.objects.all()
    template = (
        templates.filter(pk__in=assignments.filter(assign_type="location").values("handbook_id")).order_by("pk").first()
        or templates.filter(pk__in=assignments.filter(assign_type="brand").values("handbook_id")).order_by("pk").first()
        or templates.filter(location_id=location_id).order_by("pk").first()
    )
    if template:
        sections = []
        for entry in models.VisionContent.objects.filter(vision_id=template.pk).order_by("pk"):
            lines = content_lines(entry.description)
            if lines:
                sections.append({"label": entry.title, "text": "\n".join(lines),
                                 "values": lines if entry.title.strip().casefold() == "values" else []})
        if sections:
            return template, sections
    sections = []
    for model, label in ((models.BrandVision, "Vision"), (models.BrandMission, "Mission"), (models.BrandValues, "Values")):
        for entry in model.objects.filter(brand_id=brand_id).order_by("pk"):
            lines = content_lines(entry.content)
            if lines:
                sections.append({
                    "label": entry.title or label,
                    "values": lines if model is models.BrandValues else [],
                    "text": "\n".join(lines),
                })
    return template, sections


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
