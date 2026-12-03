import logging
from smtplib import SMTPException

import bcrypt
from django import forms
from django.contrib.auth.decorators import login_required
from django.contrib.auth.password_validation import validate_password
from django.core import signing
from django.core.mail import send_mail
from django.db.models import Q
from django.http import JsonResponse
from django.shortcuts import render
from django.urls import reverse
from django.utils.crypto import constant_time_compare, salted_hmac
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods, require_POST

from legacydb.models import Users
from teamaccounts.models import MasterAdminTeamRole


logger = logging.getLogger(__name__)
INVITE_SALT = 'done.account-administrator-invitation'
INVITE_PASSWORD_PREFIX = '!account-invite:'
USER_INVITE_PREFIX = '!user-invite:'
ACTIVE_USER_INVITE_PREFIX = '!active-user-invite:'
INVITE_MAX_AGE = 48 * 60 * 60


def pending_administrators():
    return Users.objects.filter(
        user_type=13, active=0, password__startswith=INVITE_PASSWORD_PREFIX,
    )


def invite_fingerprint(user):
    return salted_hmac(INVITE_SALT, f'{user.pk}:{user.email}:{user.password}').hexdigest()


def pending_account_users():
    return Users.objects.filter(user_type__gt=0).filter(
        Q(active=0, password__startswith=USER_INVITE_PREFIX) |
        Q(active=1, password__startswith=ACTIVE_USER_INVITE_PREFIX)
    )


def send_administrator_invite(request, user):
    return send_account_invitation(request, user, administrator=True)


def send_account_invitation(request, user, *, administrator=False):
    token = signing.dumps(invite_fingerprint(user), salt=INVITE_SALT)
    route = 'administrator_set_password' if administrator else 'account_user_set_password'
    url = request.build_absolute_uri(reverse(route, args=[user.pk, token]))
    try:
        return send_mail(
            'Set up your DONE account',
            f'Set your DONE account password using this link:\n\n{url}\n\n'
            'This link expires in 48 hours. If you did not expect this invitation, you can ignore it.',
            None,
            [user.email],
        ) == 1
    except (SMTPException, OSError, ValueError):
        logger.warning('Could not send DONE administrator invitation for user %s', user.pk)
        return False


class AdministratorPasswordForm(forms.Form):
    password = forms.CharField(label='New password', strip=False, widget=forms.PasswordInput(
        attrs={'autocomplete': 'new-password'},
    ))
    confirm = forms.CharField(label='Confirm password', strip=False, widget=forms.PasswordInput(
        attrs={'autocomplete': 'new-password'},
    ))

    def clean(self):
        data = super().clean()
        password = data.get('password')
        if password:
            if len(password.encode('utf-8')) > 72:
                self.add_error('password', 'Use a password no longer than 72 UTF-8 bytes.')
            else:
                try:
                    validate_password(password)
                except forms.ValidationError as error:
                    self.add_error('password', error)
        if password and data.get('confirm') and password != data['confirm']:
            self.add_error('confirm', 'Passwords must match.')
        return data


@never_cache
@require_http_methods(['GET', 'POST'])
def administrator_set_password(request, user_id, token, *, administrator=True):
    pending = pending_administrators if administrator else pending_account_users
    user = pending().filter(pk=user_id).first()
    try:
        fingerprint = signing.loads(token, salt=INVITE_SALT, max_age=INVITE_MAX_AGE)
    except signing.BadSignature:
        fingerprint = ''
    valid = user and isinstance(fingerprint, str) and constant_time_compare(fingerprint, invite_fingerprint(user))
    form = AdministratorPasswordForm(request.POST if request.method == 'POST' else None)
    complete = False
    if valid and request.method == 'POST' and form.is_valid():
        password = form.cleaned_data['password'].encode('utf-8')
        hashed = bcrypt.hashpw(password, bcrypt.gensalt()).decode('ascii')
        hashed = '$2y$' + hashed[4:]
        complete = pending().filter(
            pk=user.pk, password=user.password, email=user.email,
        ).update(password=hashed, active=1, resettoken='') == 1
        valid = False

    response = render(request, 'accounts/administrator_password.html', {
        'form': form, 'valid': valid, 'complete': complete,
    }, status=200 if valid or complete else 400)
    response.headers['Referrer-Policy'] = 'no-referrer'
    return response


@login_required(login_url='superadmin_login')
@require_POST
def resend_administrator_invite(request, user_id, *, administrator=True):
    if not MasterAdminTeamRole.objects.filter(
        user_id=request.user.pk, role='SUPER_ADMIN', is_active=1,
    ).exists():
        return JsonResponse({'message': 'Permission denied.'}, status=403)
    pending = pending_administrators if administrator else pending_account_users
    user = pending().filter(pk=user_id).first()
    if not user:
        return JsonResponse({'message': 'No pending invitation was found.'}, status=404)
    if not send_account_invitation(request, user, administrator=administrator):
        return JsonResponse({'message': 'The invitation could not be sent. Try again.'}, status=502)
    return JsonResponse({'message': 'Invitation sent.'})
