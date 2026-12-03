from collections import defaultdict
from datetime import UTC, datetime
from decimal import Decimal

from django.contrib.auth.decorators import login_required
from django.db.models import Q
from django.http import JsonResponse
from django.shortcuts import get_object_or_404
from django.utils import timezone
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET

from accounts.querysets import get_active_users
from accounts.revenue_views import next_renewal
from accounts.views import build_accounts_data, is_accounts_super_admin
from legacydb.models import Accounts, BrandsData, LocationAssignBrands, Locations, UserLocations, Users, UsersTypes


RISK_ORDER = {'high': 0, 'risk': 1, 'watch': 2, 'low': 3}


def health_metrics(users, admins, now):
    cutoff = int(now.timestamp()) - 30 * 86400
    recent = sum(bool(login and login >= cutoff) for login in users)
    active_admins = sum(bool(login and login >= cutoff) for login in admins)
    adoption = recent * 100 / len(users) if users else 0
    last_admin = max((login for login in admins if login), default=None)
    admin_age = None
    if last_admin:
        local_login = timezone.localtime(datetime.fromtimestamp(last_admin, UTC))
        admin_age = max((timezone.localdate(now) - local_login.date()).days, 0)

    recency = 0
    if admin_age is not None:
        if admin_age <= 7:
            recency = 100
        elif admin_age <= 30:
            recency = 100 - 50 * (admin_age - 7) / 23
        else:
            recency = max(0, 50 * (60 - admin_age) / 30)
    admin_activity = .6 * recency + .4 * (active_admins * 100 / len(admins) if admins else 0)
    adoption_score = min(adoption / 40, 1) * 100 * min(len(users) / 10, 1)
    score = round(.6 * adoption_score + .4 * admin_activity)
    risk = ('high' if len(users) < 5 or adoption < 5 or score < 25
            else 'risk' if score < 45 else 'watch' if score < 70 else 'low')
    return {
        'adoption': round(adoption, 1), 'admin_activity': round(admin_activity, 1), 'score': score, 'risk': risk,
        'users': len(users), 'never_logged_in': sum(not login for login in users),
        'admins': len(admins), 'admins_active': active_admins, 'last_admin_days': admin_age,
    }


def _account_people(account_ids):
    admin_types = UsersTypes.objects.filter(Q(is_admin=1) | Q(is_god=1)).values('pk')
    eligible = get_active_users().filter(account_id__in=account_ids).exclude(user_type=0)
    learners = eligible.exclude(user_type__in=admin_types).values_list('account_id', 'pk', 'last_login')
    admins = Users.objects.filter(
        active=1, account_id__in=account_ids, user_type__in=admin_types,
    ).exclude(pk=449).exclude(user_type=0).values_list('account_id', 'pk', 'last_login')
    return learners, admins


def _group_logins(rows):
    result = defaultdict(list)
    for account_id, _, login in rows:
        result[account_id].append(login)
    return result


@never_cache
@login_required(login_url='superadmin_login')
@require_GET
def account_health_api(request):
    if not is_accounts_super_admin(request.user.pk):
        return JsonResponse({'error': 'Permission denied.'}, status=403)

    now = timezone.now()
    today = timezone.localdate(now)
    accounts = list(Accounts.objects.filter(delete_acc=0, status=1).order_by('company', 'pk'))
    learners, admins = _account_people([account.pk for account in accounts])
    user_logins, admin_logins = _group_logins(learners), _group_logins(admins)
    estimates = {
        row['id']: Decimal(str(row['annual_income']))
        for row in build_accounts_data(accounts, active_locations_only=True)
    }
    records = []
    summary = dict.fromkeys(RISK_ORDER, 0)
    summary.update(at_risk_value=Decimal(0), never_logged_in=0)
    for account in accounts:
        if not user_logins[account.pk]:
            continue
        record = health_metrics(user_logins[account.pk], admin_logins[account.pk], now)
        estimate = Decimal(0) if account.is_complimentary else estimates.get(account.pk, Decimal(0))
        record.update(
            id=account.pk, name=account.company, annual_value=estimate,
            renewal=next_renewal(account.renudate, today) if account.renudate else None,
        )
        records.append(record)
        summary[record['risk']] += 1
        summary['never_logged_in'] += record['never_logged_in']
        if record['risk'] in ('high', 'risk'):
            summary['at_risk_value'] += estimate
    records.sort(key=lambda row: (RISK_ORDER[row['risk']], row['score'], row['name'].casefold()))
    return JsonResponse({'as_of': today, 'summary': summary, 'accounts': records})


@never_cache
@login_required(login_url='superadmin_login')
@require_GET
def account_health_locations_api(request, account_id):
    if not is_accounts_super_admin(request.user.pk):
        return JsonResponse({'error': 'Permission denied.'}, status=403)
    account = get_object_or_404(Accounts, pk=account_id, delete_acc=0, status=1)
    brand_ids = BrandsData.objects.filter(account_id=account.pk, active=1, delete_brand=0).values('pk')
    assigned = LocationAssignBrands.objects.filter(brand_id__in=brand_ids).values('location_id')
    locations = list(Locations.objects.filter(pk__in=assigned, active=1).order_by('name', 'pk').values('id', 'name'))
    learners, admins = _account_people([account.pk])
    learner_login = {pk: login for _, pk, login in learners}
    admin_login = {pk: login for _, pk, login in admins}
    user_ids = learner_login.keys() | admin_login.keys()
    location_users = defaultdict(set)
    for location_id, user_id in UserLocations.objects.filter(
        location_id__in=[row['id'] for row in locations], user_id__in=user_ids,
    ).values_list('location_id', 'user_id'):
        location_users[location_id].add(user_id)

    now = timezone.now()
    records = []
    for location in locations:
        members = location_users[location['id']]
        users = [learner_login[pk] for pk in members if pk in learner_login]
        admins = [admin_login[pk] for pk in members if pk in admin_login]
        records.append({**location, **health_metrics(users, admins, now)})
    return JsonResponse({'account': account.company, 'locations': records})
