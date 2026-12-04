from calendar import monthrange
import csv
from collections import defaultdict
from datetime import date
from decimal import Decimal, ROUND_HALF_UP
import re

from django.contrib.auth.decorators import login_required
from django.http import HttpResponse, JsonResponse
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET

from legacydb.models import AccountOwnerShare, AccountPartnerShare, AccountRegionShare, Accounts

from .views import build_accounts_data, is_accounts_super_admin


SEGMENTS = {
    'global': AccountOwnerShare,
    'region': AccountRegionShare,
    'partner': AccountPartnerShare,
}
CATEGORIES = ('license', 'integration', 'extra')


def report_accounts():
    accounts = list(Accounts.objects.filter(status=1, delete_acc=0, is_complimentary=0).order_by('company', 'pk'))
    values = build_accounts_data(accounts, active_locations_only=True)
    return [
        {
            'id': row['id'],
            'company': account.company,
            'renewal': account.renudate,
            'license': Decimal(str(row['annual_income'])),
            'integration': Decimal(str(row['integration'])),
            'extra': Decimal(str(row['extras'])),
        }
        for account, row in zip(accounts, values, strict=True)
    ]


def next_renewal(saved, today):
    # A February 29 anniversary falls on February's last day in non-leap years.
    month, day = saved.month, saved.day
    year = today.year
    renewal = date(year, month, min(day, monthrange(year, month)[1]))
    if renewal < today:
        year += 1
        renewal = date(year, month, min(day, monthrange(year, month)[1]))
    return renewal


def renewal_rows(accounts, today):
    renewals = []
    for row in accounts:
        if not row['renewal'] or row['license'] <= 0:
            continue
        renewal = next_renewal(row['renewal'], today)
        renewals.append({
            'company': row['company'],
            'renewal': renewal,
            'days': (renewal - today).days,
            'license': row['license'],
            'url': reverse('view_account', args=[row['id']]),
        })
    return sorted(renewals, key=lambda row: (row['renewal'], row['company'].casefold()))


def renewal_forecast(renewals, today):
    months = defaultdict(Decimal)
    for row in renewals:
        renewal = row['renewal']
        months[renewal.year, renewal.month] += row['license']

    forecast = {}
    serial = today.year * 12 + today.month - 1
    for period, size, length in (('monthly', 1, 6), ('quarterly', 3, 4), ('annual', 12, 3)):
        first = serial - serial % size
        buckets = []
        for offset in range(length):
            start = first + offset * size
            year, month_index = divmod(start, 12)
            if period == 'monthly':
                label = date(year, month_index + 1, 1).strftime('%b %Y')
            elif period == 'quarterly':
                label = f'Q{month_index // 3 + 1} {year}'
            else:
                label = str(year)
            total = sum((months[n // 12, n % 12 + 1] for n in range(start, start + size)),
                        Decimal(0))
            buckets.append({'label': label, 'amount': total})
        forecast[period] = buckets
    return forecast


def revenue_split(accounts):
    ids = [account['id'] for account in accounts]
    terms = defaultdict(dict)
    for segment, model in SEGMENTS.items():
        for row in model.objects.filter(account_id__in=ids).order_by('pk').values(
            'account_id', 'year', 'license_share', 'integration_share', 'extra_share',
        ):
            try:
                year = int(row['year'] or 0)
            except (TypeError, ValueError):
                year = 0
            terms[row['account_id']].setdefault(year, {})[segment] = row

    totals = {segment: {key: Decimal(0) for key in CATEGORIES} for segment in (*SEGMENTS, 'unallocated')}
    for account in accounts:
        history = terms.get(account['id'], {})
        latest = history[max(history)] if history else {}
        for category in CATEGORIES:
            value = account[category]
            rates = {
                segment: (latest.get(segment, {}).get(category + '_share') or 0)
                for segment in SEGMENTS
            }
            if any(not 0 <= rate <= 100 for rate in rates.values()) or sum(rates.values()) > 100:
                totals['unallocated'][category] += value
                continue
            for segment, rate in rates.items():
                totals[segment][category] += value * rate / 100
            totals['unallocated'][category] += value * (100 - sum(rates.values())) / 100
    return totals


def _csv_cell(value):
    value = str(value)
    return "'" + value if value.lstrip().startswith(('=', '+', '-', '@')) or value.startswith(('\t', '\r', '\n')) else value


@never_cache
@login_required(login_url='superadmin_login')
@require_GET
def revenue_report_api(request):
    if not (getattr(request, "dashboard_granted", False) or is_accounts_super_admin(request.user.pk)):
        return JsonResponse({'error': 'Permission denied.'}, status=403)
    today = timezone.localdate()
    accounts = report_accounts()
    renewals = renewal_rows(accounts, today)
    annual = sum((row['license'] for row in accounts), Decimal(0))
    paying = sum(row['license'] > 0 for row in accounts)
    def money(amount):
        return amount.quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)

    return JsonResponse({
        'summary': {
            'annual': money(annual),
            'monthly': money(annual / 12),
            'renewing_soon': sum(row['days'] <= 7 for row in renewals),
            'average': money(annual / paying) if paying else Decimal(0),
        },
        'forecast': renewal_forecast(renewals, today),
        'renewals': renewals[:100],
        'renewal_count': len(renewals),
        'split': revenue_split(accounts),
    })


@never_cache
@login_required(login_url='superadmin_login')
@require_GET
def revenue_renewals_csv(request):
    if not (getattr(request, "dashboard_granted", False) or is_accounts_super_admin(request.user.pk)):
        return JsonResponse({'error': 'Permission denied.'}, status=403)
    month = request.GET.get('month', '')
    if not re.fullmatch(r'\d{4}-(?:0[1-9]|1[0-2])', month) or month.startswith('0000'):
        return JsonResponse({'error': 'Select a valid report month.'}, status=400)
    response = HttpResponse(content_type='text/csv; charset=utf-8')
    response['Content-Disposition'] = f'attachment; filename="renewal-forecast-{month}.csv"'
    writer = csv.writer(response)
    writer.writerow(['Account', 'Renewal date', 'Estimated license amount'])
    for row in renewal_rows(report_accounts(), date.fromisoformat(month + '-01')):
        if row['renewal'].strftime('%Y-%m') == month:
            writer.writerow([_csv_cell(row['company']), row['renewal'].isoformat(), row['license']])
    return response
