import json
from collections import Counter, defaultdict

from django import forms
from django.contrib.auth.decorators import login_required
from django.db import IntegrityError, transaction
from django.db.models import OuterRef, Subquery
from django.http import JsonResponse
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods

from legacydb.models import AccountPartnerShare, AccountRegion, AccountRegionShare, Accounts

from .models import AccountPartnerTerms, AccountRegionDefaults
from .views import is_accounts_super_admin


class RegionForm(forms.ModelForm):
    license_share = forms.IntegerField(min_value=0, max_value=100, required=False)

    class Meta:
        model = AccountRegion
        fields = ('name',)

    def clean_name(self):
        name = self.cleaned_data['name']
        matches = AccountRegion.objects.filter(name__iexact=name)
        if self.instance.pk:
            matches = matches.exclude(pk=self.instance.pk)
        if matches.exists():
            raise forms.ValidationError('A region with this name already exists.')
        return name


def regions_with_defaults():
    defaults = dict(AccountRegionDefaults.objects.values_list('region_id', 'license_share'))
    regions = list(AccountRegion.objects.order_by('name', 'pk').values('id', 'name'))
    for region in regions:
        region['license_share'] = defaults.get(region['id'])
    return regions


def _latest_shares(model, account_ids):
    latest = model.objects.filter(account_id=OuterRef('account_id')).order_by('-year', '-pk')
    return model.objects.filter(account_id__in=account_ids, pk=Subquery(latest.values('pk')[:1]))


def region_rows():
    active_ids = Accounts.objects.filter(delete_acc=0).values('pk')
    assignments = dict(_latest_shares(AccountRegionShare, active_ids).values_list('account_id', 'region_id'))
    account_counts = Counter(assignments.values())
    partners = defaultdict(set)
    for account_id, partner_id in _latest_shares(AccountPartnerShare, assignments).values_list('account_id', 'partner_id'):
        if partner_id:
            partners[assignments[account_id]].add(partner_id)
    regions = regions_with_defaults()
    for region in regions:
        region_id = region['id']
        region['accounts'] = account_counts[region_id]
        region['partners'] = len(partners[region_id])
    return regions


@never_cache
@login_required(login_url='superadmin_login')
@require_http_methods(['GET', 'POST'])
def regions_api(request):
    if not is_accounts_super_admin(request.user.pk):
        return JsonResponse({'error': 'Permission denied.'}, status=403)
    if request.method == 'GET':
        return JsonResponse({'regions': region_rows()})

    try:
        data = json.loads(request.body)
    except ValueError:
        return JsonResponse({'error': 'Invalid region data.'}, status=400)
    if not isinstance(data, dict) or data.get('action') not in ('create', 'update', 'delete'):
        return JsonResponse({'error': 'Invalid region action.'}, status=400)

    action = data['action']
    try:
        with transaction.atomic():
            region = None
            if action != 'create':
                region_id = data.get('id')
                if type(region_id) is not int or not 0 < region_id <= 2147483647:
                    return JsonResponse({'error': 'Invalid region ID.'}, status=400)
                region = AccountRegion.objects.select_for_update().filter(pk=region_id).first()
                if region is None:
                    return JsonResponse({'error': 'Region not found.'}, status=404)

            if action == 'delete':
                if AccountRegionShare.objects.filter(region_id=region.pk).exists() or AccountPartnerTerms.objects.filter(region_id=region.pk).exists():
                    return JsonResponse({'error': 'This region has account or partner assignments or revenue history.'}, status=409)
                AccountRegionDefaults.objects.filter(region_id=region.pk).delete()
                region.delete()
            else:
                form = RegionForm(data, instance=region)
                if not form.is_valid():
                    return JsonResponse({'error': next(iter(form.errors.values()))[0]}, status=400)
                saved = form.save()
                share = form.cleaned_data['license_share']
                if share is None:
                    AccountRegionDefaults.objects.filter(region_id=saved.pk).delete()
                else:
                    AccountRegionDefaults.objects.update_or_create(region_id=saved.pk, defaults={'license_share': share})
    except IntegrityError:
        return JsonResponse({'error': 'The region could not be saved because of a database conflict.'}, status=409)

    return JsonResponse({'regions': region_rows()}, status=201 if action == 'create' else 200)
