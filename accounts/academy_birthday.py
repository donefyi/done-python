import json
import re
from datetime import time, timedelta
from urllib.parse import urlsplit
from uuid import uuid4
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from django import forms
from django.core.files.storage import default_storage
from django.db import transaction
from django.utils import timezone

from legacydb import models

from .academy_home_labels import plain_text
from .academy_template_settings import video_upload
from .academy_wiki import wiki_media_url
from .models import BirthdayCardDelivery, LocationBirthdayCard


FONTS = {
    "fraunces": ("Fraunces", "'Fraunces', serif"),
    "inter": ("Inter", "'Inter', sans-serif"),
    "georgia": ("Georgia", "Georgia, serif"),
    "brush": ("Brush Script", "'Brush Script MT', cursive"),
    "mono": ("IBM Plex Mono", "'IBM Plex Mono', monospace"),
}
SCHEDULES = {
    "day_0800": ("On the day at 8:00 AM", time(8), 0),
    "day_0900": ("On the day at 9:00 AM", time(9), 0),
    "eve_1700": ("Day before at 5:00 PM", time(17), 1),
}
COLOR = r"#[0-9a-fA-F]{6}"
VIDEO_SUFFIXES = (".mp4", ".webm", ".mov")


def card_style(background, text_color, font):
    if (all(isinstance(value, str) for value in (background, text_color, font))
            and re.fullmatch(COLOR, background) and re.fullmatch(COLOR, text_color) and font in FONTS):
        return f"background-color:{background};color:{text_color};font-family:{FONTS[font][1]}"
    return ""


def is_video(value):
    return value.split("?", 1)[0].split("#", 1)[0].lower().endswith(VIDEO_SUFFIXES)


def legacy_defaults(brand_id):
    old = models.BirthdayCardSettings.objects.filter(brand_id=brand_id).order_by("pk").first()
    if not old:
        return {}
    values = {}
    message = "\n".join(filter(None, map(plain_text, (old.first_line_text, old.second_line_text))))
    if message:
        values["message"] = message
    if old.image:
        values["media"] = old.image
    for key, value in (("background", old.background_color), ("text_color", old.font_color)):
        if re.fullmatch(COLOR, value or ""):
            values[key] = value
    return values


class CardForm(forms.Form):
    enabled = forms.BooleanField(required=False)
    message = forms.CharField(max_length=2000)
    media_url = forms.URLField(max_length=2000, required=False, assume_scheme="https")
    background = forms.RegexField(COLOR + r"\Z")
    text_color = forms.RegexField(COLOR + r"\Z")
    font = forms.ChoiceField(choices=[(key, label) for key, (label, _) in FONTS.items()])
    remove_media = forms.BooleanField(required=False)

    def clean_media_url(self):
        value = self.cleaned_data["media_url"]
        if value:
            parsed = urlsplit(value)
            if parsed.scheme != "https" or parsed.username is not None:
                raise forms.ValidationError("Enter an HTTPS media URL.")
        return value


def uploaded_media(files):
    file = files.get("media")
    if not file:
        return ""
    if file.name.lower().endswith(VIDEO_SUFFIXES):
        _, extension, _ = video_upload(file)
    else:
        image = forms.ImageField().clean(file)
        extension = {"PNG": "png", "JPEG": "jpg", "WEBP": "webp"}.get(image.image.format)
        if not extension or image.size > 10 * 1024 * 1024:
            raise forms.ValidationError("Choose a PNG, JPEG, or WebP image under 10 MB.")
    file.seek(0)
    return default_storage.save(f"birthday_{uuid4().hex}.{extension}", file)


def location_zone(name):
    try:
        return ZoneInfo(name or "UTC")
    except (ValueError, ZoneInfoNotFoundError):
        return timezone.get_default_timezone()


def due_birthdays(card, now, zone):
    local = now.astimezone(zone)
    _, send_time, lead = SCHEDULES[card.schedule]
    if local.time() < send_time:
        return []
    birthday = local.date() + timedelta(days=lead)
    members = models.UserLocations.objects.filter(location_id=card.location_id)
    brand_members = models.UsersBrands.objects.filter(brand_id=card.brand_id, active=1)
    users = models.Users.objects.filter(
        pk__in=members.values("user_id"), active=1, account_id__isnull=False,
        dob__month=birthday.month, dob__day=birthday.day,
    ).filter(pk__in=brand_members.values("user_id")).exclude(user_type=0)
    return [(user, birthday) for user in users.only("pk", "account_id", "first_name", "username")]


@transaction.atomic
def deliver(card, user, birthday, now):
    _, created = BirthdayCardDelivery.objects.get_or_create(card=card, user_id=user.pk, birthday=birthday)
    if not created:
        return False
    text = card.message.replace("{name}", user.first_name or user.username or "team member")
    meta = {"text": text, "birthday_card": {
        "background": card.background, "text_color": card.text_color, "font": card.font,
    }}
    if card.media:
        meta["video" if is_video(card.media) else "image"] = card.media
    audience = {"brand": [card.brand_id], "location": [card.location_id]}
    common = {"account_id": user.account_id, "content_id": user.pk, "deleted": 0, "created_at": now}
    models.Posts.objects.create(**common, user_id=user.pk, type="birthday",
                                meta=json.dumps(meta), assign_detail=json.dumps(audience))
    sender = models.Users.objects.filter(pk=card.updated_by, account_id=user.account_id).values_list("pk", flat=True).first()
    models.Posts.objects.create(**common, user_id=sender or user.pk, type="post",
                                meta=json.dumps({**meta, "type": "dm"}),
                                assign_detail=json.dumps({**audience, "users": [user.pk]}))
    return True


def preview_media(value):
    return wiki_media_url(value) if value else ""
