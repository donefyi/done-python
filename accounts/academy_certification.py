"""The learner's CI certification journey and eligibility rules."""

from base64 import b64encode
from datetime import datetime, timezone
from urllib.parse import quote

from django.urls import reverse

from legacydb.models import UserEvaluation

from .academy_dashboard import COURSES
from .academy_job_description import latest_program


LEGACY_APP = "https://done.fyi/app/"
TRAINING_ROUTES = {
    "mvv": "done_ui_mvv", "handbook": "done_ui_handbook", "job": "done_ui_job_description",
    "orientation": "done_ui_orientation", "program": "done_ui_orientation", "onboarding": "done_ui_orientation",
    "product": "done_ui_menu", "advance": "done_ui_advanced",
}
MILESTONE_LABELS = {"mvv": "MVV", "handbook": "Handbook", "job": "Job Description",
                    "orientation": "Orientation", "program": "Program", "onboarding": "Onboarding",
                    "product": "Product", "advance": "Advanced"}


def legacy_id(value):
    return quote(b64encode(str(value).encode("ascii")).decode("ascii"), safe="")


def journey(user, dashboard):
    courses = {course["key"]: course for course in dashboard["courses"]}
    steps = []
    for key, route in TRAINING_ROUTES.items():
        course = courses.get(key)
        if not course and key not in {"mvv", "handbook", "job"}:
            continue
        title, description, icon, _, _ = COURSES[key]
        url = reverse(route)
        if route == "done_ui_orientation":
            url += f"?track={key}"
        steps.append({
            "title": course["title"] if course else title,
            "description": course["description"] if course else description,
            "icon": icon, "url": url,
            "label": MILESTONE_LABELS[key],
            "total": course.get("total", 0) if course else 0,
            "completed": course.get("completed", 0) if course else 0,
            "complete": bool(course and course["count_status"] == "done"),
            "percentage": course["percentage"] if course else 0,
        })

    program = latest_program(user.pk)
    evaluation_url = ""
    evaluations = []
    if program:
        evaluations = list(UserEvaluation.objects.filter(
            user_id=user.pk, program_id=program.pk, stage=1,
        ).order_by("-pk").values("evaldatem", "certdate"))
        action = "self_evaluation_pdf" if evaluations else "evaluate_program"
        evaluation_url = f"{LEGACY_APP}evaluation/{action}/{legacy_id(user.pk)}/{legacy_id(program.pk)}"
    steps.append({
        "title": "Self evaluation", "label": "Self Evaluation", "icon": "✓",
        "url": evaluation_url, "external": True,
        "description": "Reflect on how you are doing in your role.",
        "complete": bool(evaluations), "percentage": 100 if evaluations else 0,
    })
    completed = sum(step["complete"] for step in steps)
    earned = completed == len(steps)
    issued = next((entry["certdate"] for entry in evaluations if entry["certdate"] > 0), None)
    return {
        "steps": steps, "completed": completed, "total": len(steps),
        "progress": round(completed * 100 / len(steps)),
        "next_step": next((step["label"] for step in steps if not step["complete"]), ""),
        "manager_evaluated": any(entry["evaldatem"] > 0 for entry in evaluations),
        "earned": earned, "issued": datetime.fromtimestamp(issued, timezone.utc) if issued else None,
        "certificate_url": (
            f"{LEGACY_APP}certification/viewcertificate/{quote(user.ckey, safe='')}" if earned and user.ckey else ""
        ),
    }
