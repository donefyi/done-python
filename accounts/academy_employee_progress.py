"""Enrollment and progress changes made by the CI employee settings flow."""

from django.db import connection

from legacydb import models

from .academy_quiz import refresh_progress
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


def employee_program(user_id, program_id=None):
    programs = models.DepartmentPrograms.objects.all()
    if program_id is None:
        # The employee form may omit a program managed by a different brand.
        program_id = models.UsersProgramsState.objects.filter(
            user_id=user_id, program_id__in=programs.filter(active=1, deleted=0).values("pk"),
        ).order_by("-start_date", "-pk").values_list("program_id", flat=True).first()
    return programs.filter(pk=program_id).only("pk", "bootcamp_id").first() if program_id else None


def refresh_employee_progress(user_id, program, now):
    if program is None:
        program = employee_program(user_id)
    program_id = program.pk if program else None
    bootcamp_id = (program.bootcamp_id or None) if program else None
    refresh_progress(user_id, "orientation", bootcamp_id, program_id, now)
    refresh_progress(user_id, "program", bootcamp_id, program_id, now)


def queue_employee_progress(user_id, program, location_id, now, *, kind="ALL"):
    models.UsersProgressCron.objects.create(
        user_id=user_id, program_id=program.pk if program else None,
        bootcamp_id=(program.bootcamp_id or None) if program else None, location_id=location_id,
        type=kind, status=0, created_at=now,
    )


def assign_employee_progress(user, program, previous_program_id, actor_id, location_id, now, *, created, location_move=False):
    if not created:
        if previous_program_id:
            if not location_move:
                carry_shared_sessions(user.pk, previous_program_id, program.pk, program_sessions(program.pk))
            archive_program(user.pk, previous_program_id, actor_id)
            models.UserEvaluation.objects.filter(user_id=user.pk).update(stage=0)

        timestamp = int(now.timestamp())
        with connection.cursor() as cursor:
            _register_training(cursor, user.pk, program.pk, program.bootcamp_id, timestamp)
        models.UsersProgramsState.objects.filter(user_id=user.pk, program_id=program.pk).update(start_date=timestamp)
    refresh_employee_progress(user.pk, program, now)

    if program:
        queue_employee_progress(user.pk, program, location_id, now)
