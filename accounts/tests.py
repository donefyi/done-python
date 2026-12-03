from datetime import date
from unittest.mock import patch

from django.template.loader import render_to_string
from django.test import SimpleTestCase, TestCase

from .create_views import ProvisionError, _validate_brands


class AccountCreationTests(SimpleTestCase):
    def test_brand_and_location_fields_use_legacy_types(self):
        brands = [{
            'name': 'Test brand',
            'active': False,
            'custom_app': True,
            'renew_date': '2027-12-01',
            'feature_ids': ['5'],
            'countries': [{
                'name': 'India',
                'locations': [{
                    'name': 'Test location',
                    'active': True,
                    'timezone': 'Asia/Kolkata',
                    'number_of_users': '20',
                    'renew_date': '2027-12-15',
                }],
            }],
        }]
        with patch('accounts.create_views.CompanyFeatures.objects.filter') as features:
            features.return_value.values_list.return_value = [5]
            (name, custom_app, active, renewal, feature_ids, countries), = _validate_brands(brands)
        self.assertEqual((name, custom_app, active, renewal.date(), feature_ids),
                         ('Test brand', True, False, date(2027, 12, 1), [5]))
        (country_name, (location,)), = countries
        loc_name, loc_active, user_limit, tz, loc_renewal = location
        self.assertEqual((country_name, loc_name, loc_active, user_limit, tz, loc_renewal.date()),
                         ('India', 'Test location', True, 20, 'Asia/Kolkata', date(2027, 12, 15)))

        brands[0]['countries'][0]['locations'][0]['timezone'] = 'Invalid/Timezone'
        with self.assertRaisesMessage(ProvisionError, 'Invalid timezone for Test location.'):
            _validate_brands(brands)

    def test_form_renders_ids_and_administrator_fields_for_submission(self):
        html = render_to_string('dashboard/superadmin/views/create_account.html', {
            'account_owners': [{'pk': 21, 'first_name': 'Test', 'last_name': 'Owner'}],
            'account_brand_features': [{'id': 5, 'title': 'Test feature'}],
            'account_live_training': [{'pk': 19, 'title': 'Train the Trainer', 'price': '4950'}],
            'account_integrations': [{'pk': 15, 'title': 'Test integration', 'price': '200'}],
        })
        self.assertIn('<option value="21">Test Owner</option>', html)
        self.assertIn('<option value="5">Test feature</option>', html)
        self.assertIn('data-package-id="15"', html)
        self.assertIn('data-group="live" data-package-id="19"', html)
        self.assertIn('id="ca-admin-email"', html)
        self.assertIn('id="ca-account-renewal"', html)

class AdministratorOnboardingTests(SimpleTestCase):
    def test_invitation_sets_legacy_password_and_cannot_be_reused(self):
        from types import SimpleNamespace
        from urllib.parse import urlsplit

        from django.test import RequestFactory

        from .admin_onboarding import send_administrator_invite
        from .legacy_password import verify_legacy_password

        user = SimpleNamespace(
            pk=42, email='admin@example.com', password='!account-invite:example',
        )
        request = RequestFactory().get('/', secure=True)
        with patch('accounts.admin_onboarding.send_mail', return_value=1) as send:
            self.assertTrue(send_administrator_invite(request, user))
        text = send.call_args.args[1]
        link = next(line for line in text.splitlines() if line.startswith('https://'))
        self.assertNotIn(user.password, link)
        path = urlsplit(link).path
        password = '4!Novel-Blue-Entry'
        with patch('accounts.admin_onboarding.pending_administrators') as pending:
            queryset = pending.return_value.filter.return_value
            queryset.first.side_effect = [user, user, None]
            queryset.update.return_value = 1
            self.assertContains(self.client.get(path, secure=True), 'Set your password')
            result = self.client.post(path, {
                'password': password, 'confirm': password,
            }, secure=True)
            self.assertContains(result, 'Password set')
            changes = queryset.update.call_args.kwargs
            self.assertEqual(changes['active'], 1)
            self.assertEqual(changes['resettoken'], '')
            self.assertTrue(verify_legacy_password(password, changes['password']))
            replay = self.client.post(path, {'password': password, 'confirm': password}, secure=True)
            self.assertContains(replay, 'Invitation unavailable', status_code=400)
            queryset.update.assert_called_once()

    def test_tampered_invitation_does_not_change_account(self):
        from types import SimpleNamespace

        from django.urls import reverse

        path = reverse('administrator_set_password', args=[42, 'invalid-signature'])
        with patch('accounts.admin_onboarding.pending_administrators') as pending:
            queryset = pending.return_value.filter.return_value
            queryset.first.return_value = SimpleNamespace(
                pk=42, email='admin@example.com', password='!account-invite:example',
            )
            self.assertContains(self.client.post(path, {
                'password': '4!Novel-Blue-Entry', 'confirm': '4!Novel-Blue-Entry',
            }), 'Invitation unavailable', status_code=400)
            queryset.update.assert_not_called()

class PointOfContactTests(TestCase):
    def test_contact_fields_are_saved_separately_and_returned_in_account_details(self):
        from types import SimpleNamespace
        from django.urls import reverse
        from .create_views import _validate_contact
        from .models import AccountContact

        contact = _validate_contact({
            'first_name': ' Sam ', 'last_name': 'Patel', 'email': 'sam@example.com',
            'phone': '+1 555 0100', 'role': 'Operations',
        })
        AccountContact.objects.create(account_id=42, **contact)
        staff = SimpleNamespace(pk=1, is_authenticated=True)
        with (
            patch('django.contrib.auth.middleware.auth.get_user', return_value=staff),
            patch('accounts.views.is_accounts_super_admin', return_value=True),
            patch('accounts.views.Accounts.objects.filter') as accounts,
            patch('accounts.views.build_accounts_data', return_value=[{'company': 'Test Company'}]),
        ):
            accounts.return_value.first.return_value = SimpleNamespace(pk=42)
            response = self.client.get(reverse('account_detail', args=[42]))
        self.assertEqual(response.json()['account']['contact'], contact)

    def test_blank_contact_and_invalid_email(self):
        from .create_views import _validate_contact

        self.assertEqual(_validate_contact({'first_name': ' '}), {})
        with self.assertRaisesMessage(ProvisionError, 'Enter a valid Point of Contact email.'):
            _validate_contact({'email': 'invalid'})
