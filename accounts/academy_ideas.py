"""Submit ideas through the CI mailbox and list the learner's own submissions."""

from html import unescape
from smtplib import SMTPException

from django.core.exceptions import ValidationError
from django.core.mail import send_mail
from django.core.validators import validate_email
from django.db import transaction
from django.db.models import Q
from django.utils import timezone
from django.utils.html import escape, strip_tags

from legacydb.models import EvalSettings, Messagess, Mreciver, UserLocations, Users


CATEGORIES = ("General", "Guest Experience", "Operations", "Team Culture", "Menu")
SUBJECT_PREFIX = "MY IDEA - "


def submitted_ideas(user_id):
    own_messages = Mreciver.objects.filter(reciver=user_id).values("messageid")
    messages = Messagess.objects.filter(
        Q(recivers=str(user_id)) | Q(recivers="0", pk__in=own_messages),
        is_idea=1, isdraft=0, trash=0,
    ).order_by("-created", "-pk")
    return [
        {"message": unescape(strip_tags((row.content or "").replace("<br>", "\n"))), "date": row.created,
         "anonymous": row.recivers == "0",
         "category": row.subject.removeprefix(SUBJECT_PREFIX) if row.subject.startswith(SUBJECT_PREFIX) else "General"}
        for row in messages
    ]


@transaction.atomic
def save_idea(user, category, text, anonymous=False):
    subject = "MY IDEA" if category == "General" else SUBJECT_PREFIX + category
    message = Messagess.objects.create(
        sender=1, recivers="0" if anonymous else str(user.pk), subject=subject, content=escape(text).replace("\n", "<br>"),
        isdraft=0, created=timezone.now(), parent_id=0, attech="0", trash=0, is_idea=1, is_done=0,
    )
    Mreciver.objects.create(messageid=message.pk, reciver=user.pk, isread=0, trash=0, archive=0)
    return message


def notify_management(user, location_id, category, text, anonymous=False):
    routing = EvalSettings.objects.filter(location_id=location_id, userid=user.account_id).order_by("pk").first()
    location_members = UserLocations.objects.filter(location_id=location_id).values("user_id")
    recipients = list(Users.objects.filter(
        Q(user_type=13) | Q(user_type=7, pk__in=location_members), account_id=user.account_id, active=1,
    ).values_list("email", flat=True))
    if routing:
        recipients += [routing.gm_email, routing.hr_email]
    emails = {}
    for value in recipients:
        address = (value or "").strip()
        try:
            validate_email(address)
        except ValidationError:
            continue
        emails.setdefault(address.casefold(), address)
    if not emails:
        return False
    name = "Anonymous" if anonymous else (" ".join(filter(None, (user.first_name, user.last_name))) or user.username)
    try:
        # Separate messages keep the configured recipients' email addresses private.
        results = [send_mail("Idea", f"From: {name}\nCategory: {category}\n\n{text}", None, [address])
                   for address in emails.values()]
        return all(result == 1 for result in results)
    except (SMTPException, OSError, ValueError):
        return False
