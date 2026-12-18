from calendar import monthrange
import re
from uuid import uuid4

from django import forms
from django.core.files.storage import default_storage
from django.db import transaction

from legacydb import models

from .academy_template_settings import IMAGE_TYPES
from .academy_wiki import wiki_media_url
from .models import LocationCertificateSettings, LocationTemplateSettings


MILESTONES = (
    ("auto_learning", "My Learning"),
    ("auto_advanced", "Advanced Programs"),
    ("auto_accreditation", "Accreditation"),
    ("auto_live_training", "Live Training"),
)
EXPIRY = ((0, "Never"), (12, "12 months"), (24, "24 months"), (36, "36 months"))
DISPLAY = ("show_location", "show_department", "show_signatures")


def settings_at(brand, location):
    return LocationCertificateSettings.objects.filter(brand_id=brand["id"], location_id=location["id"])


def legacy_signatories(brand, location):
    old = models.CertificateSetting.objects.filter(brand_id=brand["id"], location_id=location["id"]).order_by("pk").first()
    if not old:
        return []
    rows = []
    for slot, prefix in enumerate(("first", "second"), 1):
        if slot == 2 and str(old.second_sign_check or "").lower() not in {"1", "on", "true"}:
            continue
        name = getattr(old, f"{prefix}_sign_title") or ""
        title = getattr(old, f"{prefix}_sign") or ""
        image = getattr(old, f"{prefix}_digital_sign") or ""
        if name or title or image:
            rows.append({"slot": slot, "name": name, "title": title, "image": image,
                         "hand": getattr(old, f"signature_type_{slot}") == 1})
    return rows


def signatory_slots(settings):
    existing = {row["slot"]: row for row in settings.signatories}
    return [
        {**existing.get(slot, {"slot": slot}), "visible": slot in existing or slot == 1,
         "image_url": wiki_media_url(existing[slot]["image"]) if slot in existing and existing[slot].get("image") else ""}
        for slot in range(1, 4)
    ]


def design(brand, location, settings):
    theme = LocationTemplateSettings.objects.filter(pk=location["id"]).first() or LocationTemplateSettings()
    return {
        "brand_label": theme.brand_name or brand.get("brand_name") or location["name"],
        "location_label": location["name"] if settings.show_location else "",
        "logo": theme.logo.url if theme.logo else "",
        "primary": theme.primary if re.fullmatch(r"#[0-9a-fA-F]{6}", theme.primary) else "#0A1F3A",
        "accent": theme.accent if re.fullmatch(r"#[0-9a-fA-F]{6}", theme.accent) else "#C6A15B",
        "font": "Inter, sans-serif" if theme.font == "inter" else "'Fraunces', serif",
        "signatories": [row for row in signatory_slots(settings)
                        if settings.show_signatures and (row.get("name") or row.get("title") or row.get("image_url"))],
    }


def expiry_date(issued, months):
    if not months:
        return None
    year, month = divmod(issued.month - 1 + months, 12)
    year += issued.year
    month += 1
    return issued.replace(year=year, month=month, day=min(issued.day, monthrange(year, month)[1]))


@transaction.atomic
def save(brand, location, panel, post, files, stored):
    models.Locations.objects.select_for_update().get(pk=location["id"])
    current = settings_at(brand, location).first()
    defaults = {} if current else {"signatories": legacy_signatories(brand, location)}
    if panel == "certtemplates":
        value = post.get("expiry_months")
        if value not in {str(months) for months, _ in EXPIRY}:
            raise forms.ValidationError("Choose a certificate expiry period.")
        changes = {name: name in post for name, _ in MILESTONES}
        changes.update(expiry_months=int(value), renewal_reminder="renewal_reminder" in post)
    else:
        changes = {name: name in post for name in DISPLAY}
        existing = {row["slot"]: row for row in (current.signatories if current else defaults["signatories"])}
        changes["signatories"] = []
        for slot in range(1, 4):
            if post.get(f"slot_{slot}") != "1":
                continue
            name = post.get(f"name_{slot}", "").strip()
            title = post.get(f"title_{slot}", "").strip()
            hand = f"hand_{slot}" in post
            upload = files.get(f"image_{slot}")
            image = "" if post.get(f"remove_image_{slot}") == "1" else existing.get(slot, {}).get("image", "")
            if not name and not title and not upload:
                continue
            if not name or len(name) > 250 or len(title) > 250:
                raise forms.ValidationError("Enter a signatory name and keep names and titles under 251 characters.")
            if upload and not hand:
                checked = forms.ImageField().clean(upload)
                if checked.size > 900_000 or checked.image.format not in IMAGE_TYPES:
                    raise forms.ValidationError("Choose a PNG, JPEG, or WebP signature image under 900 KB.")
                extension, content_type = IMAGE_TYPES[checked.image.format]
                checked.content_type = content_type
                checked.seek(0)
                image = default_storage.save(f"certificate_signature_{uuid4().hex}.{extension}", checked)
                stored.append(image)
            changes["signatories"].append({"slot": slot, "name": name, "title": title, "hand": hand, "image": image})
    if current:
        settings_at(brand, location).filter(pk=current.pk).update(**changes)
    else:
        LocationCertificateSettings.objects.create(brand_id=brand["id"], location_id=location["id"], **{**defaults, **changes})
