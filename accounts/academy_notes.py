"""Personal session notes and their CodeIgniter share mappings."""

from urllib.parse import urlencode

from django.db import transaction
from django.http import Http404
from django.shortcuts import get_object_or_404
from django.urls import reverse
from django.utils import timezone
from django.utils.html import strip_tags

from legacydb.models import MyNotes, SharedNotesMapped, Users

from . import academy_accreditation, academy_advanced
from .academy_url_ids import encode_id


def visible_notes():
    return MyNotes.objects.exclude(status=0)


def session_url(note):
    kind = note.session_type.strip().lower()
    if kind in {"advance", "advanced", "accreditation"}:
        if not note.program_id:
            return ""
        builder = (academy_accreditation.accreditation_url if kind == "accreditation"
                   else academy_advanced.advanced_url)
        return builder(program=note.program_id, session=note.session_id)
    track = {
        "bootcamp": "orientation", "orientation": "orientation",
        "program": "program", "induction": "program", "onboarding": "onboarding",
    }.get(kind)
    if not track or (track == "onboarding" and not note.program_id):
        return ""
    params = {"track": track, "session": encode_id("session", note.session_id, track)}
    if track == "onboarding":
        params["checklist"] = encode_id("checklist", note.program_id, track)
    return f'{reverse("done_ui_orientation")}?{urlencode(params)}'


def display_note(note, starred, sender=None):
    labels = {"advance": "Advanced Program", "bootcamp": "Orientation", "program": "Induction"}
    kind = note.session_type.strip()
    return {
        "id": note.pk,
        "title": strip_tags(note.sesssion_title).strip() or "Untitled note",
        "description": note.description or "",
        "preview": strip_tags(note.description or ""),
        "category": labels.get(kind.lower(), kind),
        "created": note.created,
        "starred": note.pk in starred,
        "sender": sender,
    }


def person_name(person):
    return " ".join(filter(None, (person.first_name, person.last_name))) or person.username or str(person.pk)


def recipients(user):
    if not user.account_id:
        return Users.objects.none()
    return Users.objects.filter(account_id=user.account_id, active=1).exclude(
        pk=user.pk,
    ).exclude(user_type=0).order_by("first_name", "last_name", "pk")


@transaction.atomic
def update_note(request, note_id, starred):
    user = request.user
    # Use the same lock order as the session note editor.
    Users.objects.select_for_update().only("pk").get(pk=user.pk)
    note = get_object_or_404(visible_notes().select_for_update(), pk=note_id, users_id=user.pk)
    action = request.POST.get("action")
    if action == "edit":
        description = request.POST.get("description", "").strip()
        if len(description) > 10000:
            raise ValueError("Notes must be 10,000 characters or fewer.")
        note.description = description
        note.save(update_fields=["description"])
    elif action == "share":
        target = request.POST.get("recipient", "")
        if not target.isascii() or not target.isdecimal() or len(target) > 10:
            raise ValueError("Select a team member.")
        if not recipients(user).filter(pk=int(target)).exists():
            raise ValueError("That team member is unavailable.")
        mapping = SharedNotesMapped.objects.filter(
            note_id=note.pk, sender_id=user.pk, receiver_id=int(target),
        )
        if not mapping.exists():
            mapping.create(note_id=note.pk, sender_id=user.pk, receiver_id=int(target), created=timezone.now())
    elif action == "delete":
        note.status = 0
        note.save(update_fields=["status"])
        starred.discard(note.pk)
        return None
    elif action == "star":
        starred.symmetric_difference_update({note.pk})
    else:
        raise ValueError("Unknown note action.")
    return note


def load(request):
    user = request.user
    params = request.POST if request.method == "POST" else request.GET
    tab = "shared" if params.get("tab") == "shared" else "mine"
    note_id = params.get("note", "")
    if note_id and (not note_id.isascii() or not note_id.isdecimal() or len(note_id) > 10):
        raise Http404
    star_key = f"academy_note_stars_{user.pk}"
    starred = set(request.session.get(star_key, ()))
    if request.method == "POST":
        note = update_note(request, int(note_id) if note_id else None, starred)
        if params.get("action") in {"star", "delete"}:
            request.session[star_key] = sorted(starred)
        note_id = str(note.pk) if note else ""

    mine = list(visible_notes().filter(users_id=user.pk).order_by("-created", "-pk"))
    shares = SharedNotesMapped.objects.filter(receiver_id=user.pk).order_by("-created", "-pk")
    shared_notes = visible_notes().exclude(users_id=user.pk).filter(pk__in=shares.values("note_id")).in_bulk()
    shared = {}
    for share in shares:
        note = shared_notes.get(share.note_id)
        if note and note.users_id == share.sender_id:
            shared.setdefault(note.pk, note)
    people = Users.objects.in_bulk({note.users_id for note in shared.values()})
    rows = ([display_note(note, starred, person_name(people[note.users_id])
                         if note.users_id in people else "Team member") for note in shared.values()]
            if tab == "shared" else [display_note(note, starred) for note in mine])
    context = {"tab": tab, "mine_count": len(mine), "shared_count": len(shared)}
    if not note_id:
        context.update(rows=rows, categories=sorted({row["category"] for row in rows if row["category"]}, key=str.casefold))
        return context

    selected = next((row for row in rows if row["id"] == int(note_id)), None)
    if selected is None:
        raise Http404
    note = shared.get(selected["id"]) if tab == "shared" else next(item for item in mine if item.pk == selected["id"])
    context.update(note=selected, session_url=session_url(note))
    if tab == "mine":
        shared_ids = set(SharedNotesMapped.objects.filter(note_id=note.pk, sender_id=user.pk).values_list(
            "receiver_id", flat=True,
        ))
        context["recipients"] = [(person.pk, person_name(person)) for person in recipients(user).exclude(pk__in=shared_ids)]
        context["shared_with"] = sorted(map(person_name, Users.objects.in_bulk(shared_ids).values()), key=str.casefold)
        context["mode"] = params.get("mode") if request.method != "POST" else ""
    return context
