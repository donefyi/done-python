from django.core.management.base import BaseCommand
from django.utils import timezone

from accounts.academy_birthday import SCHEDULES, deliver, due_birthdays, location_zone
from accounts.models import LocationBirthdayCard
from legacydb.models import Locations


class Command(BaseCommand):
    help = "Post due Academy birthday cards to the Feed and send direct messages."

    def handle(self, *args, **options):
        now = timezone.now()
        cards = LocationBirthdayCard.objects.filter(enabled=True, schedule__in=SCHEDULES)
        zones = dict(Locations.objects.filter(pk__in=cards.values("location_id"), active=1).values_list("pk", "timezone"))
        sent = 0
        for card in cards.iterator():
            if card.location_id in zones:
                for user, birthday in due_birthdays(card, now, location_zone(zones[card.location_id])):
                    sent += deliver(card, user, birthday, now)
        self.stdout.write(f"Delivered {sent} birthday cards.")
