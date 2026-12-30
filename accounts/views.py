from legacydb.models import Locations
import uuid
from django.shortcuts import render, redirect
from django.urls import Resolver404, resolve, reverse
from django.contrib.auth import authenticate, login, logout
from django.contrib import messages
from django.views.decorators.http import require_http_methods
from accounts.models import AccountContact, UserLoginLog
from django.contrib.auth.decorators import login_required
from django.http import HttpResponseForbidden, JsonResponse
from django.views.decorators.http import require_POST,require_GET
from django.db import IntegrityError, transaction
from django.utils import timezone
from accounts.models import Attendance
from taskmanager.models import DevelopmentTaskTracking
from taskmanager.models import DevelopmentActivityLog, DevelopmentTaskTracking
from datetime import datetime, timedelta
from accounts.querysets import get_active_users
from django.db.models import Q

from collections import defaultdict
from decimal import Decimal, InvalidOperation
from django.core.paginator import Paginator

from legacydb.models import (
    Accounts,
    BrandsData,
    LocationAssignBrands,
    CompanyLavel,
    Development,
    CompanyIntegration,
    CompanyExtraFeature,
    AssignCompanyIntegrationToAccount,
    AssignCompanyExtraToAccount,
)

from teamaccounts.models import MasterAdminTeamRole


@require_http_methods(["GET", "POST"])
def superadmin_login(request, academy_only=False):
    verification_next = request.GET.get("next", "")
    if verification_next.startswith("/") and not verification_next.startswith("//"):
        try:
            if resolve(verification_next).url_name not in {"done_ui_verify", "done_ui_live_attendance", "done_ui_live_assessment"}:
                verification_next = ""
        except Resolver404:
            verification_next = ""
    else:
        verification_next = ""

    if request.user.is_authenticated:
        if request.user.is_active:
            if academy_only and request.user.user_type == 0:
                return HttpResponseForbidden("You do not have access to the DONE academy.")
            if request.user.user_type == 0:
                return redirect("superadmin_dashboard")
            return redirect(verification_next or "done_ui")
        logout(request)

    if request.method == "POST":

        identity = request.POST.get("identity", "").strip()
        password = request.POST.get("password", "")

        user = authenticate(
            request,
            username=identity,
            password=password
        )

        if user is not None:
            if academy_only and user.user_type == 0:
                messages.error(request, "You do not have access to the DONE academy.")
                return redirect("superadmin_login")

            # Login user
            login(request, user)

            # Generate unique tracking token
            tracking_token = uuid.uuid4().hex

            # Store token in signed-cookie session
            request.session['login_tracking_token'] = tracking_token

            # Current timestamp
            now = timezone.now()

            # Record login
            UserLoginLog.objects.create(
                user_id=user.pk,
                login_at=now,
                last_activity_at=now,
                ip_address=get_client_ip(request),
                user_agent=request.META.get('HTTP_USER_AGENT', ''),
                session_key=tracking_token,
                status='active',
                created_at=now
            )

            if user.user_type == 0:
                return redirect("superadmin_dashboard")
            return redirect(verification_next or reverse("done_ui") + "#home")

        messages.error(
            request,
            "Invalid username/email or password."
        )

    return render(request, "accounts/login.html")


def superadmin_logout(request):

    if request.user.is_authenticated:

        tracking_token = request.session.get('login_tracking_token')

        if tracking_token:
            now = timezone.now()

            UserLoginLog.objects.filter(
                user_id=request.user.pk,
                session_key=tracking_token,
                status='active'
            ).update(
                logout_at=now,
                last_activity_at=now,
                status='logged_out'
            )

    logout(request)

    return redirect('superadmin_login')

def get_client_ip(request):
    return request.META.get('REMOTE_ADDR')



@login_required(login_url='/accounts/login/')
@require_POST
def attendance_clock_in(request):

    now = timezone.now()

    try:
        with transaction.atomic():

            existing = Attendance.objects.filter(
                user_id=request.user.pk,
                status='active'
            ).first()

            if existing:
                return JsonResponse({
                    'success': False,
                    'message': 'You are already clocked in.',
                    'clock_in': existing.clock_in.isoformat()
                }, status=409)

            attendance = Attendance.objects.create(
                user_id=request.user.pk,
                clock_in=now,
                status='active',
                total_seconds=0,
                created_at=now,
                updated_at=now
            )

        return JsonResponse({
            'success': True,
            'message': 'Clocked in successfully.',
            'attendance_id': attendance.id,
            'clock_in': attendance.clock_in.isoformat()
        })

    except IntegrityError:

        return JsonResponse({
            'success': False,
            'message': 'An active attendance session already exists.'
        }, status=409)

@login_required(login_url='/accounts/login/')
@require_POST
def attendance_clock_out(request):

    try:
        now = timezone.now()
        total_seconds = 0

        with transaction.atomic():

            # 1. Get active attendance record
            attendance = Attendance.objects.select_for_update().filter(
                user_id=request.user.pk,
                status='active'
            ).order_by('-clock_in').first()

            if not attendance:
                return JsonResponse({
                    'success': False,
                    'message': 'You are not currently clocked in.'
                }, status=409)

            # 2. Calculate attendance duration
            total_seconds = max(
                0,
                int((now - attendance.clock_in).total_seconds())
            )

            # 3. Stop all running task timers for this user
            running_sessions = DevelopmentTaskTracking.objects.select_for_update().filter(
                user_id=request.user.pk,
                status='RUNNING'
            )

            for tracking in running_sessions:

                elapsed = 0

                if tracking.current_started_at:
                    elapsed = max(
                        0,
                        int((now - tracking.current_started_at).total_seconds())
                    )

                tracking.accumulated_seconds += elapsed
                tracking.status = 'STOPPED'
                tracking.current_started_at = None
                tracking.ended_at = now
                tracking.updated_at = now

                tracking.save(update_fields=[
                    'accumulated_seconds',
                    'status',
                    'current_started_at',
                    'ended_at',
                    'updated_at'
                ])

                # 4. Update task status only if In Progress
                task = Development.objects.select_for_update().filter(
                    id=tracking.dev_id,
                    is_deleted=0
                ).first()

                if task and task.status == 1:

                    task.status = 0
                    task.updated = now

                    task.save(update_fields=[
                        'status',
                        'updated'
                    ])

                    DevelopmentActivityLog.objects.create(
                        dev_id=tracking.dev_id,
                        user_id=request.user.pk,
                        action='STATUS_CHANGED',
                        description='Task status changed from In Progress to Open after clock-out.',
                        created_at=now
                    )

                # 5. Log timer stopped
                DevelopmentActivityLog.objects.create(
                    dev_id=tracking.dev_id,
                    user_id=request.user.pk,
                    action='TIMER_STOPPED',
                    description=f'Task timer automatically stopped on clock-out. Session duration: {elapsed} seconds.',
                    created_at=now
                )

            # 6. Complete attendance
            attendance.clock_out = now
            attendance.total_seconds = total_seconds
            attendance.status = 'completed'
            attendance.updated_at = now

            attendance.save(update_fields=[
                'clock_out',
                'total_seconds',
                'status',
                'updated_at'
            ])

        return JsonResponse({
            'success': True,
            'message': 'Clocked out successfully.',
            'clock_out': now.isoformat(),
            'total_seconds': total_seconds
        })

    except Exception as error:

        print('Attendance Clock Out Error:', str(error))

        return JsonResponse({
            'success': False,
            'message': 'Unable to clock out. Please try again.'
        }, status=500)



# ==========================================
# PERMISSIONS
# ==========================================

def is_accounts_super_admin(user_id):
    return MasterAdminTeamRole.objects.filter(
        user_id=user_id,
        role='SUPER_ADMIN',
        is_active=1
    ).exists()


def accounts_permission_denied():
    return JsonResponse({
        'status': False,
        'message': 'Permission denied.'
    }, status=403)


# ==========================================
# PRICE HELPERS
# ==========================================

ZERO = Decimal('0.00')


def parse_price(value):
    try:
        price = Decimal(
            str(value or '0')
            .replace(',', '')
            .replace('$', '')
            .strip()
        )

        if not price.is_finite():
            return ZERO

        return price

    except (InvalidOperation, ValueError, TypeError):
        return ZERO


def get_company_prices():

    prices = {
        'brand': Decimal('999'),
        'location': Decimal('599'),
        'first_location': Decimal('2268'),
        'additional_location': Decimal('708'),
    }

    for item in CompanyLavel.objects.filter(
        id__in=[1, 2, 6, 7]
    ):
        price = parse_price(item.price)

        if item.id == 1:
            prices['brand'] = price

        elif item.id == 2:
            prices['location'] = price

        elif item.id == 6:
            prices['first_location'] = price

        elif item.id == 7:
            prices['additional_location'] = price

    return prices


def calculate_brand_location_price(
    location_count,
    first_price,
    additional_price
):
    if location_count <= 0:
        return ZERO

    return (
        first_price
        + Decimal(location_count - 1) * additional_price
    )


# ==========================================
# ACCOUNT PRICING DATA
# ==========================================

def build_accounts_data(accounts, *, active_locations_only=False):

    account_ids = [account.id for account in accounts]

    if not account_ids:
        return []

    # ======================================
    # BRANDS
    # ======================================

    brands = list(
        BrandsData.objects.filter(
            account_id__in=account_ids,
            delete_brand=0
        ).values(
            'id',
            'account_id',
            'brand_name'
        )
    )

    account_brands = defaultdict(list)
    brand_to_account = {}

    if active_locations_only:
        active_brand_ids = set(BrandsData.objects.filter(pk__in=[brand['id'] for brand in brands], active=1)
                               .values_list('pk', flat=True))
        brands = [brand for brand in brands if brand['id'] in active_brand_ids]

    for brand in brands:
        account_id = brand['account_id']
        brand_id = brand['id']

        account_brands[account_id].append(brand)
        brand_to_account[brand_id] = account_id

    # ======================================
    # LOCATIONS
    # ======================================

    brand_locations = defaultdict(set)
    account_locations = defaultdict(set)

    if brand_to_account:

        assignments = (
            LocationAssignBrands.objects.filter(
                brand_id__in=list(brand_to_account.keys())
            ).values('brand_id', 'location_id')
        )

        if active_locations_only:
            assignments = assignments.filter(location_id__in=Locations.objects.filter(active=1).values('pk'))

        for assignment in assignments:
            brand_id = assignment['brand_id']
            location_id = assignment['location_id']

            if location_id is None:
                continue

            account_id = brand_to_account.get(brand_id)

            if account_id is None:
                continue

            brand_locations[brand_id].add(location_id)
            account_locations[account_id].add(location_id)

    # ======================================
    # COMPANY PRICES
    # ======================================

    prices = get_company_prices()

    first_price = prices['first_location']
    additional_price = prices['additional_location']

    # ======================================
    # INTEGRATION PRICES
    # ======================================

    integration_prices = {
        item.id: parse_price(item.price)
        for item in CompanyIntegration.objects.all()
    }

    integration_totals = defaultdict(lambda: ZERO)

    integration_assignments = (
        AssignCompanyIntegrationToAccount.objects.filter(
            account_id__in=account_ids
        ).values(
            'account_id',
            'company_integration_id'
        )
    )

    for assignment in integration_assignments:
        integration_totals[
            assignment['account_id']
        ] += integration_prices.get(
            assignment['company_integration_id'],
            ZERO
        )

    # ======================================
    # EXTRA FEATURE PRICES
    # ======================================

    extra_prices = {
        item.id: parse_price(item.price)
        for item in CompanyExtraFeature.objects.all()
    }

    extra_totals = defaultdict(lambda: ZERO)

    extra_assignments = (
        AssignCompanyExtraToAccount.objects.filter(
            account_id__in=account_ids
        ).values(
            'account_id',
            'company_extra_id'
        )
    )

    for assignment in extra_assignments:
        extra_totals[
            assignment['account_id']
        ] += extra_prices.get(
            assignment['company_extra_id'],
            ZERO
        )

    # ======================================
    # BUILD ACCOUNT LIST
    # ======================================

    rows = []

    for account in accounts:

        brand_list = account_brands.get(account.id, [])

        first_locations = 0
        additional_locations = 0
        annual_income = ZERO

        brand_details = []

        for brand in brand_list:

            brand_id = brand['id']

            count = len(
                brand_locations.get(brand_id, set())
            )

            brand_price = calculate_brand_location_price(
                count,
                first_price,
                additional_price
            )

            if count > 0:
                first_locations += 1
                additional_locations += count - 1

            annual_income += brand_price

            brand_details.append({
                'id': brand_id,
                'name': brand['brand_name'],
                'locations': count,
                'annual_income': float(brand_price)
            })

        integration = integration_totals[account.id]
        extras = extra_totals[account.id]

        total = annual_income + integration + extras

        rows.append({
            'id': account.id,
            'ref': f'D{account.id:04d}',

            'company': account.company,
            'company_name': account.company_name,
            'email': account.email,
            'phone': account.phone,
            'address': account.address,
            'website': account.website,

            # These require owner/region mappings.
            'owner': None,
            'region': None,

            'brands': len(brand_list),
            'locations': len(
                account_locations.get(account.id, set())
            ),

            'first_locations': first_locations,
            'additional_locations': additional_locations,

            'annual_income': float(annual_income),
            'integration': float(integration),
            'extras': float(extras),
            'total': float(total),

            'status': account.status,
            'is_online_account': account.is_online_account,
            'is_complimentary': account.is_complimentary,

            'renew_date': (
                account.renudate.isoformat()
                if account.renudate else None
            ),

            'created_at': (
                account.created_at.isoformat()
                if account.created_at else None
            ),

            'brand_details': brand_details
        })

    return rows


# ==========================================
# ACCOUNTS DASHBOARD API
# ==========================================

@login_required
@require_GET
def accounts_dashboard_api(request):

    if not (getattr(request, "dashboard_granted", False) or is_accounts_super_admin(request.user.pk)):
        return accounts_permission_denied()

    try:
        filter_type = request.GET.get(
            'filter', 'active'
        ).lower()

        search = request.GET.get(
            'search', ''
        ).strip()

        try:
            page = max(
                1,
                int(request.GET.get('page', 1))
            )

            per_page = min(
                100,
                max(
                    1,
                    int(request.GET.get('per_page', 20))
                )
            )

        except (ValueError, TypeError):
            return JsonResponse({
                'status': False,
                'message': 'Invalid pagination values.'
            }, status=400)

        # ==================================
        # ALL NON-DELETED ACCOUNTS
        # ==================================

        base_queryset = Accounts.objects.filter(
            delete_acc=0
        )

        # ==================================
        # SUMMARY COUNTS
        # ==================================

        active_count = base_queryset.filter(
            status=1,
            is_online_account=0
        ).count()

        online_count = base_queryset.filter(
            is_online_account=1
        ).count()

        deactivated_count = base_queryset.exclude(
            status=1
        ).count()

        # ==================================
        # FILTER
        # ==================================

        queryset = base_queryset

        if filter_type == 'active':
            queryset = queryset.filter(
                status=1,
                is_online_account=0
            )

        elif filter_type == 'online':
            queryset = queryset.filter(
                is_online_account=1
            )

        elif filter_type == 'deactivated':
            queryset = queryset.exclude(
                status=1
            )

        elif filter_type != 'all':
            return JsonResponse({
                'status': False,
                'message': 'Invalid account filter.'
            }, status=400)

        # ==================================
        # SEARCH
        # ==================================

        if search:
            search_query = (
                Q(company__icontains=search)
                | Q(company_name__icontains=search)
                | Q(email__icontains=search)
                | Q(phone__icontains=search)
            )

            if search.isdigit():
                search_query |= Q(id=int(search))

            queryset = queryset.filter(search_query)

        queryset = queryset.order_by('-id')

        # ==================================
        # PAGINATION
        # ==================================

        paginator = Paginator(queryset, per_page)
        page_obj = paginator.get_page(page)

        account_list = list(page_obj.object_list)

        # ==================================
        # BUILD ACCOUNT DATA
        # ==================================

        rows = build_accounts_data(account_list)

        # ==================================
        # TOTAL ANNUAL INCOME
        # ==================================

        # Calculated for active non-online accounts,
        # not just the currently displayed page.
        active_accounts = list(
            base_queryset.filter(
                status=1,
                is_online_account=0
            )
        )

        active_rows = build_accounts_data(active_accounts)

        total_annual_income = sum(
            Decimal(str(row['annual_income']))
            for row in active_rows
        )

        total_account_value = sum(
            Decimal(str(row['total']))
            for row in active_rows
        )

        return JsonResponse({
            'status': True,

            'summary': {
                'active_accounts': active_count,
                'online_accounts': online_count,
                'deactivated_accounts': deactivated_count,
                'total_annual_income': float(
                    total_annual_income
                ),
                'total_account_value': float(
                    total_account_value
                )
            },

            'pricing': {
                key: float(value)
                for key, value in get_company_prices().items()
            },

            'accounts': rows,

            'pagination': {
                'page': page_obj.number,
                'per_page': per_page,
                'total_records': paginator.count,
                'total_pages': paginator.num_pages,
                'has_next': page_obj.has_next(),
                'has_previous': page_obj.has_previous()
            },

            'filter': filter_type
        })

    except Exception:
        import logging
        logging.getLogger(__name__).exception(
            'Accounts dashboard API failed'
        )

        return JsonResponse({
            'status': False,
            'message': 'Unable to load accounts.'
        }, status=500)


# ==========================================
# SINGLE ACCOUNT DETAILS
# ==========================================

@login_required
@require_GET
def account_detail_api(request, account_id):

    if not (getattr(request, "dashboard_granted", False) or is_accounts_super_admin(request.user.pk)):
        return accounts_permission_denied()

    account = Accounts.objects.filter(
        id=account_id,
        delete_acc=0
    ).first()

    if not account:
        return JsonResponse({
            'status': False,
            'message': 'Account not found.'
        }, status=404)

    rows = build_accounts_data([account])
    rows[0]['contact'] = AccountContact.objects.filter(account_id=account_id).values(
        'first_name', 'last_name', 'email', 'phone', 'role',
    ).first()

    return JsonResponse({
        'status': True,
        'account': rows[0]
    })
    
