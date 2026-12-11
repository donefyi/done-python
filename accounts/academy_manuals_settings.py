"""Administrative management for the legacy Franchise Manuals records."""

import json
from pathlib import PurePosixPath
from urllib.parse import urlencode
from uuid import uuid4

from botocore.exceptions import BotoCoreError, ClientError
from django.core.files.storage import default_storage
from django.db import transaction
from django.shortcuts import get_object_or_404
from django.urls import reverse
from django.utils import timezone

from legacydb import models

from .academy_dashboard import read_json
from .academy_url_ids import decode_id, encode_id


SCOPE = "franchise-settings"


def panel_url(**params):
    url = reverse("done_ui_settings_panel", args=["franchisesettings"])
    return f"{url}?{urlencode(params)}" if params else url


def folders(location_id):
    return models.Folders.objects.filter(location_id=location_id, franchise_id__isnull=True, deleted=0)


def handbook_rows(brand_id, location_id):
    return models.CompanyHandbook.objects.filter(brand_id=brand_id, location_id=location_id).order_by("pk")


def context(brand_id, location_id, users, token):
    tree = folders(location_id)
    folder = get_object_or_404(tree, pk=decode_id("folder", token, SCOPE)) if token else None
    crumbs = []
    ancestor = folder
    seen = set()
    while ancestor and ancestor.pk not in seen:
        seen.add(ancestor.pk)
        crumbs.append((ancestor.name, panel_url(folder=encode_id("folder", ancestor.pk, SCOPE))))
        ancestor = tree.filter(pk=ancestor.parent_id).first() if ancestor.parent_id else None
    children = tree.filter(parent_id=folder.pk if folder else None).order_by("name", "pk")
    handbook = handbook_rows(brand_id, location_id).first()
    allowed = {str(value) for value in read_json(handbook.users, list)} if handbook else set()
    people = list(users.order_by("first_name", "last_name", "pk"))
    files = []
    if folder:
        for entry in models.Files.objects.filter(folder_id=folder.pk, deleted=0).order_by("original_name", "pk"):
            file_token = encode_id("file", entry.pk, SCOPE)
            filename = entry.original_name or entry.name
            files.append({
                "token": file_token, "name": filename,
                "extension": PurePosixPath(filename).suffix[1:6].upper() or "FILE",
                "required": entry.is_read_accept == 1, "url": panel_url(file=file_token),
            })
    return {
        "folder": folder, "folder_token": token or "", "breadcrumbs": list(reversed(crumbs)),
        "root_url": panel_url(),
        "children": [(item.name, panel_url(folder=encode_id("folder", item.pk, SCOPE))) for item in children],
        "files": files, "granted": [user for user in people if str(user.pk) in allowed],
        "available": [user for user in people if user.active and str(user.pk) not in allowed],
    }


def name_field(post, field, limit):
    name = post.get(field, "").strip()
    if not name or len(name) > limit or any(char in name for char in ("/", "\\", "\x00", "\r", "\n")):
        raise ValueError(f"Enter a name of up to {limit} characters without path separators.")
    return name


def save(actor_id, brand_id, location_id, users, post, upload):
    stored = []
    try:
        with transaction.atomic():
            return save_changes(actor_id, brand_id, location_id, users, post, upload, stored)
    except Exception:
        for key in stored:
            try:
                default_storage.delete(key)
            except (BotoCoreError, ClientError, OSError):
                pass
        raise


def save_changes(actor_id, brand_id, location_id, users, post, upload, stored):
    action = post.get("action")
    token = post.get("folder") or None
    models.Locations.objects.select_for_update().only("pk").get(pk=location_id)
    tree = folders(location_id)
    folder = get_object_or_404(tree, pk=decode_id("folder", token, SCOPE)) if token else None
    parent_id = folder.pk if folder else None
    if action in {"grant", "revoke"}:
        user_id = post.get("user", "")
        if not user_id.isascii() or not user_id.isdecimal():
            raise ValueError("Choose a user.")
        eligible = users.filter(pk=user_id)
        if action == "grant":
            eligible = eligible.filter(active=1)
        if not eligible.exists():
            raise ValueError("Choose a user assigned to this location.")
        rows = handbook_rows(brand_id, location_id)
        handbook = rows.select_for_update().first()
        if handbook is None and action == "grant":
            handbook = rows.create(brand_id=brand_id, location_id=location_id, title="Employee Handbook",
                                   status="NO", is_handbook_franchise="NO", is_created_by_master=0,
                                   created_at=timezone.now())
        if handbook:
            assigned = {str(value) for value in read_json(handbook.users, list)}
            (assigned.add if action == "grant" else assigned.discard)(user_id)
            handbook.users = json.dumps(sorted(assigned))
            handbook.save(update_fields=["users"])
        return token, "Access updated."
    if action in {"create_folder", "rename_folder"}:
        name = name_field(post, "name", 255)
        if action == "rename_folder" and folder is None:
            raise ValueError("Open the folder you want to rename.")
        siblings = tree.filter(parent_id=folder.parent_id if action == "rename_folder" else parent_id)
        if action == "rename_folder":
            siblings = siblings.exclude(pk=folder.pk)
        if siblings.filter(name=name).exists():
            raise ValueError("A folder with that name already exists here.")
        if action == "create_folder":
            tree.create(location_id=location_id, parent_id=parent_id, name=name, deleted=0, users="[]")
            return token, "Folder created."
        folder.name = name
        folder.save(update_fields=["name"])
        return token, "Folder renamed."
    if folder is None:
        raise ValueError("Open a folder to manage its files.")
    files = models.Files.objects.filter(folder_id=folder.pk, deleted=0)
    if action == "delete_folder":
        if tree.filter(parent_id=folder.pk).exists() or files.exists():
            raise ValueError("Delete the files and subfolders before deleting this folder.")
        folder.deleted = 1
        folder.save(update_fields=["deleted"])
        return encode_id("folder", folder.parent_id, SCOPE) if folder.parent_id else None, "Folder deleted."
    if action == "upload":
        if not upload or not upload.size or upload.size > 50 * 1024 * 1024:
            raise ValueError("Choose a file under 50 MB.")
        name = PurePosixPath(upload.name).name
        if len(name) > 250 or any(ord(char) < 32 for char in name):
            raise ValueError("The filename is too long or contains unsupported characters.")
        suffix = PurePosixPath(name).suffix
        suffix = suffix.lower() if suffix[1:].isascii() and suffix[1:].isalnum() and len(suffix) <= 12 else ""
        stored.append(default_storage.save(f"franchise_{uuid4().hex}{suffix}", upload))
        files.create(user_id=actor_id, name=stored[0], original_name=name, folder_id=folder.pk,
                     is_read_accept=int(post.get("required") == "yes"), deleted=0, created_at=timezone.now())
        return token, "File uploaded."
    if action not in {"edit_file", "delete_file"} or not post.get("file"):
        raise ValueError("Choose a file action.")
    file = get_object_or_404(files, pk=decode_id("file", post["file"], SCOPE))
    if action == "delete_file":
        file.deleted = 1
        file.save(update_fields=["deleted"])
        return token, "File deleted."
    file.original_name = name_field(post, "name", 250)
    file.is_read_accept = int(post.get("required") == "yes")
    file.save(update_fields=["original_name", "is_read_accept"])
    return token, "File updated."


def stored_file(location_id, token):
    return get_object_or_404(
        models.Files.objects.filter(folder_id__in=folders(location_id).values("pk"), deleted=0),
        pk=decode_id("file", token, SCOPE),
    )
