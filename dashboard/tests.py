import json
from io import BytesIO
from urllib.parse import urlencode
from unittest.mock import patch
from types import SimpleNamespace

from django.core.files.uploadedfile import SimpleUploadedFile
from django.http import Http404
from django.test import Client, RequestFactory, SimpleTestCase, TestCase, override_settings
from django.urls import resolve, reverse

from PIL import Image

from .models import SupportConversation, SupportImage, SupportMessage


@override_settings(ANTHROPIC_API_KEY='')
class LiveHelpTests(TestCase):
    def setUp(self):
        self.factory = RequestFactory()
        self.requester = SimpleNamespace(pk=20, user_type=5, is_authenticated=True, is_active=True)
        self.staff = SimpleNamespace(pk=7, user_type=0, is_authenticated=True, is_active=True)
        self.other = SimpleNamespace(pk=21, user_type=5, is_authenticated=True, is_active=True)

    def send(self, route, user, conversation_id=None, data=None, *, embedded=False):
        kwargs = {'conversation_id': conversation_id} if conversation_id else {}
        url = reverse(route, kwargs=kwargs)
        request = self.factory.get(url) if data is None else self.factory.post(url, data)
        if embedded:
            request.META['HTTP_X_LIVE_HELP'] = 'dashboard'
        request.user = user
        match = resolve(url)
        return match.func(request, **match.kwargs)

    def test_requester_and_staff_conversation(self):
        result = self.send('support_home', self.requester, data={
            'subject': 'Cannot open training', 'body': 'The page is blank.',
        })
        thread = SupportConversation.objects.get()
        self.assertRedirects(result, reverse('support_thread', args=[thread.pk]), fetch_redirect_response=False)
        self.assertContains(self.send('support_inbox', self.staff), thread.subject)
        self.assertContains(self.send('support_inbox_thread', self.staff, thread.pk), 'The page is blank.')

        self.send('support_inbox_thread', self.staff, thread.pk, {'action': 'reply', 'body': 'Please retry.'})
        self.assertContains(self.send('support_thread', self.requester, thread.pk), 'Please retry.')
        self.assertEqual(self.send('support_thread', self.requester, thread.pk, {'action': 'resolve'}).status_code, 403)
        self.send('support_inbox_thread', self.staff, thread.pk, {'action': 'resolve'})
        self.send('support_thread', self.requester, thread.pk, {'action': 'reply', 'body': 'Too late.'})
        thread.refresh_from_db()
        self.assertTrue(thread.resolved)
        self.assertContains(self.send('support_inbox', self.staff), thread.subject)
        self.assertEqual(SupportMessage.objects.count(), 2)

    def test_other_requesters_cannot_read_or_reply(self):
        thread = SupportConversation.objects.create(requester_id=self.requester.pk, subject='Private conversation')
        self.assertNotContains(self.send('support_home', self.other), thread.subject)
        with self.assertRaises(Http404):
            self.send('support_thread', self.other, thread.pk)
        with self.assertRaises(Http404):
            self.send('support_thread', self.other, thread.pk, {'action': 'reply', 'body': 'Other user'})
        self.assertEqual(self.send('support_inbox', self.other).status_code, 403)
        self.assertFalse(thread.messages.exists())

    def test_anonymous_requester_can_reach_sign_in(self):
        home = reverse('support_home')
        login = reverse('support_login')
        self.assertRedirects(self.client.get(home), f'{login}?next={home}')
        self.assertContains(self.client.get(login), 'Sign in to Live Help')
    @patch('dashboard.support_views.Users.objects.filter')
    def test_dashboard_inbox_renders_embedded_conversations_and_replies(self, users):
        users.return_value.values_list.return_value = [(self.requester.pk, 'Sally', 'Rowe')]
        thread = SupportConversation.objects.create(
            requester_id=self.requester.pk, subject='Training support'
        )
        SupportConversation.objects.create(
            requester_id=self.requester.pk, subject='AI answered this', awaiting_staff=False,
        )
        SupportConversation.objects.create(
            requester_id=self.requester.pk, subject='Already resolved', resolved=True,
        )
        queue = self.send('support_inbox', self.staff, embedded=True)
        self.assertContains(queue, 'data-unresolved-count="2"')
        self.assertContains(queue, 'class="uq-queue"')
        self.assertContains(queue, 'Sally Rowe')
        self.assertContains(queue, 'id="live-help-stats"')
        self.assertContains(queue, thread.subject)
        self.assertNotContains(queue, '<!doctype html>')
        self.assertEqual(self.send('support_inbox', self.other, embedded=True).status_code, 403)

        client = Client(enforce_csrf_checks=True)
        url = reverse('support_inbox_thread', args=[thread.pk]) + '?status=open'
        headers = {'HTTP_X_LIVE_HELP': 'dashboard'}
        with (
            patch('django.contrib.auth.middleware.auth.get_user', return_value=self.staff),
            patch('teamaccounts.dashboard_access.dashboard_access', return_value=('SUPER_ADMIN', set())),
        ):
            self.assertContains(client.get(url, **headers), 'csrfmiddlewaretoken')
            body = urlencode({
                'csrfmiddlewaretoken': client.cookies['csrftoken'].value,
                'action': 'reply',
                'body': 'Try refreshing.',
            })
            detail = client.post(url, data=body, content_type='application/x-www-form-urlencoded', **headers)
        self.assertContains(detail, 'name="status" value="open"')
        self.assertContains(detail, 'Try refreshing.')
        self.assertContains(detail, 'id="live-help-reply"')
        self.send('support_inbox_thread', self.staff, thread.pk, {'action': 'resolve'}, embedded=True)
        detail = self.send('support_inbox_thread', self.staff, thread.pk, embedded=True)
        self.assertContains(detail, 'Resolved')
        self.assertNotContains(detail, 'id="live-help-reply"')
        self.assertContains(detail, 'data-unresolved-count="1"')
    def test_website_can_frame_requester_pages_but_not_staff_inbox(self):
        response = self.client.get(reverse('support_login'))
        self.assertEqual(
            response.headers['Content-Security-Policy'],
            "frame-ancestors 'self' https://done.fyi https://www.done.fyi https://dev.done.fyi",
        )
        self.assertNotIn('X-Frame-Options', response.headers)
        thread = SupportConversation.objects.create(
            requester_id=self.requester.pk, subject='Website support'
        )
        requester_page = self.send('support_thread', self.requester, thread.pk)
        self.assertEqual(
            requester_page.headers['Content-Security-Policy'],
            response.headers['Content-Security-Policy'],
        )
        staff_page = self.client.get(reverse('support_inbox'))
        self.assertIn('X-Frame-Options', staff_page.headers)
        self.assertNotIn('Content-Security-Policy', staff_page.headers)
    @patch('dashboard.support_views.first_reply', return_value='Try reopening the DONE app.')
    def test_ai_replies_automatically_until_handed_to_staff(self, ai_reply):
        self.send('support_home', self.requester, data={
            'subject': 'App is stuck', 'body': 'What should I try?',
        })
        thread = SupportConversation.objects.get()
        ai_reply.assert_called_once_with('App is stuck', 'What should I try?')
        self.assertFalse(thread.awaiting_staff)
        answer = thread.messages.last()
        self.assertTrue(answer.from_ai)
        self.assertContains(self.send('support_thread', self.requester, thread.pk), 'AI Assistant')
        self.send('support_thread', self.requester, thread.pk, {
            'action': 'reply', 'body': 'What else should I try?',
        })
        ai_reply.assert_called_with('App is stuck', 'What else should I try?')
        self.assertEqual(thread.messages.filter(from_ai=True).count(), 2)
        self.send('support_thread', self.requester, thread.pk, {'action': 'staff'})
        self.send('support_thread', self.requester, thread.pk, {
            'action': 'reply', 'body': 'I would like a person to help.',
        })
        self.assertEqual(ai_reply.call_count, 2)
        thread.refresh_from_db()
        self.assertTrue(thread.awaiting_staff)

    @patch('dashboard.support_views.first_reply', return_value='HANDOFF: Thanks. Support can take a look.')
    def test_first_message_gets_acknowledgement_when_handed_off(self, ai_reply):
        self.send('support_home', self.requester, data={
            'subject': 'Training error', 'body': 'The page does not work.',
        })
        thread = SupportConversation.objects.get()
        self.assertTrue(thread.awaiting_staff)
        self.assertEqual(thread.messages.get(from_ai=True).body, 'Thanks. Support can take a look.')
        self.assertContains(self.send('support_thread', self.requester, thread.pk), 'Waiting for support')


    @patch('dashboard.support_views.first_reply', return_value=None)
    def test_ai_unavailable_and_explicit_staff_request_stay_in_queue(self, ai_reply):
        for action in ('ai', 'staff'):
            self.send('support_home', self.requester, data={
                'subject': action, 'body': 'Please help.', 'action': action,
            })
        self.assertEqual(SupportConversation.objects.filter(awaiting_staff=True).count(), 2)
        self.assertEqual(SupportMessage.objects.count(), 2)
        ai_reply.assert_called_once_with('ai', 'Please help.')
    @patch('dashboard.support_views.suggested_reply', return_value='Could you tell us what error you see?')
    def test_dashboard_suggestion_uses_transcript_without_sending_a_message(self, suggest):
        thread = SupportConversation.objects.create(requester_id=self.requester.pk, subject='Training issue')
        thread.messages.create(body='Training fails to open.')
        data = {'action': 'suggest', 'previous': 'Try again.'}
        forbidden = self.send('support_thread', self.requester, thread.pk, data, embedded=True)
        self.assertEqual(forbidden.status_code, 403)
        suggest.assert_not_called()

        response = self.send('support_inbox_thread', self.staff, thread.pk, data, embedded=True)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(json.loads(response.content)['draft'], 'Could you tell us what error you see?')
        suggest.assert_called_once_with('Training issue', [
            {'speaker': 'Requester', 'message': 'Training fails to open.'},
        ], 'Try again.')
        self.assertEqual(thread.messages.count(), 1)

        thread.resolved = True
        thread.save(update_fields=['resolved'])
        resolved = self.send('support_inbox_thread', self.staff, thread.pk, data, embedded=True)
        self.assertEqual(resolved.status_code, 409)
        self.assertEqual(suggest.call_count, 1)


    def test_requester_can_upload_images_and_only_owner_or_staff_can_open_them(self):
        file = BytesIO()
        Image.new('RGB', (24, 24), 'red').save(file, 'PNG')

        def upload():
            return SimpleUploadedFile('screenshot.png', file.getvalue(), content_type='image/png')

        response = self.send('support_home', self.requester, data={
            'subject': 'Screenshot', 'image': upload(),
        })
        self.assertEqual(response.status_code, 302)
        thread = SupportConversation.objects.get()
        response = self.send('support_thread', self.requester, thread.pk, {
            'action': 'reply', 'body': 'Another screenshot', 'image': upload(),
        })
        self.assertEqual(response.status_code, 302)
        self.assertEqual(thread.messages.count(), 2)
        self.assertEqual(SupportImage.objects.count(), 2)
        image_url = reverse('support_image', args=[thread.messages.first().pk])
        requester_page = self.send('support_thread', self.requester, thread.pk)
        self.assertContains(requester_page, image_url)
        with patch('dashboard.support_views.Users.objects.filter'):
            self.assertContains(
                self.send('support_inbox_thread', self.staff, thread.pk, embedded=True), image_url,
            )

        for user in (self.requester, self.staff):
            role_access = ('SUPER_ADMIN', set()) if user == self.staff else (None, set())
            with (
                patch('django.contrib.auth.middleware.auth.get_user', return_value=user),
                patch('dashboard.support_views.dashboard_access', return_value=role_access),
            ):
                image_response = self.client.get(image_url)
            self.assertEqual(image_response.status_code, 200)
            self.assertEqual(image_response.headers['Content-Type'], 'image/webp')
            with Image.open(BytesIO(image_response.content)) as image:
                self.assertEqual(image.size, (24, 24))
        with patch('django.contrib.auth.middleware.auth.get_user', return_value=self.other):
            self.assertEqual(self.client.get(image_url).status_code, 404)
        self.assertEqual(self.client.get(image_url).status_code, 302)

    def test_image_upload_rejects_non_image_content(self):
        response = self.send('support_home', self.requester, data={
            'subject': 'Invalid upload',
            'image': SimpleUploadedFile('fake.png', b'invalid data', content_type='image/png'),
        })
        self.assertContains(response, 'Upload a valid JPEG, PNG, or WebP image.')
        self.assertFalse(SupportConversation.objects.exists())


    @patch('dashboard.support_views.first_reply', return_value='HANDOFF: Thanks for the screenshot.')
    def test_image_only_first_message_gets_ai_acknowledgement_without_sending_image(self, ai_reply):
        file = BytesIO()
        Image.new('RGB', (24, 24), 'red').save(file, 'PNG')
        response = self.send('support_home', self.requester, data={
            'subject': 'Screenshot',
            'image': SimpleUploadedFile('image.png', file.getvalue(), content_type='image/png'),
        })
        self.assertEqual(response.status_code, 302)
        ai_reply.assert_called_once_with('Screenshot', '', has_attachment=True)
        thread = SupportConversation.objects.get()
        self.assertTrue(thread.awaiting_staff)
        self.assertEqual(thread.messages.get(from_ai=True).body, 'Thanks for the screenshot.')
        self.assertEqual(SupportImage.objects.count(), 1)


    def test_ai_filter_includes_handed_off_and_resolved_threads_with_ai_replies(self):
        for subject, resolved in [('Handed-off AI chat', False), ('Resolved AI chat', True)]:
            thread = SupportConversation.objects.create(
                requester_id=self.requester.pk, subject=subject, resolved=resolved,
            )
            thread.messages.create(body='First answer', from_support=True, from_ai=True)
            thread.messages.create(body='Another AI answer', from_support=True, from_ai=True)
            thread.messages.create(body='Staff follow-up', from_support=True)
        SupportConversation.objects.create(
            requester_id=self.requester.pk, subject='Staff-only chat',
        )

        with (
            patch('django.contrib.auth.middleware.auth.get_user', return_value=self.staff),
            patch('teamaccounts.dashboard_access.dashboard_access', return_value=('SUPER_ADMIN', set())),
            patch('dashboard.support_views.Users.objects.filter'),
        ):
            page = self.client.get(reverse('support_inbox'), {'status': 'ai'}, HTTP_X_LIVE_HELP='dashboard')

        self.assertContains(page, 'Handed-off AI chat')
        self.assertContains(page, 'Resolved AI chat')
        self.assertNotContains(page, 'Staff-only chat')
        self.assertContains(page, 'id="live-help-ai-count">(2)</span>')
        self.assertContains(page, 'AI replied', count=2)


@override_settings(
    ANTHROPIC_API_KEY='test-key',
    ANTHROPIC_WORKSPACE_ID='test-workspace',
    LIVE_HELP_CLAUDE_MODEL='claude-haiku-5-5',
)
class ClaudeSupportTests(SimpleTestCase):
    @patch('dashboard.support_ai.urlopen')
    def test_claude_message_reply_and_handoff(self, send):
        from .support_ai import first_reply

        for reply, expected in [('Try reopening the app.', 'Try reopening the app.'), ('HANDOFF: Thanks. Support can help.', 'HANDOFF: Thanks. Support can help.')]:
            with self.subTest(reply=reply):
                send.return_value = BytesIO(json.dumps({
                    'stop_reason': 'end_turn',
                    'content': [{'type': 'text', 'text': reply}],
                }).encode())
                self.assertEqual(first_reply('App issue', 'It is stuck.'), expected)
                request = send.call_args.args[0]
                payload = json.loads(request.data)
                self.assertEqual(request.full_url, 'https://api.anthropic.com/v1/messages')
                self.assertEqual(request.get_header('Authorization'), 'Bearer test-key')
                self.assertEqual(request.get_header('Anthropic-workspace-id'), 'test-workspace')
                self.assertEqual(payload['model'], 'claude-haiku-5-5')
                self.assertEqual(payload['messages'], [
                    {'role': 'user', 'content': 'Subject: App issue\nMessage: It is stuck.'},
                ])
    def test_missing_key_uses_staff_without_calling_claude(self):
        from .support_ai import first_reply

        with override_settings(ANTHROPIC_API_KEY=''), patch('dashboard.support_ai.urlopen') as send:
            self.assertIsNone(first_reply('App issue', 'Please help.'))
        send.assert_not_called()
class MasterPricingTests(TestCase):
    def test_saves_rates_and_package_prices_for_authorized_staff(self):
        from types import SimpleNamespace
        from .models import AccountPricing

        user = SimpleNamespace(pk=1, is_authenticated=True)
        payload = {
            'rates': {'primary': '200.50', 'other': '40', 'custom_app': '70', 'annual_discount': '20'},
            'integrations': {'3': '2499.95'},
        }
        url = reverse('save_master_pricing')
        with (
            patch('django.contrib.auth.middleware.auth.get_user', return_value=user),
            patch('teamaccounts.dashboard_access.dashboard_access', return_value=('SUPER_ADMIN', set())),
            patch('dashboard.pricing.is_accounts_super_admin', return_value=True) as allowed,
            patch('dashboard.pricing.CompanyIntegration.objects.select_for_update') as packages,
        ):
            packages.return_value.in_bulk.return_value = {}
            invalid = self.client.post(url, payload, content_type='application/json')
            self.assertEqual(invalid.status_code, 400)
            self.assertFalse(AccountPricing.objects.exists())

            from unittest.mock import Mock
            package = SimpleNamespace(price='1950', save=Mock())
            packages.return_value.in_bulk.return_value = {3: package}
            response = self.client.post(url, payload, content_type='application/json')
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response.json()['rates']['primary'], 200.50)
            self.assertEqual(str(AccountPricing.objects.get(pk=1).annual_discount), '20.00')
            self.assertEqual(package.price, '2499.95')
            package.save.assert_called_once_with(update_fields=['price'])

            allowed.return_value = False
            self.assertEqual(self.client.post(url, payload, content_type='application/json').status_code, 403)
