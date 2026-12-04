from collections import defaultdict
from copy import copy
import json
import logging
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from django import forms
from django.contrib.auth.decorators import login_required
from django.db import IntegrityError, connection, transaction
from django.http import HttpResponse, HttpResponseForbidden, HttpResponseNotAllowed, JsonResponse, QueryDict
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

from .create_views import (
    ProvisionError, _renewal_date, _text, _validate_brands, provision_brand, provision_location,
    validate_location,
)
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
        return validate_location_timezone(self.cleaned_data['timezone'])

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


class BrandDetailsForm(forms.ModelForm):
    renew_date = forms.DateField(required=False, widget=forms.DateInput(format='%Y-%m-%d', attrs={'type': 'date'}))
    active = forms.TypedChoiceField(choices=((1, 'Active'), (0, 'Inactive')), coerce=int)
    custom_app = forms.TypedChoiceField(choices=((0, 'No'), (1, 'Yes')), coerce=int)
    features = forms.ModelMultipleChoiceField(queryset=CompanyFeatures.objects.order_by('title'), required=False)

    class Meta:
        model = BrandsData
        fields = ('brand_name', 'custom_app', 'renew_date', 'active')
        labels = {'renew_date': 'Brand renewal date'}

    def __init__(self, *args, feature_ids=(), **kwargs):
        super().__init__(*args, **kwargs)
        self.initial['features'] = list(feature_ids)
        self.fields['features'].label_from_instance = lambda feature: feature.title
        self.initial['active'] = int(bool(self.instance.active))
        self.initial['custom_app'] = int(bool(self.instance.custom_app))
        self.initial['renew_date'] = _date_value(self.instance.renew_date)

    def clean_renew_date(self):
        value = self.cleaned_data['renew_date']
        return _renewal_date(value.isoformat(), 'brand renewal date') if value else None


class LocationDetailsForm(forms.ModelForm):
    renew_date = forms.DateField(required=False, widget=forms.DateInput(format='%Y-%m-%d', attrs={'type': 'date'}))
    active = forms.TypedChoiceField(choices=((1, 'Active'), (0, 'Inactive')), coerce=int)
    number_of_users = forms.IntegerField(label='User limit', min_value=0, max_value=2147483647)

    class Meta:
        model = Locations
        fields = ('name', 'active', 'number_of_users', 'timezone', 'renew_date')
        labels = {'name': 'Location name', 'renew_date': 'Location renewal date'}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.initial['active'] = int(bool(self.instance.active))
        self.initial['renew_date'] = _date_value(self.instance.renew_date)

    def clean_timezone(self):
        return validate_location_timezone(self.cleaned_data['timezone'])

    def clean_renew_date(self):
        value = self.cleaned_data['renew_date']
        return _renewal_date(value.isoformat(), 'location renewal date') if value else None


def _date_value(value):
    return timezone.localtime(value).date() if value and timezone.is_aware(value) else value


def validate_location_timezone(value):
    if value:
        try:
            ZoneInfo(value)
        except (ValueError, ZoneInfoNotFoundError):
            raise forms.ValidationError('Enter an IANA timezone such as Asia/Kolkata.') from None
    return value


def style_fields(form):
    for field in form.fields.values():
        if isinstance(field.widget, forms.CheckboxInput):
            continue
        if isinstance(field.widget, forms.Textarea):
            field.widget.attrs['class'] = 'reply-box'
        elif isinstance(field.widget, forms.Select):
            field.widget.attrs['class'] = 'field-select'
        else:
            field.widget.attrs['class'] = 'field-input'
    return form


def _structure_edit(account, action, item_id, data):
    owned = BrandsData.objects.filter(account_id=account.pk)
    active_brands = owned.filter(delete_brand=0)
    if action == 'edit_brand':
        brand = get_object_or_404(active_brands.select_for_update(), pk=item_id)
        assignments = AssignCompanyFeatureToAccount.objects.filter(account_id=account.pk, brand_id=item_id)
        form = BrandDetailsForm(data, instance=brand, prefix=f'brand-{item_id}',
                                feature_ids=assignments.values_list('company_feature_id', flat=True))
        if not form.is_valid():
            return form
        fields = [field for field in form.changed_data if field != 'features']
        if fields:
            form.save(commit=False).save(update_fields=fields)
        if 'features' in form.changed_data:
            assignments.delete()
            AssignCompanyFeatureToAccount.objects.bulk_create([
                AssignCompanyFeatureToAccount(account_id=account.pk, brand_id=item_id, company_feature_id=feature.pk)
                for feature in form.cleaned_data['features']
            ])
        return None

    links = LocationAssignBrands.objects.filter(location_id=item_id)
    location_ids = links.filter(brand_id__in=active_brands.values('pk')).values('location_id')
    location = get_object_or_404(Locations.objects.select_for_update().filter(pk__in=location_ids), pk=item_id)
    form = LocationDetailsForm(data, instance=location, prefix=f'location-{item_id}')
    if not form.is_valid():
        return form
    if links.exclude(brand_id__in=owned.values('pk')).exists():
        form.add_error(None, 'This location is shared with another account. It cannot be changed here.')
        return form
    if form.changed_data:
        form.save(commit=False).save(update_fields=form.changed_data)
    return None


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


def save_workspace_structure(account, payload):
    try:
        data = json.loads(payload)
    except (TypeError, ValueError):
        raise forms.ValidationError('Invalid account changes.') from None
    if not isinstance(data, dict):
        raise forms.ValidationError('Invalid account changes.')
    for key in ('brands', 'locations', 'edits'):
        if not isinstance(data.get(key, []), list):
            raise forms.ValidationError('Invalid brand or location changes.')

    now = timezone.now()
    owned = BrandsData.objects.filter(account_id=account.pk, delete_brand=0)
    if data.get('brands'):
        with connection.cursor() as cursor:
            for brand_data in _validate_brands(data['brands']):
                if owned.filter(brand_name__iexact=brand_data[0]).exists():
                    raise forms.ValidationError(f'A brand named {brand_data[0]} already exists.')
                provision_brand(cursor, account.pk, brand_data, now)

    for draft in data.get('locations', []):
        if not isinstance(draft, dict):
            raise forms.ValidationError('Invalid location changes.')
        brand = get_object_or_404(owned, pk=draft.get('brand_id'))
        location_data = validate_location(draft.get('location'))
        country_name = _text(draft.get('country'), 'Country name', 250, required=True)
        country = Country.objects.filter(brand_id=brand.pk, name__iexact=country_name).order_by('pk').first()
        if country is None:
            country = Country.objects.create(brand_id=brand.pk, name=country_name, created_on=now)
        linked = LocationAssignBrands.objects.filter(brand_id=brand.pk, country_id=country.pk).values('location_id')
        if Locations.objects.filter(pk__in=linked, name__iexact=location_data[0]).exists():
            raise forms.ValidationError(f'A location named {location_data[0]} already exists in {country.name}.')
        provision_location(brand.pk, country.pk, location_data, now)

    for update in data.get('edits', []):
        if (
            not isinstance(update, dict) or update.get('target') not in ('edit_brand', 'edit_location')
            or type(update.get('id')) is not int or not isinstance(update.get('fields'), dict)
        ):
            raise forms.ValidationError('Invalid brand or location edit.')
        fields = QueryDict(mutable=True)
        for field, values in update['fields'].items():
            if not isinstance(values, list) or not all(isinstance(value, str) for value in values):
                raise forms.ValidationError('Invalid brand or location fields.')
            fields.setlist(field, values)
        failed = _structure_edit(account, update['target'], update['id'], fields)
        if failed is not None:
            error = next(iter(failed.errors.values()), ['Check the brand or location fields.'])[0]
            raise forms.ValidationError(error)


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
            by_country[row.brand_id, row.country_id].append(copy(location))
    by_brand = defaultdict(list)
    for country in countries:
        country.locations = by_country[country.brand_id, country.pk]
        by_brand[country.brand_id].append(country)

    feature_rows = list(AssignCompanyFeatureToAccount.objects.filter(account_id=account_id))
    feature_names = CompanyFeatures.objects.in_bulk({row.company_feature_id for row in feature_rows})
    feature_ids = defaultdict(list)
    features = defaultdict(list)
    for row in feature_rows:
        feature_ids[row.brand_id].append(row.company_feature_id)
        feature = feature_names.get(row.company_feature_id)
        if feature:
            features[row.brand_id].append(feature.title)
    for brand in brands:
        brand.countries = by_brand[brand.pk]
        brand.features = features[brand.pk]
        brand.feature_ids = feature_ids[brand.pk]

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
    if not (readonly and getattr(request, "dashboard_granted", False)) and not is_accounts_super_admin(request.user.pk):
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

    action, _, item_id = request.POST.get('action', '').partition(':') if request.method == 'POST' else ('', '', '')
    structure_error = None
    brand_form = AddBrandForm(request.POST if action == 'add_brand' else None, prefix='add-brand')
    location_form = AddExistingBrandLocationForm(
        account_id, request.POST if action == 'add_location' else None, prefix='add-location',
    )

    if action in ('edit_brand', 'edit_location'):
        if not item_id.isascii() or not item_id.isdecimal() or len(item_id) > 19:
            return HttpResponse(status=400)
        item_id = int(item_id)
        with transaction.atomic():
            account = get_object_or_404(accounts.select_for_update(), pk=account_id)
            structure_error = _structure_edit(account, action, item_id, request.POST)
            if structure_error is None:
                return redirect(f"{reverse('edit_account', args=[account.pk])}?updated={action[5:]}#account-structure")
        account_form, contact_form = forms_for(account)
    elif action in ('add_brand', 'add_location'):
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
            workspace = request.POST.get('workspace')
            if workspace is not None and not (account_valid and contact_valid):
                error = next(iter((account_form.errors or contact_form.errors).values()))[0]
                return JsonResponse({'error': error}, status=422)
            if account_valid and contact_valid:
                if workspace is not None:
                    try:
                        with transaction.atomic():
                            save_workspace_structure(account, workspace)
                    except (ProvisionError, forms.ValidationError, ValueError, TypeError) as error:
                        message = error.messages[0] if isinstance(error, forms.ValidationError) else str(error)
                        return JsonResponse({'error': message}, status=422)
                    except IntegrityError:
                        logger.exception('Could not save account structure for account %s', account_id)
                        return JsonResponse({'error': 'Could not save the brand or location changes.'}, status=409)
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

    configuration = account_configuration(account.pk)
    for form in (account_form, contact_form, brand_form, location_form):
        style_fields(form)
    structure_form_ids = []
    if not readonly:
        location_editors = set()
        for brand in configuration['brands']:
            if not isinstance(brand, BrandsData):
                continue
            form = structure_error if action == 'edit_brand' and item_id == brand.pk else BrandDetailsForm(
                instance=brand, prefix=f'brand-{brand.pk}', feature_ids=brand.feature_ids,
            )
            brand.editor = style_fields(form)
            for field in form.fields.values():
                field.widget.attrs['form'] = form.prefix
            structure_form_ids.append(form.prefix)
            for country in brand.countries:
                for location in country.locations:
                    if location.pk not in location_editors:
                        form = structure_error if action == 'edit_location' and item_id == location.pk else LocationDetailsForm(
                            instance=location, prefix=f'location-{location.pk}',
                        )
                        location.editor = style_fields(form)
                        for field in form.fields.values():
                            field.widget.attrs['form'] = form.prefix
                        structure_form_ids.append(form.prefix)
                        location_editors.add(location.pk)


    template = 'accounts/account_editor_content.html' if embedded else 'accounts/edit_account.html'
    return render(request, template, {
        'readonly': readonly,
        'configuration': configuration,
        'account': account,
        'account_form': account_form,
        'contact_form': contact_form,
        'back_url': back_url,
        'brand_form': brand_form,
        'location_form': location_form,
        'added': request.GET.get('added'),
        'updated': request.GET.get('updated'),
        'structure_form_ids': structure_form_ids,
    })
