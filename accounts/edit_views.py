from django import forms
from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.http import HttpResponseForbidden
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods

from legacydb.models import Accounts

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


@never_cache
@login_required(login_url='superadmin_login')
@require_http_methods(['GET', 'POST'])
def edit_account(request, account_id):
    if not is_accounts_super_admin(request.user.pk):
        return HttpResponseForbidden()

    accounts = Accounts.objects.filter(delete_acc=0)
    back_url = reverse('superadmin_dashboard') + '?view=accountlist'

    def forms_for(account, data=None):
        contact = AccountContact.objects.filter(account_id=account.pk).first()
        return (
            AccountEditForm(data, instance=account),
            AccountContactEditForm(data, instance=contact, prefix='contact'),
        )

    if request.method == 'POST':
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
                return redirect(back_url)
    else:
        account = get_object_or_404(accounts, pk=account_id)
        account_form, contact_form = forms_for(account)

    return render(request, 'accounts/edit_account.html', {
        'account': account,
        'account_form': account_form,
        'contact_form': contact_form,
        'back_url': back_url,
    })
