"""Location-specific branding and media for the Academy shell."""

import logging
from uuid import uuid4

from django import forms
from django.core.files.storage import default_storage
from django.db import transaction

from legacydb.models import Locations

from .models import LocationTemplateSettings


logger = logging.getLogger(__name__)
MEDIA = ("logo", "intro_video", "outro_video")
COLORS = ("primary", "accent", "background")
TEXT = ("brand_name", "brand_description", *COLORS, "font")
IMAGE_TYPES = {"PNG": ("png", "image/png"), "JPEG": ("jpg", "image/jpeg"), "WEBP": ("webp", "image/webp")}


class TemplateSettingsForm(forms.Form):
    brand_name = forms.CharField(max_length=150, required=False)
    brand_description = forms.CharField(max_length=3000, required=False)
    primary = forms.RegexField(r"\A#[0-9a-fA-F]{6}\Z", error_messages={"invalid": "Enter a six-digit primary color."})
    accent = forms.RegexField(r"\A#[0-9a-fA-F]{6}\Z", error_messages={"invalid": "Enter a six-digit accent color."})
    background = forms.RegexField(r"\A#[0-9a-fA-F]{6}\Z", error_messages={"invalid": "Enter a six-digit background color."})
    font = forms.ChoiceField(choices=[("fraunces", "Fraunces"), ("inter", "Inter")])
    logo = forms.ImageField(required=False)
    intro_video = forms.FileField(required=False)
    outro_video = forms.FileField(required=False)
    remove_logo = forms.BooleanField(required=False)
    remove_intro_video = forms.BooleanField(required=False)
    remove_outro_video = forms.BooleanField(required=False)

    def clean_logo(self):
        file = self.cleaned_data["logo"]
        if file and (file.size > 900_000 or file.image.format not in IMAGE_TYPES):
            raise forms.ValidationError("Choose a PNG, JPEG, or WebP logo under 900 KB.")
        return file

    def clean_intro_video(self):
        return video_upload(self.cleaned_data["intro_video"])

    def clean_outro_video(self):
        return video_upload(self.cleaned_data["outro_video"])


def video_upload(file):
    if not file:
        return None
    if file.size > 40 * 1024 * 1024:
        raise forms.ValidationError("Choose a video under 40 MB.")
    header = file.read(512)
    file.seek(0)
    if len(header) >= 16 and header[4:8] == b"ftyp" and header[8:12] != b"qt  ":
        return file, "mp4", "video/mp4"
    if header.startswith(b"\x1a\x45\xdf\xa3") and b"\x42\x82\x84webm" in header:
        return file, "webm", "video/webm"
    raise forms.ValidationError("Choose a video in MP4 or WebM format.")


def theme_payload(theme):
    return {
        **{name: getattr(theme, name) for name in TEXT},
        **{name: getattr(theme, name).url if getattr(theme, name) else None for name in MEDIA},
    }


def load_theme(location_id):
    theme = LocationTemplateSettings.objects.filter(pk=location_id).first()
    return theme_payload(theme or LocationTemplateSettings(location_id=location_id))


def delete_assets(names):
    for name in names:
        try:
            default_storage.delete(name)
        except Exception:
            logger.exception("Template Settings could not remove replaced media")


def save_theme(location_id, user_id, data=None):
    """Persist a theme, or reset to defaults when no data is supplied."""
    defaults = LocationTemplateSettings()
    uploads = {}
    if data is not None:
        logo = data["logo"]
        if logo:
            uploads["logo"] = (logo, *IMAGE_TYPES[logo.image.format])
        uploads.update({key: data[key] for key in ("intro_video", "outro_video") if data[key]})
    new_names = {}
    try:
        for key, (file, extension, mime) in uploads.items():
            file.content_type = mime
            new_names[key] = default_storage.save(f"academy/location-themes/{location_id}/{uuid4().hex}.{extension}", file)
        with transaction.atomic():
            Locations.objects.select_for_update().only("pk").get(pk=location_id)
            theme, _ = LocationTemplateSettings.objects.get_or_create(pk=location_id)
            replaced = []
            for key in TEXT:
                value = getattr(defaults, key) if data is None else data[key]
                setattr(theme, key, value.upper() if key in COLORS else value)
            for key in MEDIA:
                if key in new_names or data is None or data[f"remove_{key}"]:
                    previous = getattr(theme, key)
                    if previous:
                        replaced.append(previous.name)
                    setattr(theme, key, new_names.get(key, ""))
            theme.updated_by = user_id
            theme.save()
            transaction.on_commit(lambda: delete_assets(replaced))
    except Exception:
        delete_assets(new_names.values())
        raise
    return theme_payload(theme)
