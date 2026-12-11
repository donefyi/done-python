"""Manage the selected location's CodeIgniter handbook and documents."""

from datetime import timedelta
from pathlib import PurePosixPath
from uuid import uuid4

from botocore.exceptions import BotoCoreError, ClientError
from django.core.files.storage import default_storage
from django.db import transaction
from django.db.models import Count
from django.utils import timezone
from django.utils.html import escape, format_html

from legacydb import models

from . import academy_handbook
from .academy_home_labels import plain_text
from .add_user import available_departments, available_programs


ASSIGNMENTS = {
    1: (models.CompanyHandbookFilesAssignDepartment, "dep_id", "Departments"),
    2: (models.CompanyHandbookFilesAssignProgram, "program_id", "Programs"),
    3: (models.CompanyHandbookFilesAssignUser, "user_id", "Users"),
}
RESET_ACTION = "academy_handbook_reset"


def handbook_at(brand, location):
    return models.CompanyHandbook.objects.filter(
        brand_id=brand["id"], location_id=location["id"],
    ).order_by("pk")


def assignment_choices(brand, users):
    departments = available_departments([brand["id"]])
    return {
        1: list(departments.order_by("dep_name", "pk").values_list("pk", "dep_name")),
        2: list(available_programs(departments.values("pk")).order_by("program_name", "pk").values_list("pk", "program_name")),
        3: [(user.pk, f"{user.first_name or ''} {user.last_name or ''}".strip() or user.email)
            for user in users.order_by("first_name", "last_name", "pk")],
    }


def render_context(brand, location, users):
    handbook = handbook_at(brand, location).first()
    files = models.CompanyHandbookFiles.objects.filter(handbook_id=handbook.pk) if handbook else models.CompanyHandbookFiles.objects.none()
    main_files = files.filter(type="handbook").order_by("pk")
    main = main_files.first()
    documents = list(files.filter(type="document").order_by("pk"))
    selected = {}
    for kind, (model, field, _) in ASSIGNMENTS.items():
        for file_id, value in model.objects.filter(file_id__in=[doc.pk for doc in documents], status=1).values_list("file_id", field):
            selected.setdefault((file_id, kind), set()).add(value)

    choices = assignment_choices(brand, users)
    def options(document=None):
        return [
            {"kind": kind, "label": label, "selected": (document.assign_type or 1) == kind if document else kind == 1,
             "choices": [(pk, name, pk in selected.get((document.pk, kind), ())) if document else (pk, name, False)
                         for pk, name in choices[kind]]}
            for kind, (_, _, label) in ASSIGNMENTS.items()
        ]

    for doc in documents:
        doc.display_title = plain_text(doc.title)
        doc.options = options(doc)
        doc.assignment_summary = " · ".join(
            f"{len(selected[doc.pk, kind])} {label.lower()}"
            for kind, (_, _, label) in ASSIGNMENTS.items() if (doc.pk, kind) in selected
        )
    accepted = models.UsersHandbookStatus.objects.filter(
        handbook_file_id__in=main_files.values("pk"), user_id__in=users.values("pk"), status=1,
    ).order_by().values("user_id").annotate(
        signed=Count("handbook_file_id", distinct=True),
    ).filter(signed=main_files.count()).count() if main else 0
    total = users.count() if main else 0
    return {
        "handbook": handbook, "main_file": main, "documents": documents, "new_options": options(),
        "description": plain_text(handbook.description) if handbook else "",
        "preview_url": academy_handbook.handbook_url(preview="yes", **({"file": main.pk} if main else {})),
        "filename": (plain_text(main.title) or PurePosixPath(main.file_name or "").name) if main else "",
        "pages": models.CompanyHandbookImages.objects.filter(file_id=main.pk).count() if main and handbook.type == "image" else 0,
        "accepted": accepted, "pending": total - accepted, "completion": round(100 * accepted / total) if total else 0,
    }


def validated_files(files, media_type):
    signatures = {".pdf": (b"%PDF-",), ".png": (b"\x89PNG\r\n\x1a\n",),
                  ".jpg": (b"\xff\xd8\xff",), ".jpeg": (b"\xff\xd8\xff",),
                  ".gif": (b"GIF87a", b"GIF89a"), ".webp": (b"RIFF",)}
    if (media_type == "pdf" and len(files) > 1) or len(files) > 50:
        raise ValueError("Upload one PDF or up to 50 image pages.")
    output = []
    for upload in files:
        suffix = PurePosixPath(upload.name).suffix.lower()
        header = upload.read(12)
        upload.seek(0)
        if (suffix not in signatures or (media_type == "pdf") != (suffix == ".pdf")
                or not header.startswith(signatures[suffix]) or (suffix == ".webp" and header[8:12] != b"WEBP")
                or upload.size > 50 * 1024 * 1024):
            raise ValueError("Choose valid PDF or image files under 50 MB that match the selected format.")
        output.append((suffix, upload))
    return output


def inform_users(actor, users, document, now):
    subject = "Handbook" if document.type == "handbook" else "Documents"
    content = str(format_html("<p>The employee {} has been updated.</p><p>{}</p>", subject.lower(), plain_text(document.title)))
    for user in users.exclude(user_type=13).iterator():
        message = models.Messagess.objects.create(
            sender=actor.pk, recivers=str(user.pk), subject=subject, content=content,
            isdraft=0, created=now, parent_id=0, attech="", trash=0, is_idea=0, is_done=0,
        )
        models.Mreciver.objects.create(messageid=message.pk, reciver=user.pk, isread=0, trash=0, archive=0)
        if user.email:
            models.EmailQueue.objects.create(to=user.email, message=content, status="pending", date=now, headers=subject)


def save(actor, brand, location, users, post, uploads):
    stored = []
    try:
        with transaction.atomic():
            return save_locked(actor, brand, location, users, post, uploads, stored)
    except Exception:
        for key in stored:
            try:
                default_storage.delete(key)
            except (BotoCoreError, ClientError, OSError):
                pass
        raise


def save_locked(actor, brand, location, users, post, uploads, stored):
    action = post.get("action")
    if action not in {"access", "handbook", "handbook_inform", "document", "document_inform", "delete", "reset"}:
        raise ValueError("Choose a handbook action.")
    now = timezone.now()
    models.Locations.objects.select_for_update().only("pk").get(pk=location["id"])
    handbook = handbook_at(brand, location).select_for_update().first()
    if handbook is None:
        if action in {"delete", "reset"} or post.get("document_id"):
            raise ValueError("This document is no longer available.")
        handbook = models.CompanyHandbook.objects.create(
            brand_id=brand["id"], location_id=location["id"], title="Employee Handbook", status="NO",
            type="pdf", created_at=now, is_created_by_master=0, is_handbook_franchise="NO",
        )
    files = models.CompanyHandbookFiles.objects.filter(handbook_id=handbook.pk)
    primary = action.startswith("handbook")
    if action == "access":
        description = post.get("description", "").strip()
        if len(description) > 10000:
            raise ValueError("Keep the introduction under 10,000 characters.")
        handbook.description = str(escape(description))
        handbook.status = "YES" if post.get("visible") == "yes" else "NO"
        handbook.save(update_fields=["description", "status"])
        return "Access settings saved."
    if action == "reset":
        if post.get("confirmed") != "yes":
            raise ValueError("Confirm that employees should accept the handbook again.")
        if models.Logs.objects.filter(action=RESET_ACTION, refid=handbook.pk, date_time__gte=now - timedelta(days=90)).exists():
            raise ValueError("Read & Accept was reset within the last 90 days.")
        handbook_ids = files.filter(type="handbook").values("pk")
        if not handbook_ids.exists():
            raise ValueError("Upload a handbook before resetting acceptance.")
        user_ids = list(users.order_by("pk").select_for_update().values_list("pk", flat=True))
        models.UsersHandbookStatus.objects.filter(handbook_file_id__in=handbook_ids, user_id__in=user_ids).update(status=0, accepted_at=None)
        models.HandbookReadAcceptStatus.objects.filter(file_id__in=handbook_ids, user_id__in=user_ids).delete()
        models.Logs.objects.create(users_id=actor.pk, reftable="company_handbook", refid=handbook.pk,
                                   action=RESET_ACTION, date_time=now, status=1, atype=0, data="")
        return "Handbook acceptance reset."
    doc_id = post.get("document_id", "")
    if doc_id and not doc_id.isdecimal():
        raise ValueError("Choose an existing document.")
    document = (files.filter(type="handbook").order_by("pk").first() if primary else
                files.filter(type="document", pk=doc_id).first() if doc_id else None)
    if (doc_id or action == "delete") and document is None:
        raise ValueError("This document is no longer available.")
    if action == "delete":
        for model, _, _ in ASSIGNMENTS.values():
            model.objects.filter(file_id=document.pk, status=1).update(status=2, updateddate=int(now.timestamp()))
        models.CompanyHandbookImages.objects.filter(file_id=document.pk).delete()
        document.delete()
        return "Document deleted."
    media_type = "pdf" if primary else post.get("media_type")
    if media_type not in {"pdf", "image"}:
        raise ValueError("Choose PDF or images.")
    if not uploads and (primary or document is None or document.media_type != media_type):
        raise ValueError("Choose the file to upload.")
    media = validated_files(uploads, media_type)
    title = (uploads[0].name if primary else post.get("title", "")).strip()
    if not title or len(title) > 250:
        raise ValueError("Enter a title of up to 250 characters.")
    kind, targets = None, set()
    if not primary:
        kind = {"1": 1, "2": 2, "3": 3}.get(post.get("assign_type"))
        if kind is None:
            raise ValueError("Choose how to assign this document.")
        target_values = ",".join(post.getlist(f"targets_{kind}")).split(",")
        if not target_values or any(not value.isdecimal() for value in target_values):
            raise ValueError("Select at least one department, program, or user.")
        targets = {int(value) for value in target_values}
        if not targets.issubset(dict(assignment_choices(brand, users)[kind])):
            raise ValueError("Some assignments are no longer available.")
    if document is None:
        document = models.CompanyHandbookFiles(handbook_id=handbook.pk, type="handbook" if primary else "document", icon="", created_at=now)
    document.title = str(escape(title))
    if len(document.title) > 250:
        raise ValueError("The document title is too long after formatting.")
    document.media_type = media_type
    document.assign_type = kind
    if media:
        for extension, upload in media:
            stored.append(default_storage.save(f"handbook_{uuid4().hex}{extension}", upload))
        document.file_name = stored[0] if media_type == "pdf" else ""
        document.created_at = now
    document.save()
    if media:
        models.CompanyHandbookImages.objects.filter(file_id=document.pk).delete()
        if media_type == "image":
            models.CompanyHandbookImages.objects.bulk_create([
                models.CompanyHandbookImages(file_id=document.pk, image=key) for key in stored
            ])
    if primary:
        handbook.type = "pdf"
        handbook.save(update_fields=["type"])
    else:
        stamp = int(now.timestamp())
        for assign_type, (model, field, _) in ASSIGNMENTS.items():
            rows = model.objects.filter(file_id=document.pk)
            if kind != assign_type:
                rows.filter(status=1).update(status=2, updateddate=stamp)
                continue
            rows.filter(status=1).exclude(**{f"{field}__in": targets}).update(status=2, updateddate=stamp)
            for target in targets:
                if not rows.filter(status=1, **{field: target}).exists():
                    model.objects.create(file_id=document.pk, status=1, createddate=stamp, updateddate=stamp, **{field: target})
    if action.endswith("_inform"):
        inform_users(actor, users, document, now)
        return "Saved. Messages were sent and emails queued."
    return "Handbook saved." if primary else "Document saved."
