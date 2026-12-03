from io import BytesIO
from pathlib import PurePath
from zipfile import BadZipFile, ZipFile

from django import forms
from django.contrib.auth.decorators import login_required
from django.db import IntegrityError, transaction
from django.http import FileResponse, HttpResponseForbidden, JsonResponse
from django.shortcuts import get_object_or_404
from django.urls import reverse
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET, require_http_methods

from legacydb.models import AccountPartner, AccountPartnerShare, AccountRegion

from .models import AccountPartnerAgreement, AccountPartnerTerms
from .views import is_accounts_super_admin


PERCENTAGES = ('license_year_one', 'license_year_two', 'license_year_three',
               'integration_share', 'training_share', 'commission_share')


class PartnerForm(forms.Form):
    entity_type = forms.ChoiceField(choices=(('individual', 'Individual'), ('company', 'Company')))
    first_name = forms.CharField(max_length=250, required=False)
    last_name = forms.CharField(max_length=250, required=False)
    entity_name = forms.CharField(max_length=250, required=False)
    email = forms.EmailField(max_length=250, required=False)
    phone = forms.CharField(max_length=250, required=False)
    region_id = forms.IntegerField(min_value=1, max_value=2147483647, required=False)
    revenue_path = forms.ChoiceField(choices=(('path1', 'Path 1'), ('path2', 'Path 2'), ('commission', 'Commission')))
    license_year_one = forms.IntegerField(min_value=0, max_value=100, required=False)
    license_year_two = forms.IntegerField(min_value=0, max_value=100, required=False)
    license_year_three = forms.IntegerField(min_value=0, max_value=100, required=False)
    integration_share = forms.IntegerField(min_value=0, max_value=100, required=False)
    training_share = forms.IntegerField(min_value=0, max_value=100, required=False)
    commission_share = forms.IntegerField(min_value=0, max_value=100, required=False)
    agreement = forms.FileField(required=False, max_length=250)

    def clean(self):
        data = super().clean()
        if data.get('entity_type') == 'company':
            if not data.get('entity_name'):
                self.add_error('entity_name', 'Enter the company name.')
        elif not data.get('first_name'):
            self.add_error('first_name', 'Enter the partner’s first name.')

        path = data.get('revenue_path')
        if path:
            for field in PERCENTAGES:
                required = field == 'commission_share' if path == 'commission' else field != 'commission_share'
                if not required:
                    data[field] = None
                elif field not in self.errors and data.get(field) is None:
                    self.add_error(field, 'Enter a percentage for ' + field.replace('_', ' ') + '.')
        return data

    def clean_agreement(self):
        upload = self.cleaned_data['agreement']
        if not upload:
            return None
        if upload.size > 4 * 1024 * 1024:
            raise forms.ValidationError('Choose a document up to 4 MB.')
        content = upload.read()
        extension = PurePath(upload.name).suffix.lower()
        if extension == '.pdf' and content.startswith(b'%PDF-'):
            return upload.name, content
        if extension == '.doc' and content.startswith(bytes.fromhex('D0CF11E0A1B11AE1')):
            return upload.name, content
        if extension == '.docx':
            try:
                with ZipFile(BytesIO(content)) as archive:
                    if {'[Content_Types].xml', 'word/document.xml'} <= set(archive.namelist()):
                        return upload.name, content
            except (BadZipFile, ValueError):
                pass
        raise forms.ValidationError('Choose a valid PDF, DOC, or DOCX agreement.')


def partner_rows():
    partners = list(AccountPartner.objects.order_by('first_name', 'last_name', 'pk')
                    .values('id', 'first_name', 'last_name', 'email', 'phone'))
    terms = AccountPartnerTerms.objects.in_bulk()
    regions = dict(AccountRegion.objects.values_list('pk', 'name'))
    agreements = dict(AccountPartnerAgreement.objects.values_list('partner_id', 'filename'))
    for partner in partners:
        pk = partner['id']
        agreement = agreements.get(pk)
        profile = terms.get(pk)
        if profile:
            for field in ('entity_type', 'region_id', 'revenue_path', *PERCENTAGES):
                partner[field] = getattr(profile, field)
            partner['region_name'] = regions.get(profile.region_id)
        partner['agreement_name'] = agreement
        partner['agreement_url'] = reverse('partner_agreement', args=[pk]) if agreement else None
    return partners


@never_cache
@login_required(login_url='superadmin_login')
@require_http_methods(['GET', 'POST'])
def partners_api(request):
    if not is_accounts_super_admin(request.user.pk):
        return JsonResponse({'error': 'Permission denied.'}, status=403)
    if request.method == 'GET':
        return JsonResponse({'partners': partner_rows()})

    action = request.POST.get('action')
    if action not in ('create', 'update', 'delete'):
        return JsonResponse({'error': 'Invalid partner action.'}, status=400)
    try:
        with transaction.atomic():
            partner = None
            if action != 'create':
                partner_id = forms.IntegerField(min_value=1, max_value=2147483647).clean(request.POST.get('id'))
                partner = AccountPartner.objects.select_for_update().filter(pk=partner_id).first()
                if partner is None:
                    return JsonResponse({'error': 'Partner not found.'}, status=404)

            if action == 'delete':
                if AccountPartnerShare.objects.filter(partner_id=partner.pk).exists():
                    return JsonResponse({'error': 'This partner has account assignments or revenue history.'}, status=409)
                AccountPartnerAgreement.objects.filter(partner_id=partner.pk).delete()
                AccountPartnerTerms.objects.filter(partner_id=partner.pk).delete()
                partner.delete()
            else:
                form = PartnerForm(request.POST, request.FILES)
                if not form.is_valid():
                    return JsonResponse({'error': next(iter(form.errors.values()))[0]}, status=400)
                data = form.cleaned_data
                if data['region_id'] and not AccountRegion.objects.select_for_update().filter(pk=data['region_id']).exists():
                    return JsonResponse({'error': 'Select an existing region.'}, status=400)
                if partner is None:
                    partner = AccountPartner()
                company = data['entity_type'] == 'company'
                partner.first_name = data['entity_name'] if company else data['first_name']
                partner.last_name = '' if company else data['last_name']
                partner.email = data['email']
                partner.phone = data['phone']
                partner.save()
                AccountPartnerTerms.objects.update_or_create(partner_id=partner.pk, defaults={
                    field: data[field] for field in ('entity_type', 'region_id', 'revenue_path', *PERCENTAGES)
                })
                if data['agreement']:
                    filename, content = data['agreement']
                    AccountPartnerAgreement.objects.update_or_create(
                        partner_id=partner.pk, defaults={'filename': filename, 'content': content},
                    )
    except forms.ValidationError:
        return JsonResponse({'error': 'Invalid partner ID.'}, status=400)
    except IntegrityError:
        return JsonResponse({'error': 'The partner could not be saved because of a database conflict.'}, status=409)
    return JsonResponse({'partners': partner_rows()}, status=201 if action == 'create' else 200)


@never_cache
@login_required(login_url='superadmin_login')
@require_GET
def partner_agreement(request, partner_id):
    if not is_accounts_super_admin(request.user.pk):
        return HttpResponseForbidden()
    agreement = get_object_or_404(AccountPartnerAgreement, pk=partner_id)
    response = FileResponse(BytesIO(bytes(agreement.content)), as_attachment=True, filename=agreement.filename,
                            content_type='application/octet-stream')
    response.headers['X-Content-Type-Options'] = 'nosniff'
    return response
