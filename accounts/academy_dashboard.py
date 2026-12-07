"""Read training Home data using the legacy academy's assignment rules."""

from datetime import timedelta

from django.db.models import Q
from django.db.models.functions import TruncDate
from django.utils import timezone
from django.utils.html import strip_tags

from legacydb import models


COURSES = {
    "mvv": ("MVV", "Mission, Vision & Values", "💎", "training", "vision"),
    "handbook": ("Handbook", "Employee Handbook", "📖", "training", "handbook"),
    "job": ("Job Description", "Read & Accept", "🧭", "jobdesc", ""),
    "orientation": ("Orientation", "Meet the founder", "🎯", "training", "orient"),
    "program": ("Induction Program", "Learn your role", "🏛", "training", "orient"),
    "onboarding": ("Onboarding Checklist", "Get started in your role", "📋", "training", "onboarding"),
    "advance": ("Advanced Programs", "Continue your training", "📚", "training", "advanced"),
    "product": ("Products", "Learn about your products", "🍽", "training", "menu"),
    "accreditation": ("Accreditation", "Work toward accreditation", "◎", "training", "accreditation"),
}


def csv_ids_pattern(ids):
    ids = "|".join(str(int(pk)) for pk in ids)
    return rf"(^|,)\s*({ids})\s*(,|$)" if ids else r"\b\B"


def course(settings, key, assigned, completed, overdue=False):
    default_title, default_description, icon, view, tab = COURSES[key]
    percentage = 100 if completed == assigned else min(99, round(100 * completed / assigned))
    status = "done" if completed == assigned else "overdue" if overdue else "progress"
    return {
        "title": strip_tags(settings.get(f"{key}_title") or default_title),
        "description": strip_tags(settings.get(f"{key}_description") or default_description),
        "icon": icon, "view": view, "tab": tab, "percentage": percentage, "status": status,
        "status_label": {"done": "Complete", "overdue": "Overdue"}.get(
            status, "In progress" if completed else "Not started",
        ),
    }


def session_progress(links, link_fields, state, state_fields, user_id, success):
    assigned = set(links.values_list(*link_fields))
    completed = set(state.filter(
        user_id=user_id, success__in=success, **{f"{state_fields[0]}__in": {pair[0] for pair in assigned}},
    ).values_list(*state_fields))
    return assigned, assigned & completed


def current_streak(user_id):
    # The legacy streak counts distinct login dates and allows a one-day gap at the start.
    today = timezone.localdate()
    dates = models.UsersLogs.objects.filter(
        user_id=user_id,
    ).annotate(day=TruncDate("createdon")).order_by("-day").values_list("day", flat=True).distinct()
    expected = today
    streak = 0
    for day in dates.iterator():
        if not streak and day == today - timedelta(days=1):
            expected = day
        if day != expected:
            break
        streak += 1
        expected = day - timedelta(days=1)
    return streak


def location_courses(user, brand_id, location_id):
    settings = models.TemplateSettings.objects.filter(brand_id=brand_id).filter(
        Q(location_id=location_id) | Q(is_master=1),
    ).order_by("-is_master", "-pk")
    # A location template takes priority over its brand master.
    fields = [f"{key}_title" for key in COURSES] + [
        f"{key}_description" for key in ("mvv", "orientation", "program", "onboarding", "advance", "product", "accreditation")
    ]
    labels = (
        settings.filter(location_id=location_id).values(*fields).first()
        or settings.filter(is_master=1).values(*fields).first() or {}
    )
    courses = []

    def add(key, assigned, completed, overdue=False):
        if assigned:
            courses.append(course(labels, key, assigned, completed, overdue))

    assignment = models.AssignByLocations.objects.filter(location_id=location_id)
    sessions = models.AssignSessionsByLocations.objects.filter(location_id=location_id)
    department = models.BrandDepartments.objects.filter(
        pk=user.dep_id, brand_id=brand_id, active=1, deleted=0,
    ).filter(
        Q(location_id__in=(0, location_id)) | Q(location_id__isnull=True)
        | Q(pk__in=assignment.filter(type="departments").values("program_id")),
    )
    enrolled = models.UsersProgramsState.objects.filter(user_id=user.pk)
    programs = models.DepartmentPrograms.objects.filter(
        pk__in=enrolled.values("program_id"), active=1, deleted=0,
    ).filter(Q(dep_id__in=department.values("pk")) | Q(pk__in=models.LinkedProgram.objects.filter(
        dep_id__in=department.values("pk"),
    ).values("program_id")))
    assigned_programs = csv_ids_pattern(programs.values_list("pk", flat=True))

    visions = models.Visions.objects.filter(brand_id=brand_id, location_id=location_id)
    if visions.exists():
        add("mvv", 1, int(models.UsersMissionAcceptHisotry.objects.filter(
            user_id=user.pk, location_id=location_id, mission_vision_id__in=visions.values("pk"),
        ).exists()))

    handbooks = models.CompanyHandbook.objects.filter(brand_id=brand_id).filter(
        Q(location_id=location_id) | Q(pk__in=models.AssignHandbookByLocation.objects.filter(
            location_id=location_id,
        ).values("handbook_id")),
    )
    handbook_files = models.CompanyHandbookFiles.objects.filter(handbook_id__in=handbooks.values("pk")).filter(
        Q(assign_type__isnull=True) | Q(assign_type=0)
        | Q(assign_type=1, pk__in=models.CompanyHandbookFilesAssignDepartment.objects.filter(
            dep_id__in=department.values("pk"), status=1).values("file_id"))
        | Q(assign_type=2, pk__in=models.CompanyHandbookFilesAssignProgram.objects.filter(
            program_id__in=programs.values("pk"), status=1).values("file_id"))
        | Q(assign_type=3, pk__in=models.CompanyHandbookFilesAssignUser.objects.filter(
            user_id=user.pk, status=1).values("file_id"))
    )
    add("handbook", handbook_files.count(), models.UsersHandbookStatus.objects.filter(
        user_id=user.pk, status=1, handbook_file_id__in=handbook_files.values("pk"),
    ).values("handbook_file_id").distinct().count())
    if department.exists():
        add("job", 1, int(user.rdone == 1))

    orientation = models.BootcampLinkedSessions.objects.filter(
        bootcamp_id__in=programs.values("bootcamp_id"),
        sess_id__in=sessions.filter(type="orientation").values("session_id"),
    )
    induction = models.LinkedSessions.objects.filter(
        program_id__in=programs.values("pk"), sess_id__in=sessions.filter(type="program").values("session_id"),
    )
    onboarding = models.AssignOnboardingSessions.objects.filter(
        session_id__in=models.OnboardingChecklistSessions.objects.filter(active=1, deleted=0).values("pk"),
        program_id__in=models.OnboardingPrograms.objects.filter(
            pk__in=assignment.filter(type="onboarding_programs").values("program_id"),
            brand_id=brand_id, active=1, deleted=0,
        ).filter(
            pk__in=models.AssignOnboardingPrograms.objects.filter(
                dep_id__in=department.values("pk"), program_id__regex=assigned_programs,
            ).values("onboarding_program_id"),
        ).values("pk"),
    )
    advanced = models.AdvanceLinkedSessions.objects.filter(
        bootcamp_id__in=models.AdvanceProgData.objects.filter(
            pk__in=assignment.filter(type="advance_program").values("program_id"),
            brand_id=brand_id, account_id=user.account_id, active=1, deleted=0,
            users__regex=csv_ids_pattern((user.pk,)),
        ).values("pk"),
        sess_id__in=sessions.filter(type="advance").values("session_id"),
    )
    menus = models.RestMenu.objects.filter(
        brand_id=brand_id, location_id=location_id, archived=0,
    ).filter(
        Q(program_ids__regex=assigned_programs)
        | Q(pk__in=models.MenuAssign.objects.filter(
            depid__in=department.values("pk"), programs_id__regex=assigned_programs,
        ).values("menu_id")),
    )
    product = models.MenuSections.objects.filter(menu_id__in=menus.values("pk"), archived=0)
    accreditation = models.AccreditationLinkedSessions.objects.filter(
        accreditation_id__in=models.Accreditation.objects.filter(
            brand_id=brand_id, location_id=location_id, account_id=user.account_id, deleted=0,
        ).filter(
            Q(pk__in=models.AccreditationDepartment.objects.filter(
                dep_id__in=department.values("pk"),
            ).values("accred_id"))
            | Q(pk__in=models.AccreditationProgram.objects.filter(
                prog_id__in=programs.values("pk"),
            ).values("accred_id")),
        ).values("pk"),
    )
    stages = (
        ("orientation", orientation, ("bootcamp_id", "sess_id"), models.UsersBootcampsSessionsState, ("bootcamp_id", "session_id")),
        ("program", induction, ("program_id", "sess_id"), models.UsersProgramsSessionsState, ("program_id", "session_id")),
        ("onboarding", onboarding, ("program_id", "session_id"), models.UsersOnboardingSessionsState, ("program_id", "session_id")),
        ("advance", advanced, ("bootcamp_id", "sess_id"), models.AdvanceProgress, ("bootcamp_id", "session_id")),
        ("product", product, ("menu_id", "pk"), models.UsersMenuSectionState, ("menu_id", "section_id")),
        ("accreditation", accreditation, ("accreditation_id", "sess_id"), models.UsersAccreditationSessionsState, ("accreditation_id", "session_id")),
    )
    for key, links, link_fields, model, state_fields in stages:
        successes = (1, 2) if key == "advance" else (1,)
        assigned, completed = session_progress(links, link_fields, model.objects, state_fields, user.pk, successes)
        overdue = False
        if key == "advance" and assigned - completed:
            due = models.AdvanceSessionTargetDate.objects.filter(
                program_id__in={pair[0] for pair in assigned}, date__lt=timezone.now(),
            ).values_list("program_id", "session_id")
            overdue = bool((assigned - completed).intersection(due))
        add(key, len(assigned), len(completed), overdue)
    return courses


def load_dashboard(user, brand_id, location_id):
    courses = location_courses(user, brand_id, location_id)
    unread = models.Mreciver.objects.filter(
        reciver=user.pk, isread=0, trash=0, archive=0,
        messageid__in=models.Messagess.objects.filter(isdraft=0, is_idea=0, trash=0).values("pk"),
    ).values("messageid").distinct().count()
    upcoming = models.Shedule.objects.filter(
        location_id=location_id, brand_id=brand_id, happen__gte=timezone.now(), active=1, deleted=0,
        reciver__regex=csv_ids_pattern((user.pk,)),
    ).count()
    return {
        "courses": courses,
        "total": len(courses),
        "completed": sum(item["status"] == "done" for item in courses),
        "overdue": sum(item["status"] == "overdue" for item in courses),
        "in_progress": sum(item["status"] == "progress" for item in courses),
        "overall": round(sum(item["percentage"] for item in courses) / len(courses)) if courses else 0,
        "next_course": next((item for item in courses if item["status"] != "done"), None),
        "streak": current_streak(user.pk),
        "unread": unread,
        "upcoming": upcoming,
    }
