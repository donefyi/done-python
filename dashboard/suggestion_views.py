from html import unescape

from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db.models import Q
from django.http import JsonResponse
from django.shortcuts import render
from django.utils import timezone
from django.utils.html import strip_tags
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET, require_POST

from legacydb.models import DoneTasks, Users


STATUS_LABELS = {0: 'Rejected', 1: 'Pending', 3: 'Accepted'}


@never_cache
@login_required(login_url='superadmin_login')
@require_GET
def suggestions_list(request):
    if request.user.user_type != 0:
        return JsonResponse({'error': 'Permission denied.'}, status=403)

    context = suggestion_list_context(request)
    if request.headers.get('X-Dashboard-Fragment') == 'suggestions':
        return render(request, 'dashboard/superadmin/views/suggestions_list.html', context)

    from .views import superadmin_dashboard

    return superadmin_dashboard(request, suggestions_context=context)


def suggestion_list_context(request):
    suggestions = DoneTasks.objects.filter(is_deleted=0).order_by('-created', '-pk')
    status = request.GET.get('status')
    search = request.GET.get('q', '').strip()[:250]
    if status in ('0', '1', '3'):
        suggestions = suggestions.filter(status=int(status))
    if search:
        suggestions = suggestions.filter(Q(subject__icontains=search) | Q(message__icontains=search))

    page = Paginator(suggestions.values('id', 'subject', 'message', 'status', 'created', 'user_id'), 10).get_page(request.GET.get('page'))
    authors = {
        user.pk: f'{user.first_name or ""} {user.last_name or ""}'.strip()
        for user in Users.objects.filter(pk__in={row['user_id'] for row in page}).only('first_name', 'last_name')
    }
    for row in page:
        row['author'] = authors.get(row['user_id']) or f"User #{row['user_id']}"
        row['status_label'] = STATUS_LABELS.get(row['status'], f"Status {row['status']}")
        row['message'] = unescape(strip_tags(row['message']))

    return {'page': page, 'suggestion_search': search, 'suggestion_status_filter': status,
            'can_update_suggestions': getattr(request, 'dashboard_role', None) == 'SUPER_ADMIN'}


@never_cache
@login_required(login_url='superadmin_login')
@require_POST
def suggestion_status(request, suggestion_id):
    if request.user.user_type != 0:
        return JsonResponse({'error': 'Permission denied.'}, status=403)

    status = request.POST.get('status')
    if status not in ('0', '3'):
        return JsonResponse({'error': 'Select Accepted or Rejected.'}, status=400)

    updated = DoneTasks.objects.filter(pk=suggestion_id, is_deleted=0).update(
        status=int(status), updated=timezone.now(),
    )
    if not updated:
        return JsonResponse({'error': 'Suggestion no longer exists.'}, status=404)
    return JsonResponse({'status': int(status)})
