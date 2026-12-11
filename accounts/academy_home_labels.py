"""Home card text shared with CodeIgniter's template_settings table."""

from html import escape, unescape

from django.db import transaction
from django.utils.html import strip_tags

from legacydb.models import Locations, TemplateSettings


EDITABLE = {
    "orientation": ("orientation_title", "orientation_description"),
    "onboarding": ("onboarding_title", "onboarding_description"),
    "program": ("program_title", "program_description"),
    "product": ("product_title", "product_description"),
    "advance": ("advance_title", "advance_description"),
    "accreditation": ("accreditation_title", "accreditation_description"),
    "mvv": ("mvv_title", "mvv_description"),
    "handbook": ("handbook_title", None),
    "franchise": ("franchise_manuals_title", "franchise_manuals_description"),
    "job": ("job_title", None),
}
FIELDS = tuple(field for pair in EDITABLE.values() for field in pair if field)


def plain_text(value):
    return unescape(strip_tags(value or "")).strip()


def location_labels(brand_id, location_id):
    location = TemplateSettings.objects.filter(location_id=location_id).order_by("pk").values(*FIELDS).first()
    if location is not None:
        return location
    return TemplateSettings.objects.filter(brand_id=brand_id, is_master=1).order_by("pk").values(*FIELDS).first() or {}


@transaction.atomic
def save_labels(brand_id, location_id, data=None):
    Locations.objects.select_for_update().only("pk").get(pk=location_id)
    settings = TemplateSettings.objects.filter(location_id=location_id).order_by("pk").first()
    values = {}
    for field in FIELDS:
        if data is None:
            values[field] = None
        elif field in data:
            text = data[field].strip()
            if settings is not None and text == plain_text(getattr(settings, field)):
                continue
            # CI also reads these fields in HTML. Keep user-entered text inert there.
            value = escape(text) or None
            limit = TemplateSettings._meta.get_field(field).max_length or 3000
            if value and len(value) > limit:
                raise ValueError(f"The {field.replace('_', ' ')} must be {limit:,} characters or fewer.")
            values[field] = value
    if settings is None:
        TemplateSettings.objects.create(location_id=location_id, brand_id=brand_id, image_type="", is_master=0, **values)
    elif values:
        TemplateSettings.objects.filter(pk=settings.pk).update(**values)
