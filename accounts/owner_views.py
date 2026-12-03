import json

from django import forms
from django.contrib.auth.decorators import login_required
from django.db import IntegrityError, transaction
from django.db.models import Count, OuterRef, Subquery
from django.http import JsonResponse
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods

from legacydb.models import AccountOwner, AccountOwnerShare, Accounts

from .views import is_accounts_super_admin


class AccountOwnerForm(forms.ModelForm):
    email = forms.EmailField(max_length=250)
    last_name = forms.CharField(max_length=250, required=False)
    phone = forms.CharField(max_length=250, required=False)

    class Meta:
        model = AccountOwner
        fields = ('first_name', 'last_name', 'email', 'phone')

    def clean_email(self):
        email = self.cleaned_data['email'].lower()
        duplicates = AccountOwner.objects.filter(email__iexact=email)
        if self.instance.pk:
            duplicates = duplicates.exclude(pk=self.instance.pk)
        if duplicates.exists():
            raise forms.ValidationError('An owner with this email already exists.')
        return email


def owner_rows():
    latest = AccountOwnerShare.objects.filter(account_id=OuterRef('account_id')).order_by('-year', '-pk')
    current = AccountOwnerShare.objects.filter(
        pk=Subquery(latest.values('pk')[:1]),
        account_id__in=Accounts.objects.filter(delete_acc=0).values('pk'),
    )
    counts = dict(current.values('owner_id').annotate(total=Count('account_id')).values_list('owner_id', 'total'))
    rows = list(AccountOwner.objects.order_by('first_name', 'last_name', 'pk').values(
        'id', 'first_name', 'last_name', 'email', 'phone',
    ))
    for owner in rows:
        owner['accounts_owned'] = counts.get(owner['id'], 0)
    return rows


@never_cache
@login_required(login_url='superadmin_login')
@require_http_methods(['GET', 'POST'])
def account_owners_api(request):
    if not is_accounts_super_admin(request.user.pk):
        return JsonResponse({'error': 'Permission denied.'}, status=403)
    if request.method == 'GET':
        return JsonResponse({'owners': owner_rows()})

    try:
        data = json.loads(request.body)
    except ValueError:
        return JsonResponse({'error': 'Invalid owner data.'}, status=400)
    if not isinstance(data, dict) or data.get('action') not in ('create', 'update', 'delete'):
        return JsonResponse({'error': 'Invalid owner action.'}, status=400)

    action = data['action']
    try:
        with transaction.atomic():
            owner = None
            if action != 'create':
                owner_id = data.get('id')
                if type(owner_id) is not int or not 0 < owner_id <= 2147483647:
                    return JsonResponse({'error': 'Invalid owner ID.'}, status=400)
                owner = AccountOwner.objects.select_for_update().filter(pk=owner_id).first()
                if owner is None:
                    return JsonResponse({'error': 'Account owner not found.'}, status=404)

            if action == 'delete':
                if AccountOwnerShare.objects.filter(owner_id=owner.pk).exists():
                    return JsonResponse({'error': 'This owner has account assignments or ownership history.'}, status=409)
                owner.delete()
            else:
                form = AccountOwnerForm(data, instance=owner)
                if not form.is_valid():
                    return JsonResponse({'error': next(iter(form.errors.values()))[0]}, status=400)
                form.save()
    except IntegrityError:
        return JsonResponse({'error': 'The owner could not be saved because of a database conflict.'}, status=409)

    return JsonResponse({'owners': owner_rows()}, status=201 if action == 'create' else 200)
