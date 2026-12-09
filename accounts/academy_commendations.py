"""Commendations compatible with the CI Messages, history and Feed tables."""

import json

from django.db import transaction
from django.db.models import Q
from django.utils import timezone
from django.utils.html import escape, strip_tags
from html import unescape

from legacydb.models import AssignByLocations, BrandDepartments, ConCom, Messages, Posts, UserLocations, Users, UsersMessageMapped

from .academy_url_ids import decode_id, encode_id


SCOPE = "commendations"


def audience(user, location_id):
    assignments = AssignByLocations.objects.filter(location_id=location_id, type="departments")
    departments = BrandDepartments.objects.filter(pk__in=assignments.values("program_id"), deleted=0)
    members = UserLocations.objects.filter(location_id=location_id).values("user_id")
    recipients = Users.objects.filter(account_id=user.account_id, pk__in=members, active=1).exclude(user_type=0)
    return departments.order_by("step_nb", "dep_name", "pk"), recipients.exclude(pk=user.pk)


def name(user):
    return " ".join(filter(None, (user.first_name, user.last_name))) or user.username


def popup(user, location_id):
    departments, recipients = audience(user, location_id)
    department_tokens = {row.pk: encode_id("department", row.pk, SCOPE) for row in departments}
    account_users = Users.objects.filter(account_id=user.account_id)
    members = UserLocations.objects.filter(location_id=location_id).values("user_id")
    history = list(ConCom.objects.filter(
        Q(sender=user.pk) | Q(user_id=user.pk),
        ctype="cm", rescind=0, sender__in=account_users.filter(active=1).values("pk"),
        user_id__in=account_users.filter(pk__in=members).values("pk"),
    ).order_by("-pk")[:50])
    people = {person.pk: name(person) for person in account_users.filter(
        pk__in={pk for row in history for pk in (row.sender, row.user_id)},
    )}
    return {
        "departments": [(department_tokens[row.pk], row.dep_name) for row in departments],
        "recipients": [(encode_id("recipient", row.pk, SCOPE), name(row), department_tokens.get(row.dep_id, ""))
                       for row in recipients.order_by("first_name", "last_name", "pk")],
        "history": [{"sender": people.get(row.sender, "Team member"), "recipient": people.get(row.user_id, "Team member"),
                     "initials": "".join(part[0].upper() for part in people.get(row.user_id, "Team member").split()[:2]),
                     "message": unescape(strip_tags(row.content)), "date": row.sdate} for row in history],
    }


@transaction.atomic
def send(request, location_id):
    user = request.user
    text = request.POST.get("message", "").strip()
    if not text or len(text) > 5000:
        raise ValueError("Enter a message up to 5,000 characters.")
    departments, recipients = audience(user, location_id)
    department_ids = {decode_id("department", token, SCOPE) for token in request.POST.getlist("department")}
    recipient_ids = {decode_id("recipient", token, SCOPE) for token in request.POST.getlist("recipient")}
    if department_ids and departments.filter(pk__in=department_ids).count() != len(department_ids):
        raise ValueError("Select departments assigned to this location.")
    if recipient_ids:
        ids = list(recipients.filter(pk__in=recipient_ids).values_list("pk", flat=True))
        if len(ids) != len(recipient_ids):
            raise ValueError("Select valid recipients at this location.")
    elif department_ids:
        ids = list(recipients.filter(dep_id__in=department_ids).values_list("pk", flat=True))
    else:
        ids = []
    if not ids:
        raise ValueError("Select at least one eligible recipient.")
    now = timezone.now()
    content = escape(text).replace("\n", "<br>")
    message = Messages.objects.create(sender_id=user.pk, subject="Commendation", content=content,
                                      type=1, is_draft=0, trash=0, created_at=now)
    UsersMessageMapped.objects.bulk_create([
        UsersMessageMapped(message_id=message.pk, user_id=pk, is_read=0) for pk in ids
    ])
    ConCom.objects.bulk_create([
        ConCom(user_id=pk, status=1, subject="Commendation", sdate=now, content=content, ctype="cm",
               sender=user.pk, rescind=0, rescind_desc="", rsender=0, rdone=0, image="") for pk in ids
    ])
    feed_audience = {"users": ids}
    if department_ids and not recipient_ids:
        feed_audience.update(department=sorted(map(int, department_ids)), location=[location_id])
    Posts.objects.create(
        user_id=user.pk, account_id=user.account_id, type="post", content_id=0, deleted=0, created_at=now,
        meta=json.dumps({"type": "dm", "text": text, "caption": "Commendation", "like": 0, "comment": 0}),
        assign_detail=json.dumps(feed_audience),
    )
    return len(ids)
