
import time

from legacydb.models import (
    UsersProgramsState,
    UsersBootcamps,
)


def register_user_in_prog_if_not(user_id, program_id):
    """
    Equivalent to:
    register_user_in_prog_if_not()
    """

    existing = UsersProgramsState.objects.filter(
        user_id=user_id,
        program_id=program_id
    ).exists()

    if existing:
        return False

    UsersProgramsState.objects.create(
        user_id=user_id,
        program_id=program_id,
        success=0,
        start_date=int(time.time())
    )

    return True


def register_user_in_bootcamp_if_not(user_id, bootcamp_id):
    """
    Equivalent to:
    register_user_in_bootcamp_if_not()
    """

    existing = UsersBootcamps.objects.filter(
        user_id=user_id,
        bootcamp_id=bootcamp_id
    ).exists()

    if existing:
        return False

    UsersBootcamps.objects.create(
        user_id=user_id,
        bootcamp_id=bootcamp_id,
        success=0,
        start_date=int(time.time())
    )

    return True


def register_admin_training(
    user_id,
    program_id,
    bootcamp_id
):
    """
    Assign the administrator to both
    the default program and orientation.
    """

    if bootcamp_id:
        register_user_in_bootcamp_if_not(
            user_id,
            bootcamp_id
        )

    if program_id:
        register_user_in_prog_if_not(
            user_id,
            program_id
        )
