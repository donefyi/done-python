from datetime import datetime, timedelta

from django.db.models import Exists, OuterRef, Subquery
from django.utils import timezone

from legacydb.models import Users, Accounts, UserLocations, Locations,LocationAssignBrands,BrandsData,Country
from accounts.models import Attendance
from django.db.models import Count
from django.db import connection


def _users_with_status(active):

    active_accounts = Accounts.objects.filter(
        delete_acc=0,
        status=1
    ).values('id')

    user_has_location = UserLocations.objects.filter(
        user_id=OuterRef('id')
    )

    return Users.objects.filter(
        active=active,
        account_id__in=active_accounts
    ).exclude(
        id=449
    ).annotate(
        has_location=Exists(user_has_location)
    ).filter(
        has_location=True
    ).distinct()

def get_active_users():
    return _users_with_status(1)


def get_inactive_users():
    return _users_with_status(0)


def get_active_users_today_count():

    today = timezone.localdate()

    day_start = timezone.make_aware(
        datetime.combine(today, datetime.min.time())
    )

    next_day = day_start + timedelta(days=1)

    return Attendance.objects.filter(
        clock_in__gte=day_start,
        clock_in__lt=next_day
    ).values('user_id').distinct().count()


def get_live_users_count():

    return Attendance.objects.filter(
        status='active',
        clock_out__isnull=True
    ).values('user_id').distinct().count()

def get_active_locations_count():

    valid_accounts = Accounts.objects.filter(
        delete_acc=0,
        status=1
    ).values('id')

    valid_brands = BrandsData.objects.filter(
        active=1,
        delete_brand=0,
        account_id__in=valid_accounts
    ).values('id')

    assigned_locations = LocationAssignBrands.objects.filter(
        location_id=OuterRef('pk'),
        brand_id__in=valid_brands
    )

    return Locations.objects.filter(
        active=1
    ).filter(
        Exists(assigned_locations)
    ).count()

def get_active_countries_count():

    valid_accounts = Accounts.objects.filter(
        delete_acc=0,
        status=1
    ).values('id')

    valid_brands = BrandsData.objects.filter(
        active=1,
        delete_brand=0,
        account_id__in=valid_accounts
    ).values('id')

    return Country.objects.filter(
        brand_id__in=valid_brands
    ).count()

def get_sessions_count():

    with connection.cursor() as cursor:
        cursor.execute("""
            SELECT
                (
                    SELECT COUNT(id)
                    FROM advance_progress
                    WHERE DATE(FROM_UNIXTIME(end_date))
                    >= DATE_SUB(NOW(), INTERVAL 30 DAY)
                ) AS advance_sessions,

                (
                    SELECT COUNT(id)
                    FROM users_bootcamps_sessions_state
                    WHERE DATE(FROM_UNIXTIME(end_date))
                    >= DATE_SUB(NOW(), INTERVAL 30 DAY)
                ) AS bootcamp_sessions,

                (
                    SELECT COUNT(id)
                    FROM users_programs_sessions_state
                    WHERE DATE(FROM_UNIXTIME(end_date))
                    >= DATE_SUB(NOW(), INTERVAL 30 DAY)
                ) AS program_sessions
        """)

        row = cursor.fetchone()

    advance_count = row[0]
    bootcamp_count = row[1]
    program_count = row[2]

    return {
        'advance_sessions': advance_count,
        'bootcamp_sessions': bootcamp_count,
        'program_sessions': program_count,
        'total_sessions': advance_count + bootcamp_count + program_count
    }

