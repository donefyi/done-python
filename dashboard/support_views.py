from functools import wraps

from django import forms
from django.conf import settings
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db import transaction
from django.db.models import Count, Exists, OuterRef, Q, Subquery
from django.http import HttpResponse, HttpResponseForbidden, HttpResponseNotFound, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.cache import never_cache
from django.views.decorators.clickjacking import xframe_options_exempt
from django.views.decorators.http import require_GET, require_http_methods

from legacydb.models import Users

from teamaccounts.dashboard_access import dashboard_access

from .models import SupportConversation, SupportImage, SupportMessage
from .support_ai import first_reply, suggested_reply
from .support_images import clean_chat_image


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


class RequesterReplyForm(ReplyForm):
    body = forms.CharField(
        label='Message', max_length=4000, required=False, widget=forms.Textarea(attrs={'rows': 4}),
    )
    image = forms.FileField(
        label='Attach an image',
        required=False,
        help_text='JPEG, PNG, or WebP up to 4 MB.',
        widget=forms.ClearableFileInput(attrs={'accept': 'image/jpeg,image/png,image/webp'}),
    )

    def clean_image(self):
        upload = self.cleaned_data['image']
        return clean_chat_image(upload) if upload else None

    def clean(self):
        data = super().clean()
        if not self.errors and not (data.get('body') or data.get('image')):
            raise forms.ValidationError('Enter a message or attach an image.')
        return data


class StartConversationForm(RequesterReplyForm):
    subject = forms.CharField(max_length=150)
    field_order = ['subject', 'body', 'image']


def save_chat_message(thread, data, *, staff=False):
    message = SupportMessage.objects.create(conversation=thread, from_support=staff, body=data['body'])
    if data.get('image'):
        SupportImage.objects.create(message=message, content=data['image'])


@never_cache
@login_required(login_url='support_login')
@require_GET
def support_image(request, message_id):
    if not request.user.is_active:
        return HttpResponseForbidden()

    images = SupportImage.objects.all()
    role, permissions = dashboard_access(request.user)
    if role != 'SUPER_ADMIN' and 'live_help' not in permissions:
        images = images.filter(message__conversation__requester_id=request.user.pk)
    image = get_object_or_404(images, message_id=message_id)
    response = HttpResponse(bytes(image.content), content_type='image/webp')
    response.headers['X-Content-Type-Options'] = 'nosniff'
    return response


def add_ai_reply(thread, message, *, has_attachment=False):
    if has_attachment:
        reply = first_reply(thread.subject, message, has_attachment=True)
    else:
        reply = first_reply(thread.subject, message)
    if not reply:
        return
    handoff = reply.upper() == 'HANDOFF' or reply.upper().startswith('HANDOFF:')
    if handoff:
        reply = reply.partition(':')[2].strip() or (
            'Thanks for your message. The support team can follow up on this.'
        )

    with transaction.atomic():
        unchanged = SupportConversation.objects.select_for_update().filter(
            pk=thread.pk, updated_at=thread.updated_at, resolved=False,
        ).first()
        if unchanged:
            SupportMessage.objects.create(
                conversation=unchanged, from_support=True, from_ai=True, body=reply,
            )
            unchanged.awaiting_staff = handoff or has_attachment
            unchanged.save(update_fields=['awaiting_staff', 'updated_at'])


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
        form = None if staff else StartConversationForm()
        if request.method == 'POST':
            if staff:
                return HttpResponseNotFound()
            form = StartConversationForm(request.POST, request.FILES)
            if form.is_valid():
                with transaction.atomic():
                    thread = conversations.create(
                        requester_id=request.user.pk, subject=form.cleaned_data['subject']
                    )
                    save_chat_message(thread, form.cleaned_data)
                if request.POST.get('action') != 'staff':
                    add_ai_reply(
                        thread, form.cleaned_data['body'], has_attachment=bool(form.cleaned_data['image']),
                    )
                return redirect(thread_url, conversation_id=thread.pk)
    else:
        reply_form = ReplyForm if staff else RequesterReplyForm
        form = reply_form()
        if request.method == 'POST':
            action = request.POST.get('action')
            if action == 'suggest':
                if not embedded:
                    return HttpResponseForbidden()
                thread = get_object_or_404(conversations, pk=conversation_id)
                if thread.resolved:
                    return JsonResponse({'error': 'This conversation is resolved.'}, status=409)
                latest = list(thread.messages.order_by('-pk')[:8])
                transcript = [
                    {
                        'speaker': 'AI' if entry.from_ai else 'Support' if entry.from_support else 'Requester',
                        'message': entry.body[:1200],
                    }
                    for entry in reversed(latest)
                ]
                draft = suggested_reply(thread.subject, transcript, request.POST.get('previous', '')[:4000])
                if not draft:
                    return JsonResponse({'error': 'Could not generate a draft. Please try again.'}, status=503)
                return JsonResponse({'draft': draft})
            ai_message = None
            with transaction.atomic():
                thread = get_object_or_404(conversations.select_for_update(), pk=conversation_id)
                if action == 'resolve' and staff:
                    if not thread.resolved:
                        thread.resolved = True
                        thread.save(update_fields=['resolved', 'updated_at'])
                    if not embedded:
                        return redirect(thread_url, conversation_id=thread.pk)
                elif action == 'staff' and not staff:
                    if not thread.resolved:
                        thread.awaiting_staff = True
                        thread.save(update_fields=['awaiting_staff', 'updated_at'])
                    return redirect(thread_url, conversation_id=thread.pk)
                elif action != 'reply':
                    return HttpResponseForbidden()
                elif thread.resolved:
                    if not embedded:
                        return redirect(thread_url, conversation_id=thread.pk)
                else:
                    form = reply_form(request.POST, request.FILES)
                    if form.is_valid():
                        if not staff and not thread.awaiting_staff:
                            previous = thread.messages.last()
                            if previous and previous.from_ai:
                                ai_message = form.cleaned_data['body']
                        save_chat_message(thread, form.cleaned_data, staff=staff)
                        thread.awaiting_staff = not staff
                        thread.save(update_fields=['awaiting_staff', 'updated_at'])
                        form = reply_form()
            if ai_message is not None:
                add_ai_reply(thread, ai_message, has_attachment=bool(request.FILES.get('image')))
            if not embedded and not form.errors:
                return redirect(thread_url, conversation_id=thread.pk)
        else:
            thread = get_object_or_404(conversations, pk=conversation_id)

    inbox_counts = None
    if embedded:
        ai_messages = SupportMessage.objects.filter(conversation_id=OuterRef('pk'), from_ai=True)
        conversations = conversations.annotate(has_ai_reply=Exists(ai_messages))
        inbox_counts = conversations.aggregate(
            total=Count('pk'),
            ai_replied=Count('pk', filter=Q(has_ai_reply=True)),
            unresolved=Count('pk', filter=Q(resolved=False)),
            resolved_count=Count('pk', filter=Q(resolved=True)),
            needs_staff=Count('pk', filter=Q(resolved=False, awaiting_staff=True)),
        )
        latest_message = SupportMessage.objects.filter(
            conversation_id=OuterRef('pk')
        ).order_by('-pk')
        conversations = conversations.annotate(
            preview=Subquery(latest_message.values('body')[:1]),
        )

    status = request.GET.get('status', 'all')
    search = request.GET.get('q', '').strip()[:150] if embedded else ''
    if search:
        conversations = conversations.filter(subject__icontains=search)
    if status in ('open', 'resolved'):
        conversations = conversations.filter(resolved=status == 'resolved')
    if status == 'needs-staff' and staff:
        conversations = conversations.filter(resolved=False, awaiting_staff=True)
    if status == 'ai' and embedded:
        conversations = conversations.filter(has_ai_reply=True)
    queue = Paginator(conversations, 30).get_page(request.GET.get('page'))

    if embedded:
        requester_ids = {item.requester_id for item in queue}
        if thread:
            requester_ids.add(thread.requester_id)
        names = {
            user_id: f'{first or ""} {last or ""}'.strip()
            for user_id, first, last in Users.objects.filter(pk__in=requester_ids)
            .values_list('pk', 'first_name', 'last_name')
        }
        for item in queue:
            item.requester_name = names.get(item.requester_id) or f'User #{item.requester_id}'
        if thread:
            thread.requester_name = names.get(thread.requester_id) or f'User #{thread.requester_id}'

    template = 'dashboard/superadmin/views/live_help_inbox.html' if embedded else 'dashboard/support.html'
    return render(request, template, {
        'search': search,
        'inbox_counts': inbox_counts,
        'ai_enabled': bool(settings.ANTHROPIC_API_KEY and settings.LIVE_HELP_CLAUDE_MODEL),
        'staff': staff,
        'inbox_url': inbox_url,
        'thread_url': thread_url,
        'queue': queue,
        'status': status,
        'thread': thread,
        'thread_messages': thread.messages.annotate(
            has_image=Exists(SupportImage.objects.filter(message_id=OuterRef('pk'))),
        ) if thread else (),
        'form': form,
    })
