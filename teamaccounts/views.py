
from datetime import datetime
from django.contrib.auth.decorators import login_required
from django.db.models import Q
from django.http import JsonResponse
from django.utils import timezone
from django.views.decorators.http import require_GET,require_POST

from legacydb.models import Users
from .models import MasterAdminTeamRole,MasterAdminPermission
from django.db import transaction

from django.core.validators import validate_email
from django.core.exceptions import ValidationError
from django.db import transaction, IntegrityError

from datetime import date


import json
import time
import secrets
import bcrypt


@login_required
@require_GET
def team_accounts_list(request):

    # -------------------------------------------------
    # 1. Read filters
    # -------------------------------------------------
    search = request.GET.get('search', '').strip()
    role = request.GET.get('role', '').strip().upper()
    status = request.GET.get('status', 'all').strip().lower()

    # -------------------------------------------------
    # 2. Base queryset
    # -------------------------------------------------
    queryset = MasterAdminTeamRole.objects.all()

    # Role filter
    valid_roles = [
        'SUPER_ADMIN',
        'ADMIN',
        'DEVELOPER'
    ]

    if role:
        if role not in valid_roles:
            return JsonResponse({
                'status': False,
                'message': 'Invalid role.'
            }, status=400)

        queryset = queryset.filter(role=role)

    # Status filter
    if status == 'active':
        queryset = queryset.filter(is_active=True)

    elif status == 'inactive':
        queryset = queryset.filter(is_active=False)

    elif status != 'all':
        return JsonResponse({
            'status': False,
            'message': 'Invalid status filter.'
        }, status=400)

    # -------------------------------------------------
    # 3. Search members
    # -------------------------------------------------
    if search:
        matching_users = Users.objects.filter(
            Q(first_name__icontains=search) |
            Q(last_name__icontains=search) |
            Q(email__icontains=search)
        ).values_list('id', flat=True)

        queryset = queryset.filter(
            user_id__in=matching_users
        )

    # -------------------------------------------------
    # 4. Summary counts
    #    Independent of table search and filters
    # -------------------------------------------------
    active_members = MasterAdminTeamRole.objects.filter(
        is_active=True
    )

    super_admin_count = active_members.filter(
        role='SUPER_ADMIN'
    ).count()

    admin_count = active_members.filter(
        role='ADMIN'
    ).count()

    developer_count = active_members.filter(
        role='DEVELOPER'
    ).count()

    # -------------------------------------------------
    # 5. Pagination
    # -------------------------------------------------
    try:
        page = max(int(request.GET.get('page', 1)), 1)

        page_size = int(
            request.GET.get('page_size', 25)
        )

        page_size = min(max(page_size, 1), 100)

    except (ValueError, TypeError):
        return JsonResponse({
            'status': False,
            'message': 'Invalid pagination values.'
        }, status=400)

    total_records = queryset.count()

    total_pages = (
        (total_records + page_size - 1) // page_size
    )

    team_members = list(
        queryset.order_by('role', 'user_id')[
            (page - 1) * page_size:
            page * page_size
        ]
    )

    # -------------------------------------------------
    # 6. Fetch user IDs and reporting manager IDs
    # -------------------------------------------------
    user_ids = set()

    for member in team_members:
        user_ids.add(member.user_id)

        if member.reports_to:
            user_ids.add(member.reports_to)

    users = Users.objects.filter(
        id__in=user_ids
    ).values(
        'id',
        'first_name',
        'last_name',
        'email',
        'last_login'
    )

    user_map = {
        user['id']: user
        for user in users
    }

    # -------------------------------------------------
    # 7. Active today calculation
    #    Based on last_login Unix timestamp
    # -------------------------------------------------
    local_now = timezone.localtime()

    start_of_day = local_now.replace(
        hour=0,
        minute=0,
        second=0,
        microsecond=0
    )

    start_timestamp = int(start_of_day.timestamp())

    active_today_count = Users.objects.filter(
        id__in=active_members.values_list(
            'user_id',
            flat=True
        ),
        last_login__gte=start_timestamp
    ).count()

    # -------------------------------------------------
    # 8. Prepare team records
    # -------------------------------------------------
    role_labels = {
        'SUPER_ADMIN': 'Super Admin',
        'ADMIN': 'Admin',
        'DEVELOPER': 'Developer',
    }

    team_data = []

    for member in team_members:

        user = user_map.get(member.user_id, {})

        first_name = user.get('first_name') or ''
        last_name = user.get('last_name') or ''

        full_name = (
            member.display_name or
            f'{first_name} {last_name}'.strip()
        )

        manager = user_map.get(
            member.reports_to, {}
        )

        manager_name = (
            f"{manager.get('first_name') or ''} "
            f"{manager.get('last_name') or ''}"
        ).strip()

        last_login = user.get('last_login')

        last_login_display = None

        if last_login:
            try:
                last_login_display = datetime.fromtimestamp(
                    int(last_login),
                    tz=timezone.get_current_timezone()
                ).strftime('%d-%m-%Y %H:%M')
            except (ValueError, TypeError, OverflowError):
                last_login_display = None

        team_data.append({
            'id': member.id,
            'user_id': member.user_id,

            'name': full_name or 'Unknown',
            'email': user.get('email') or '',

            'role': member.role,
            'role_label': role_labels.get(
                member.role,
                member.role
            ),

            'reports_to': member.reports_to,
            'reports_to_name': manager_name or '—',

            'last_login': last_login_display,

            'is_active': member.is_active,
            'status_label': (
                'Active' if member.is_active else 'Inactive'
            ),
        })

    # -------------------------------------------------
    # 9. Response
    # -------------------------------------------------
    return JsonResponse({
        'status': True,

        'summary': {
            'super_admins': super_admin_count,
            'admins': admin_count,
            'developers': developer_count,
            'active_today': active_today_count,
        },

        'team_members': team_data,

        'pagination': {
            'current_page': page,
            'page_size': page_size,
            'total_records': total_records,
            'total_pages': total_pages,
            'has_next': page < total_pages,
            'has_previous': page > 1,
        }
    })


@login_required
@require_GET
def search_team_users(request):
    search = request.GET.get('q', '').strip()

    users = Users.objects.filter(
        user_type=0,
        active__gt=0
    )

    if search:
        users = users.filter(
            Q(first_name__icontains=search) |
            Q(last_name__icontains=search) |
            Q(email__icontains=search) |
            Q(username__icontains=search)
        )

    users = users.order_by(
        'first_name',
        'last_name'
    )[:20]

    results = []

    for user in users:
        results.append({
            'id': user.pk,
            'name': f'{user.first_name} {user.last_name}'.strip(),
            'email': user.email,
            'user_type': getattr(user, 'user_type', None),
        })

    return JsonResponse({
        'status': True,
        'results': results
    })


@login_required
@require_POST
def add_team_member(request):

    # -----------------------------------------
    # 1. Read form data
    # -----------------------------------------
    try:
        if request.content_type == 'application/json':
            payload = json.loads(request.body or '{}')
        else:
            payload = request.POST

        first_name = str(payload.get('first_name', '')).strip()
        last_name = str(payload.get('last_name', '')).strip()
        email = str(payload.get('email', '')).strip().lower()
        phone = str(payload.get('phone', '')).strip()

        dob_value = payload.get('dob') or None

        role = str(payload.get('role', '')).upper()
        display_name = str(payload.get('display_name') or '').strip()

        reports_to_value = payload.get('reports_to')
        reports_to = int(reports_to_value) if reports_to_value else None

    except (ValueError, TypeError, json.JSONDecodeError):
        return JsonResponse({
            'status': False,
            'message': 'Invalid form data.'
        }, status=400)

    # -----------------------------------------
    # 2. Validate required fields
    # -----------------------------------------
    if not first_name or not last_name or not email:
        return JsonResponse({
            'status': False,
            'message': 'First name, last name and email are required.'
        }, status=400)

    try:
        validate_email(email)
    except ValidationError:
        return JsonResponse({
            'status': False,
            'message': 'Please enter a valid email address.'
        }, status=400)

    if len(first_name) > 500 or len(last_name) > 50:
        return JsonResponse({
            'status': False,
            'message': 'First name or last name is too long.'
        }, status=400)

    if len(email) > 100 or len(phone) > 250:
        return JsonResponse({
            'status': False,
            'message': 'Email or phone number is too long.'
        }, status=400)

    if len(display_name) > 150:
        return JsonResponse({
            'status': False,
            'message': 'Display name cannot exceed 150 characters.'
        }, status=400)

    # -----------------------------------------
    # 3. Validate date of birth
    # -----------------------------------------
    dob = None

    if dob_value:
        try:
            dob = date.fromisoformat(str(dob_value))
        except ValueError:
            return JsonResponse({
                'status': False,
                'message': 'Invalid date of birth.'
            }, status=400)

    # -----------------------------------------
    # 4. Validate role
    # -----------------------------------------
    valid_roles = ['SUPER_ADMIN', 'ADMIN', 'DEVELOPER']

    if role not in valid_roles:
        return JsonResponse({
            'status': False,
            'message': 'Please select a valid role.'
        }, status=400)

    if getattr(request, 'dashboard_role', 'SUPER_ADMIN') != 'SUPER_ADMIN' and role != 'DEVELOPER':
        return JsonResponse({'status': False, 'message': 'Only Super Admin can add an Admin or Super Admin.'}, status=403)

    # -----------------------------------------
    # 5. Validate reporting manager
    # -----------------------------------------
    manager = None

    if reports_to:
        manager = MasterAdminTeamRole.objects.filter(
            user_id=reports_to,
            role='SUPER_ADMIN',
            is_active=True
        ).first()

        if not manager:
            return JsonResponse({
                'status': False,
                'message': 'Please select an active Super Admin.'
            }, status=400)

    if role in ['ADMIN', 'DEVELOPER'] and not manager:
        return JsonResponse({
            'status': False,
            'message': 'Please select a Super Admin as reporting manager.'
        }, status=400)

    # -----------------------------------------
    # 6. Check duplicate email
    # -----------------------------------------
    if Users.objects.filter(email__iexact=email).exists():
        return JsonResponse({
            'status': False,
            'message': 'A user with this email already exists.'
        }, status=400)

    # -----------------------------------------
    # 7. Generate temporary password
    # -----------------------------------------
    temporary_password = secrets.token_urlsafe(12)

    # Python bcrypt generates $2b$.
    # Convert prefix to $2y$ for compatibility
    # with the existing CodeIgniter bcrypt format.
    password_hash = bcrypt.hashpw(
        temporary_password.encode('utf-8'),
        bcrypt.gensalt(rounds=12)
    ).decode('utf-8').replace('$2b$', '$2y$', 1)

    # -----------------------------------------
    # 8. Get user's IP address
    # -----------------------------------------
    ip_address = request.META.get('REMOTE_ADDR', '0.0.0.0')

    # Legacy column supports only 15 characters.
    if len(ip_address) > 15:
        ip_address = '0.0.0.0'

    # -----------------------------------------
    # 9. Create user and team role together
    # -----------------------------------------
    try:
        with transaction.atomic():

            # Create user in existing users table
            new_user = Users.objects.create(
                first_name=first_name,
                last_name=last_name,
                email=email,
                username=email,
                phone=phone,
                dob=dob,

                # Team user
                user_type=0,

                # Password
                password=password_hash,
                salt=None,

                # Existing CodeIgniter defaults
                ip_address=ip_address,
                created_on=int(time.time()),
                active=1,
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
                permission='',
                adv_lastquiz=0,

                # Other required legacy fields
                dev_password='',
                ori_prog_session=0,
                mail_check=1,
                notification=1,
                is_trial=0,

                # Existing account defaults
                notify_jd=1,
                both_access='NO',

                created_by=request.user.pk
            )

            # Automatically generated user ID
            new_user_id = new_user.id

            # Create team role
            member = MasterAdminTeamRole.objects.create(
                user_id=new_user_id,
                role=role,
                display_name=display_name or None,
                reports_to=reports_to,
                is_active=True,
                created_by=request.user.pk,
                created_at=timezone.now(),
                updated_at=None
            )

        return JsonResponse({
            'status': True,
            'message': 'Team member added successfully.',
            'user_id': new_user_id,
            'member_id': member.id,
            'temporary_password': temporary_password
        })

    except IntegrityError:
        return JsonResponse({
            'status': False,
            'message': 'Email or username already exists.'
        }, status=400)

    except Exception:
        # Log the actual exception server-side.
        import logging
        logging.getLogger(__name__).exception(
            'Unable to create team member'
        )

        return JsonResponse({
            'status': False,
            'message': 'Unable to create team member. Please check server logs.'
        }, status=500)

@login_required
@require_GET
def team_account_managers(request):
    role = request.GET.get('role', '').upper()

    if role not in ['SUPER_ADMIN', 'ADMIN', 'DEVELOPER']:
        return JsonResponse({
            'status': False,
            'message': 'Invalid role',
            'managers': []
        }, status=400)

    # All non-top-level team members report to an active Super Admin.
    managers = MasterAdminTeamRole.objects.filter(
        role='SUPER_ADMIN',
        is_active=True
    ).order_by('user_id')

    users = Users.objects.filter(
        id__in=managers.values_list('user_id', flat=True)
    ).values('id', 'first_name', 'last_name', 'email')

    user_map = {u['id']: u for u in users}

    results = []

    for manager in managers:
        user = user_map.get(manager.user_id, {})

        name = (
            manager.display_name
            or f"{user.get('first_name', '')} {user.get('last_name', '')}".strip()
        )

        results.append({
            'id': manager.user_id,
            'name': name,
            'email': user.get('email', '')
        })

    return JsonResponse({
        'status': True,
        'managers': results
    })

def get_master_admin_role(user_id):
    return MasterAdminTeamRole.objects.filter(
        user_id=user_id,
        is_active=True
    ).first()


def has_permission(user_id, permission_key):
    team_role = get_master_admin_role(user_id)

    if not team_role:
        return False

    if team_role.role == 'SUPER_ADMIN':
        return True

    permission = MasterAdminPermission.objects.filter(
        permission_key=permission_key
    ).first()

    if not permission:
        return False

    if team_role.role == 'ADMIN':
        return permission.admin

    if team_role.role == 'DEVELOPER':
        return permission.developer

    return False

@login_required
@require_GET
def permissions_list(request):

    user_id = request.user.pk
    team_role = get_master_admin_role(user_id)

    if not team_role:
        return JsonResponse({
            'status': False,
            'message': 'Access denied.'
        }, status=403)

    if not has_permission(user_id, 'permissions_view'):
        return JsonResponse({
            'status': False,
            'message': 'You do not have permission to view this page.'
        }, status=403)

    permissions = MasterAdminPermission.objects.all().values(
        'permission_key',
        'category',
        'label',
        'super_admin',
        'admin',
        'developer',
        'sort_order'
    ).order_by('sort_order')

    return JsonResponse({
        'status': True,
        'can_edit': team_role.role == 'SUPER_ADMIN',
        'permissions': list(permissions)
    })

@login_required
@require_POST
def permissions_save(request):

    team_role = get_master_admin_role(request.user.pk)

    if not team_role or team_role.role != 'SUPER_ADMIN':
        return JsonResponse({
            'status': False,
            'message': 'Only Super Admin can change permissions.'
        }, status=403)

    try:
        payload = json.loads(request.body or '{}')
        updates = payload.get('permissions', [])

        if not isinstance(updates, list) or not updates:
            return JsonResponse({
                'status': False,
                'message': 'No permission changes received.'
            }, status=400)

        with transaction.atomic():

            for item in updates:

                if not isinstance(item, dict):
                    raise ValueError('Invalid permission data.')

                permission_key = item.get('permission_key')

                if not permission_key:
                    raise ValueError('Permission key is required.')

                if 'admin' not in item or 'developer' not in item:
                    raise ValueError('Admin and Developer values are required.')

                if item['admin'] not in (True, False, 0, 1):
                    raise ValueError('Invalid Admin permission value.')

                if item['developer'] not in (True, False, 0, 1):
                    raise ValueError('Invalid Developer permission value.')

                permission = MasterAdminPermission.objects.select_for_update().get(
                    permission_key=permission_key
                )

                permission.admin = bool(item['admin'])
                permission.developer = bool(item['developer'])
                permission.updated_by = request.user.pk
                permission.updated_at = timezone.now()

                # Super Admin access is never changed by this API.
                permission.super_admin = True

                permission.save(update_fields=[
                    'admin',
                    'developer',
                    'super_admin',
                    'updated_by',
                    'updated_at'
                ])

        return JsonResponse({
            'status': True,
            'message': 'Permissions saved successfully.'
        })

    except MasterAdminPermission.DoesNotExist:
        return JsonResponse({
            'status': False,
            'message': 'Invalid permission key.'
        }, status=400)

    except (ValueError, TypeError, json.JSONDecodeError) as e:
        return JsonResponse({
            'status': False,
            'message': str(e)
        }, status=400)

    except Exception:
        return JsonResponse({
            'status': False,
            'message': 'Unable to save permissions.'
        }, status=500)