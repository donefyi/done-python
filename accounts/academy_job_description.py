"""Read and accept the learner's latest active CI job description."""

from django.db import transaction
from django.utils import timezone
from django.utils.html import strip_tags

from legacydb import models

from .academy_dashboard import read_json
from .academy_mvv import content_lines
from .academy_orientation import media_url, video_url, youtube_video_id


def latest_program(user_id):
    programs = models.DepartmentPrograms.objects.filter(active=1, deleted=0)
    enrollment = models.UsersProgramsState.objects.filter(
        user_id=user_id, program_id__in=programs.values("pk"),
    ).order_by("-start_date", "-pk").first()
    return programs.filter(pk=enrollment.program_id).first() if enrollment else None


def job_description(program):
    data = read_json(program.msg_desc, dict)
    activities = data.get("activities_of_this_job")
    activities = activities if isinstance(activities, dict) else {}
    facts = [
        {"label": label, "value": value, "icon": icon}
        for field, label, icon in (
            ("job_title", "Job title", "🧭"), ("reports_to", "Reports to", "👤"),
            ("works_with", "Works with", "🤝"),
        )
        if isinstance((value := data.get(field)), str) and value.strip()
    ]
    cadence = [
        {"key": period, "label": f"{period.title()} activities", "items": values}
        for period in ("daily", "weekly", "monthly", "quarterly")
        if (values := text_list(activities.get(f"{period}_activities")))
    ]
    video = video_url(program.video_link)
    summary = data.get("job_summary")
    return {
        "title": strip_tags(program.program_name), "facts": facts, "cadence": cadence,
        "qualities": text_list(data.get("qualities_of_the_person_in_this_position")),
        "responsibilities": text_list(data.get("organizing_responsibilities")),
        "summary": summary.strip() if isinstance(summary, str) else "",
        "description": "\n".join(content_lines(program.description) or (content_lines(program.msg_desc) if not data else [])),
        "image": media_url(program.image), "video": video, "youtube": youtube_video_id(video),
        "pdf": media_url(program.pdf_file),
    }


def text_list(value):
    return [item.strip() for item in value if isinstance(item, str) and item.strip()] if isinstance(value, list) else []


@transaction.atomic
def accept(user_id):
    user = models.Users.objects.select_for_update().get(pk=user_id)
    if user.rdone == 1:
        return
    now = timezone.now()
    user.rdone = user.notify_jd = 1
    user.rdoned = timezone.localtime(now).strftime("%Y-%m-%d %H:%M:%S")
    user.save(update_fields=("rdone", "notify_jd", "rdoned"))
    models.JobDescriptionHistory.objects.create(user_id=user_id, status=1, created_at=now)
