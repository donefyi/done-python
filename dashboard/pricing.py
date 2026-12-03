import json

from django import forms
from django.contrib.auth.decorators import login_required
from django.core.exceptions import ValidationError
from django.db import transaction
from django.http import JsonResponse
from django.views.decorators.http import require_POST

from accounts.views import is_accounts_super_admin
from legacydb.models import CompanyExtraFeature, CompanyIntegration

from .models import AccountPricing


RATE_FIELDS = ('primary', 'other', 'custom_app', 'annual_discount')


def current_pricing():
    return AccountPricing.objects.filter(pk=1).first() or AccountPricing()


def serialized_pricing(pricing):
    return {field: float(getattr(pricing, field)) for field in RATE_FIELDS}


class PricingForm(forms.Form):
    primary = forms.DecimalField(min_value=0, max_digits=10, decimal_places=2)
    other = forms.DecimalField(min_value=0, max_digits=10, decimal_places=2)
    custom_app = forms.DecimalField(min_value=0, max_digits=10, decimal_places=2)
    annual_discount = forms.DecimalField(min_value=0, max_value=100, max_digits=5, decimal_places=2)


def package_prices(data):
    if not isinstance(data, dict):
        raise ValidationError('Invalid package prices.')
    price = forms.DecimalField(min_value=0, max_digits=10, decimal_places=2)
    cleaned = {}
    for key, raw in data.items():
        if not key.isascii() or not key.isdecimal() or not 0 < int(key) <= 2147483647:
            raise ValidationError('Invalid package ID.')
        cleaned[int(key)] = format(price.clean(raw), 'f')
    return cleaned


@login_required(login_url='superadmin_login')
@require_POST
def save_master_pricing(request):
    if not is_accounts_super_admin(request.user.pk):
        return JsonResponse({'error': 'Permission denied.'}, status=403)
    try:
        data = json.loads(request.body)
        if not isinstance(data, dict) or not isinstance(data.get('rates'), dict):
            raise ValidationError('Invalid pricing data.')
        form = PricingForm(data['rates'])
        if not form.is_valid():
            return JsonResponse({'error': 'Check the recurring rates and annual discount.', 'fields': form.errors}, status=400)
        integrations = package_prices(data.get('integrations', {}))
        extras = package_prices(data.get('extras', {}))
        with transaction.atomic():
            pricing, _ = AccountPricing.objects.update_or_create(pk=1, defaults=form.cleaned_data)
            for model, prices in ((CompanyIntegration, integrations), (CompanyExtraFeature, extras)):
                entries = model.objects.select_for_update().in_bulk(prices)
                if entries.keys() != prices.keys():
                    raise ValidationError('A selected package no longer exists. Reload and try again.')
                for pk, entry in entries.items():
                    if entry.price != prices[pk]:
                        entry.price = prices[pk]
                        entry.save(update_fields=['price'])
    except (ValueError, ValidationError, TypeError) as error:
        message = error.messages[0] if isinstance(error, ValidationError) else 'Invalid pricing data.'
        return JsonResponse({'error': message}, status=400)
    return JsonResponse({'rates': serialized_pricing(pricing), 'integrations': integrations, 'extras': extras})
