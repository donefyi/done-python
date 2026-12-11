import logging
import secrets
from datetime import datetime, time

from django import forms
from django.contrib.auth.decorators import login_required
from django.db import IntegrityError, connection, transaction
from django.db.models import Q
from django.http import JsonResponse
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods

from legacydb.models import (
    Accounts, BrandDepartments, BrandsData, DepartmentPrograms, LinkedProgram,
    LocationAssignBrands, Locations, UserLocations, UserRoles, Users, UsersBrands,
    UsersTypes, UsersTypesRoles,
)

from .admin_onboarding import ACTIVE_USER_INVITE_PREFIX, send_account_invitation
from .create_views import _register_training
from .views import is_accounts_super_admin


logger = logging.getLogger(__name__)


def active_accounts():
    return Accounts.objects.filter(delete_acc=0, status=1)


def account_brands(account_id):
    return BrandsData.objects.filter(account_id=account_id, active=1, delete_brand=0)


def account_roles():
    return UsersTypes.objects.filter(pk__gt=0).order_by('ord', 'type_name')


def available_locations(brand_ids):
    links = LocationAssignBrands.objects.filter(brand_id__in=brand_ids)
    return Locations.objects.filter(active=1, pk__in=links.values('location_id'))


def available_departments(brand_ids):
    return BrandDepartments.objects.filter(brand_id__in=brand_ids, deleted=0, active=1)


def available_programs(department_ids):
    links = LinkedProgram.objects.filter(dep_id__in=department_ids)
    return DepartmentPrograms.objects.filter(
        Q(pk__in=links.values('program_id')) | Q(dep_id__in=department_ids), active=1, deleted=0,
    )


class AddUserForm(forms.Form):
    first_name = forms.CharField(max_length=500)
    last_name = forms.CharField(max_length=50)
    email = forms.EmailField(max_length=100)
    phone = forms.CharField(max_length=250)
    dob = forms.DateField(required=False)
    gender = forms.ChoiceField(required=False, choices=(('', 'Not specified'), ('Male', 'Male'), ('Female', 'Female')))
    start_date = forms.DateField(required=False)
    active = forms.TypedChoiceField(choices=(('1', 'Active after password setup'), ('0', 'Inactive')), coerce=int)
    account_id = forms.IntegerField(min_value=1, max_value=2147483647)
    user_type = forms.IntegerField(min_value=1, max_value=2147483647)
    department = forms.IntegerField(min_value=1, max_value=2147483647)
    program = forms.IntegerField(min_value=1, max_value=2147483647)

    def clean_email(self):
        email = self.cleaned_data['email'].lower()
        if Users.objects.filter(email__iexact=email).exists():
            raise forms.ValidationError('A user with this email already exists.')
        return email

    def clean(self):
        data = super().clean()
        self.read_assignments('brands', data)
        self.read_assignments('locations', data)
        return data

    def read_assignments(self, field, data):
        ids = self.data.getlist(field)
        if not ids or len(ids) > 500:
            self.add_error(None, f'Select at least one {field[:-1]} (up to 500).')
            return
        validator = forms.IntegerField(min_value=1, max_value=2147483647)
        try:
            data[field] = list(dict.fromkeys(validator.clean(value) for value in ids))
        except forms.ValidationError:
            self.add_error(None, f'Invalid {field} selection.')


def account_scope(account_id):
    brands = list(account_brands(account_id).order_by('brand_name').values('id', 'brand_name'))
    ids = [brand['id'] for brand in brands]
    departments = list(available_departments(ids).order_by('dep_name').values('id', 'dep_name', 'brand_id'))
    department_ids = [department['id'] for department in departments]
    return {
        'brands': brands,
        'locations': list(available_locations(ids).order_by('name').values('id', 'name')),
        'location_links': list(LocationAssignBrands.objects.filter(brand_id__in=ids).values('brand_id', 'location_id')),
        'departments': departments,
        'programs': list(available_programs(department_ids).order_by('program_name').values('id', 'program_name')),
        'program_links': list(LinkedProgram.objects.filter(dep_id__in=department_ids).values('dep_id', 'program_id')),
    }


def create_user(data, creator_id):
    account_id = data['account_id']
    if not active_accounts().select_for_update().filter(pk=account_id).exists():
        raise forms.ValidationError('Select an active account.')
    if not account_roles().filter(pk=data['user_type']).exists():
        raise forms.ValidationError('Select a valid account user type.')

    brand_ids = data['brands']
    location_ids = data['locations']
    if account_brands(account_id).filter(pk__in=brand_ids).count() != len(brand_ids):
        raise forms.ValidationError('Select brands from the chosen account.')
    if available_locations(brand_ids).filter(pk__in=location_ids).count() != len(location_ids):
        raise forms.ValidationError('Select locations from the chosen brands.')
    if data['department'] and not available_departments(brand_ids).filter(pk=data['department']).exists():
        raise forms.ValidationError('Select a department from the chosen brands.')
    program = available_programs([data['department']]).filter(pk=data['program']).only('id', 'bootcamp_id').first()
    if data['program'] and program is None:
        raise forms.ValidationError('Select a program from the chosen department.')

    now = timezone.now()
    timestamp = int(now.timestamp())
    start = timezone.make_aware(datetime.combine(data['start_date'], time.min)) if data['start_date'] else now
    user = Users.objects.create(
        ip_address='0.0.0.0', username=None, email=data['email'],
        password=(ACTIVE_USER_INVITE_PREFIX if data['active'] else '!inactive:') + secrets.token_urlsafe(48),
        dev_password='', active=data['active'], first_name=data['first_name'], last_name=data['last_name'],
        phone=data['phone'], dob=data['dob'], gender=data['gender'] or None,
        user_type=data['user_type'], account_id=account_id, dep_id=data['department'],
        start_date=start, created_on=timestamp, created_by=creator_id,
        ckey='', user_cv='', rdone=0, mdone=0, resettoken='', mypdf='', lastquiz=0,
        rdoned='', pass_date=0, pass_update=0, isupport=0, is_trial=0, permission='',
        adv_lastquiz=0, mail_check=0, notification=0, ori_prog_session=0,
    )
    UsersBrands.objects.bulk_create([
        UsersBrands(user_id=user.pk, brand_id=brand_id, add_date=timestamp, active=data['active'])
        for brand_id in brand_ids
    ])
    UserLocations.objects.bulk_create([
        UserLocations(user_id=user.pk, location_id=location_id) for location_id in location_ids
    ])
    roles = UsersTypesRoles.objects.filter(type_id=data['user_type']).values_list('role_id', flat=True).distinct()
    UserRoles.objects.bulk_create([UserRoles(userid=user.pk, roleid=role_id, adddate=now) for role_id in roles])
    if program:
        with connection.cursor() as cursor:
            _register_training(cursor, user.pk, program.pk, program.bootcamp_id, timestamp)
    return user


@never_cache
@login_required(login_url='superadmin_login')
@require_http_methods(['GET', 'POST'])
def add_user_api(request):
    if not is_accounts_super_admin(request.user.pk):
        return JsonResponse({'error': 'Permission denied.'}, status=403)

    if request.method == 'GET':
        if 'account' in request.GET:
            try:
                account_id = forms.IntegerField(min_value=1, max_value=2147483647).clean(request.GET['account'])
            except forms.ValidationError:
                return JsonResponse({'error': 'Select a valid account.'}, status=400)
            if not active_accounts().filter(pk=account_id).exists():
                return JsonResponse({'error': 'Account not found.'}, status=404)
            return JsonResponse(account_scope(account_id))
        return JsonResponse({
            'accounts': list(active_accounts().order_by('company', 'pk').values('id', 'company')),
            'roles': list(account_roles().values('id', 'type_name')),
            'today': timezone.localdate(),
        })

    form = AddUserForm(request.POST)
    if not form.is_valid():
        return JsonResponse({'error': next(iter(form.errors.values()))[0]}, status=400)
    try:
        with transaction.atomic():
            user = create_user(form.cleaned_data, request.user.pk)
    except forms.ValidationError as error:
        return JsonResponse({'error': error.messages[0]}, status=400)
    except IntegrityError:
        logger.exception('Legacy Add User failed an integrity check')
        return JsonResponse({'error': 'Could not save the user. Check for an existing user with that email.'}, status=409)

    if not form.cleaned_data['active']:
        return JsonResponse({'message': 'Inactive user created.'}, status=201)
    sent = send_account_invitation(request, user)
    return JsonResponse({
        'message': 'User created and invitation sent.' if sent else 'User created, but the invitation could not be sent.',
        'resend_url': None if sent else reverse('resend_account_user_invite', args=[user.pk]),
    }, status=201)
