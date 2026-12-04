from datetime import timedelta

from django.contrib.auth.decorators import login_required
from django.db.models import Count, Q
from django.db.models.functions import Lower
from django.http import HttpResponseForbidden
from django.shortcuts import render, redirect
from django.utils import timezone

from accounts.region_views import regions_with_defaults
from legacydb.models import AccountOwner, AccountPartner, CompanyExtraFeature, CompanyFeatures, CompanyIntegration, Users
from .models import SupportConversation
from .notification_views import RECIPIENTS as NOTIFICATION_RECIPIENTS
from teamaccounts.dashboard_access import PAGE_PERMISSIONS, ROLE_LABELS, dashboard_access
from teamaccounts.models import MasterAdminTeamRole
from .pricing import current_pricing, serialized_pricing
from accounts.models import UserLoginLog
from accounts.models import Attendance
from django.db.models import Sum
from accounts.querysets import get_active_users
from accounts.querysets import (
    get_active_users_today_count,
    get_live_users_count,
    get_active_locations_count,
    get_active_countries_count,
    get_sessions_count,
)

# Keep this function because dashboard/urls.py uses it
def index(request):
    return redirect('superadmin_dashboard')


@login_required(login_url='/accounts/login/')
def superadmin_dashboard(request, suggestions_context=None):

    role, permissions = dashboard_access(request.user)
    if role not in ROLE_LABELS or (role != 'SUPER_ADMIN' and 'dashboard_view' not in permissions):
        return HttpResponseForbidden(
            "You do not have permission to access this page."
        )

    user_stats = Users.objects.aggregate(
        total_users=Count('id'),
        active_users=Count('id', filter=Q(active=1)),
        inactive_users=Count('id', filter=Q(active=0))
    )

    cutoff = timezone.now() - timedelta(minutes=5)

    online_user_ids = set(
        UserLoginLog.objects.filter(
            status='active',
            last_activity_at__gte=cutoff
        ).values_list('user_id', flat=True).distinct()
    )


    team_users = Users.objects.filter(
    active=1,
    user_type=0
).values(
    'id',
    'first_name',
    'last_name',
    'email',
    'user_type'
).order_by('first_name')

    roles_by_user = dict(MasterAdminTeamRole.objects.filter(is_active=True).values_list('user_id', 'role'))
    team_today = []

    for user in team_users:

        first_name = user.get('first_name') or ''
        last_name = user.get('last_name') or ''

        full_name = f"{first_name} {last_name}".strip()

        team_today.append({
            'id': user['id'],
            'name': full_name or user.get('email') or 'Unnamed User',
            'role': ROLE_LABELS.get(roles_by_user.get(user['id']), 'Team member'),
            'initials': (
                (first_name[:1] + last_name[:1]).upper()
                if first_name or last_name else 'U'
            ),
            'is_online': user['id'] in online_user_ids,
        })

    active_attendance = Attendance.objects.filter(
        user_id=request.user.pk,
        status='active'
    ).order_by('-clock_in').first()

    attendance_data = None

    if active_attendance:
        attendance_data = {
            'is_clocked_in': True,
            'clock_in': active_attendance.clock_in.isoformat(),
        }
    else:
        attendance_data = {
            'is_clocked_in': False,
            'clock_in': None,
        }

    today = timezone.localdate()

    # Total completed attendance time for today
    completed_seconds = Attendance.objects.filter(
        user_id=request.user.pk,
        clock_in__date=today,
        status='completed'
    ).aggregate(
        total=Sum('total_seconds')
    )['total'] or 0

    # Check whether the user is currently clocked in
    active_attendance = Attendance.objects.filter(
        user_id=request.user.pk,
        clock_in__date=today,
        status='active'
    ).order_by('-clock_in').first()

    # Add current running session time
    active_seconds = 0

    if active_attendance:
        active_seconds = max(
            0,
            int((timezone.now() - active_attendance.clock_in).total_seconds())
        )

    today_total_seconds = completed_seconds + active_seconds

    first_name = request.user.first_name or ''
    last_name = request.user.last_name or ''

    activeUsers = get_active_users()
    total_active_users_today = get_active_users_today_count()
    total_live_users = get_live_users_count()

    context = {
        'user_stats': user_stats,
        'team_today': team_today,
        'online_count': sum(
            1 for user in team_today if user['is_online']
        ),
        'total_active_users': activeUsers.count(),
        'total_active_users_today':total_active_users_today,
        'total_live_users':total_live_users,
        'total_active_locations': get_active_locations_count(),
        'total_active_countries': get_active_countries_count(),
        'get_sessions_count' : get_sessions_count(),
        # Dynamic header
        'header_user_name': f'{first_name} {last_name}'.strip(),
        'header_user_first_name': first_name or 'User',
        'header_user_initials': (
            (first_name[:1] + last_name[:1]).upper()
            if first_name or last_name else 'U'
        ),
        'header_user_role': ROLE_LABELS[role],
        'attendance_data': attendance_data,
        'today_total_seconds': today_total_seconds,
        # 'header_user_image': request.user.user_img,
    }

    context['dashboard_super_admin'] = role == 'SUPER_ADMIN'
    context['dashboard_role_label'] = ROLE_LABELS[role]
    context['dashboard_permissions'] = permissions
    context['dashboard_permission_keys'] = sorted(permissions)
    context['notification_recipients'] = NOTIFICATION_RECIPIENTS
    context['dashboard_pages'] = [page for page, keys in PAGE_PERMISSIONS.items() if permissions.intersection(keys)]
    context['account_pricing_data'] = {}
    if role == 'SUPER_ADMIN':
        context['account_owners'] = AccountOwner.objects.order_by('first_name', 'last_name')
        context['account_regions'] = regions_with_defaults()
        context['account_partners'] = AccountPartner.objects.order_by('first_name', 'last_name')
        pricing = current_pricing()
        context['account_pricing'] = pricing
        context['account_pricing_data'] = serialized_pricing(pricing)
        context['account_integrations'] = CompanyIntegration.objects.order_by('title')
        live_training_titles = ('train the trainer', 'management development program', 'future leaders program')
        extras = CompanyExtraFeature.objects.order_by('title').annotate(normalized_title=Lower('title'))
        context['account_live_training'] = extras.filter(normalized_title__in=live_training_titles)
        context['account_extras'] = extras.exclude(normalized_title__in=live_training_titles)
        context['account_brand_features'] = CompanyFeatures.objects.order_by('title').values('id', 'title')
    if role == 'SUPER_ADMIN' or 'live_help' in permissions:
        context['unresolved_live_help_count'] = SupportConversation.objects.filter(resolved=False).count()
    if suggestions_context is not None:
        context.update(suggestions_context, show_suggestions=True)
    return render(
        request,
        'dashboard/superadmin.html',
        context
    )