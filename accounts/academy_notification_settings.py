"""Notification preferences managed per Academy location."""

from .models import LocationNotificationSetting


GROUPS = (
    ("Had A Chat", (
        ("hadachat_logged", "Had A Chat logged — notify the flagged manager"),
        ("hadachat_checkin", "Check-in date reached — remind the manager who logged it"),
    )),
    ("Verification & Certification", (
        ("verification_queued", "Session enters the Verification queue — notify senior roles"),
        ("certification_expiring", "Certification expiring within 30 days — notify user and manager"),
    )),
    ("Feed & recognition", (
        ("commendation_received", "Commendation received — Messages, notification, and Feed post"),
        ("idea_status_changed", "Idea status changes — notify the submitter"),
        ("feed_badge", "New Feed post or session shared — badge on My Feed"),
    )),
    ("Live Training & programs", (
        ("live_training_shared", "Live Training session shared — notify users"),
        ("program_published", "New program published — notify the audience"),
    )),
    ("Checklists", (
        ("checklist_critical", "Critical checklist item flagged"),
        ("checklist_submitted_with_flags", "Checklist submitted with one or more flags"),
        ("checklist_overdue", "Checklist overdue — notify the assignee"),
        ("onboarding_item_due", "Onboarding item approaching its due date — notify the new hire and manager"),
    )),
    ("Daily Briefing & Messages", (
        ("daily_briefing_ready", "Daily Briefing ready — notify recipients"),
        ("message_unread_badge", "New message in the unified inbox — unread badge"),
    )),
)
EVENTS = frozenset(key for _, group in GROUPS for key, _ in group)


def notification_groups(location_id):
    settings = dict(LocationNotificationSetting.objects.filter(location_id=location_id).values_list("event", "enabled"))
    return [(title, [(key, label, settings.get(key, True)) for key, label in group]) for title, group in GROUPS]


def save_preference(location_id, user_id, event, value):
    if event not in EVENTS or value not in {"0", "1"}:
        raise ValueError("Choose a valid notification preference.")
    enabled = value == "1"
    LocationNotificationSetting.objects.update_or_create(
        location_id=location_id, event=event, defaults={"enabled": enabled, "updated_by": user_id},
    )
    return enabled
