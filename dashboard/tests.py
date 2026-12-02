from types import SimpleNamespace

from django.http import Http404
from django.test import RequestFactory, TestCase
from django.urls import resolve, reverse

from .models import SupportConversation, SupportMessage


class LiveHelpTests(TestCase):
    def setUp(self):
        self.factory = RequestFactory()
        self.requester = SimpleNamespace(pk=20, user_type=5, is_authenticated=True, is_active=True)
        self.staff = SimpleNamespace(pk=7, user_type=0, is_authenticated=True, is_active=True)
        self.other = SimpleNamespace(pk=21, user_type=5, is_authenticated=True, is_active=True)

    def send(self, route, user, conversation_id=None, data=None):
        kwargs = {'conversation_id': conversation_id} if conversation_id else {}
        url = reverse(route, kwargs=kwargs)
        request = self.factory.get(url) if data is None else self.factory.post(url, data)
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