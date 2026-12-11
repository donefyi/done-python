"""Enrollment and progress changes made by the CI employee settings flow."""

from django.db import connection

from legacydb import models

from .academy_quiz import EXAMS, TRACKS, new_session_state, refresh_progress
from .create_views import _register_training


def program_sessions(program_id):
    links = models.LinkedSessions.objects.filter(program_id=program_id).values("sess_id")
    return models.ProgramSessions.objects.filter(pk__in=links, deleted=0, type=0).values_list("pk", flat=True)


def carry_shared_sessions(user_id, old_program_id, program_id, session_ids):
    states = models.UsersProgramsSessionsState.objects.filter(user_id=user_id)
    target = {}
    for state in states.filter(program_id=program_id, session_id__in=session_ids).order_by("-success", "-pk"):
        target.setdefault(state.session_id, state)
    for old in states.filter(program_id=old_program_id, session_id__in=session_ids).order_by("-success", "-pk"):
        current = target.get(old.session_id)
        if current is None:
            old.program_id = program_id
            old.save(update_fields=["program_id"])
            target[old.session_id] = old
        elif old.success == 1 and current.success != 1:
            fields = [
                field.attname for field in old._meta.concrete_fields
                if not field.primary_key and field.name not in {"user_id", "program_id", "session_id"}
            ]
            states.filter(pk=current.pk).update(**{field: getattr(old, field) for field in fields})
            current.success = 1


def archive_program(user_id, program_id, actor_id):
    histories = (
        (models.UsersProgramsState, "users_programs_state_logs"),
        (models.UsersProgramsSessionsState, "users_programs_sessions_state_logs"),
        (models.UsersProgramsEx1, "users_programs_ex1_logs"),
        (models.UsersProgramsEx2, "users_programs_ex2_logs"),
    )
    quote = connection.ops.quote_name
    with connection.cursor() as cursor:
        for model, history in histories:
            columns = ", ".join(quote(field.column) for field in model._meta.concrete_fields)
            source, destination = columns, columns
            params = [user_id, program_id]
            if model is models.UsersProgramsState:
                source += ", %s"
                destination += ", " + quote("by_user")
                params.insert(0, actor_id)
            table = quote(model._meta.db_table)
            cursor.execute(
                f"INSERT INTO {quote(history)} ({destination}) "
                f"SELECT {source} FROM {table} WHERE user_id = %s AND program_id = %s",
                params,
            )
            cursor.execute(f"DELETE FROM {table} WHERE user_id = %s AND program_id = %s", [user_id, program_id])


def credit_location_transfer(user_id, track, course_id, session_ids, now):
    _, _, state_model, field, _ = TRACKS[track]
    session_ids = list(session_ids)
    scope = {"user_id": user_id, field: course_id}
    states = state_model.objects.filter(**scope)
    existing = set(states.values_list("session_id", flat=True))
    timestamp = int(now.timestamp())
    credit = {"start_date": timestamp, "end_date": timestamp, "success": 1, "attempts": 1, "score": 100, "reviewd": 2}
    states.update(**credit)
    new_states = []
    for session_id in set(session_ids) - existing:
        state = new_session_state(track, user_id, {"key": session_id, "program_id": course_id}, now)
        for key, value in {**credit, "pending": 0, "flagtime": 0}.items():
            setattr(state, key, value)
        new_states.append(state)
    state_model.objects.bulk_create(new_states)
    for key, exam in EXAMS[track].items():
        exams = exam.objects.filter(**scope)
        if key == "ex1" and track == "orientation" and len(session_ids) == 1:
            exams.delete()
            continue
        if session_ids and not exams.exists():
            exam.objects.create(
                **scope, success=0, date=timestamp, attempts=0, score=0, pending=0, reviewd=0,
            )
        # CI credits the final exam in induction and both orientation exams.
        if key == "ex2" or track == "orientation":
            exams.update(success=1, date=timestamp, attempts=1, score=100)
    enrollment = models.UsersBootcamps if track == "orientation" else models.UsersProgramsState
    enrollment.objects.filter(**scope).update(success=1, end_date=timestamp)


def assign_employee_progress(user, program, previous_program_id, actor_id, source_location_id, location_id, now, *, created):
    program_id = program.pk if program else None
    bootcamp_id = (program.bootcamp_id or None) if program else None
    if not created:
        if previous_program_id:
            previous = models.UsersProgramsState.objects.filter(user_id=user.pk, program_id=previous_program_id)
            completed = bool(previous.order_by("-start_date", "-pk").values_list("success", flat=True).first())
            sessions = program_sessions(program.pk)
            carry_shared_sessions(user.pk, previous_program_id, program.pk, sessions)
            archive_program(user.pk, previous_program_id, actor_id)
            models.UserEvaluation.objects.filter(user_id=user.pk).update(stage=0)
        else:
            completed = False

        timestamp = int(now.timestamp())
        with connection.cursor() as cursor:
            _register_training(cursor, user.pk, program.pk, bootcamp_id, timestamp)
        models.UsersProgramsState.objects.filter(user_id=user.pk, program_id=program.pk).update(start_date=timestamp)
        if completed and source_location_id != location_id:
            credit_location_transfer(user.pk, "program", program.pk, sessions, now)
            if bootcamp_id:
                links = models.BootcampLinkedSessions.objects.filter(bootcamp_id=bootcamp_id).values("sess_id")
                orientation = models.BootcampSessions.objects.filter(pk__in=links, deleted=0).values_list("pk", flat=True)
                credit_location_transfer(user.pk, "orientation", bootcamp_id, orientation, now)
    refresh_progress(user.pk, "orientation", bootcamp_id, program_id, now)
    refresh_progress(user.pk, "program", bootcamp_id, program_id, now)

    if program:
        models.UsersProgressCron.objects.create(
            user_id=user.pk, program_id=program_id, bootcamp_id=bootcamp_id, location_id=location_id,
            type="ALL", status=0, created_at=now,
        )
