"""Carry completed training between the locations changed by an employee edit."""

from django.db.models import Q

from legacydb import models

from .academy_orientation import onboarding_programs


# Each track has its own session IDs and progress records.
TRACKS = {
    "orientation": (models.BootcampLinkedSessions, models.BootcampSessions, models.UsersBootcampsSessionsState, "bootcamp_id"),
    "program": (models.LinkedSessions, models.ProgramSessions, models.UsersProgramsSessionsState, "program_id"),
    "advance": (models.AdvanceLinkedSessions, models.AdvanceSessions, models.AdvanceProgress, "bootcamp_id"),
    "accreditation": (models.AccreditationLinkedSessions, models.AccreditationSessions, models.UsersAccreditationSessionsState, "accreditation_id"),
    "onboarding": (models.AssignOnboardingSessions, models.OnboardingChecklistSessions, models.UsersOnboardingSessionsState, "program_id"),
}


def training_sessions(user_id, brand_id, location_ids, program, *, tracks=TRACKS, all_advanced_links=False):
    """Return eligible (course, session) pairs for each track at those locations."""
    program_id = program.pk if program else None
    bootcamp_id = program.bootcamp_id if program else None
    advanced = models.AssignByLocations.objects.filter(
        location_id__in=location_ids, type="advance_program",
    ).values("program_id")
    advanced_ids = models.AdvanceProgData.objects.filter(
        pk__in=advanced, brand_id=brand_id, active=1, deleted=0,
        users__regex=rf"(^|,)\s*{int(user_id)}\s*(,|$)",
    ).values("pk")
    accreditation_links = models.AccreditationProgram.objects.filter(prog_id=program_id).values("accred_id")
    accreditation_assignments = models.AccreditationUserDetail.objects.filter(user_id=user_id).values("accreditation_id")
    accreditation_ids = models.Accreditation.objects.filter(
        Q(location_id__in=location_ids) | Q(location_id=0) | Q(location_id__isnull=True),
        pk__in=accreditation_links, deleted=0,
    ).filter(pk__in=accreditation_assignments).values("pk") if program_id else []
    course_ids = {
        "orientation": [bootcamp_id] if bootcamp_id else [],
        "program": [program_id] if program_id else [],
        "advance": advanced_ids,
        "accreditation": accreditation_ids,
        "onboarding": onboarding_programs(program_id, brand_id).values("pk") if program_id else [],
    }
    result = {}
    for track in tracks:
        link_model, session_model, _, field = TRACKS[track]
        session_field = "session_id" if track == "onboarding" else "sess_id"
        sessions = session_model.objects.filter(deleted=0)
        if track in {"orientation", "program"}:
            sessions = sessions.filter(admin_verify=1)
        if track == "onboarding":
            sessions = sessions.filter(active=1)
        pairs = link_model.objects.filter(**{f"{field}__in": course_ids[track]})
        if track in {"orientation", "program"} or (track == "advance" and not all_advanced_links):
            assigned = models.AssignSessionsByLocations.objects.filter(
                location_id__in=location_ids, type=track,
            ).values("session_id")
            pairs = pairs.filter(**{f"{session_field}__in": assigned})
        pairs = set(pairs.filter(**{f"{session_field}__in": sessions.values("pk")}).values_list(field, session_field))
        live = set(sessions.filter(
            pk__in={session for _, session in pairs}, verification_type=2,
        ).values_list("pk", flat=True))
        result[track] = pairs, live
    return result


def completed(success, flagit, reviewd, track, needs_review):
    passed = success in ((1, 2) if track == "accreditation" else (1,))
    return passed and flagit != 2 and not (needs_review and reviewd == 1)


def carry_track(user_id, track, source, destination):
    source_pairs, source_live = source
    dest_pairs, dest_live = destination
    matching = {session for _, session in source_pairs} & {session for _, session in dest_pairs}
    if not matching:
        return False

    _, _, state_model, course_field = TRACKS[track]
    course_ids = {course for course, session in source_pairs | dest_pairs if session in matching}
    states = state_model.objects.filter(user_id=user_id, session_id__in=matching, **{f"{course_field}__in": course_ids})
    latest = {}
    for state in states.order_by("-pk"):
        latest.setdefault((getattr(state, course_field), state.session_id), state)
    credits = {}
    for pair, state in latest.items():
        if pair in source_pairs and completed(
            state.success, state.flagit, state.reviewd, track, track == "onboarding" or state.session_id in source_live,
        ):
            credits.setdefault(state.session_id, state)

    fields = [field.attname for field in state_model._meta.concrete_fields if not field.primary_key
              and field.attname not in {"user_id", course_field, "session_id"}]
    new_rows = []
    changed = False
    for course_id, session_id in sorted(dest_pairs):
        credit = credits.get(session_id)
        current = latest.get((course_id, session_id))
        if credit is None or (current and (
            current.flagit == 2 or completed(
                current.success, current.flagit, current.reviewd, track, track == "onboarding" or session_id in dest_live,
            )
        )):
            continue
        values = {key: getattr(credit, key) for key in fields}
        if current:
            states.filter(pk=current.pk).update(**values)
        else:
            new_rows.append(state_model(user_id=user_id, session_id=session_id, **{course_field: course_id}, **values))
        changed = True
    state_model.objects.bulk_create(new_rows)
    return changed


def carry_location_sessions(user_id, source, destination):
    return {track for track in TRACKS if carry_track(user_id, track, source[track], destination[track])}
