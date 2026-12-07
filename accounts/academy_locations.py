"""Read the brand and location assignments used by the academy."""

import re

from legacydb.models import (
    AdvanceProgData, AssignByLocations, BrandsData, Language, LocationAssignBrands,
    Locations, UserLocations, UsersBrands,
)


def assigned_brands(user):
    if not user.account_id:
        return []

    brand_ids = UsersBrands.objects.filter(user_id=user.pk, active=1).values("brand_id")
    brands = BrandsData.objects.filter(
        pk__in=brand_ids, account_id=user.account_id, active=1, delete_brand=0,
    ).order_by("brand_name", "pk").values("id", "brand_name", "header_background_color")
    by_brand = {brand["id"]: {**brand, "locations": []} for brand in brands}
    location_ids = UserLocations.objects.filter(user_id=user.pk).values("location_id")
    locations = Locations.objects.filter(pk__in=location_ids, active=1).values(
        "id", "name", "timezone", "admin_verification", "edit_admin_verification", "is_admin_in_reports",
    )
    by_location = {location["id"]: location for location in locations}
    links = LocationAssignBrands.objects.filter(
        brand_id__in=by_brand, location_id__in=by_location,
    ).order_by("pk").values(
        "brand_id", "location_id", "country_id", "language_id_1", "language_id_2", "is_video_subtitle",
    )
    countries = {brand_id: set() for brand_id in by_brand}
    seen = set()
    for link in links:
        brand_id, location_id = link["brand_id"], link["location_id"]
        if link["country_id"] > 0:
            countries[brand_id].add(link["country_id"])
        key = f"{brand_id}:{location_id}"
        if key in seen:
            continue
        seen.add(key)
        by_brand[brand_id]["locations"].append({**by_location[location_id], **link, "key": key})

    for brand in by_brand.values():
        brand["locations"].sort(key=lambda location: (location["name"].casefold(), location["id"]))
        brand["country_count"] = len(countries[brand["id"]])
        brand["color"] = brand_color(brand)
    return [brand for brand in by_brand.values() if brand["locations"]]


def brand_color(brand):
    color = brand["header_background_color"] or ""
    return color if re.fullmatch(r"#[0-9a-fA-F]{6}", color) else ""


def load_location(user, brand, location):
    language_ids = {location["language_id_1"], location["language_id_2"]} - {None, 0}
    languages = dict(Language.objects.filter(pk__in=language_ids).values_list("pk", "name"))
    primary_language = location["language_id_1"]
    assignments = AssignByLocations.objects.filter(
        location_id=location["id"], type="advance_program",
    ).values("program_id")
    programs = AdvanceProgData.objects.filter(
        pk__in=assignments, account_id=user.account_id, brand_id=brand["id"], active=1, deleted=0,
    ).order_by("rank", "title", "pk").values("title", "description")
    return {
        "brand": brand,
        "location": location,
        "primary_language": languages.get(primary_language) if primary_language else "English",
        "secondary_language": languages.get(location["language_id_2"]),
        "brand_color": brand_color(brand),
        "programs": list(programs),
    }
