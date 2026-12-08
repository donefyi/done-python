"""Access and progress for location-scoped Franchise Manuals."""

from collections import defaultdict
from pathlib import PurePosixPath
from urllib.parse import urlencode

from django.db import transaction
from django.http import Http404
from django.urls import reverse
from django.utils import timezone

from legacydb import models

from .academy_dashboard import franchise_folder_visible, read_json
from .academy_url_ids import encode_id


SCOPE = "franchise"


def manuals_url(**params):
    url = reverse("done_ui_manuals")
    encoded = {key: encode_id(key, value, SCOPE) if key in {"folder", "file"} else value for key, value in params.items()}
    return f"{url}?{urlencode(encoded)}" if encoded else url


def handbook_for(user_id, brand_id, location_id):
    handbook = models.CompanyHandbook.objects.filter(
        brand_id=brand_id, location_id=location_id,
    ).order_by("pk").first()
    if handbook and str(user_id) in {str(value) for value in read_json(handbook.users, list)}:
        return handbook
    return None


def folders_for(user_id, location_id):
    by_parent = defaultdict(list)
    for folder in models.Folders.objects.filter(
        location_id=location_id, franchise_id__isnull=True, deleted=0,
    ).order_by("name", "pk"):
        if franchise_folder_visible(folder.users, user_id):
            by_parent[folder.parent_id].append(folder)
    folders = {}
    pending = [(folder, 0) for folder in reversed(by_parent[None])]
    while pending:
        folder, depth = pending.pop()
        folder.depth = depth
        folder.url = manuals_url(folder=folder.pk)
        folders[str(folder.pk)] = folder
        pending.extend((child, depth + 1) for child in reversed(by_parent[folder.pk]))
    return folders


def file_list(files, user_id, folder, query):
    entries = []
    if not query:
        files = files.filter(folder_id=folder.pk if folder else None)
    for file in files.order_by("original_name", "pk"):
        title = file.original_name or file.name
        if query and query.casefold() not in title.casefold():
            continue
        entries.append({
            "title": title, "file": file, "extension": PurePosixPath(title).suffix.lstrip(".").upper(),
            "open_url": manuals_url(file=file.pk), "token": encode_id("file", file.pk, SCOPE),
        })
    accepted = set(models.UserFranchiseFileStatus.objects.filter(
        user_id=user_id, file_id__in=[entry["file"].pk for entry in entries], status=1,
    ).values_list("file_id", flat=True))
    for entry in entries:
        entry["accepted"] = entry["file"].pk in accepted
    return entries


def file_key(value):
    path = PurePosixPath(value)
    if not value or path.name != value or value in {".", ".."} or "\\" in value:
        raise Http404
    return value


@transaction.atomic
def accept_file(user_id, file):
    models.Users.objects.select_for_update().only("pk").get(pk=user_id)
    if not models.UserFranchiseFileStatus.objects.filter(user_id=user_id, file_id=file.pk, status=1).exists():
        models.UserFranchiseFileStatus.objects.create(user_id=user_id, file_id=file.pk, status=1, created=timezone.now())
