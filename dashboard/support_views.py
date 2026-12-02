from functools import wraps

from django import forms
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db import transaction
from django.http import HttpResponseForbidden, HttpResponseNotFound
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.cache import never_cache
from django.views.decorators.clickjacking import xframe_options_exempt
from django.views.decorators.http import require_http_methods

from .models import SupportConversation, SupportMessage


def allow_website_chat_frame(view):
    @xframe_options_exempt
    @wraps(view)
    def wrapped(request, *args, **kwargs):
        response = view(request, *args, **kwargs)
        response.headers['Content-Security-Policy'] = (
            "frame-ancestors 'self' https://done.fyi https://www.done.fyi https://dev.done.fyi"
        )
        return response

    return wrapped


class ReplyForm(forms.Form):
    body = forms.CharField(label='Message', max_length=4000, widget=forms.Textarea(attrs={'rows': 4}))


class StartConversationForm(ReplyForm):
    subject = forms.CharField(max_length=150)
    field_order = ['subject', 'body']


@never_cache
@login_required(login_url='support_login')
@require_http_methods(['GET', 'POST'])
def live_help(request, conversation_id=None, *, staff=False):
    if not request.user.is_active or (staff and getattr(request.user, 'user_type', None) != 0):
        return HttpResponseForbidden()

    inbox_url = 'support_inbox' if staff else 'support_home'
    thread_url = 'support_inbox_thread' if staff else 'support_thread'
    conversations = SupportConversation.objects.all()
    if not staff:
        conversations = conversations.filter(requester_id=request.user.pk)

    embedded = staff and request.headers.get('X-Live-Help') == 'dashboard'

    thread = None
    if conversation_id is None:
        form = None if staff else StartConversationForm(request.POST if request.method == 'POST' else None)
        if request.method == 'POST':
            if staff:
                return HttpResponseNotFound()
            if form.is_valid():
                with transaction.atomic():
                    thread = conversations.create(
                        requester_id=request.user.pk, subject=form.cleaned_data['subject']
                    )
                    SupportMessage.objects.create(conversation=thread, body=form.cleaned_data['body'])
                return redirect(thread_url, conversation_id=thread.pk)
    else:
        form = ReplyForm()
        if request.method == 'POST':
            action = request.POST.get('action')
            with transaction.atomic():
                thread = get_object_or_404(conversations.select_for_update(), pk=conversation_id)
                if action == 'resolve' and staff:
                    if not thread.resolved:
                        thread.resolved = True
                        thread.save(update_fields=['resolved', 'updated_at'])
                    if not embedded:
                        return redirect(thread_url, conversation_id=thread.pk)
                elif action != 'reply':
                    return HttpResponseForbidden()
                elif thread.resolved:
                    if not embedded:
                        return redirect(thread_url, conversation_id=thread.pk)
                else:
                    form = ReplyForm(request.POST)
                    if form.is_valid():
                        SupportMessage.objects.create(
                            conversation=thread, from_support=staff, body=form.cleaned_data['body']
                        )
                        thread.save(update_fields=['updated_at'])
                        if not embedded:
                            return redirect(thread_url, conversation_id=thread.pk)
                        form = ReplyForm()
        else:
            thread = get_object_or_404(conversations, pk=conversation_id)

    status = request.GET.get('status', 'all')
    search = request.GET.get('q', '').strip()[:150] if embedded else ''
    if search:
        conversations = conversations.filter(subject__icontains=search)
    if status in ('open', 'resolved'):
        conversations = conversations.filter(resolved=status == 'resolved')
    queue = Paginator(conversations, 30).get_page(request.GET.get('page'))

    template = 'dashboard/superadmin/views/live_help_inbox.html' if embedded else 'dashboard/support.html'
    return render(request, template, {
        'search': search,
        'staff': staff,
        'inbox_url': inbox_url,
        'thread_url': thread_url,
        'queue': queue,
        'status': status,
        'thread': thread,
        'thread_messages': thread.messages.all() if thread else (),
        'form': form,
    })
