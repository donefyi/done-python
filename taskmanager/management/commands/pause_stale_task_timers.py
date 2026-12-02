
from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

from taskmanager.models import DevelopmentTaskTracking
from taskmanager.views import pause_stale_tracking


class Command(BaseCommand):

    help = 'Automatically pause task timers after 30 minutes of inactivity.'

    def handle(self, *args, **options):

        now = timezone.now()

        # Find potentially stale running timers.
        stale_ids = list(
            DevelopmentTaskTracking.objects.filter(
                status='RUNNING',
                updated_at__lte=now - timezone.timedelta(minutes=5)
            ).values_list('id', flat=True)
        )

        paused_count = 0

        for tracking_id in stale_ids:

            try:

                with transaction.atomic():

                    tracking = DevelopmentTaskTracking.objects.select_for_update().filter(
                        id=tracking_id,
                        status='RUNNING'
                    ).first()

                    if not tracking:
                        continue

                    # Recheck the timestamp after acquiring the lock.
                    if pause_stale_tracking(tracking, timezone.now()):
                        paused_count += 1

            except Exception as e:

                self.stderr.write(
                    self.style.ERROR(
                        f'Unable to process tracking ID {tracking_id}: {e}'
                    )
                )

        self.stdout.write(
            self.style.SUCCESS(
                f'Stale timer cleanup completed. Paused: {paused_count}'
            )
        )
