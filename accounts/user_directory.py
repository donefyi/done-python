from collections import defaultdict

from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db.models import Count, Q, Value
from django.db.models.functions import Coalesce, Concat
from django.http import JsonResponse
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET

from legacydb.models import Accounts, BrandsData, Locations, UserLocations, Users, UsersBrands, UsersTypes

from .querysets import get_active_users, get_inactive_users
from .views import is_accounts_super_admin


def _filter_id(request, field, *, allow_zero=False):
    text = request.GET.get(field, '')
    if not text:
        return None
    if not text.isascii() or not text.isdecimal() or len(text) > 10:
        raise ValueError(f'Invalid {field} filter.')
    value = int(text)
    if not int(not allow_zero) <= value <= 2147483647:
        raise ValueError(f'Invalid {field} filter.')
    return value


@never_cache
@login_required(login_url='superadmin_login')
@require_GET
def users_directory_api(request):
    if not (getattr(request, "dashboard_granted", False) or is_accounts_super_admin(request.user.pk)):
        return JsonResponse({'error': 'Permission denied.'}, status=403)

    user_types = list(UsersTypes.objects.order_by('ord', 'type_name').values('id', 'type_name', 'is_admin', 'is_god'))
    type_labels = {row['id']: row['type_name'] for row in user_types}
    type_labels.setdefault(0, 'Super Admin')
    users = Users.objects.all()
    if request.GET.get('mode') == 'options':
        admins = [row['id'] for row in user_types if row['is_admin'] or row['is_god']]
        counts = users.aggregate(
            total=Count('pk'),
            admins=Count('pk', filter=Q(user_type__in=[0, *admins])),
        )
        counts['active_count'] = get_active_users().count()
        counts['inactive'] = get_inactive_users().count()
        return JsonResponse({
            'counts': counts,
            'accounts': list(Accounts.objects.filter(delete_acc=0, status=1).order_by('company', 'pk').values('id', 'company')),
            'types': [{'id': key, 'name': value} for key, value in type_labels.items()],
        })

    try:
        account_id = _filter_id(request, 'account')
        user_type = _filter_id(request, 'type', allow_zero=True)
    except ValueError as error:
        return JsonResponse({'error': str(error)}, status=400)

    status = request.GET.get('status', 'active')
    if status not in ('active', 'inactive'):
        return JsonResponse({'error': 'Invalid status filter.'}, status=400)

    search = request.GET.get('q', '').strip()[:150]
    if len(search) < 3 and account_id is None and user_type is None:
        return JsonResponse({'users': [], 'total': 0, 'page': 1, 'pages': 1})

    users = get_active_users() if status == 'active' else get_inactive_users()
    if account_id is not None:
        users = users.filter(account_id=account_id)
    if user_type is not None:
        users = users.filter(user_type=user_type)
    if len(search) >= 3:
        users = users.annotate(full_name=Concat(
            Coalesce('first_name', Value('')), Value(' '), Coalesce('last_name', Value('')),
        )).filter(Q(full_name__icontains=search) | Q(email__icontains=search) | Q(username__icontains=search))

    page = Paginator(users.order_by('first_name', 'last_name', 'pk').values(
        'id', 'first_name', 'last_name', 'email', 'username', 'account_id', 'user_type',
        'last_login', 'ip_address',
    ), 25).get_page(request.GET.get('page'))
    rows = list(page)
    user_ids = [row['id'] for row in rows]
    accounts = Accounts.objects.in_bulk({row['account_id'] for row in rows if row['account_id']})
    brand_links = list(UsersBrands.objects.filter(user_id__in=user_ids, active=1).values_list('user_id', 'brand_id'))
    location_links = list(UserLocations.objects.filter(user_id__in=user_ids).values_list('user_id', 'location_id'))
    brands = BrandsData.objects.filter(delete_brand=0).in_bulk({brand_id for _, brand_id in brand_links})
    locations = Locations.objects.in_bulk({location_id for _, location_id in location_links})
    brand_names = defaultdict(set)
    location_names = defaultdict(set)
    for user_id, brand_id in brand_links:
        if brand_id in brands and brands[brand_id].brand_name:
            brand_names[user_id].add(brands[brand_id].brand_name)
    for user_id, location_id in location_links:
        if location_id in locations:
            location_names[user_id].add(locations[location_id].name)
    for row in rows:
        account = accounts.get(row['account_id'])
        row['account'] = account.company if account else ''
        row['type'] = type_labels.get(row['user_type'], f"Type {row['user_type']}")
        row['brands'] = sorted(brand_names[row['id']], key=str.casefold)
        row['locations'] = sorted(location_names[row['id']], key=str.casefold)
    return JsonResponse({'users': rows, 'total': page.paginator.count, 'page': page.number,
                         'pages': page.paginator.num_pages})
