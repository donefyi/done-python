"""Enrollment and progress changes made by the CI employee settings flow."""

import json

from django.db import connection

from legacydb import models

from .academy_dashboard import SNAPSHOT_KEYS, read_json
from .academy_quiz import refresh_progress
from .academy_session_transfer import TRACKS, completed, training_sessions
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


def count_course_sessions(user_id, track, pairs, live):
    if not pairs:
        return 0
    _, _, state_model, field = TRACKS[track]
    states = state_model.objects.filter(
        user_id=user_id, session_id__in={session_id for _, session_id in pairs},
        **{f"{field}__in": {course_id for course_id, _ in pairs}},
    ).order_by("-pk").values_list(field, "session_id", "success", "flagit", "reviewd")
    seen = set()
    done = 0
    for course_id, session_id, success, flagit, reviewd in states:
        key = (course_id, session_id)
        if key in seen or key not in pairs:
            continue
        seen.add(key)
        done += completed(success, flagit, reviewd, track, track == "onboarding" or session_id in live)
    return done


def product_progress(user_id, brand_id, location_id, program):
    access = models.ManageMenu.objects.filter(user_id=user_id, view="1").values("menu_id")
    menus = models.RestMenu.objects.filter(pk__in=access, brand_id=brand_id, location_id=location_id, archived=0)
    if program:
        linked = models.MenuAssign.objects.filter(programs_id__regex=rf"(^|,)\s*{program.pk}\s*(,|$)").values("menu_id")
        menus = menus.filter(pk__in=linked)
    sections = models.MenuSections.objects.filter(menu_id__in=menus.values("pk"), archived=0)
    total = sections.count()
    quizzes = models.SectionQuestions.objects.filter(
        section_id__in=sections.values("pk"), section_type=1,
    ).values("section_id").distinct()
    quiz_count = quizzes.count()
    passed = models.UsersMenuSectionState.objects.filter(
        user_id=user_id, section_id__in=quizzes, success=1,
    ).exclude(flagit=2).values("section_id").distinct().count()
    return total, passed * 100 / quiz_count if quiz_count else 100 if total else 0


def refresh_additional_courses(user_id, program, brand_id, location_id, now):
    program = program or employee_program(user_id)
    courses = training_sessions(
        user_id, brand_id, {location_id}, program,
        tracks=("advance", "accreditation", "onboarding"), all_advanced_links=True,
    )
    snapshot = models.UsersProgress.objects.select_for_update().filter(user_id=user_id).order_by("pk").first()
    if snapshot is None:
        snapshot = models.UsersProgress(user_id=user_id, created_at=now)
    detail = read_json(snapshot.progress_detail, dict)
    for track, (pairs, live) in courses.items():
        total_key, success_key, percentage_key = SNAPSHOT_KEYS[track]
        success = count_course_sessions(user_id, track, pairs, live)
        detail.update({total_key: len(pairs), success_key: success,
                       percentage_key: success * 100 / len(pairs) if pairs else 0})
    detail["product_total_section"], detail["product_percentage"] = product_progress(
        user_id, brand_id, location_id, program,
    )
    snapshot.progress_detail = json.dumps(detail)
    snapshot.updated_at = now
    if snapshot.pk:
        snapshot.save(update_fields=["progress_detail", "updated_at"])
    else:
        snapshot.save()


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
