"""Legacy DONE account provisioning endpoint.

Review the legacy database defaults and authentication/onboarding integration before
using this endpoint in production. All writes must target the same database alias.
"""
import json
import logging
import secrets
import time
from datetime import date
from decimal import Decimal, InvalidOperation

from django.contrib.auth.decorators import login_required
from django.db import IntegrityError, connection, transaction
from django.http import JsonResponse
from django.utils import timezone
from django.views.decorators.http import require_POST

from legacydb.models import (
    Accounts, BrandsData, Country, Locations, LocationAssignBrands,
    CompanyIntegration, CompanyExtraFeature,
    AssignCompanyIntegrationToAccount, AssignCompanyExtraToAccount,
    Users,
)
from teamaccounts.models import MasterAdminTeamRole

logger = logging.getLogger(__name__)


class ProvisionError(ValueError):
    pass


def _text(value, label, max_length=None, required=False):
    value = str(value or '').strip()
    if required and not value:
        raise ProvisionError(f'{label} is required.')
    if max_length and len(value) > max_length:
        raise ProvisionError(f'{label} exceeds {max_length} characters.')
    return value


def _positive_id(value, label, required=False):
    if value in (None, ''):
        if required:
            raise ProvisionError(f'{label} is required.')
        return None
    try:
        value = int(value)
    except (TypeError, ValueError):
        raise ProvisionError(f'Invalid {label}.')
    if value <= 0:
        raise ProvisionError(f'Invalid {label}.')
    return value


def _percent(value):
    try:
        number = Decimal(str(value))
    except (InvalidOperation, TypeError, ValueError):
        raise ProvisionError('Invalid revenue share percentage.')
    if not number.is_finite() or not (0 <= number <= 100):
        raise ProvisionError('Revenue shares must be between 0 and 100.')
    return number


def _split(payload, label):
    if not isinstance(payload, dict):
        raise ProvisionError(f'Invalid {label} revenue split.')
    result = tuple(_percent(payload.get(key, 0)) for key in ('global', 'region', 'partner'))
    if sum(result) != 100:
        raise ProvisionError(f'{label} revenue shares must total 100%.')
    return result


def _package_ids(value, model, label):
    if not isinstance(value, list):
        raise ProvisionError(f'{label} must be a list.')
    ids = [_positive_id(v, label, required=True) for v in value]
    if len(ids) != len(set(ids)):
        raise ProvisionError(f'Duplicate {label} selections.')
    if set(model.objects.filter(pk__in=ids).values_list('pk', flat=True)) != set(ids):
        raise ProvisionError(f'Unknown {label} selection.')
    return ids


def _insert(cursor, table, values):
    """Use placeholders for values; table/column names are hardcoded internally."""
    columns = ', '.join(f'`{column}`' for column in values)
    placeholders = ', '.join(['%s'] * len(values))
    cursor.execute(
        f'INSERT INTO `{table}` ({columns}) VALUES ({placeholders})',
        list(values.values()),
    )
    return cursor.lastrowid


def _register_training(cursor, user_id, program_id, bootcamp_id, timestamp):
    cursor.execute(
        'SELECT 1 FROM `users_programs_state` WHERE `user_id`=%s AND `program_id`=%s LIMIT 1',
        [user_id, program_id],
    )
    if cursor.fetchone() is None:
        _insert(cursor, 'users_programs_state', {
            'program_id': program_id, 'success': 0,
            'user_id': user_id, 'start_date': timestamp,
        })
    cursor.execute(
        'SELECT 1 FROM `users_bootcamps` WHERE `user_id`=%s AND `bootcamp_id`=%s LIMIT 1',
        [user_id, bootcamp_id],
    )
    if cursor.fetchone() is None:
        _insert(cursor, 'users_bootcamps', {
            'bootcamp_id': bootcamp_id, 'success': 0,
            'user_id': user_id, 'start_date': timestamp,
        })


def _validate_brands(brands):
    if not isinstance(brands, list) or not brands:
        raise ProvisionError('Add at least one brand.')
    cleaned = []
    for brand in brands:
        if not isinstance(brand, dict):
            raise ProvisionError('Invalid brand data.')
        name = _text(brand.get('name'), 'Brand name', 100, required=True)
        countries = brand.get('countries')
        if not isinstance(countries, list) or not countries:
            raise ProvisionError(f'Add a country for {name}.')
        clean_countries = []
        for country in countries:
            if not isinstance(country, dict):
                raise ProvisionError('Invalid country data.')
            country_name = _text(country.get('name'), 'Country name', 255, required=True)
            locations = country.get('locations')
            if not isinstance(locations, list) or not locations:
                raise ProvisionError(f'Add a location for {country_name}.')
            clean_locations = []
            for location in locations:
                if not isinstance(location, dict):
                    raise ProvisionError('Invalid location data.')
                location_name = _text(location.get('name'), 'Location name', 250, required=True)
                active = location.get('active', True)
                if not isinstance(active, bool):
                    raise ProvisionError('Location active must be true or false.')
                try:
                    users_count = int(location.get('number_of_users') or 0)
                except (TypeError, ValueError):
                    raise ProvisionError('Invalid number of users.')
                if users_count < 0:
                    raise ProvisionError('Number of users cannot be negative.')
                tz = _text(location.get('timezone') or 'UTC', 'Timezone', 250)
                clean_locations.append((location_name, active, users_count, tz))
            clean_countries.append((country_name, clean_locations))
        custom_app = brand.get('custom_app', False)
        if not isinstance(custom_app, bool):
            raise ProvisionError('Custom app must be true or false.')
        cleaned.append((name, custom_app, clean_countries))
    return cleaned


@login_required
@require_POST
def create_account_api(request):
    if not MasterAdminTeamRole.objects.filter(
        user_id=request.user.pk, role='SUPER_ADMIN', is_active=1
    ).exists():
        return JsonResponse({'status': False, 'message': 'Permission denied.'}, status=403)

    try:
        payload = json.loads(request.body)
        if not isinstance(payload, dict):
            raise ProvisionError('Invalid JSON payload.')
        business = payload.get('business') or {}
        administrator = payload.get('administrator') or {}
        packages = payload.get('packages') or {}
        revenue = payload.get('revenue_split') or {}
        complimentary = payload.get('complimentary') or {}
        if not all(isinstance(v, dict) for v in (business, administrator, packages, revenue, complimentary)):
            raise ProvisionError('Invalid form structure.')

        company = _text(business.get('company'), 'Company name', 128, required=True)
        address = _text(business.get('address'), 'Business address', required=True)
        company_number = _text(business.get('company_number'), 'Registration number', 255)
        phone = _text(business.get('phone'), 'Company phone', 50)
        website = _text(business.get('website'), 'Website', 250)
        org_size = _text(business.get('organization_size') or '100', 'Organization size', 250)
        owner_id = _positive_id(business.get('owner_id'), 'Account owner', required=True)
        region_id = _positive_id(business.get('region_id'), 'Region')
        partner_id = _positive_id(business.get('partner_id'), 'Partner')
        cycle = business.get('billing_cycle', 'yearly')
        if cycle != 'yearly':
            raise ProvisionError('Only yearly billing is configured for this legacy endpoint.')

        first_name = _text(administrator.get('first_name'), 'Administrator first name', 500, required=True)
        last_name = _text(administrator.get('last_name'), 'Administrator last name', 50, required=True)
        email = _text(administrator.get('email'), 'Administrator email', 100, required=True).lower()
        admin_phone = _text(administrator.get('phone'), 'Administrator phone', 250)
        if '@' not in email or email.startswith('@') or email.endswith('@'):
            raise ProvisionError('Enter a valid administrator email.')
        if Users.objects.filter(email__iexact=email).exists():
            raise ProvisionError('Administrator email already exists.')

        license_split = _split(revenue.get('license') or {}, 'License')
        integration_split = _split(revenue.get('integration') or {}, 'Integration')
        extra_split = _split(revenue.get('extra') or {}, 'Extra')
        if not region_id and any(x[1] for x in (license_split, integration_split, extra_split)):
            raise ProvisionError('Region is required for a nonzero region share.')
        if not partner_id and any(x[2] for x in (license_split, integration_split, extra_split)):
            raise ProvisionError('Partner is required for a nonzero partner share.')

        integration_ids = _package_ids(packages.get('integrations') or [], CompanyIntegration, 'Integration')
        extra_ids = _package_ids(packages.get('video') or [], CompanyExtraFeature, 'Video package')
        if packages.get('live'):
            raise ProvisionError('Live training package database mapping is not configured.')
        if complimentary.get('enabled'):
            raise ProvisionError('Complimentary account reason mapping is not configured.')
        if payload.get('price_overrides'):
            raise ProvisionError('Manual price overrides are not configured.')
        if payload.get('contact') and any(payload['contact'].values()):
            raise ProvisionError('Point of Contact storage is not yet configured.')
        if business.get('academy_name'):
            raise ProvisionError('Academy name storage is not yet configured.')

        brands = _validate_brands(payload.get('brands'))
        now = timezone.now()
        timestamp = int(now.timestamp())
        year = now.year
        brand_ids = []
        location_ids = []
        setup_records = []

        with transaction.atomic():
            # CI create_account(), with explicit defaults required by legacy models.
            account = Accounts.objects.create(
                company=company, company_name=company,
                company_number=company_number or None,
                phone=phone or None, address=address,
                website=website or None, organization_size=org_size,
                created_at=now, landing_image='', is_online_account=0,
                is_complimentary=0, payment_option='payment',
                delete_acc=0, status=1, onboarding_check=0,
                language_translate=0, amount=0,
            )
            account_id = account.pk

            with connection.cursor() as cursor:
                _insert(cursor, 'account_owner_share', {
                    'account_id': account_id, 'owner_id': owner_id,
                    'license_share': license_split[0],
                    'integration_share': integration_split[0],
                    'extra_share': extra_split[0], 'year': year,
                })
                if region_id:
                    _insert(cursor, 'account_region_share', {
                        'account_id': account_id, 'region_id': region_id,
                        'license_share': license_split[1],
                        'integration_share': integration_split[1],
                        'extra_share': extra_split[1], 'year': year,
                    })
                if partner_id:
                    _insert(cursor, 'account_partner_share', {
                        'account_id': account_id, 'partner_id': partner_id,
                        'license_share': license_split[2],
                        'integration_share': integration_split[2],
                        'extra_share': extra_split[2], 'year': year,
                    })

                for integration_id in integration_ids:
                    AssignCompanyIntegrationToAccount.objects.create(
                        account_id=account_id, company_integration_id=integration_id
                    )
                for extra_id in extra_ids:
                    AssignCompanyExtraToAccount.objects.create(
                        account_id=account_id, company_extra_id=extra_id
                    )

                for brand_name, custom_app, countries in brands:
                    brand = BrandsData.objects.create(
                        brand_name=brand_name, account_id=account_id,
                        active=1, delete_brand=0, custom_app=int(custom_app),
                        add_date=timestamp, activation_date=timestamp,
                        active_until=timestamp + 365 * 24 * 60 * 60,
                    )
                    brand_ids.append(brand.pk)
                    _insert(cursor, 'exams_config', {'brand_id': brand.pk})
                    _insert(cursor, 'eval_permissions', {'permission': '1', 'brand_id': brand.pk})
                    brand_locations = []
                    for country_name, locations in countries:
                        country = Country.objects.create(name=country_name, brand_id=brand.pk)
                        for loc_name, active, users_count, tz in locations:
                            location = Locations.objects.create(
                                name=loc_name, number_of_users=users_count,
                                timezone=tz, created_at=now,
                                active=int(active), admin_verification=1,
                            )
                            LocationAssignBrands.objects.create(
                                location_id=location.pk, brand_id=brand.pk,
                                country_id=country.pk, is_video_subtitle=0,
                            )
                            brand_locations.append(location.pk)
                            location_ids.append(location.pk)

                    # Initialize each brand, rather than accidentally using
                    # the last brand's IDs as in the old CI controller.
                    # Default content is assigned to the brand's first location.
                    primary_location_id = brand_locations[0]
                    department_id = _insert(cursor, 'brand_departments', {
                        'dep_name': 'Human Resources & Administration',
                        'brand_id': brand.pk, 'location_id': primary_location_id,
                    })
                    _insert(cursor, 'assign_by_locations', {
                        'location_id': primary_location_id,
                        'program_id': department_id, 'type': 'departments',
                    })
                    bootcamp_id = _insert(cursor, 'bootcamp_data', {
                        'title': 'Our Orientation Program',
                        'brand_id': brand.pk, 'active': 1,
                        'location_id': primary_location_id,
                    })
                    _insert(cursor, 'assign_by_locations', {
                        'location_id': primary_location_id,
                        'program_id': bootcamp_id, 'type': 'orientation_program',
                    })
                    program_id = _insert(cursor, 'department_programs', {
                        'program_name': 'System Administrator',
                        'dep_id': department_id, 'bootcamp_id': bootcamp_id,
                    })
                    _insert(cursor, 'linked_program', {
                        'dep_id': department_id, 'program_id': program_id,
                    })
                    setup_records.append({
                        'brand_id': brand.pk, 'department_id': department_id,
                        'program_id': program_id, 'bootcamp_id': bootcamp_id,
                    })

                # Users.dep_id is a single ID. Use the first brand as
                # administrator's primary department; enroll in every brand.
                primary_department_id = setup_records[0]['department_id']
                admin = Users.objects.create(
                    ip_address='0.0.0.0', username=None,
                    password=secrets.token_urlsafe(48), salt=None,
                    email=email, active=0,
                    first_name=first_name, last_name=last_name,
                    phone=admin_phone, user_type=13,
                    account_id=account_id, dep_id=primary_department_id,
                    start_date=now, created_on=timestamp,
                    created_by=request.user.pk,
                    ckey='', user_cv='', rdone=0, mdone=0,
                    resettoken='', mypdf='', lastquiz=0,
                    rdoned='', pass_date=0, pass_update=0,
                    isupport=0, is_trial=0, adv_lastquiz=0,
                    mail_check=0, notification=0,
                    dev_password='', ori_prog_session=0,
                )
                user_id = admin.pk
                for brand_id in brand_ids:
                    _insert(cursor, 'users_brands', {
                        'user_id': user_id, 'brand_id': brand_id,
                        'add_date': timestamp, 'active': 1,
                    })
                for location_id in location_ids:
                    _insert(cursor, 'user_locations', {
                        'user_id': user_id, 'location_id': location_id,
                    })
                for setup in setup_records:
                    _register_training(
                        cursor, user_id, setup['program_id'],
                        setup['bootcamp_id'], timestamp,
                    )
                # Legacy role table and type->role mapping are not yet supplied.
                # Do not guess role assignments.

        return JsonResponse({
            'status': True,
            'message': 'Account and inactive administrator created. Role assignment and password onboarding are pending.',
            'account_id': account_id, 'administrator_id': user_id,
            'brand_ids': brand_ids, 'location_ids': location_ids,
            'setup': setup_records,
            'onboarding_complete': False,
        }, status=201)

    except (ProvisionError, json.JSONDecodeError) as exc:
        return JsonResponse({'status': False, 'message': str(exc)}, status=400)
    except IntegrityError:
        logger.exception('Legacy account creation integrity error')
        return JsonResponse({'status': False, 'message': 'Database constraint failed. Verify legacy table defaults and required fields.'}, status=409)
    except Exception:
        logger.exception('Legacy account creation failed')
        return JsonResponse({'status': False, 'message': 'Unable to create account. Check server logs.'}, status=500)
