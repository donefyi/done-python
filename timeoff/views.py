
from datetime import date, datetime, timedelta
from collections import defaultdict
import math
from calendar import monthrange

from django.http import JsonResponse
from django.views.decorators.http import require_POST
from django.db import transaction
from django.contrib.auth.decorators import login_required
from django.utils import timezone
from django.db.models import Q

from legacydb.models import (
    LeaveRequests,
    LeaveSettings,
    Users
)

from teamaccounts.models import MasterAdminTeamRole,MasterAdminPermission


ANNUAL_LEAVE_QUOTA = 20
MAX_CARRY_FORWARD = 15


# =====================================================
# DATE HELPER
# =====================================================

def to_date(value):

    if value is None:
        return None

    if isinstance(value, datetime):
        return value.date()

    return value


# =====================================================
# ROUND TO NEAREST HALF DAY
# =====================================================

def round_to_half_day(days):

    return math.floor(float(days) * 2 + 0.5) / 2


# =====================================================
# CHECK SUPER ADMIN
# =====================================================

def is_super_admin(user_id):

    return MasterAdminTeamRole.objects.filter(
        user_id=user_id,
        role='SUPER_ADMIN',
        is_active=1
    ).exists()


# =====================================================
# COMPLETED SERVICE YEARS
# =====================================================

def get_completed_years(joining_date, check_date):

    joining_date = to_date(joining_date)
    check_date = to_date(check_date)

    if not joining_date or not check_date:
        return 0

    years = check_date.year - joining_date.year

    if (check_date.month, check_date.day) < (
        joining_date.month,
        joining_date.day
    ):
        years -= 1

    return max(0, years)


# =====================================================
# EXTRA DAYS
# =====================================================

def calculate_extra_days(joining_date, check_date):

    completed_years = get_completed_years(
        joining_date,
        check_date
    )

    # 2 completed years = 1 extra day.
    # Every additional completed year = 1 more day.

    return max(0, completed_years - 1)


# =====================================================
# CALCULATE EARNED ANNUAL LEAVE
# =====================================================

def calculate_earned_leave(joining_date, period_start, check_date):

    joining_date = to_date(joining_date)
    period_start = to_date(period_start)
    check_date = to_date(check_date)

    if not joining_date or not period_start or not check_date:
        return 0.0

    working_start = max(joining_date, period_start)

    if check_date < working_start:
        return 0.0

    days_worked = (check_date - working_start).days + 1

    # Fixed annual quota of 20 days.

    days_worked = min(days_worked, 365)

    earned = (
        ANNUAL_LEAVE_QUOTA * days_worked
    ) / 365

    return round_to_half_day(earned)


# =====================================================
# CALCULATE LEAVE USED IN A PERIOD
# =====================================================

def get_request_days_in_period(
    request_row,
    period_start,
    period_end
):

    period_start = to_date(period_start)
    period_end = to_date(period_end)

    leave_type = request_row['leave_type']

    total_days = float(
        request_row['total_days'] or 0
    )

    if leave_type == 'single':

        leave_date = to_date(request_row['date'])

        if (
            leave_date
            and period_start <= leave_date <= period_end
        ):
            return total_days

        return 0.0

    if leave_type == 'multi':

        from_date = to_date(request_row['from_date'])
        to_date_value = to_date(request_row['to_date'])

        if not from_date or not to_date_value:
            return 0.0

        overlap_start = max(
            from_date,
            period_start
        )

        overlap_end = min(
            to_date_value,
            period_end
        )

        if overlap_start > overlap_end:
            return 0.0

        total_calendar_days = (
            to_date_value - from_date
        ).days + 1

        overlap_calendar_days = (
            overlap_end - overlap_start
        ).days + 1

        if total_calendar_days <= 0:
            return 0.0

        return round(
            total_days
            * overlap_calendar_days
            / total_calendar_days,
            2
        )

    return 0.0


# =====================================================
# GET APPROVED LEAVE USAGE
# =====================================================

def calculate_leave_usage(
    approved_requests,
    period_start,
    period_end
):

    usage = {
        'paid': 0.0,
        'sick': 0.0,
        'unpaid': 0.0
    }

    for row in approved_requests:

        category = (
            row['category'] or ''
        ).lower().strip()

        if category not in usage:
            continue

        usage[category] += get_request_days_in_period(
            row,
            period_start,
            period_end
        )

    return {
        key: round(value, 2)
        for key, value in usage.items()
    }


# =====================================================
# CALCULATE EMPLOYEE LEAVE BALANCE
# =====================================================

def calculate_employee_leave(
    user,
    settings_rows,
    approved_requests,
    today
):

    today = to_date(today)

    for setting in settings_rows:

        setting.leave_year_start = to_date(
            setting.leave_year_start
        )

        setting.leave_year_end = to_date(
            setting.leave_year_end
        )

    joining_date = to_date(user.start_date)

    if not joining_date:
        return None

    # =====================================
    # FIND CURRENT LEAVE YEAR
    # =====================================

    current_setting = None

    for setting in settings_rows:

        if not setting.leave_year_start or not setting.leave_year_end:
            continue

        if (
            setting.leave_year_start
            <= today
            <= setting.leave_year_end
        ):
            current_setting = setting
            break

    if not current_setting:
        return None

    current_start = current_setting.leave_year_start
    current_end = current_setting.leave_year_end

    # =====================================
    # CURRENT YEAR EARNED LEAVE
    # =====================================

    earned_leave = calculate_earned_leave(
        joining_date,
        current_start,
        today
    )

    extra_days = calculate_extra_days(
        joining_date,
        today
    )

    # =====================================
    # PREVIOUS YEAR CARRY FORWARD
    # Only previous leave year is considered.
    # =====================================

    previous_settings = [
        setting
        for setting in settings_rows
        if (
            setting.leave_year_end
            and setting.leave_year_end < current_start
        )
    ]

    carry_forward = 0.0

    if previous_settings:

        previous_setting = max(
            previous_settings,
            key=lambda row: row.leave_year_end
        )

        previous_start = previous_setting.leave_year_start
        previous_end = previous_setting.leave_year_end

        previous_earned = calculate_earned_leave(
            joining_date,
            previous_start,
            previous_end
        )

        previous_extra = calculate_extra_days(
            joining_date,
            previous_end
        )

        previous_usage = calculate_leave_usage(
            approved_requests,
            previous_start,
            previous_end
        )

        previous_paid_used = previous_usage['paid']

        previous_remaining = max(
            0,
            previous_earned
            + previous_extra
            - previous_paid_used
        )

        carry_forward = min(
            previous_remaining,
            MAX_CARRY_FORWARD
        )

    # =====================================
    # CURRENT YEAR LEAVE USAGE
    # =====================================

    usage = calculate_leave_usage(
        approved_requests,
        current_start,
        min(today, current_end)
    )

    paid_used = usage['paid']

    # =====================================
    # FINAL BALANCE
    # =====================================

    allowed = round(
        earned_leave
        + extra_days
        + carry_forward,
        2
    )

    remaining = round(
        max(0, allowed - paid_used),
        2
    )

    return {

        'yearly_quota': ANNUAL_LEAVE_QUOTA,

        'earned_leave': earned_leave,

        'extra_days': extra_days,

        'carry_forward': carry_forward,

        'allowed': allowed,

        'used': paid_used,

        'remaining': remaining,

        'paid_days': paid_used,

        'sick_days': usage['sick'],

        'unpaid_days': usage['unpaid'],

        'leave_year_start': current_start.isoformat(),

        'leave_year_end': current_end.isoformat()

    }


# =====================================================
# TIME OFF DASHBOARD API
# =====================================================

@login_required
def time_off_dashboard_api(request):

    today = timezone.localdate()

    current_user_id = request.user.pk

    # =====================================
    # CHECK SUPER ADMIN
    # =====================================

    super_admin = is_super_admin(current_user_id) or 'timeoff_approve' in getattr(request, 'dashboard_permissions', ())

    # =====================================
    # GET USERS TO DISPLAY
    # =====================================

    if super_admin:

        # Super Admin can see all active employees.

        users = list(
            Users.objects.filter(
                user_type=0,
                active=1
            ).order_by('first_name')
        )

    else:

        # Other users can see only their own record.
        # They do not get access to other employees.

        own_user = Users.objects.filter(
            id=current_user_id
        ).first()

        users = [own_user] if own_user else []

    user_map = {
        user.id: user
        for user in users
    }

    user_ids = list(user_map.keys())

    # =====================================
    # GET LEAVE SETTINGS
    # =====================================

    settings_rows = LeaveSettings.objects.filter(
        user_id__in=user_ids
    ).order_by(
        'user_id',
        'leave_year_start'
    )

    settings_map = defaultdict(list)

    for setting in settings_rows:

        settings_map[setting.user_id].append(
            setting
        )

    # =====================================
    # GET APPROVED LEAVE REQUESTS
    # =====================================

    approved_requests = list(
        LeaveRequests.objects.filter(
            user_id__in=user_ids,
            status='approved'
        ).values(
            'user_id',
            'leave_type',
            'category',
            'date',
            'from_date',
            'to_date',
            'total_days'
        )
    )

    requests_map = defaultdict(list)

    for row in approved_requests:

        requests_map[row['user_id']].append(row)

    # =====================================
    # CALCULATE BALANCES
    # =====================================

    user_balances = {}

    for user_id, user in user_map.items():

        balance = calculate_employee_leave(
            user,
            settings_map[user_id],
            requests_map[user_id],
            today
        )

        if balance:

            balance['user_id'] = user_id

            user_balances[user_id] = balance

    # =====================================
    # BUILD TEAM BALANCES
    # =====================================

    team_balances = []

    for user in users:

        balance = user_balances.get(user.id)

        if not balance:
            continue

        full_name = (
            f"{user.first_name or ''} "
            f"{user.last_name or ''}"
        ).strip()

        team_balances.append({

            'user_id': user.id,

            'name': full_name,

            'start_date': (
                to_date(user.start_date).isoformat()
                if user.start_date else None
            ),

            'leave_year': (
                f"{balance['leave_year_start']} – "
                f"{balance['leave_year_end']}"
            ),

            **balance

        })

    # =====================================
    # PERSONAL BALANCE
    # =====================================

    personal_balance = user_balances.get(
        current_user_id
    )

    current_user = Users.objects.filter(
        id=current_user_id
    ).first()

    if personal_balance:

        personal_balance = {
            **personal_balance
        }

    else:

        personal_balance = {

            'user_id': current_user_id,

            'yearly_quota': ANNUAL_LEAVE_QUOTA,

            'earned_leave': 0,

            'extra_days': 0,

            'carry_forward': 0,

            'allowed': 0,

            'used': 0,

            'remaining': 0,

            'paid_days': 0,

            'sick_days': 0,

            'unpaid_days': 0,

            'leave_year_start': None,

            'leave_year_end': None

        }

    personal_balance['name'] = (
        f"{current_user.first_name or ''} "
        f"{current_user.last_name or ''}"
    ).strip() if current_user else ''

    personal_balance['start_date'] = (
        to_date(current_user.start_date).isoformat()
        if current_user and current_user.start_date
        else None
    )

    # =====================================
    # PENDING LEAVE APPROVALS (SUPER ADMIN ONLY)
    # =====================================

    pending_approvals = []

    if super_admin:
        pending_rows = LeaveRequests.objects.filter(
            status='pending'
        ).order_by('id').values(
            'id', 'user_id', 'leave_type', 'category',
            'date', 'from_date', 'to_date', 'total_days'
        )

        pending_user_ids = {row['user_id'] for row in pending_rows}
        pending_users = Users.objects.filter(id__in=pending_user_ids)
        pending_user_map = {user.id: user for user in pending_users}

        for row in pending_rows:
            employee = pending_user_map.get(row['user_id'])
            if not employee:
                continue

            pending_approvals.append({
                'id': row['id'],
                'user_id': row['user_id'],
                'name': f"{employee.first_name or ''} {employee.last_name or ''}".strip(),
                'leave_type': row['leave_type'],
                'category': row['category'],
                'date': to_date(row['date']).isoformat() if row['date'] else None,
                'from_date': to_date(row['from_date']).isoformat() if row['from_date'] else None,
                'to_date': to_date(row['to_date']).isoformat() if row['to_date'] else None,
                'total_days': float(row['total_days'] or 0),
                'status': 'pending',
            })

    # =====================================
    # FINAL RESPONSE
    # =====================================

    return JsonResponse({

        'status': True,

        'year': today.year,

        'is_super_admin': super_admin,

        'personal_balance': personal_balance,

        'team_balances': team_balances,

        'pending_approvals': pending_approvals

    })


# =====================================================
# APPROVE / DECLINE LEAVE (SUPER ADMIN ONLY)
# =====================================================

@login_required
@require_POST
@transaction.atomic
def decide_leave_request_api(request, leave_id):
    if not (getattr(request, "dashboard_granted", False) or is_super_admin(request.user.pk)):
        return JsonResponse({
            'status': False,
            'message': 'You do not have permission to approve or decline leave.'
        }, status=403)

    decision = request.POST.get('decision', '').strip().lower()
    if decision not in ('approved', 'declined'):
        return JsonResponse({
            'status': False,
            'message': 'Decision must be approved or declined.'
        }, status=400)

    leave = LeaveRequests.objects.select_for_update().filter(pk=leave_id).first()
    if not leave:
        return JsonResponse({'status': False, 'message': 'Leave request not found.'}, status=404)

    if (leave.status or '').lower() != 'pending':
        return JsonResponse({
            'status': False,
            'message': 'This request has already been processed.'
        }, status=409)

    leave.status = decision
    leave.save(update_fields=['status'])

    return JsonResponse({
        'status': True,
        'message': f'Leave request {decision} successfully.',
        'leave_id': leave.pk,
        'decision': decision
    })


@login_required
@require_POST
def submit_leave_request_api(request):
    try:
        user_id = request.user.pk

        # Validate logged-in employee
        employee = Users.objects.filter(
            id=user_id,
            active=1
        ).first()

        if not employee:
            return JsonResponse({
                'status': False,
                'message': 'Employee account not found.'
            }, status=403)

        category = request.POST.get(
            'category', ''
        ).strip().lower()

        duration = request.POST.get(
            'duration', 'full'
        ).strip().lower()

        session = request.POST.get(
            'session', ''
        ).strip().lower()

        reason = request.POST.get(
            'reason', ''
        ).strip()

        start_date_str = request.POST.get(
            'start_date', ''
        )

        end_date_str = request.POST.get(
            'end_date', ''
        )

        # Validate category
        if category not in ('paid', 'sick', 'unpaid'):
            return JsonResponse({
                'status': False,
                'message': 'Invalid leave category.'
            }, status=400)

        # Validate duration
        if duration not in ('full', 'half'):
            return JsonResponse({
                'status': False,
                'message': 'Invalid leave duration.'
            }, status=400)

        if len(reason) > 255:
            return JsonResponse({
                'status': False,
                'message': 'Reason must not exceed 255 characters.'
            }, status=400)

        # Validate dates
        try:
            start_date = date.fromisoformat(start_date_str)
            end_date = date.fromisoformat(end_date_str)
        except (ValueError, TypeError):
            return JsonResponse({
                'status': False,
                'message': 'Invalid leave dates.'
            }, status=400)

        if end_date < start_date:
            return JsonResponse({
                'status': False,
                'message': 'End date cannot be before start date.'
            }, status=400)

        if start_date < timezone.localdate():
            return JsonResponse({
                'status': False,
                'message': 'Past dates are not allowed.'
            }, status=400)

        # Half-day rules
        if duration == 'half':
            if start_date != end_date:
                return JsonResponse({
                    'status': False,
                    'message': (
                        'Half-day leave must be for '
                        'a single date.'
                    )
                }, status=400)

            if session not in ('morning', 'afternoon'):
                return JsonResponse({
                    'status': False,
                    'message': (
                        'Select Morning or Afternoon session.'
                    )
                }, status=400)

            total_days = 0.5
            day_mode = 'half'

        else:
            session = ''
            day_mode = 'full'

            # Calendar-day calculation.
            # Change if your policy excludes weekends/holidays.
            total_days = (
                end_date - start_date
            ).days + 1

        leave_type = (
            'single'
            if start_date == end_date
            else 'multi'
        )

        # Find overlapping pending or approved requests.
        # Exclude declined requests.
        overlap_query = (
            Q(
                leave_type='single',
                date__gte=start_date,
                date__lte=end_date
            )
            |
            Q(
                leave_type='multi',
                from_date__lte=end_date,
                to_date__gte=start_date
            )
        )

        with transaction.atomic():
            existing_requests = (
                LeaveRequests.objects
                .filter(
                    user_id=user_id,
                    status__in=['pending', 'approved']
                )
                .filter(overlap_query)
            )

            for existing in existing_requests:
                existing_mode = (
                    existing.day_mode or 'full'
                ).lower()

                existing_session = (
                    existing.session or ''
                ).lower()

                # Two different half-day sessions on
                # the same date do not conflict.
                if (
                    duration == 'half'
                    and existing_mode == 'half'
                    and existing_session in (
                        'morning', 'afternoon'
                    )
                    and existing_session != session
                ):
                    continue

                return JsonResponse({
                    'status': False,
                    'message': (
                        'A pending or approved leave request '
                        'already overlaps these dates.'
                    )
                }, status=400)

            create_data = {
                'user_id': user_id,
                'leave_type': leave_type,
                'category': category,
                'total_days': float(total_days),
                'day_mode': day_mode,
                'session': (
                    session if duration == 'half' else None
                ),
                'reason': reason,
                'status': 'pending',
                'created_at': timezone.now()
            }

            if leave_type == 'single':
                create_data['date'] = start_date
            else:
                create_data['from_date'] = start_date
                create_data['to_date'] = end_date

            leave = LeaveRequests.objects.create(
                **create_data
            )

        return JsonResponse({
            'status': True,
            'message': (
                'Leave request submitted successfully.'
            ),
            'leave_id': leave.pk,
            'request_status': 'pending',
            'total_days': total_days,
            'session': session
        }, status=201)

    except Exception:
        import logging
        logging.getLogger(__name__).exception(
            'Failed to submit leave request'
        )

        return JsonResponse({
            'status': False,
            'message': 'Unable to submit leave request.'
        }, status=500)
    

@login_required
def time_off_calendar_api(request):

    current_user_id = request.user.pk
    super_admin = is_super_admin(current_user_id) or 'timeoff_approve' in getattr(request, 'dashboard_permissions', ())

    try:
        year = int(
            request.GET.get('year', timezone.localdate().year)
        )
        month = int(
            request.GET.get('month', timezone.localdate().month)
        )

        if not (1 <= year <= 9999 and 1 <= month <= 12):
            raise ValueError()

    except (TypeError, ValueError):
        return JsonResponse({
            'status': False,
            'message': 'Invalid year or month.'
        }, status=400)

    month_start = date(year, month, 1)
    month_end = date(
        year, month, monthrange(year, month)[1]
    )

    if super_admin:
        users = list(
            Users.objects.filter(
                user_type=0,
                active=1
            )
        )
    else:
        users = list(
            Users.objects.filter(
                id=current_user_id
            )
        )

    user_map = {
        user.id: user
        for user in users
    }

    user_ids = list(user_map.keys())

    leave_requests = LeaveRequests.objects.filter(
        user_id__in=user_ids,
        status='approved'
    ).filter(
        Q(
            leave_type='single',
            date__gte=month_start,
            date__lte=month_end
        )
        |
        Q(
            leave_type='multi',
            from_date__lte=month_end,
            to_date__gte=month_start
        )
    ).order_by('user_id', 'date', 'from_date')

    calendar_events = []

    for leave in leave_requests:

        employee = user_map.get(leave.user_id)

        if not employee:
            continue

        name = (
            f"{employee.first_name or ''} "
            f"{employee.last_name or ''}"
        ).strip()

        day_mode = (leave.day_mode or 'full').lower()
        session = (leave.session or '').lower()
        category = (leave.category or 'paid').lower()

        if leave.leave_type == 'single':
            start = leave.date
            end = leave.date
        else:
            start = leave.from_date
            end = leave.to_date

        if not start or not end or end < start:
            continue

        current = max(start, month_start)
        last = min(end, month_end)

        while current <= last:

            calendar_events.append({
                'id': leave.pk,
                'user_id': employee.id,
                'name': name,
                'date': current.isoformat(),
                'category': category,
                'day_mode': day_mode,
                'session': session,
                'total_days': leave.total_days
            })

            current += timedelta(days=1)

    employees = [
        {
            'user_id': user.id,
            'name': (
                f"{user.first_name or ''} "
                f"{user.last_name or ''}"
            ).strip()
        }
        for user in users
    ]

    return JsonResponse({
        'status': True,
        'year': year,
        'month': month,
        'is_super_admin': super_admin,
        'employees': employees,
        'events': calendar_events
    })   
