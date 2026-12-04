from django.http import JsonResponse

from .models import MasterAdminPermission, MasterAdminTeamRole


ROLE_FIELDS = {'ADMIN': 'admin', 'DEVELOPER': 'developer'}
ROLE_LABELS = {'SUPER_ADMIN': 'Super Admin', 'ADMIN': 'Admin', 'DEVELOPER': 'Developer'}


def dashboard_access(user):
    if getattr(user, 'user_type', None) != 0:
        return None, set()
    role = MasterAdminTeamRole.objects.filter(
        user_id=user.pk, is_active=True,
    ).values_list('role', flat=True).first()
    field = ROLE_FIELDS.get(role)
    permissions = set(MasterAdminPermission.objects.filter(
        **{field: True},
    ).values_list('permission_key', flat=True)) if field else set()
    return role, permissions


PAGE_PERMISSIONS = {
    'dashboard': ('dashboard_view',),
    'taskmanager': ('task_view_own', 'task_view_all'),
    'teamaccounts': ('team_accounts_view',),
    'accesspermissions': ('permissions_view',),
    'devreport': ('development_report_own', 'development_report_team'),
    'summary': ('summary_team_stats',),
    'weeklymeeting': ('weekly_meeting',),
    'timeoff': ('timeoff_request', 'timeoff_approve'),
    'livehelp': ('live_help',),
    'accountlist': ('accounts_view',),
    'accounteditor': ('accounts_view',),
    'revenuereports': ('billing_view',),
    'userslist': ('platform_users_view',),
    'wikilist': ('wiki_view',),
    'programs': ('programs_view',),
    'notificationlist': ('notifications_manage',),
    'notificationeditor': ('notifications_manage',),
    'suggestions': ('suggestions_view',),
    **dict.fromkeys(
        ('myinbox', 'prospects', 'salescalendar', 'sentemails', 'traininglibrary',
         'offertemplates', 'autoemail', 'feedcomposer', 'journey', 'ads', 'referralcodes',
         'videolibrary', 'campaignhistory', 'marketingteam', 'revenueideas'),
        ('marketing_view',),
    ),
}


ENDPOINT_PERMISSIONS = {
    'attendance_clock_in': ('dashboard_view',),
    'attendance_clock_out': ('dashboard_view',),
    'team_accounts_list': ('team_accounts_view',),
    'search_team_users': ('team_accounts_edit',),
    'add_team_member': ('team_accounts_edit',),
    'team_account_managers': ('team_accounts_edit',),
    'permissions_list': ('permissions_view',),
    'permissions_save': (),
    'taskmanager:development_report_api': PAGE_PERMISSIONS['devreport'],
    'taskmanager:summary_api': PAGE_PERMISSIONS['summary'],
    'taskmanager:today_activity': ('dashboard_view',),
    'taskmanager:search_team_members': ('task_create_general', 'task_create_ticket'),
    'taskmanager:delete_task': ('task_delete_restore',),
    'time_off_dashboard_api': PAGE_PERMISSIONS['timeoff'],
    'time_off_calendar': PAGE_PERMISSIONS['timeoff'],
    'submit_leave_request': ('timeoff_request',),
    'decide_leave_request': ('timeoff_approve',),
    'support_inbox': ('live_help',),
    'support_inbox_thread': ('live_help',),
    'accounts_dashboard': PAGE_PERMISSIONS['accountlist'],
    'account_detail': PAGE_PERMISSIONS['accountlist'],
    'view_account': PAGE_PERMISSIONS['accountlist'],
    'revenue_report_api': PAGE_PERMISSIONS['revenuereports'],
    'revenue_renewals_csv': PAGE_PERMISSIONS['revenuereports'],
    'users_directory_api': PAGE_PERMISSIONS['userslist'],
    'wiki_articles': PAGE_PERMISSIONS['wikilist'],
    'suggestions_list': PAGE_PERMISSIONS['suggestions'],
    'suggestion_status': (),
    'advanced_program_list': PAGE_PERMISSIONS['programs'],
    'advanced_program_options': (),
    'advanced_program_copy': (),
    'advanced_program_status': (),
    'notification_rules': ('notifications_manage',),
    'notification_rule_detail': ('notifications_manage',),
    'create_wiki': (),
    'add_user_api': (),
    'create_account_api': (),
    'save_master_pricing': ('manual_price_override',),
    'edit_account': (),
    'account_owners_api': (),
    'account_regions_api': (),
    'account_partners_api': (),
    'partner_agreement': (),
    'account_health_api': (),
    'account_health_locations_api': (),
}

for name in ('my_tasks', 'task_detail', 'task_manager_list', 'current_tracking', 'tracking_action',
             'task_workspace_detail', 'add_task_comment', 'update_task_status'):
    ENDPOINT_PERMISSIONS[f'taskmanager:{name}'] = PAGE_PERMISSIONS['taskmanager']

for name in ('weekly_meetings_api', 'weekly_meeting_detail_api', 'weekly_meeting_users_api',
             'create_weekly_meeting_api', 'create_meeting_topic_api'):
    ENDPOINT_PERMISSIONS[f'taskmanager:{name}'] = PAGE_PERMISSIONS['weeklymeeting']


class DashboardPermissionMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        return self.get_response(request)

    def process_view(self, request, view, view_args, view_kwargs):
        name = request.resolver_match.view_name
        if not request.user.is_authenticated:
            return None
        if name == 'taskmanager:create_item':
            required = ('task_create_ticket',) if request.POST.get('category', '').strip().lower() == 'ticket' else ('task_create_general',)
        elif name == 'wiki_categories':
            required = PAGE_PERMISSIONS['wikilist'] if request.method == 'GET' else ()
        elif name in ENDPOINT_PERMISSIONS:
            required = ENDPOINT_PERMISSIONS[name]
        else:
            return None

        role, permissions = dashboard_access(request.user)
        if role == 'SUPER_ADMIN' or permissions.intersection(required):
            request.dashboard_granted = True
            request.dashboard_role = role
            request.dashboard_permissions = permissions
            return None
        return JsonResponse({'status': False, 'error': 'Permission denied.', 'message': 'Permission denied.'}, status=403)
