"""Upload Central onboarding programs, job assignments, and checklist items."""

import json
from datetime import timedelta
from html import escape

from django.db import transaction
from django.db.models import Max, Q
from django.shortcuts import get_object_or_404
from django.urls import reverse
from django.utils import timezone

from legacydb import models

from . import academy_orientation_sessions_settings as quiz
from .academy_home_labels import plain_text
from .academy_mvv import content_lines
from .add_user import available_departments, available_programs


MODES = {"none": "None", "quiz": "Quiz", "qr": "QR code verification"}
QUESTION_TABLES = (models.OnboardingQuestions, models.OnboardingQuestionsAnswers)


def programs_at(brand_id):
    return models.OnboardingPrograms.objects.filter(brand_id=brand_id, deleted=0)


def items_at(brand_id, location_id):
    return models.OnboardingChecklistSessions.objects.filter(brand_id=brand_id, deleted=0).filter(
        Q(location_id=location_id) | Q(location_id__isnull=True) | Q(location_id=0),
    )


def job_programs(brand_id):
    return available_programs(available_departments([brand_id]).values("pk"))


def links_for(program):
    return models.AssignOnboardingSessions.objects.filter(program_id=program.pk)


def assigned_jobs(program):
    return models.AssignOnboardingPrograms.objects.filter(onboarding_program_id=program.pk)


def mode(item, quiz_ids):
    if item.quiz == 1 or item.verification_type == 2:
        return "qr"
    if item.verification_type == 0 and item.quiz == 0:
        return "none"
    if item.verification_type == 1 or item.pk in quiz_ids:
        return "quiz"
    return "none"


def panel_context(brand_id, location_id, program_id=None, item_id=None):
    panel_url = reverse("done_ui_settings_panel", args=["onboardingbuilder"])
    catalog = list(programs_at(brand_id).order_by("title", "pk"))
    jobs = list(job_programs(brand_id).order_by("program_name", "pk"))
    assignments = {}
    for program_pk, csv in models.AssignOnboardingPrograms.objects.filter(
        onboarding_program_id__in=[program.pk for program in catalog],
    ).values_list("onboarding_program_id", "program_id"):
        assignments.setdefault(program_pk, set()).update(value.strip() for value in (csv or "").split(","))
    links = list(models.AssignOnboardingSessions.objects.filter(
        program_id__in=[program.pk for program in catalog],
    ).order_by("rank", "pk"))
    items = items_at(brand_id, location_id).in_bulk({link.session_id for link in links})
    quiz_ids = set(models.OnboardingQuestions.objects.filter(session_id__in=items).values_list("session_id", flat=True))
    for program in catalog:
        program.display_title = plain_text(program.title)
        selected = assignments.get(program.pk, set())
        program.jobs = [(job.pk, job.program_name, str(job.pk) in selected) for job in jobs]
        program.job_count = sum(selected for _, _, selected in program.jobs)
        program.items = []
        for pk in dict.fromkeys(link.session_id for link in links if link.program_id == program.pk):
            item = items.get(pk)
            if item is None:
                continue
            item.display_title = plain_text(item.title)
            item.note = "\n".join(content_lines(item.description))
            item.mode = mode(item, quiz_ids)
            item.mode_label = MODES[item.mode]
            item.due_date = item.created_at + timedelta(days=item.days) if item.created_at and item.days else None
            program.items.append(item)
    output = {"programs": catalog, "panel_url": panel_url}
    if program_id and item_id:
        program, item = get_item(brand_id, location_id, program_id, item_id)
        questions = list(models.OnboardingQuestions.objects.filter(session_id=item.pk).order_by("pk"))
        if mode(item, {item.pk} if questions else set()) != "quiz":
            raise ValueError("Choose a checklist item that uses a quiz.")
        answers = {}
        for answer in models.OnboardingQuestionsAnswers.objects.filter(
            question_id__in=[question.pk for question in questions], deleted=0,
        ).order_by("pk"):
            answers.setdefault(answer.question_id, []).append(answer)
        rendered = []
        for question in questions:
            options = [{"text": plain_text(row.answer_text), "correct": row.answer_validity == 1}
                       for row in answers.get(question.pk, ())]
            kind = {1: "single", 2: "text", 3: "multiple", 4: "tf"}.get(question.qtype)
            if kind == "tf" and {option["text"].casefold() for option in options} == {"yes", "no"}:
                kind = "yn"
            text = plain_text(question.question_text)
            rendered.append({
                "id": question.pk, "text": text, "options": options, "choices": [option["text"] for option in options],
                "type": quiz.QUESTION_TYPES[kind][0] if kind else "Video response",
                "answer": plain_text(question.includes) if kind == "text" else ", ".join(
                    option["text"] for option in options if option["correct"]),
                "edit": {"id": question.pk, "question": text, "type": kind, "options": options,
                         "minutes": question.times, "expected": plain_text(question.includes)} if kind else None,
            })
        output.update(checklist_quiz=True, checklist_id=program.pk, token=item.pk, title=plain_text(item.title),
                      questions=rendered, minimum_questions=7, remaining_questions=max(0, 7 - len(questions)),
                      return_url=panel_url)
    return output


def get_item(brand_id, location_id, program_id, item_id):
    if any(not isinstance(value, str) or not value.isascii() or not value.isdecimal() or len(value) > 10
           for value in (program_id, item_id)):
        raise ValueError("Choose a checklist and an item.")
    program = get_object_or_404(programs_at(brand_id), pk=program_id)
    item = get_object_or_404(items_at(brand_id, location_id),
                             pk=item_id, pk__in=links_for(program).values("session_id"))
    return program, item


@transaction.atomic
def save(actor, brand_id, location_id, data, files):
    action = data.get("action")
    models.BrandsData.objects.select_for_update().only("pk").get(pk=brand_id)
    now = timezone.now()
    if action == "create_program":
        name = data.get("title", "").strip()
        if not name or len(escape(name)) > 250:
            raise ValueError("Enter a checklist name of up to 250 characters.")
        programs_at(brand_id).create(user_id=actor.pk, brand_id=brand_id, account_id=actor.account_id,
                                     title=escape(name), active=1, deleted=0, is_corporate=0, created_at=now)
        return "Checklist added."
    program_id = data.get("program", "")
    if not program_id.isascii() or not program_id.isdecimal() or len(program_id) > 10:
        raise ValueError("Choose a checklist.")
    program = get_object_or_404(programs_at(brand_id), pk=program_id)
    if action == "delete_program":
        programs_at(brand_id).filter(pk=program.pk).update(deleted=1, active=0)
        return "Checklist removed."
    if action == "assign":
        selected = set(data.getlist("job"))
        scoped = {str(row.pk): row for row in job_programs(brand_id)}
        if not selected <= scoped.keys():
            raise ValueError("Some selected job programs are no longer available.")
        old = assigned_jobs(program)
        for row in old:
            remaining = [value.strip() for value in (row.program_id or "").split(",")
                         if value.strip() and value.strip() not in scoped]
            if remaining:
                old.filter(pk=row.pk).update(program_id=",".join(remaining))
            else:
                old.filter(pk=row.pk).delete()
        by_department = {}
        for pk in sorted(selected, key=int):
            by_department.setdefault(scoped[pk].dep_id, []).append(pk)
        models.AssignOnboardingPrograms.objects.bulk_create([
            models.AssignOnboardingPrograms(onboarding_program_id=program.pk, dep_id=dep_id,
                                           program_id=",".join(ids), created_at=now)
            for dep_id, ids in by_department.items()
        ])
        return "Job program assignments saved."
    if action != "add_item":
        _, item = get_item(brand_id, location_id, program_id, data.get("session"))
    if action == "remove_item":
        links_for(program).filter(session_id=item.pk).delete()
        return "Checklist item removed."
    if action in {"question", "question_edit", "question_delete", "question_batch"}:
        return save_questions(actor, item, action, data, files)
    if action not in {"add_item", "edit_item"}:
        raise ValueError("Choose a checklist action.")
    title, duration, note = (data.get(field, "").strip() for field in ("title", "duration", "note"))
    due, verification = data.get("days", "").strip(), data.get("verification")
    if not title or len(title) > 250 or len(duration) > 255 or len(note) > 4000 or verification not in MODES:
        raise ValueError("Enter a valid title, duration, and verification type.")
    if due and (not due.isascii() or not due.isdecimal() or len(due) > 4 or not 1 <= int(due) <= 3650):
        raise ValueError("Enter a due period between 1 and 3,650 days.")
    fields = dict(title=escape(title), times=duration, days=int(due) if due else None,
                  description=quiz.html_text(note), quiz=int(verification == "qr"),
                  verification_type={"none": 0, "quiz": 1, "qr": 2}[verification])
    if action == "edit_item":
        if note.replace("\r\n", "\n") == "\n".join(content_lines(item.description)):
            fields.pop("description")
        items_at(brand_id, location_id).filter(pk=item.pk).update(updated_at=now, **fields)
        return "Checklist item saved."
    item = models.OnboardingChecklistSessions.objects.create(
        brand_id=brand_id, location_id=location_id, user_id=actor.pk, account_id=actor.account_id,
        active=1, deleted=0, step_nb=0, admin_verify=1, is_corporate=0, is_edit=0, created_at=now, **fields,
    )
    rank = links_for(program).aggregate(last=Max("rank"))["last"]
    links_for(program).create(program_id=program.pk, session_id=item.pk, rank=0 if rank is None else rank + 1, created_at=now)
    return "Checklist item added."


def save_questions(actor, item, action, data, files):
    if mode(item, {item.pk} if QUESTION_TABLES[0].objects.filter(session_id=item.pk).exists() else set()) != "quiz":
        raise ValueError("Choose a checklist item that uses a quiz.")
    questions, answers = QUESTION_TABLES
    question = None
    if action in {"question_edit", "question_delete"}:
        question_id = data.get("question_id", "")
        if not question_id.isascii() or not question_id.isdecimal() or len(question_id) > 10:
            raise ValueError("Choose a question.")
        question = get_object_or_404(questions, session_id=item.pk, pk=question_id)
    if action == "question_delete":
        answers.objects.filter(question_id=question.pk).update(deleted=1)
        question.delete()
        return "Question removed."
    if action == "question_batch":
        drafts = data.get("drafts", "")
        if len(drafts) > 250000:
            raise ValueError("The draft is too large.")
        for draft in quiz.validate_drafts(json.loads(drafts)):
            quiz.save_quiz_question(actor, item, draft, tables=QUESTION_TABLES)
        return "Generated questions saved."
    stored = []
    try:
        quiz.add_question(actor, item, data, files, stored, question=question, tables=QUESTION_TABLES)
    except Exception:
        quiz.cleanup_uploads(stored)
        raise
    return "Question updated." if question else "Question added."
