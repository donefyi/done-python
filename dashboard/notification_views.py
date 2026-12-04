from html import unescape
import json

from django import forms
from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.db.models import F, Max
from django.http import JsonResponse
from django.shortcuts import get_object_or_404
from django.utils import timezone
from django.utils.html import escape, strip_tags
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods

from legacydb.models import NotificationContent, Notifications


RECIPIENTS = {'13': 'GM / Admin', '7': 'HR', '15': 'Manager', '10': 'Department Head',
              '6': 'User', '12': 'Online User'}


class NotificationRuleForm(forms.Form):
    title = forms.CharField(max_length=250)
    message = forms.CharField(max_length=20000, widget=forms.Textarea)
    recipients = forms.MultipleChoiceField(choices=RECIPIENTS.items())
    email = forms.BooleanField(required=False)
    app = forms.BooleanField(required=False)
    done_mail = forms.BooleanField(required=False)
    daily_reminder = forms.BooleanField(required=False)

    def clean(self):
        data = super().clean()
        if not any(data.get(channel) for channel in ('email', 'app', 'done_mail')):
            raise forms.ValidationError('Choose at least one delivery channel.')
        values = []
        for raw in self.data.getlist('reminder'):
            if not raw.strip():
                continue
            try:
                offset = int(raw)
                if abs(offset) > 365:
                    raise ValueError
            except ValueError:
                raise forms.ValidationError('Enter reminder offsets in whole days from -365 to 365.')
            values.append(str(offset))
        if len(values) > 20:
            raise forms.ValidationError('Add up to 20 reminders.')
        data['reminders'] = list(dict.fromkeys(values))
        return data


def legacy_values(raw):
    try:
        parsed = json.loads(raw or '[]')
    except (TypeError, ValueError):
        return []
    if isinstance(parsed, dict):
        parsed = parsed.values()
    elif not isinstance(parsed, list):
        return []
    return [str(value) for value in parsed]


def rule_data(rule):
    return {
        'id': rule.pk, 'title': rule.title, 'email': bool(rule.email), 'app': bool(rule.app),
        'done_mail': bool(rule.done_mail), 'daily_reminder': bool(rule.daily_reminder),
        'recipients': legacy_values(rule.recipients), 'reminders': legacy_values(rule.reminder),
    }


def rule_message(rule):
    lines = NotificationContent.objects.filter(notification_id=rule.pk).order_by('pk').values_list('content', flat=True)
    return unescape(strip_tags('\n'.join(lines))).strip() or unescape(strip_tags(rule.message or '')).strip()


@never_cache
@login_required(login_url='superadmin_login')
@require_http_methods(['GET', 'POST'])
def notification_rules(request, rule_id=None):
    if not getattr(request, 'dashboard_granted', False):
        return JsonResponse({'error': 'Permission denied.'}, status=403)

    if request.method == 'GET':
        if rule_id is None:
            rules = Notifications.objects.order_by(F('rank').asc(nulls_last=True), 'pk')
            return JsonResponse({'rules': [rule_data(rule) for rule in rules]})
        rule = get_object_or_404(Notifications, pk=rule_id)
        return JsonResponse({**rule_data(rule), 'message': rule_message(rule)})

    form = NotificationRuleForm(request.POST)
    if not form.is_valid():
        return JsonResponse({'error': ' '.join(message for errors in form.errors.values() for message in errors)}, status=400)
    data = form.cleaned_data
    with transaction.atomic():
        if rule_id is None:
            last_rank = Notifications.objects.aggregate(last_rank=Max('rank'))['last_rank']
            rule = Notifications(created=timezone.now(), rank=0 if last_rank is None else last_rank + 1)
        else:
            rule = get_object_or_404(Notifications.objects.select_for_update(), pk=rule_id)
        message_changed = rule_id is None or data['message'] != rule_message(rule)
        if message_changed:
            lines = data['message'].splitlines()
            rule.message = '\n'.join(f'<p>{escape(line)}</p>' for line in lines)
        rule.title = data['title']
        for field in ('email', 'app', 'done_mail', 'daily_reminder'):
            setattr(rule, field, int(data[field]))
        rule.recipients = json.dumps(data['recipients'])
        rule.reminder = json.dumps(data['reminders'])
        rule.save()
        if message_changed:
            NotificationContent.objects.filter(notification_id=rule.pk).delete()
            NotificationContent.objects.bulk_create(
                NotificationContent(notification_id=rule.pk, content=escape(line)) for line in lines
            )
    return JsonResponse({'id': rule.pk, 'message': 'Notification rule saved.'}, status=201 if rule_id is None else 200)
