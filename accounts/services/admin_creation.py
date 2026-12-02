
import secrets
import time

from django.utils import timezone

from legacydb.models import Users


class AdminCreationError(Exception):
    pass


def create_account_administrator(
    account_id,
    department_id,
    admin_data,
    created_by=None,
):
    email = str(
        admin_data.get('email') or ''
    ).strip().lower()

    first_name = str(
        admin_data.get('first_name') or ''
    ).strip()

    last_name = str(
        admin_data.get('last_name') or ''
    ).strip()

    if not email or not first_name:
        raise AdminCreationError(
            'Administrator first name and email are required.'
        )

    if Users.objects.filter(email=email).exists():
        raise AdminCreationError(
            'An administrator with this email already exists.'
        )

    now = timezone.now()

    # This is not a usable login password.
    # The account remains inactive until onboarding.
    disabled_password = secrets.token_urlsafe(48)

    administrator = Users.objects.create(
        ip_address='0.0.0.0',
        username=None,
        email=email,
        password=disabled_password,
        salt=None,
        active=0,
        first_name=first_name,
        last_name=last_name,
        phone=admin_data.get('phone') or '',
        user_type=13,
        account_id=account_id,
        dep_id=department_id,
        start_date=now,
        created_on=int(time.time()),
        created_by=created_by,
        ckey='',
        user_cv='',
        rdone=0,
        mdone=0,
        resettoken='',
        mypdf='',
        lastquiz=0,
        rdoned='',
        pass_date=0,
        pass_update=0,
        isupport=0,
        is_trial=0,
        adv_lastquiz=0,
        mail_check=0,
        notification=0,
        dev_password='',
        ori_prog_session=0,
    )

    return administrator
