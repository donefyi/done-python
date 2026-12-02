from datetime import timedelta

from django.db.models import Q
from django.utils import timezone

from accounts.models import UserLoginLog


class UserActivityMiddleware:

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):

        response = self.get_response(request)

        if request.user.is_authenticated:

            tracking_token = request.session.get(
                'login_tracking_token'
            )

            if tracking_token:

                now = timezone.now()
                cutoff = now - timedelta(seconds=60)

                UserLoginLog.objects.filter(
                    user_id=request.user.pk,
                    session_key=tracking_token,
                    status='active'
                ).filter(
                    Q(last_activity_at__isnull=True) |
                    Q(last_activity_at__lt=cutoff)
                ).update(
                    last_activity_at=now
                )

        return response