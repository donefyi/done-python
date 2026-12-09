"""Learner Had a Chat workflow backed by the CI conversation tables."""

from datetime import date, timedelta

from django.db import transaction
from django.db.models import Q
from django.http import Http404
from django.utils import timezone

from legacydb.models import (
    HadachatAcknowledgements, HadachatConversations, HadachatExtensions, HadachatNotes, UserLocations, Users,
)

from .academy_url_ids import decode_id, encode_id


TOPICS = ("General check-in", "Career growth", "Performance", "Wellbeing", "Feedback")
SCOPE = "hadachat"
REPORT_STATUSES = (
    ("open", "Open"), ("awaiting_followup", "Awaiting follow-up"),
    ("not_yet_effective", "Not yet effective"), ("closed", "Closed"), ("escalated_hr", "Referred to HR"),
)


def conversations(user):
    return HadachatConversations.objects.filter(Q(giver_user_id=user.pk) | Q(recipient_user_id=user.pk))


def recipients(user, location_id):
    members = UserLocations.objects.filter(location_id=location_id).values("user_id")
    return Users.objects.filter(account_id=user.account_id, active=1, pk__in=members).exclude(
        Q(pk=user.pk) | Q(user_type=0),
    ).order_by("first_name", "last_name", "pk")


def person_name(person):
    return " ".join(filter(None, (person.first_name, person.last_name))) or person.username


def describe(chat, user_id, names, today):
    chat.token = encode_id("chat", chat.pk, SCOPE)
    chat.is_giver = chat.giver_user_id == user_id
    other_id = chat.recipient_user_id if chat.is_giver else chat.giver_user_id
    chat.other = names.get(other_id, "Team member")
    chat.initials = "".join(word[0].upper() for word in chat.other.split()[:2])
    chat.tone, chat.label = {
        "closed": ("done", "Verified · closed"),
        "verified": ("done", "Verified · closed"),
        "not_yet_effective": ("due", "New check-in date needed"),
        "escalated_hr": ("hr", "Referred to HR"),
    }.get(chat.status, ("open", "On track"))
    chat.needs_action = (chat.is_giver and chat.status == "awaiting_followup"
                         and chat.followup_due_date is not None and chat.followup_due_date <= today)
    if chat.status == "awaiting_followup" and chat.followup_due_date:
        if chat.followup_due_date < today:
            chat.tone, chat.label = "overdue", "Overdue · check-in needed"
        elif chat.followup_due_date == today:
            chat.tone, chat.label = "due", "Check-in due today"
    return chat


def page(request, location_id):
    user = request.user
    today = timezone.localdate()
    queue = list(conversations(user).order_by("-conversation_date", "-pk"))
    people_ids = {pk for chat in queue for pk in (chat.giver_user_id, chat.recipient_user_id)}
    names = {person.pk: person_name(person) for person in Users.objects.filter(pk__in=people_ids)}
    queue = [describe(chat, user.pk, names, today) for chat in queue]
    token = request.GET.get("chat")
    selected = None
    acks, notes, extensions = [], [], []
    my_ack = None
    if token:
        pk = decode_id("chat", token, SCOPE)
        selected = next((chat for chat in queue if str(chat.pk) == pk), None)
        if not selected:
            raise Http404
        acks = HadachatAcknowledgements.objects.filter(conversation=selected)
        if request.method == "GET":
            acks.filter(user_id=user.pk, status="not_read").update(status="read", read_at=timezone.now())
        acks = list(acks.order_by("role"))
        my_ack = next((ack for ack in acks if ack.user_id == user.pk), None)
        notes = HadachatNotes.objects.filter(conversation=selected).order_by("created_at", "pk")
        extensions = HadachatExtensions.objects.filter(conversation=selected).order_by("created_at", "pk")
    chat_filter = request.GET.get("filter", "")
    filtered_queue = {
        "needs": lambda chat: chat.needs_action,
        "sent": lambda chat: chat.is_giver,
        "received": lambda chat: not chat.is_giver,
    }
    if chat_filter not in filtered_queue:
        chat_filter = ""
    report = request.GET.get("tab") == "report"
    report_role = "recipient" if request.GET.get("role") == "recipient" else "giver"
    report_status = request.GET.get("status", "")
    report_rows = []
    dates = {}
    if report:
        for field in ("date_from", "date_to"):
            value = request.GET.get(field)
            if value:
                dates[field] = parse_date(value, "Choose a valid report date.")
        report_rows = [
            chat for chat in queue if chat.is_giver == (report_role == "giver")
            and (not report_status or chat.status == report_status)
            and dates.get("date_from", date.min) <= chat.conversation_date <= dates.get("date_to", date.max)
        ]
    compose = not selected and request.GET.get("compose") == "1"
    activity = [(chat.created_at, chat, "System", "") for chat in queue]
    if not report:
        by_id = {chat.pk: chat for chat in queue}
        for note in HadachatNotes.objects.filter(conversation_id__in=by_id).order_by("-created_at")[:40]:
            activity.append((note.created_at, by_id[note.conversation_id], "Update", note.note))
        for extension in HadachatExtensions.objects.filter(conversation_id__in=by_id).order_by("-created_at")[:40]:
            activity.append((extension.created_at, by_id[extension.conversation_id], "Check-in moved", extension.note))
    activity.sort(key=lambda entry: entry[0], reverse=True)
    return {
        "queue": list(filter(filtered_queue[chat_filter], queue)) if chat_filter else queue, "chat": selected,
        "filter": chat_filter, "need_count": sum(chat.needs_action for chat in queue), "report": report,
        "other_ack": next((ack for ack in acks if ack.user_id != user.pk), None),
        "report_rows": report_rows, "report_role": report_role, "report_status": report_status,
        "report_statuses": REPORT_STATUSES, **{key: value.isoformat() for key, value in dates.items()},
        "activity": activity[:40], "acks": acks, "my_ack": my_ack, "notes": notes, "extensions": extensions,
        "compose": compose,
        "topics": tuple(dict.fromkeys((*TOPICS, *(chat.topic for chat in queue if chat.is_giver and chat.topic)))),
        "min_extend": today + timedelta(days=15), "max_extend": today + timedelta(days=30),
        "recipients": [(encode_id("recipient", person.pk, SCOPE), person_name(person))
                       for person in recipients(user, location_id)] if compose else [],
    }


def parse_date(value, error):
    try:
        return date.fromisoformat(value)
    except (TypeError, ValueError):
        raise ValueError(error) from None


@transaction.atomic
def act(request, location_id):
    user = request.user
    action = request.POST.get("action")
    now = timezone.now()
    today = timezone.localdate()
    if action == "compose":
        recipient = recipients(user, location_id).filter(
            pk=decode_id("recipient", request.POST.get("recipient"), SCOPE),
        ).first()
        topic = request.POST.get("topic", "").strip()
        message = request.POST.get("message", "").strip()
        if not recipient or not topic or len(topic) > 40 or not message or len(message) > 20000:
            raise ValueError("Choose a team member and topic, then write a note.")
        chat_date = today
        due = None
        if request.POST.get("requires_followup"):
            due = parse_date(request.POST.get("followup_due_date"), "Choose a follow-up date.")
            if due < chat_date:
                raise ValueError("The follow-up date must be on or after the conversation date.")
        chat = HadachatConversations.objects.create(
            giver_user_id=user.pk, recipient_user_id=recipient.pk, topic=topic, message=message,
            conversation_date=chat_date, requires_followup=int(bool(due)), followup_due_date=due,
            status="awaiting_followup" if due else "open", escalated_to_hr=0, created_at=now, updated_at=now,
        )
        HadachatAcknowledgements.objects.bulk_create([
            HadachatAcknowledgements(conversation=chat, user_id=pk, role=role, status="not_read", created_at=now)
            for pk, role in ((user.pk, "giver"), (recipient.pk, "recipient"))
        ])
        return chat
    chat = conversations(user).select_for_update().filter(
        pk=decode_id("chat", request.POST.get("chat"), SCOPE),
    ).first()
    if not chat:
        raise Http404
    if action == "accept":
        HadachatAcknowledgements.objects.filter(conversation=chat, user_id=user.pk).exclude(status="accepted").update(
            status="accepted", read_at=now, accepted_at=now,
        )
        return chat
    if chat.giver_user_id != user.pk:
        raise PermissionError("Only the person who logged this chat can add updates or change the follow-up.")
    if action == "note":
        note = request.POST.get("note", "").strip()
        if not note or len(note) > 20000:
            raise ValueError("Enter an update to save.")
        HadachatNotes.objects.create(conversation=chat, author_user_id=user.pk, note=note, created_at=now)
        return chat
    if action == "resolve" and chat.status == "awaiting_followup":
        resolution = request.POST.get("resolution")
        if resolution not in {"verified", "not_yet_effective"}:
            raise ValueError("Choose a valid follow-up outcome.")
        chat.resolution = resolution
        chat.resolved_at = now
        chat.status = "closed" if resolution == "verified" else "not_yet_effective"
    elif action == "extend" and chat.status == "not_yet_effective" and chat.followup_due_date:
        due = parse_date(request.POST.get("followup_due_date"), "Choose a valid follow-up date.")
        if not today + timedelta(days=15) <= due <= today + timedelta(days=30):
            raise ValueError("Choose a follow-up date 15 to 30 days from today.")
        HadachatExtensions.objects.create(
            conversation=chat, previous_due_date=chat.followup_due_date, new_due_date=due,
            extended_by_user_id=user.pk, note=request.POST.get("note", "")[:20000], created_at=now,
        )
        chat.followup_due_date, chat.status, chat.resolution = due, "awaiting_followup", None
    else:
        raise ValueError("This action is unavailable for the current chat status.")
    chat.updated_at = now
    chat.save(update_fields=["status", "resolution", "resolved_at", "followup_due_date", "updated_at"])
    return chat
