from collections import defaultdict
import logging
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from django import forms
from django.contrib.auth.decorators import login_required
from django.db import IntegrityError, connection, transaction
from django.http import HttpResponse, HttpResponseForbidden, HttpResponseNotAllowed
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods

from legacydb.models import (
    AccountOwner, AccountOwnerShare, AccountPartner, AccountPartnerShare,
    AccountRegion, AccountRegionShare, Accounts, AssignCompanyExtraToAccount,
    AssignCompanyFeatureToAccount, AssignCompanyIntegrationToAccount, BrandsData,
    CompanyExtraFeature, CompanyFeatures, CompanyIntegration, Country,
    LocationAssignBrands, Locations, Users,
)

from .create_views import _renewal_date, provision_brand, provision_location
from .models import AccountContact
from .views import is_accounts_super_admin


class AccountEditForm(forms.ModelForm):
    email = forms.EmailField(required=False, max_length=128)

    class Meta:
        model = Accounts
        fields = (
            'company', 'company_number', 'email', 'phone', 'website', 'address',
            'organization_size', 'renudate',
        )
        labels = {'company_number': 'Registration number', 'renudate': 'Renewal date'}
        widgets = {
            'renudate': forms.DateInput(format='%Y-%m-%d', attrs={'type': 'date'}),
            'address': forms.Textarea(attrs={'rows': 3}),
        }


class AccountContactEditForm(forms.ModelForm):
    class Meta:
        model = AccountContact
        fields = ('first_name', 'last_name', 'email', 'phone', 'role')


logger = logging.getLogger(__name__)


class AddLocationForm(forms.Form):
    country = forms.CharField(max_length=250)
    location = forms.CharField(label='Location name', max_length=250)
    number_of_users = forms.IntegerField(label='User limit', min_value=0, max_value=2147483647, initial=0)
    timezone = forms.CharField(max_length=250, initial='UTC')
    renew_date = forms.DateField(required=False, widget=forms.DateInput(attrs={'type': 'date'}))

    def clean_timezone(self):
        value = self.cleaned_data['timezone']
        try:
            ZoneInfo(value)
        except (ValueError, ZoneInfoNotFoundError):
            raise forms.ValidationError('Enter an IANA timezone such as Asia/Kolkata.') from None
        return value

    def location_data(self):
        data = self.cleaned_data
        return (
            data['location'], True, data['number_of_users'], data['timezone'],
            _renewal_date(data['renew_date'].isoformat(), 'location renewal date') if data['renew_date'] else None,
        )


class AddBrandForm(AddLocationForm):
    brand_name = forms.CharField(max_length=100)
    custom_app = forms.BooleanField(required=False)
    field_order = ['brand_name', 'custom_app', 'country', 'location', 'number_of_users', 'timezone', 'renew_date']


class AddExistingBrandLocationForm(AddLocationForm):
    brand = forms.ModelChoiceField(queryset=BrandsData.objects.none())
    field_order = ['brand', 'country', 'location', 'number_of_users', 'timezone', 'renew_date']

    def __init__(self, account_id, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['brand'].queryset = BrandsData.objects.filter(
            account_id=account_id, delete_brand=0,
        ).order_by('brand_name')
        self.fields['brand'].label_from_instance = lambda brand: brand.brand_name or f'Brand #{brand.pk}'


def add_account_structure(account, form, action):
    data = form.cleaned_data
    now = timezone.now()
    if action == 'add_brand':
        if BrandsData.objects.filter(
            account_id=account.pk, delete_brand=0, brand_name__iexact=data['brand_name'],
        ).exists():
            raise forms.ValidationError('A brand with this name already exists for this account.')
        brand_data = (
            data['brand_name'], data['custom_app'], True, None, [],
            [(data['country'], [form.location_data()])],
        )
        with connection.cursor() as cursor:
            provision_brand(cursor, account.pk, brand_data, now)
        return

    brand = data['brand']
    country = Country.objects.filter(brand_id=brand.pk, name__iexact=data['country']).order_by('pk').first()
    if country is None:
        country = Country.objects.create(name=data['country'], brand_id=brand.pk, created_on=now)
    linked_locations = LocationAssignBrands.objects.filter(
        brand_id=brand.pk, country_id=country.pk,
    ).values('location_id')
    if Locations.objects.filter(pk__in=linked_locations, name__iexact=data['location']).exists():
        raise forms.ValidationError('A location with this name already exists in that brand and country.')
    provision_location(brand.pk, country.pk, form.location_data(), now)


def account_configuration(account_id):
    brands = list(BrandsData.objects.filter(account_id=account_id, delete_brand=0).order_by('brand_name'))
    brand_ids = [brand.pk for brand in brands]
    countries = Country.objects.filter(brand_id__in=brand_ids).order_by('name')
    assignments = list(LocationAssignBrands.objects.filter(brand_id__in=brand_ids))
    location_ids = {row.location_id for row in assignments}
    locations = Locations.objects.in_bulk(location_ids)
    by_country = defaultdict(list)
    for row in assignments:
        location = locations.get(row.location_id)
        if location:
            by_country[row.brand_id, row.country_id].append(location)
    by_brand = defaultdict(list)
    for country in countries:
        country.locations = by_country[country.brand_id, country.pk]
        by_brand[country.brand_id].append(country)

    feature_rows = list(AssignCompanyFeatureToAccount.objects.filter(account_id=account_id))
    feature_names = CompanyFeatures.objects.in_bulk({row.company_feature_id for row in feature_rows})
    features = defaultdict(list)
    for row in feature_rows:
        feature = feature_names.get(row.company_feature_id)
        if feature:
            features[row.brand_id].append(feature.title)
    for brand in brands:
        brand.countries = by_brand[brand.pk]
        brand.features = features[brand.pk]

    integrations = CompanyIntegration.objects.filter(pk__in=AssignCompanyIntegrationToAccount.objects.filter(
        account_id=account_id,
    ).values('company_integration_id')).order_by('title')
    extras = CompanyExtraFeature.objects.filter(pk__in=AssignCompanyExtraToAccount.objects.filter(
        account_id=account_id,
    ).values('company_extra_id')).order_by('title')
    parties = []
    for label, shares, directory, field in (
        ('Account owner', AccountOwnerShare, AccountOwner, 'owner_id'),
        ('Distribution region', AccountRegionShare, AccountRegion, 'region_id'),
        ('Account partner', AccountPartnerShare, AccountPartner, 'partner_id'),
    ):
        share = shares.objects.filter(account_id=account_id).order_by('-year', '-pk').first()
        if share:
            party = directory.objects.filter(pk=getattr(share, field)).first()
            if party:
                name = party.name if field == 'region_id' else f'{party.first_name} {party.last_name}'.strip()
                parties.append({'label': label, 'name': name, 'share': share})

    return {
        'brands': brands,
        'location_count': len(locations),
        'parties': parties,
        'integrations': integrations,
        'extras': extras,
        'administrators': Users.objects.filter(account_id=account_id, user_type=13)
        .values('first_name', 'last_name', 'email', 'phone', 'active').order_by('first_name', 'last_name'),
    }


@never_cache
@login_required(login_url='superadmin_login')
@require_http_methods(['GET', 'POST'])
def edit_account(request, account_id, *, readonly=False):
    if not is_accounts_super_admin(request.user.pk):
        return HttpResponseForbidden()

    if readonly and request.method != 'GET':
        return HttpResponseNotAllowed(['GET'])

    accounts = Accounts.objects.filter(delete_acc=0)
    embedded = request.headers.get('X-Account-Editor') == 'dashboard'
    back_url = reverse('superadmin_dashboard') + '?view=accountlist'

    def forms_for(account, data=None):
        contact = AccountContact.objects.filter(account_id=account.pk).first()
        return (
            AccountEditForm(data, instance=account),
            AccountContactEditForm(data, instance=contact, prefix='contact'),
        )

    action = request.POST.get('action') if request.method == 'POST' else None
    brand_form = AddBrandForm(request.POST if action == 'add_brand' else None, prefix='add-brand')
    location_form = AddExistingBrandLocationForm(
        account_id, request.POST if action == 'add_location' else None, prefix='add-location',
    )

    if action in ('add_brand', 'add_location'):
        structure_form = brand_form if action == 'add_brand' else location_form
        try:
            with transaction.atomic():
                account = get_object_or_404(accounts.select_for_update(), pk=account_id)
                if structure_form.is_valid():
                    add_account_structure(account, structure_form, action)
                    added = 'brand' if action == 'add_brand' else 'location'
                    return redirect(f"{reverse('edit_account', args=[account.pk])}?added={added}#account-structure")
        except forms.ValidationError as error:
            structure_form.add_error(None, error)
        except IntegrityError:
            logger.exception('Could not add account structure for account %s', account_id)
            structure_form.add_error(None, 'Could not save the new brand or location.')
        account_form, contact_form = forms_for(account)
    elif request.method == 'POST':
        with transaction.atomic():
            account = get_object_or_404(accounts.select_for_update(), pk=account_id)
            account_form, contact_form = forms_for(account, request.POST)
            account_valid = account_form.is_valid()
            contact_valid = contact_form.is_valid()
            if account_valid and contact_valid:
                if account_form.changed_data:
                    changed_fields = list(account_form.changed_data)
                    if 'company' in changed_fields:
                        account.company_name = account.company
                        changed_fields.append('company_name')
                    account.save(update_fields=changed_fields)
                if contact_form.has_changed():
                    contact = contact_form.save(commit=False)
                    if any(contact_form.cleaned_data.values()):
                        contact.account_id = account.pk
                        contact.save()
                    elif not contact._state.adding:
                        contact.delete()
                if embedded:
                    return HttpResponse(status=204)
                return redirect(back_url)
    else:
        account = get_object_or_404(accounts, pk=account_id)
        account_form, contact_form = forms_for(account)

    for form in (account_form, contact_form, brand_form, location_form):
        for field in form.fields.values():
            if isinstance(field.widget, forms.CheckboxInput):
                continue
            if isinstance(field.widget, forms.Textarea):
                field.widget.attrs['class'] = 'reply-box'
            elif isinstance(field.widget, forms.Select):
                field.widget.attrs['class'] = 'field-select'
            else:
                field.widget.attrs['class'] = 'field-input'

    template = 'accounts/account_editor_content.html' if embedded else 'accounts/edit_account.html'
    return render(request, template, {
        'readonly': readonly,
        'configuration': account_configuration(account.pk),
        'account': account,
        'account_form': account_form,
        'contact_form': contact_form,
        'back_url': back_url,
        'brand_form': brand_form,
        'location_form': location_form,
        'added': request.GET.get('added'),
    })
