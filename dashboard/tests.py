from urllib.parse import urlencode
from unittest.mock import patch
from types import SimpleNamespace

from django.http import Http404
from django.test import Client, RequestFactory, TestCase
from django.urls import resolve, reverse

from .models import SupportConversation, SupportMessage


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
        queue = self.send('support_inbox', self.staff, embedded=True)
        self.assertContains(queue, 'class="uq-queue"')
        self.assertContains(queue, 'Sally Rowe')
        self.assertContains(queue, 'id="live-help-stats"')
        self.assertContains(queue, thread.subject)
        self.assertNotContains(queue, '<!doctype html>')
        self.assertEqual(self.send('support_inbox', self.other, embedded=True).status_code, 403)

        client = Client(enforce_csrf_checks=True)
        url = reverse('support_inbox_thread', args=[thread.pk]) + '?status=open'
        headers = {'HTTP_X_LIVE_HELP': 'dashboard'}
        with patch('django.contrib.auth.middleware.auth.get_user', return_value=self.staff):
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