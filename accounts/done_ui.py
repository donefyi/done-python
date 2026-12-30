"""Serve the DONE academy prototype to authenticated academy users."""

import csv
import logging
import re
from functools import wraps
from hashlib import sha256
from pathlib import Path, PurePosixPath
from urllib.parse import quote, urlencode
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from botocore.exceptions import BotoCoreError, ClientError
from django.contrib.auth.decorators import login_required
from django.core.exceptions import ValidationError
from django.core import signing
from django.core.cache import cache
from django.core.files.storage import default_storage
from django.db import DatabaseError, IntegrityError, transaction
from django.core.paginator import Paginator
from django.http import FileResponse, Http404, HttpResponse, HttpResponseForbidden, HttpResponseNotAllowed, JsonResponse
from django.shortcuts import redirect, render
from django.template.loader import render_to_string
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods, require_safe

from legacydb.models import (
    Accounts, CompanyHandbook, CompanyHandbookImages, FeedSettings, Files, HandbookReadAcceptStatus,
    MissionVisionQuestions, OnboardingQuestions, UserFranchiseFileStatus, Users,
    UsersHandbookStatus, UsersMissionQuizState,
)

from .academy_dashboard import COURSES, REQUIRED, load_dashboard
from .academy_certification import journey
from . import academy_checklists, academy_commendations, academy_flags, academy_hadachat, academy_ideas, academy_notes
from .academy_locations import assigned_brands, load_location
from .academy_orientation import LEGACY_ORIENTATION_URL, load_learning, load_onboarding, media_url, player_content, video_url
from . import academy_accreditation, academy_advanced, academy_feed, academy_handbook, academy_job_description, academy_manuals, academy_menu, academy_mvv, academy_quiz, academy_verification
from . import academy_handbook_settings, academy_manuals_settings
from . import academy_departments_settings, academy_onboarding_settings, academy_orientation_settings, academy_orientation_sessions_settings, academy_orientation_video_upload
from . import academy_accreditation_settings, academy_advanced_settings, academy_how_it_works
from . import academy_birthday, academy_certificate_settings, academy_hr_settings, academy_live_training, academy_log_settings, academy_product_settings, academy_reports
from .models import LocationBirthdayCard, LocationCertificateSettings
from .academy_url_ids import decode_id, encode_id
from . import academy_employee, academy_home_labels, academy_notification_settings, academy_permissions, academy_settings, academy_template_settings, academy_wiki
from .admin_onboarding import send_account_invitation
from .legacy_password import verify_legacy_password


UI = Path(__file__).resolve().parents[1] / "shared-db-python" / "ui"
logger = logging.getLogger(__name__)
INCLUDE = re.compile(r"<!-- include:([a-z0-9/-]+\.html) -->")
DYNAMIC_FRAGMENTS = {
    "layout/initial-theme.html": "accounts/academy/initial_theme.html",
    "layout/initial-view.html": "accounts/academy/initial_view.html",
    "views/wiki.html": "accounts/academy/wiki.html",
    "modals/notes-scrim.html": "accounts/academy/notes_mount.html",
    "modals/ideas-scrim.html": "accounts/academy/ideas_mount.html",
    "modals/cm-scrim.html": "accounts/academy/commendation_mount.html",
    "views/brand.html": "accounts/academy/brand.html",
    "views/home.html": "accounts/academy/home.html",
    "views/orientation.html": "accounts/academy/orientation.html",
    "views/jobdesc.html": "accounts/academy/job_description.html",
    "views/feed.html": "accounts/academy/feed.html",
    "views/cert.html": "accounts/academy/certification.html",
    "views/checklists.html": "accounts/academy/checklists.html",
    "views/hadachat.html": "accounts/academy/hadachat.html",
    "views/flag.html": "accounts/academy/flag_session.html",
    "layout/session.html": "accounts/academy/session.html",
}
ASSETS = {
    "app.css": "text/css",
    "cert-flag-style.css": "text/css",
    "browser-storage.js": "text/javascript",
}
MODAL_SCRIPTS = {"commendations.js": "89-commendations.js", "ideas.js": "90-ideas.js", "notes.js": "56-notes.js"}


def academy_access(view):
    @never_cache
    @login_required(login_url="superadmin_login")
    @wraps(view)
    def gated(request, *args, **kwargs):
        if not request.user.is_active or request.user.user_type == 0:
            return HttpResponseForbidden("You do not have access to the DONE academy.")
        return view(request, *args, **kwargs)

    return gated


def render_template(name, context, request):
    if name == "views/jobdesc.html" and not context.get("job_page"):
        return (UI / name).read_text(encoding="utf-8")
    if name in DYNAMIC_FRAGMENTS:
        return render_to_string(DYNAMIC_FRAGMENTS[name], context, request=request)
    source = (UI / name).read_text(encoding="utf-8")
    if name == "index.html":
        for asset_name in (*ASSETS, "app.js"):
            source = source.replace(f'"assets/{asset_name}"', f'"{reverse("done_ui_asset", args=[asset_name])}"')
        for asset_name, filename in MODAL_SCRIPTS.items():
            version = sha256((UI / "scripts" / filename).read_bytes()).hexdigest()[:12]
            script_url = reverse("done_ui_asset", args=[asset_name])
            source = source.replace("</body>", f'<script src="{script_url}?v={version}"></script>\n</body>')
    return INCLUDE.sub(lambda match: render_template(match[1], context, request), source)


def location_choices(brands):
    return {location["key"]: (brand, location) for brand in brands for location in brand["locations"]}


def current_selection(request, choices):
    selection = request.session.get("academy_location")
    if selection in choices:
        return selection
    request.session.pop("academy_location", None)
    location_ids = {location["id"] for _, location in choices.values()}
    return next(iter(choices)) if len(location_ids) == 1 else None


@academy_access
@require_http_methods(["GET", "HEAD", "POST"])
def home(request):
    brands = assigned_brands(request.user)
    choices = location_choices(brands)
    if request.method == "POST":
        selection = request.POST.get("location")
        if selection not in choices:
            return HttpResponseForbidden("This location is unavailable for your account.")
        request.session["academy_location"] = selection
        return redirect(reverse("done_ui") + "#home")

    return render_academy(request, brands, choices, current_selection(request, choices))


@academy_access
@require_http_methods(["GET", "HEAD", "POST"])
def notes(request):
    try:
        context = academy_notes.load(request)
    except ValueError as error:
        return HttpResponse(str(error), status=400, content_type="text/plain")
    return render(request, "accounts/academy/notes_panel.html", context)


def render_academy(request, brands, choices, selection, dashboard=None, **page):
    selected = load_location(*choices[selection]) if selection else None
    start_view = next(
        (view for key, view in (
            ("orientation_page", "orientation"), ("job_page", "jobdesc"),
            ("feed_page", "feed"), ("certification", "cert"), ("checklists", "checklists"),
            ("hadachat", "hadachat"), ("flag_page", "flag"), ("wiki_page", "wiki"),
        ) if page.get(key)),
        "home" if selected else "brand",
    )
    if selected and dashboard is None:
        dashboard = load_dashboard(request.user, selected["brand"]["id"], selected["location"]["id"])
    account_name = ""
    if request.user.account_id:
        account_name = Accounts.objects.filter(pk=request.user.account_id).values_list("company", flat=True).first()
    name = " ".join(filter(None, (request.user.first_name, request.user.last_name)))
    profile_name = name or request.user.username or "Your profile"
    context = {
        "brands": brands, "selection": selection, "selected": selected,
        "start_view": start_view,
        "dashboard": dashboard, "can_change_location": len(choices) > 1,
        "account_name": account_name, "profile_name": profile_name,
        "profile_initials": "".join(part[0] for part in profile_name.split()[:2]).upper(),
        **page,
    }
    if dashboard:
        context["handbook_menu_visible"] = dashboard.get("handbook_menu_visible", False)
    if page.get("feed_page") and request.headers.get("X-Academy-Feed") == "1":
        return render(request, DYNAMIC_FRAGMENTS["views/feed.html"], context)
    if page.get("checklists") and request.headers.get("X-Academy-Checklists") == "1":
        return render(request, DYNAMIC_FRAGMENTS["views/checklists.html"], context)
    if page.get("hadachat") and request.headers.get("X-Academy-Hadachat") == "1":
        return render(request, DYNAMIC_FRAGMENTS["views/hadachat.html"], context)
    if page.get("quiz_ajax"):
        result = page["quiz"].get("result", {})
        return JsonResponse({
            "html": render_to_string("accounts/academy/quiz_panel.html", context, request=request),
            "passed": result.get("passed", False),
            "home": render_to_string(DYNAMIC_FRAGMENTS["views/home.html"], context, request=request)
            if result.get("passed") else "",
        })
    if selected:
        context["initial_palette"] = academy_template_settings.initial_palette(selected["location"]["id"])
    return HttpResponse(render_template("index.html", context, request))


@academy_access
@require_safe
def certification(request):
    brands = assigned_brands(request.user)
    choices = location_choices(brands)
    selection = current_selection(request, choices)
    if selection is None:
        return redirect(reverse("done_ui") + "#brand")
    brand, location = choices[selection]
    dashboard = load_dashboard(request.user, brand["id"], location["id"])
    result = journey(request.user, dashboard)
    printable = request.GET.get("certificate") == "print"
    settings = None
    program = None
    if result["earned"] and result["issued"]:
        try:
            settings = academy_certificate_settings.settings_at(brand, location).first()
            if settings is not None:
                program = academy_job_description.latest_program(request.user.pk)
                departments = academy_departments_settings.departments_at(request.user, brand, location)
                if program is None or not academy_departments_settings.department_programs(
                    departments.values("pk"),
                ).filter(pk=program.pk).exists():
                    settings = None
        except DatabaseError:
            settings = None
            logger.exception("Unable to load certificate design for location %s", location["id"])
    if printable:
        if settings is None:
            raise Http404
        department = academy_departments_settings.departments_at(request.user, brand, location).filter(
            pk=request.user.dep_id,
        ).values_list("dep_name", flat=True).first()
        issued = timezone.localdate(result["issued"], academy_birthday.location_zone(location.get("timezone")))
        response = render(request, "accounts/academy/certificate_print.html", {
            "design": academy_certificate_settings.design(brand, location, settings),
            "recipient": " ".join(filter(None, (request.user.first_name, request.user.last_name))) or request.user.username,
            "program_title": academy_home_labels.plain_text(program.program_name),
            "department_label": academy_home_labels.plain_text(department) if settings.show_department else "",
            "issued": issued, "expires": academy_certificate_settings.expiry_date(issued, settings.expiry_months),
        })
        response["Cache-Control"] = "private, no-store"
        return response
    if settings is not None:
        result["certificate_url"] = reverse("done_ui_certification") + "?certificate=print"
    return render_academy(request, brands, choices, selection, dashboard=dashboard, certification=result)


@academy_access
@require_http_methods(["GET", "HEAD", "POST"])
def wiki(request):
    brands = assigned_brands(request.user)
    choices = location_choices(brands)
    selection = current_selection(request, choices)
    if selection is None:
        return redirect(reverse("done_ui") + "#brand")
    brand, location = choices[selection]
    articles = academy_wiki.published(brand["id"], location["id"])
    params = request.GET.copy()
    token = params.get("article")
    filters = {key: params[key][:200] for key in ("q", "category", "page") if params.get(key)}
    if request.method == "POST":
        try:
            selected = academy_wiki.interact(articles, token, request.user.pk, location["id"], request.POST)
        except ValueError as error:
            return HttpResponse(str(error), status=422, content_type="text/plain")
        return redirect(academy_wiki.article_url(selected.pk, filters) + "#wiki-discussion")
    if token is not None:
        selected = academy_wiki.get_article(articles, token)
        context = {
            "article": academy_wiki.article_content(selected, request.user.pk, location["id"]),
            "back_query": urlencode(filters),
        }
    else:
        context = academy_wiki.catalogue(articles, params)
        if request.headers.get("X-Academy-Wiki") == "1":
            return render(request, "accounts/academy/wiki_results.html", {"wiki_page": context})
    if request.headers.get("X-Academy-Wiki") == "content":
        return render(request, DYNAMIC_FRAGMENTS["views/wiki.html"], {"wiki_page": context})
    return render_academy(request, brands, choices, selection, wiki_page=context)


GENERAL_SETTINGS_PANELS = {
    "adduser", "usertypes", "template", "notifications", "description", "handbooksettings",
    "visionsettings", "franchisesettings",
}


def customize_description(request, brand, location, selection):
    if not academy_settings.can_list_users(request.user):
        return HttpResponseForbidden("You do not have permission to change Customize Description.")
    brand_id, location_id = brand["id"], location["id"]
    try:
        if request.method == "POST":
            if request.POST.get("selection") != selection:
                return JsonResponse({"error": "The selected location changed. Reload the Academy and try again."}, status=409)
            action = request.POST.get("action")
            if action not in {"save", "reset"}:
                return JsonResponse({"error": "Choose Save or Reset."}, status=422)
            academy_home_labels.save_labels(brand_id, location_id, request.POST if action == "save" else None)
        saved = academy_home_labels.location_labels(brand_id, location_id)
        fields = {key: academy_home_labels.plain_text(saved.get(key)) for key in academy_home_labels.FIELDS}
        if request.method == "POST":
            courses = load_dashboard(request.user, brand_id, location_id)["courses"]
            return JsonResponse({
                "fields": fields,
                "courses": {card["key"]: {"title": card["title"], "description": card["description"]} for card in courses},
            })
    except ValueError as error:
        return JsonResponse({"error": str(error)}, status=422)
    except DatabaseError:
        logger.exception("Unable to load or save Home labels for location %s", location_id)
        return JsonResponse({"error": "Customize Description could not be loaded or saved."}, status=503)
    rows = []
    for course, (title, subtitle) in academy_home_labels.EDITABLE.items():
        default_title, default_subtitle, icon, *_ = COURSES[course]
        rows.append({
            "icon": icon, "title": title, "subtitle": subtitle,
            "title_value": fields[title], "subtitle_value": fields.get(subtitle, ""),
            "default_title": default_title, "default_subtitle": default_subtitle,
        })
    return render(request, "accounts/academy/settings_description.html", {"rows": rows, "selection": selection})


@academy_access
@require_http_methods(["GET", "HEAD", "POST"])
def settings_panel(request, panel):
    session_settings = academy_orientation_sessions_settings.SESSION_PANELS.get(panel)
    product_panel = panel in {"productcentral", "menubuilder", "menustorage"}
    checklist_panel = panel in {"checklistsdepts", "checklistsreports"}
    audit_panel = panel in {"auditoverview", "videogallery", "docgallery", "photogallery"}
    birthday_panel = panel in {"bdaytemplates", "bdayschedule"}
    certificate_panel = panel in {"certtemplates", "certfields"}
    log_panel = panel in academy_log_settings.PANELS
    if not session_settings and not product_panel and not checklist_panel and not audit_panel and not birthday_panel and not certificate_panel and not log_panel and panel not in {"userslist", "orientprograms", "onboardingbuilder", "deptprograms", "advprograms", "accreditation", "hiwbuilder", "hiwguides", "reports", "hr"} and panel not in GENERAL_SETTINGS_PANELS:
        raise Http404
    brands = assigned_brands(request.user)
    choices = location_choices(brands)
    selection = current_selection(request, choices)
    if selection is None:
        return HttpResponseForbidden("Choose an Academy location to open Settings.")
    if session_settings:
        return training_sessions_settings(request, *choices[selection], selection, session_settings)
    if product_panel:
        return product_settings(request, *choices[selection], selection, panel)
    if checklist_panel:
        return checklist_settings(request, choices[selection][1], selection, panel)
    if panel == "reports":
        return reports_settings(request, *choices[selection])
    if audit_panel:
        return system_audit_settings(request, *choices[selection], panel)
    if birthday_panel:
        return birthday_settings(request, *choices[selection], panel)
    if certificate_panel:
        return customize_certificate_settings(request, *choices[selection], panel)
    if log_panel:
        return academy_logs(request, choices[selection][1], panel)
    if panel == "hr":
        return evaluation_hr_settings(request, *choices[selection])
    if panel == "hiwguides":
        if request.method == "POST":
            return HttpResponseNotAllowed(["GET", "HEAD"])
        _, location = choices[selection]
        try:
            guides = academy_how_it_works.published_guides(location["id"])
        except (DatabaseError, BotoCoreError, ClientError, OSError):
            logger.exception("Unable to load How It Works guides for location %s", location["id"])
            return JsonResponse({"error": "Guides could not be loaded."}, status=503)
        response = JsonResponse({"guides": guides, "can_manage": academy_settings.can_list_users(request.user)})
        response["Cache-Control"] = "private, no-store"
        return response
    if panel == "hiwbuilder":
        return how_it_works_settings(request, *choices[selection], selection)
    if panel == "onboardingbuilder":
        return onboarding_checklist_settings(request, *choices[selection], selection)
    if panel == "deptprograms":
        return departments_settings(request, *choices[selection], selection)
    if panel == "advprograms":
        return advanced_programs_settings(request, *choices[selection], selection)
    if panel == "accreditation":
        return accreditation_settings(request, *choices[selection], selection)
    if panel == "orientprograms":
        if not academy_orientation_settings.can_manage(request.user):
            return HttpResponseForbidden("You do not have permission to manage Orientation Programs.")
        brand, location = choices[selection]
        query = (request.POST if request.method == "POST" else request.GET).get("q", "").strip()[:100]
        token = request.GET.get("program")
        tab = "sessions" if request.GET.get("tab") == "sessions" else "edit"
        notice = ""
        try:
            if request.method == "POST":
                if request.POST.get("selection") != selection:
                    return JsonResponse({"error": "The selected location changed. Reopen Orientation Programs."}, status=409)
                token, tab, notice = academy_orientation_settings.save(request.user, brand["id"], location["id"], request.POST)
            context = academy_orientation_settings.context(brand, location, request.user, query, token, tab)
        except ValueError as error:
            return JsonResponse({"error": str(error)}, status=422)
        except DatabaseError:
            logger.exception("Unable to manage Orientation Programs for location %s", location["id"])
            return JsonResponse({"error": "Orientation Programs could not be loaded or saved."}, status=503)
        context.update(selection=selection, location_name=location["name"], notice=notice)
        return render(request, "accounts/academy/settings_orientation_programs.html", context)
    if panel in {"userslist", "adduser"}:
        if not academy_settings.can_list_users(request.user):
            return HttpResponseForbidden("You do not have permission to manage the Users List.")
        brand, location = choices[selection]
        if panel == "adduser":
            if request.method == "POST":
                return HttpResponseNotAllowed(["GET", "HEAD"])
            return render(request, "accounts/academy/settings_employee_panel.html", {
                "employee_form": academy_employee.EmployeeForm(request.user, brand, location),
            })
        users = academy_settings.scoped_users(request.user, brand, location)
        notice = ""
        status = 200
        employee_form = None
        edit_id = request.GET.get("edit", "")
        list_params = request.GET
        if request.method == "POST":
            action = request.POST.get("action")
            if action in {"edit", "create"}:
                edit_id = request.POST.get("user", "") if action == "edit" else ""
                if action == "edit" and not edit_id:
                    raise Http404
                try:
                    with transaction.atomic():
                        user = (academy_settings.action_user(users.select_for_update(), request.user, edit_id)
                                if edit_id else None)
                        employee_form = academy_employee.EmployeeForm(
                            request.user, brand, location, user=user, data=request.POST,
                        )
                        if employee_form.is_valid():
                            user = academy_employee.save_employee(employee_form)
                            notice = "User created." if action == "create" else "User details saved."
                except ValidationError as error:
                    employee_form.add_error(None, error)
                except IntegrityError:
                    employee_form.add_error(None, "Could not save the user. Check that the email is unique.")
                if notice and action == "create" and user.active and not employee_form.cleaned_data["temporary_password"]:
                    notice = ("User created and invitation sent." if send_account_invitation(request, user)
                              else "User created, but the invitation could not be sent.")
                if notice:
                    employee_form = None
                    edit_id = ""
                    if action == "create":
                        list_params = {"status": "deactivated" if not user.active else "admin" if user.user_type == 13 else "active"}
                else:
                    status = 422
                    if action == "create":
                        return render(request, "accounts/academy/settings_employee_panel.html",
                                      {"employee_form": employee_form}, status=status)
            else:
                try:
                    notice = academy_settings.update_user(users, request.user, brand, request.POST)
                except ValueError as error:
                    return HttpResponse(str(error), status=422, content_type="text/plain")
                edit_id = ""
        elif edit_id:
            user = academy_settings.action_user(users, request.user, edit_id)
            employee_form = academy_employee.EmployeeForm(request.user, brand, location, user=user)
        context = academy_settings.user_list(request.user, brand, location, list_params, users=users)
        query = urlencode({
            "status": context["user_status"], "q": context["user_query"], "page": context["user_page"].number,
        })
        context.update(return_query=query, notice=notice, edit_id=edit_id, employee_form=employee_form)
        return render(request, "accounts/academy/settings_users.html", context, status=status)
    if panel == "notifications":
        if not academy_settings.can_list_users(request.user):
            return HttpResponseForbidden("You do not have permission to manage notification preferences.")
        location = choices[selection][1]
        try:
            if request.method == "POST":
                if request.POST.get("selection") != selection:
                    return JsonResponse({"error": "The selected location changed. Reload the Academy and try again."}, status=409)
                enabled = academy_notification_settings.save_preference(
                    location["id"], request.user.pk, request.POST.get("event"), request.POST.get("enabled"),
                )
                return JsonResponse({"enabled": enabled})
            return render(request, "accounts/academy/settings_notifications.html", {
                "groups": academy_notification_settings.notification_groups(location["id"]),
                "selection": selection, "location_name": location["name"],
            })
        except ValueError as error:
            return JsonResponse({"error": str(error)}, status=422)
        except DatabaseError:
            logger.exception("Unable to load or save notification preferences for location %s", location["id"])
            return JsonResponse({"error": "Notification preferences could not be loaded or saved."}, status=503)
    if panel == "description":
        return customize_description(request, *choices[selection], selection)
    if panel == "franchisesettings":
        return franchise_settings(request, *choices[selection], selection)
    if panel == "visionsettings":
        if not academy_settings.can_list_users(request.user):
            return HttpResponseForbidden("You do not have permission to manage Mission, Vision & Values.")
        brand, location = choices[selection]
        try:
            if request.method == "POST":
                if request.POST.get("selection") != selection:
                    return JsonResponse({"error": "The selected location changed. Reopen Settings and try again."}, status=409)
                academy_mvv.save_content(brand["id"], location["id"], request.POST)
                return JsonResponse({"saved": True})
            _, sections = academy_mvv.load_content(brand["id"], location["id"])
        except ValueError as error:
            return JsonResponse({"error": str(error)}, status=422)
        except DatabaseError:
            logger.exception("Unable to manage Mission, Vision & Values for location %s", location["id"])
            return JsonResponse({"error": "Mission, Vision & Values could not be loaded or saved."}, status=503)
        return render(request, "accounts/academy/settings_mvv.html", {
            "content": academy_mvv.editor_content(sections), "selection": selection,
        })
    if panel == "handbooksettings":
        if not academy_settings.can_list_users(request.user):
            return HttpResponseForbidden("You do not have permission to manage the handbook.")
        brand, location = choices[selection]
        users = academy_settings.scoped_users(request.user, brand, location).filter(active=1)
        notice = ""
        try:
            if request.method == "POST":
                if request.POST.get("selection") != selection:
                    return JsonResponse({"error": "The selected location changed. Reopen Handbook Settings."}, status=409)
                notice = academy_handbook_settings.save(
                    request.user, brand, location, users, request.POST, request.FILES.getlist("files"),
                )
            context = academy_handbook_settings.render_context(brand, location, users)
        except ValueError as error:
            return JsonResponse({"error": str(error)}, status=422)
        except (DatabaseError, BotoCoreError, ClientError, OSError):
            logger.exception("Unable to manage handbook for location %s", location["id"])
            return JsonResponse({"error": "The handbook could not be loaded or saved."}, status=503)
        context.update(selection=selection, location_name=location["name"], notice=notice)
        return render(request, "accounts/academy/settings_handbook.html", context)
    if request.method == "POST":
        return HttpResponseNotAllowed(["GET", "HEAD"])
    if panel == "usertypes":
        if not academy_settings.can_list_users(request.user):
            return HttpResponseForbidden("You do not have permission to view user types and permissions.")
        return render(request, "accounts/academy/settings_permissions.html", academy_permissions.permission_matrix())
    if panel == "template" and not academy_settings.can_list_users(request.user):
        return HttpResponseForbidden("You do not have permission to change Template Settings.")
    return HttpResponse(render_template(f"views/settings/{panel}.html", {}, request))


@academy_access
@require_http_methods(["GET", "HEAD", "POST"])
def location_theme(request):
    choices = location_choices(assigned_brands(request.user))
    selection = current_selection(request, choices)
    if selection is None or request.GET.get("selection") != selection:
        return JsonResponse({"error": "The selected location changed. Reload the Academy and try again."}, status=409)
    location_id = choices[selection][1]["id"]
    try:
        if request.method != "POST":
            return JsonResponse({"theme": academy_template_settings.load_theme(location_id)})
        if not academy_settings.can_list_users(request.user):
            return JsonResponse({"error": "You do not have permission to change Template Settings."}, status=403)
        action = request.POST.get("action")
        if action == "reset":
            theme = academy_template_settings.save_theme(location_id, request.user.pk)
        elif action == "save":
            form = academy_template_settings.TemplateSettingsForm(request.POST, request.FILES)
            if not form.is_valid():
                return JsonResponse({"error": next(iter(form.errors.values()))[0]}, status=422)
            theme = academy_template_settings.save_theme(location_id, request.user.pk, form.cleaned_data)
        else:
            return JsonResponse({"error": "Unknown theme action."}, status=422)
    except (DatabaseError, BotoCoreError, ClientError, OSError):
        logger.exception("Unable to access Academy Template Settings for location %s", location_id)
        return JsonResponse({"error": "Template Settings could not be loaded or saved. Try again."}, status=503)
    return JsonResponse({"theme": theme})


@academy_access
@require_http_methods(["GET", "HEAD", "POST"])
def flag_session(request):
    if request.user.user_type not in academy_flags.ROLES:
        return HttpResponseForbidden("You do not have access to flag sessions.")
    brands = assigned_brands(request.user)
    choices = location_choices(brands)
    selection = current_selection(request, choices)
    if selection is None:
        return redirect(reverse("done_ui") + "#brand")
    brand, location = choices[selection]
    people = academy_flags.learners(request.user, location["id"])
    if request.method == "POST":
        try:
            count = academy_flags.raise_flag(request, brand["id"], location["id"])
        except ValueError as error:
            return JsonResponse({"error": str(error)}, status=422)
        return JsonResponse({"count": count})
    if "learner" in request.GET:
        learner_id = decode_id("learner", request.GET["learner"], academy_flags.SCOPE)
        learner = people.filter(pk=learner_id).first()
        if not learner:
            raise Http404
        track = request.GET.get("track")
        if track is not None and track not in academy_flags.TRACKS:
            return JsonResponse({"error": "Select a valid flag type."}, status=400)
        options = academy_flags.session_options(learner, brand["id"], location["id"], selected_track=track)
        return JsonResponse({"sessions": [
            {**{key: row[key] for key in ("title", "track", "group", "group_token")}, "token": token}
            for token, row in options.items()
        ]})
    return render_academy(request, brands, choices, selection, flag_page=True,
                          flag_people=[(encode_id("learner", person.pk, academy_flags.SCOPE), academy_flags.person_name(person))
                                       for person in people], flag_reasons=academy_flags.REASONS,
                          flag_tracks=[(key, value[0]) for key, value in academy_flags.TRACKS.items()],
                          flag_today=timezone.localdate())


@academy_access
@require_http_methods(["GET", "HEAD", "POST"])
def commendations(request):
    choices = location_choices(assigned_brands(request.user))
    selection = current_selection(request, choices)
    if selection is None:
        return HttpResponseForbidden("Choose a location before sending a commendation.", content_type="text/plain")
    location_id = choices[selection][1]["id"]
    sent = 0
    if request.method == "POST":
        try:
            sent = academy_commendations.send(request, location_id)
        except ValueError as error:
            return HttpResponse(str(error), status=422, content_type="text/plain")
    return render(request, "accounts/academy/commendation_popup.html", {
        **academy_commendations.popup(request.user, location_id),
        "sent": sent, "sender_name": academy_commendations.name(request.user),
    })


@academy_access
@require_http_methods(["GET", "HEAD", "POST"])
def ideas(request):
    choices = location_choices(assigned_brands(request.user))
    selection = current_selection(request, choices)
    if selection is None:
        return HttpResponseForbidden("Choose a location before submitting an idea.", content_type="text/plain")
    sent = False
    delivery = False
    if request.method == "POST":
        category = request.POST.get("category", "")
        text = request.POST.get("message", "").strip()
        if category not in academy_ideas.CATEGORIES or not text or len(text) > 5000:
            return HttpResponse("Choose a category and enter an idea up to 5,000 characters.",
                                status=422, content_type="text/plain")
        anonymous = request.POST.get("anonymous") == "1"
        academy_ideas.save_idea(request.user, category, text, anonymous)
        sent = True
        delivery = academy_ideas.notify_management(request.user, choices[selection][1]["id"], category, text, anonymous)
    return render(request, "accounts/academy/ideas_popup.html", {
        "categories": academy_ideas.CATEGORIES, "ideas": academy_ideas.submitted_ideas(request.user.pk),
        "sent": sent, "delivery": delivery,
    })


@academy_access
@require_http_methods(["GET", "HEAD", "POST"])
def hadachat(request):
    brands = assigned_brands(request.user)
    choices = location_choices(brands)
    selection = current_selection(request, choices)
    if selection is None:
        return redirect(reverse("done_ui") + "#brand")
    _, location = choices[selection]
    if request.method == "POST":
        try:
            chat = academy_hadachat.act(request, location["id"])
        except ValueError as error:
            return HttpResponse(str(error), status=422, content_type="text/plain")
        except PermissionError as error:
            return HttpResponseForbidden(str(error), content_type="text/plain")
        params = {"chat": encode_id("chat", chat.pk, academy_hadachat.SCOPE)}
        chat_filter = request.POST.get("filter")
        if chat_filter in {"needs", "sent", "received"}:
            params["filter"] = chat_filter
        return redirect(f"{reverse('done_ui_hadachat')}?{urlencode(params)}")
    try:
        data = academy_hadachat.page(request, location["id"])
    except ValueError as error:
        return HttpResponse(str(error), status=422, content_type="text/plain")
    return render_academy(request, brands, choices, selection, hadachat=data)


@academy_access
@require_http_methods(["GET", "HEAD", "POST"])
def checklists(request):
    brands = assigned_brands(request.user)
    choices = location_choices(brands)
    selection = current_selection(request, choices)
    if selection is None:
        return redirect(reverse("done_ui") + "#brand")
    _, location = choices[selection]
    try:
        zone = ZoneInfo(location.get("timezone") or "UTC")
    except (ValueError, ZoneInfoNotFoundError):
        zone = timezone.get_default_timezone()
    with timezone.override(zone):
        if request.method == "POST":
            try:
                if request.POST.get("action") in {"create", "edit", "toggle"}:
                    academy_checklists.manage(request, location["id"])
                    return redirect(reverse("done_ui_checklists") + "?tab=create")
                run = academy_checklists.act(request, location["id"])
            except ValueError as error:
                return HttpResponse(str(error), status=422, content_type="text/plain")
            except PermissionError as error:
                return HttpResponseForbidden(str(error), content_type="text/plain")
            params = {"run": academy_checklists.describe(run).token}
            if request.POST.get("action") == "review":
                params["tab"] = "reports"
                period = request.POST.get("period")
                if period in academy_checklists.PERIODS:
                    params["period"] = period
            return redirect(f"{reverse('done_ui_checklists')}?{urlencode(params)}")
        if request.method == "GET" and not request.GET:
            academy_checklists.generate_runs(request.user, location["id"], timezone.localdate())
        data = academy_checklists.page(request, location["id"])
        data["pending_count"] = academy_checklists.visible_runs(request.user, location["id"]).filter(
            assigned_user_id=request.user.pk, business_date=timezone.localdate(), template__active=True,
            status__in=["pending", "progress", "overdue"],
        ).count()
        data["can_manage"] = request.user.user_type in academy_checklists.REVIEW_ROLES
        return render_academy(request, brands, choices, selection, checklists=data)


@academy_access
@require_http_methods(["GET", "HEAD", "POST"])
def feed(request):
    brands = assigned_brands(request.user)
    choices = location_choices(brands)
    selection = current_selection(request, choices)
    if selection is None:
        return redirect(reverse("done_ui") + "#brand")
    brand, location = choices[selection]
    user = request.user
    scope = academy_feed.audience(user, brand, location)
    if request.method == "POST" and request.POST.get("action") != "create":
        return academy_feed.interact(request, user.account_id, scope)
    setting = FeedSettings.objects.filter(location_id=location["id"], user_type_id=user.user_type).order_by("pk").first()
    can_post = not setting or setting.status == "on"
    composer = request.GET.get("compose") if can_post else None
    if composer not in {"dm", "news", "photo", "video", "session"}:
        composer = None
    learning = load_learning(user, brand["id"], location["id"])
    sessions = {row["key"]: row for row in (learning.get("program") or {}).get("rows", [])
                if row["content"] and not row["locked"]}
    if request.method == "POST":
        if not can_post:
            return HttpResponseForbidden("Posting is unavailable for your role at this location.")
        products = academy_feed.shareable_products(brand["id"], location["id"]) if request.POST.get("reference_type") == "product" else {}
        return academy_feed.create_post(request, scope, sessions, products, choices)
    post_id = decode_id("post", request.GET.get("post"), academy_feed.SCOPE)
    before = decode_id("before", request.GET.get("before"), academy_feed.SCOPE)
    tab = "celebrations" if request.GET.get("tab") == "celebrations" else ""
    posts, more = academy_feed.feed_page(user.account_id, scope, before, post_id, tab, sessions)
    audience_choices = {selection: choices[selection]} if composer == "session" else choices
    audience_options, audience_paths = academy_feed.audience_options(user, audience_choices) if composer else ({}, [])
    tokens = {
        field: {key: encode_id(field, key, academy_feed.SCOPE) for key in options}
        for field, options in audience_options.items()
    }
    fields = [
        {"name": field, "label": field.title(), "options": [
            {"name": name, "token": tokens[field][key]} for key, name in options.items()
        ]}
        for field, options in audience_options.items()
    ]
    audience_links = [
        {**{field: tokens[field].get(key) for field, key in branch.items() if field != "users"},
         "users": [tokens["users"][key] for key in sorted(branch["users"])]}
        for branch in audience_paths
    ]
    shareable = [{"title": row["title"], "token": encode_id("session", row["key"], academy_feed.SCOPE)}
                 for row in sessions.values()] if composer == "session" else []
    products = [
        {"title": row["title"], "token": encode_id("product", key, academy_feed.SCOPE)}
        for key, row in academy_feed.shareable_products(brand["id"], location["id"]).items()
    ] if composer == "session" else []
    return render_academy(
        request, brands, choices, selection, feed_page=True, feed_posts=posts, more_posts=more,
        feed_tab=tab, feed_detail=post_id is not None, can_post=can_post, composer=composer,
        composer_label=academy_feed.LABELS.get(composer),
        audience_fields=fields, audience_links=audience_links, reference_choices=(("session", shareable), ("product", products)),
        reactions=academy_feed.REACTIONS,
    )


@academy_access
@require_http_methods(["GET", "HEAD", "POST"])
def job_description(request):
    brands = assigned_brands(request.user)
    choices = location_choices(brands)
    selection = current_selection(request, choices)
    if selection is None:
        return redirect(reverse("done_ui") + "#brand")
    program = academy_job_description.latest_program(request.user.pk)
    if request.method == "POST":
        if program is None or request.POST.get("action") != "accept":
            return HttpResponseForbidden("There is no job description to accept.")
        academy_job_description.accept(request.user.pk)
        return redirect(reverse("done_ui") + "#home")
    pdf = (program.pdf_file or "").strip() if program else ""
    pdf_key = pdf if re.fullmatch(r"[\w .()/-]+", pdf) and all(
        part not in {"", ".", ".."} for part in pdf.split("/")
    ) else ""
    if request.GET.get("pdf") in {"open", "download"}:
        if not pdf_key:
            raise Http404
        try:
            stream = default_storage.open(pdf_key, "rb")
        except FileNotFoundError as error:
            raise Http404("Document unavailable.") from error
        response = FileResponse(stream, content_type="application/pdf", filename=PurePosixPath(pdf_key).name,
                                as_attachment=request.GET["pdf"] == "download")
        response["X-Content-Type-Options"] = "nosniff"
        return response
    job = academy_job_description.job_description(program) if program else None
    if job is not None:
        path = reverse("done_ui_job_description")
        job["pdf"] = path + "?pdf=open" if pdf_key else media_url(pdf)
        job["pdf_download"] = path + "?pdf=download" if pdf_key else job["pdf"]
    response = render_academy(request, brands, choices, selection, job_page=True, job=job)
    if job and job["youtube"]:
        response["Referrer-Policy"] = "strict-origin-when-cross-origin"
    return response


@academy_access
@require_http_methods(["GET", "HEAD", "POST"])
def employee_handbook(request):
    brands = assigned_brands(request.user)
    choices = location_choices(brands)
    selection = current_selection(request, choices)
    if selection is None:
        return redirect(reverse("done_ui") + "#brand")
    brand, location = choices[selection]
    user = request.user
    preview = request.GET.get("preview") == "yes"
    if preview and (request.method == "POST" or not academy_settings.can_list_users(user)):
        return HttpResponseForbidden("The employee preview is read-only and restricted to handbook managers.")

    def reader_url(**params):
        return academy_handbook.handbook_url(**params, **({"preview": "yes"} if preview else {}))

    handbook = CompanyHandbook.objects.filter(
        brand_id=brand["id"], location_id=location["id"],
    ).order_by("pk").first()
    documents = list(academy_handbook.assigned_files(
        handbook, user, franchise_unlocked=(
            request.session.get("academy_manuals_access") == [user.pk, selection, handbook.pk]
            and academy_manuals.handbook_for(user.pk, brand["id"], location["id"]) is not None
        ),
    )) if handbook else []
    scope = academy_handbook.SCOPE
    requested = decode_id("file", request.GET.get("file"), scope)
    document = (
        next((entry for entry in documents if str(entry.pk) == requested), None) if requested is not None else
        next((entry for entry in documents if entry.type == "handbook"), next(iter(documents), None))
    )
    if requested is not None and document is None:
        raise Http404
    context = {"handbook_page": True, "track_key": "handbook", "handbook": handbook, "document": document,
               "handbook_preview": preview}
    if document:
        images = list(CompanyHandbookImages.objects.filter(file_id=document.pk).order_by("pk"))
        scanned = (handbook.type == "image" if document.type == "handbook" else document.media_type == "image")
        pages = images if scanned or not document.file_name else []
        if "page" in request.GET:
            requested_page = decode_id("page", request.GET["page"], scope)
            current = next((entry for entry in pages if str(entry.pk) == requested_page), None)
            if current is None:
                raise Http404
        else:
            current = next(iter(pages), None)
        if request.method != "POST" and request.GET.get("media") in {"open", "download"}:
            key = PurePosixPath(current.image).name if current else document.file_name
            if not key or key.startswith("/") or any(part in {"", ".", ".."} for part in key.split("/")) or re.search(r"[:\\\x00-\x1f\x7f]", key):
                raise Http404
            extension = PurePosixPath(key).suffix.lower()
            formats = {".pdf": "application/pdf", ".png": "image/png", ".jpeg": "image/jpeg",
                       ".jpg": "image/jpeg", ".webp": "image/webp", ".gif": "image/gif"}
            mime = formats.get(extension, "application/octet-stream")
            try:
                stream = default_storage.open(key, "rb")
            except FileNotFoundError as error:
                raise Http404("Document unavailable.") from error
            response = FileResponse(stream, as_attachment=request.GET["media"] == "download" or extension not in formats,
                                    filename=PurePosixPath(key).name, content_type=mime)
            response["X-Frame-Options"] = "SAMEORIGIN"
            response["X-Content-Type-Options"] = "nosniff"
            return response
        if request.method == "POST":
            if requested is None or request.POST.get("action") != "accept":
                return HttpResponseForbidden("Select a document to accept.")
            if document.type == "document":
                if request.POST.get("confirm") != "yes":
                    return HttpResponseForbidden("Confirm that you have read the document.")
                answers = dict.fromkeys(academy_handbook.ACCEPTANCE, 0)
            else:
                responses = {key: request.POST.get(key) for key in academy_handbook.ACCEPTANCE}
                if any(value not in {"0", "1"} for value in responses.values()):
                    return HttpResponseForbidden("Answer each confirmation before submitting.")
                answers = {key: int(value) for key, value in responses.items()}
            accepted = academy_handbook.record_acceptance(user.pk, document, answers)
            return redirect(academy_handbook.handbook_url(file=document.pk, reviewed="accepted" if accepted else "incomplete"))
        accepted_ids = set(UsersHandbookStatus.objects.filter(
            user_id=user.pk, handbook_file_id__in=[entry.pk for entry in documents], status=1,
        ).values_list("handbook_file_id", flat=True))
        saved = HandbookReadAcceptStatus.objects.filter(user_id=user.pk, file_id=document.pk).order_by("-pk").first()
        page_links = [{"page": entry, "url": reader_url(file=document.pk, page=entry.pk)}
                      for entry in pages]
        index = pages.index(current) if current else 0
        pages_viewed = 0
        if current and not preview:
            progress_key = f"{selection}:{document.pk}"
            reading = request.session.get("academy_handbook_pages", {})
            viewed = set(reading.get(progress_key, [])) & {entry.pk for entry in pages}
            viewed.add(current.pk)
            reading[progress_key] = sorted(viewed)
            request.session["academy_handbook_pages"] = reading
            pages_viewed = len(viewed)
        media_params = {"file": document.pk, **({"page": current.pk} if current else {})}
        context.update(
            document_url=reader_url(file=document.pk),
            media_url=reader_url(**media_params, media="open") if current or document.file_name else "",
            pdf_reader=bool(not current and document.file_name and PurePosixPath(document.file_name).suffix.lower() == ".pdf"),
            download_url=reader_url(**media_params, media="download"),
            scanned_page=current, page_links=page_links, page_number=index + 1,
            pages_viewed=pages_viewed,
            previous_page=page_links[index - 1]["url"] if index else "",
            next_page=page_links[index + 1]["url"] if index + 1 < len(page_links) else "",
            accepted=document.pk in accepted_ids, accepted_count=len(accepted_ids), document_count=len(documents),
            acceptance_questions=[(key, label, getattr(saved, key, None)) for key, label in academy_handbook.ACCEPTANCE.items()],
            reviewed=request.GET.get("reviewed") == "incomplete",
        )
        for entry in documents:
            entry.title = academy_home_labels.plain_text(entry.title)
            entry.url = reader_url(file=entry.pk)
            entry.accepted = entry.pk in accepted_ids
        context["documents"] = documents
    elif request.method == "POST" or "media" in request.GET:
        raise Http404
    context["handbook_description"] = academy_home_labels.plain_text(handbook.description) if handbook else ""
    return render_academy(request, brands, choices, selection, orientation_page=True, **context)


@academy_access
@require_http_methods(["GET", "HEAD", "POST"])
def mission_vision(request):
    brands = assigned_brands(request.user)
    choices = location_choices(brands)
    selection = current_selection(request, choices)
    if selection is None:
        return redirect(reverse("done_ui") + "#brand")
    brand, location = choices[selection]
    user_id, location_id = request.user.pk, location["id"]
    landing = reverse("done_ui_mvv")
    preview = request.GET.get("preview") == "yes"
    if preview and (request.method == "POST" or not academy_settings.can_list_users(request.user)):
        return HttpResponseForbidden("The employee preview is read-only and restricted to managers.")
    template, sections = academy_mvv.load_content(brand["id"], location_id)
    if preview:
        return render_academy(request, brands, choices, selection, orientation_page=True,
                              mvv_page=True, track_key="mvv", mvv_sections=sections, mvv_preview=True)
    if request.method == "POST" and request.POST.get("action") == "accept":
        if not sections:
            return HttpResponseForbidden("There is no content to accept at this location.")
        academy_mvv.accept(user_id, location_id, template)
        return redirect(landing)
    questions = MissionVisionQuestions.objects.filter(location_id=location_id)
    state = UsersMissionQuizState.objects.filter(user_id=user_id, location_id=location_id).order_by("-pk").first()
    passed = bool(state and state.success == 1 and not state.retake and state.flagit != 2)
    page = {"mvv_page": True, "track_key": "mvv", "mvv_sections": sections, "mvv_accepted": request.user.mdone == 1,
            "mvv_passed": passed, "mvv_has_quiz": questions.exists(), "landing_url": landing}
    if request.GET.get("quiz") == "1" and not passed:
        quiz_url = landing + "?quiz=1"
        quiz = {"url": quiz_url, "title": "Mission, Vision & Values quiz"}
        page["quiz"] = quiz
        definition = academy_mvv.quiz_definition(brand["id"], questions)
        identity = ["mvv", user_id, selection, template.pk if template else None]
        ajax = request.method == "POST" and request.headers.get("Accept") == "application/json"
        if definition is None:
            quiz["unavailable"] = True
        elif request.method == "POST":
            try:
                graded = academy_quiz.score_quiz(
                    request, definition, identity, show_correct=bool(template and template.show_answers_on_fail),
                )
            except academy_quiz.QuizExpired:
                quiz["expired"] = True
            else:
                if graded is None:
                    quiz["error"] = "Check your answers and try submitting again."
                else:
                    result, _, answers = graded
                    quiz["result"] = academy_mvv.record_quiz(user_id, location_id, definition, result, answers)
        if ajax:
            if not quiz.get("result") and not quiz.get("expired"):
                return JsonResponse({"error": quiz.get("error", "This quiz is unavailable.")}, status=400)
            html = render_to_string("accounts/academy/quiz_panel.html", page, request=request)
            return JsonResponse({"html": html})
        if definition and not quiz.get("result") and not quiz.get("expired"):
            quiz["questions"], quiz["attempt"], quiz["seconds"] = academy_quiz.start_quiz(definition, identity)
    elif request.method == "POST":
        return HttpResponseForbidden("This page does not accept that action.")
    return render_academy(request, brands, choices, selection, orientation_page=True, **page)


@academy_access
@require_http_methods(["GET", "HEAD", "POST"])
def live_training(request):
    choices = location_choices(assigned_brands(request.user))
    selection = current_selection(request, choices)
    if selection is None:
        return JsonResponse({"error": "Choose an Academy location to open Live Training."}, status=409)
    brand, location = choices[selection]
    service = academy_live_training
    stored = []
    try:
        manager = service.can_schedule(request.user)
        entries = service.sessions(request.user, brand, location, manager)
        if request.method == "POST":
            action = request.POST.get("action", "schedule")
            if action in {"rsvp", "feedback"}:
                service.respond_to_session(service.sessions(request.user, brand, location, False), request.user, request.POST)
                return JsonResponse({"saved": True})
            if not manager:
                return JsonResponse({"error": "You do not have permission to schedule sessions."}, status=403)
            if action == "edit_session":
                service.edit_session(entries, request.POST, academy_birthday.location_zone(location.get("timezone")), request.user)
                return JsonResponse({"saved": True})
            if action in {"quiz_ai", "description_ai"}:
                from types import SimpleNamespace
                from . import academy_orientation_sessions_settings as ai

                key = f"academy-orientation-ai:{request.user.pk}"
                cache.add(key, 0, 60)
                if cache.incr(key) > 10:
                    return JsonResponse({"error": "Wait a minute before requesting another draft."}, status=429)
                prompt = request.POST.get("prompt", "").strip()
                if action == "description_ai":
                    return JsonResponse(ai.generate_draft(prompt))
                if not set(request.POST.getlist("types")) <= {"single", "tf", "yn"}:
                    raise ValueError("Choose single-answer, True/False, or Yes/No questions.")
                source = SimpleNamespace(description=prompt[:6000], learning_objects="")
                return JsonResponse({"drafts": ai.generate_session_quiz(source, request.POST)})
            if action == "group":
                return JsonResponse({"id": service.create_group(request.user, brand, location, request.POST)}, status=201)
            if action == "recording":
                service.save_recording(entries, request.user, request.POST, request.FILES, stored)
                return JsonResponse({"saved": True})
            if action == "instant_quiz":
                return JsonResponse(service.create_instant_quiz(
                    request.user, request.POST, request.FILES, stored,
                ), status=201)
            if action == "briefing":
                return JsonResponse({"id": service.publish_briefing(
                    request.user, brand, location, request.POST, request.FILES, stored,
                )}, status=201)
            if action != "schedule":
                return JsonResponse({"error": "Unknown Live Training action."}, status=400)
            event = service.schedule(request.user, brand, location, request.POST, request.FILES.getlist("attachment"), stored)
            return JsonResponse({"id": event.pk, "warning": getattr(event, "invitation_warning", "")}, status=201)
        zone = academy_birthday.location_zone(location.get("timezone"))
        mode = request.GET.get("mode", "calendar")
        if mode == "catalogue":
            payload = service.catalogue(request.user, brand, location) if manager else {}
        elif mode == "instant_quiz":
            payload = service.instant_library(request.user) if manager else {"quizzes": []}
        elif mode == "briefing":
            payload = service.briefing_list(request.user, location, zone, manager)
            if manager:
                payload["author"] = " ".join(filter(None, (request.user.first_name, request.user.last_name))) or request.user.username
                people = academy_settings.scoped_users(request.user, brand, location).filter(active=1)
                payload["people"] = [(pk, " ".join(filter(None, (first, last))) or username)
                                     for pk, first, last, username in people.order_by("first_name", "last_name").values_list(
                                         "pk", "first_name", "last_name", "username")]
        elif mode == "archive_pdf":
            if not manager:
                raise Http404
            from .academy_live_report import archive_pdf
            archived = entries.filter(active=0)
            session = service.details(archived, request.GET.get("session"), request.user, zone, manager)
            if "Attendance" in session["unavailable"]:
                raise ValueError("Attendance is unavailable. Please retry the report later.")
            event = archived.only("sub_event_id").get(pk=session["id"])
            response = FileResponse(archive_pdf(event, session, zone), as_attachment=True,
                                    filename=f"live-training-{event.pk}.pdf", content_type="application/pdf")
            response["Cache-Control"] = "private, no-store"
            return response
        elif mode == "details":
            payload = service.details(entries, request.GET.get("session"), request.user, zone, manager)
        elif mode == "list":
            payload = service.list_page(entries, zone, request.GET)
        elif mode == "excel":
            rows = service.session_rows(service.list_query(entries, request.GET), zone)
            values = [(row["title"], row["date"], row["time"], row["location"], ", ".join(row["assessments"]),
                       "AI-assisted" if row["aiGenerated"] else "Manual") for row in rows]
            file = academy_reports.excel_report(("Session", "Date", "Time", "Location", "Assessments", "Source"), values)
            response = FileResponse(file, as_attachment=True, filename="live-training.xlsx")
            response["Cache-Control"] = "private, no-store"
            return response
        else:
            payload = service.calendar(request.user, brand, location, entries, zone, request.GET.get("month"), manager)
        return JsonResponse({**payload, "canSchedule": manager})
    except (ValueError, ValidationError) as error:
        academy_template_settings.delete_assets(stored)
        message = " ".join(error.messages) if isinstance(error, ValidationError) else str(error)
        return JsonResponse({"error": message}, status=422)
    except (DatabaseError, BotoCoreError, ClientError, OSError):
        academy_template_settings.delete_assets(stored)
        logger.exception("Live Training failed at location %s", location["id"])
        return JsonResponse({"error": "Live Training could not be loaded or saved."}, status=503)
    except RuntimeError as error:
        academy_template_settings.delete_assets(stored)
        return JsonResponse({"error": str(error)}, status=503)


@academy_access
@require_http_methods(["GET", "POST"])
def live_assessment(request, identifier, kind):
    from django.shortcuts import get_object_or_404

    service = academy_live_training
    choices = location_choices(assigned_brands(request.user))
    selection = current_selection(request, choices)
    if selection is None or kind not in {1, 2, 3}:
        raise Http404
    brand, location = choices[selection]
    event = get_object_or_404(service.sessions(request.user, brand, location, False).only(
        "title", "sub_event_id", "passing_grade"), pk=identifier)
    error = ""
    score = None
    try:
        questions = service.event_assessment(event, kind)
    except ValueError as exc:
        questions = []
        error = str(exc)
    if request.method == "POST" and questions:
        try:
            score = service.submit_assessment(event, request.user, kind, questions, request.POST)
        except ValueError as exc:
            error = str(exc)
    return render_live_quiz(request, event, questions, score, error)


def render_live_quiz(request, event, questions, score, error="", phase="", notice="", guest_form=None, resume_code=None):
    from types import SimpleNamespace
    service = academy_live_training
    display = [
        (SimpleNamespace(pk=row.pk, question_text=service.plain_text(row.question_text),
                         image_url=service.wiki_media_url(row.image) if row.image else ""),
         [(option.pk, service.plain_text(option.answer_text)) for option in options])
        for row, options in questions
    ]
    response = render(request, "accounts/academy/live_instant_play.html", {
        "quiz": event, "questions": display, "score": score, "error": error, "assessment": True,
        "phase": phase, "notice": notice, "guest_form": guest_form, "resume_code": resume_code,
    })
    response["Cache-Control"] = "private, no-store"
    return response


@academy_access
@require_http_methods(["GET", "POST"])
def live_instant_play(request, token):
    from django.shortcuts import get_object_or_404
    from types import SimpleNamespace
    from legacydb import models

    quiz = get_object_or_404(models.InstantQuiz, public_token=token)
    questions = academy_live_training.instant_questions(quiz)
    score = None
    error = ""
    if request.method == "POST" and questions:
        answers = [request.POST.get(f"question_{question.pk}", "") for question, _ in questions]
        if any(answer not in {str(index) for index in range(len(options))}
               for answer, (_, options) in zip(answers, questions)):
            error = "Choose an answer for every question."
        else:
            score = sum(int(answer) == question.correct_option for answer, (question, _) in zip(answers, questions))
            models.InstantQuizAttempt.objects.create(quiz_id=quiz.pk, employee_id=request.user.pk, score=score,
                                                       total=len(questions), submitted_at=timezone.now())
    response = render(request, "accounts/academy/live_instant_play.html", {
        "quiz": quiz, "questions": [
            (SimpleNamespace(pk=row.pk, question_text=row.question_text,
                             image_url=academy_live_training.wiki_media_url(row.image_path) if row.image_path else ""),
             list(enumerate(options)))
            for row, options in questions
        ],
        "score": score, "error": error,
    })
    response["Cache-Control"] = "private, no-store"
    return response


@never_cache
@require_http_methods(["GET", "POST"])
def live_attendance(request, token):
    from urllib.parse import urlencode
    from legacydb.models import Shedule
    from django.conf import settings
    from django.shortcuts import get_object_or_404
    from .academy_verification import verification_qr

    service = academy_live_training
    try:
        identifier, brand_id, location_id, phase = signing.loads(token, salt=service.QR_SALT)
    except signing.BadSignature as error:
        raise Http404 from error
    if phase not in {"in", "live", "out"}:
        raise Http404
    guest_key = f"live_guest_{identifier}"
    guest = None
    resume = False
    cookie_age = 7 * 24 * 60 * 60
    if request.user.is_authenticated:
        if not request.user.is_active or request.user.user_type == 0:
            raise Http404
        choices = location_choices(assigned_brands(request.user))
        for brand, location in choices.values():
            if (brand["id"], location["id"]) == (brand_id, location_id):
                break
        else:
            raise Http404
        entries = service.sessions(request.user, brand, location, False)
        actor = request.user
    else:
        if request.GET.get("qr") == "1":
            raise Http404
        entries = Shedule.objects.filter(
            location_id=location_id, brand_id=brand_id, active=1, deleted=0)
        actor = None
        remembered = request.session.get(guest_key) or request.get_signed_cookie(
            guest_key, default=None, salt=service.QR_SALT, max_age=cookie_age)
        if remembered:
            guest = service.returning_guest(identifier, remembered)
        if guest is None and request.method == "POST" and "resume_code" in request.POST:
            resume = True
            guest = service.returning_guest(identifier, code=request.POST["resume_code"].strip().lower())
        if guest is None:
            event = get_object_or_404(entries.only("title", "start_code"), pk=identifier)
            allow_guest = phase == "in" and event.start_code == "on"
            if resume or not allow_guest or request.GET.get("guest") != "1":
                return render(request, "accounts/academy/live_attendance.html", {
                    "event": event, "allow_guest": allow_guest,
                    "resume_error": resume,
                    "login_url": reverse("superadmin_login") + "?" + urlencode({"next": request.path}),
                })
    if request.method == "GET" and request.GET.get("qr") == "1":
        get_object_or_404(entries.only("pk"), pk=identifier, sender=request.user.pk)
        response = HttpResponse(verification_qr(request.build_absolute_uri(request.path)), content_type="image/svg+xml")
    else:
        state = service.scan_session(entries, actor, identifier, phase,
                                     request.POST if request.method == "POST" and not resume else None,
                                     guest_id=guest.pk if guest else None)
        if "guest_id" in state:
            guest = service.returning_guest(identifier, state.pop("guest_id"))
        if guest and phase == "in" and not guest.logout_time:
            state["resume_code"] = service.guest_resume_code(guest)
        if state.get("questions"):
            response = render_live_quiz(request, **state)
        else:
            response = render(request, "accounts/academy/live_attendance.html", state,
                              status=422 if state.get("error") else 200)
        if guest:
            request.session[guest_key] = guest.pk
            response.set_signed_cookie(guest_key, str(guest.pk), salt=service.QR_SALT, max_age=cookie_age,
                                       path=request.path.rstrip("/").rsplit("/", 1)[0] + "/",
                                       secure=settings.SESSION_COOKIE_SECURE or request.is_secure(),
                                       httponly=True, samesite="Lax")
    response["Cache-Control"] = "private, no-store"
    return response


def academy_logs(request, location, panel):
    if not academy_log_settings.allowed(request.user):
        return HttpResponseForbidden("Only account administrators can view the Log.")
    notice = ""
    try:
        if request.method == "POST":
            if panel != "deleteditems" or request.POST.get("action") != "restore_user":
                return HttpResponseNotAllowed(["GET", "HEAD"])
            academy_log_settings.restore_user(request.user, request.POST.get("entry"))
            notice = "User restored to the directory as deactivated."
        data = academy_log_settings.context(request.user, panel, request.GET)
    except ValueError as error:
        return JsonResponse({"error": str(error)}, status=422)
    except DatabaseError:
        logger.exception("Unable to load Log for account %s", request.user.account_id)
        return JsonResponse({"error": "The Log could not be loaded or saved."}, status=503)
    with timezone.override(academy_birthday.location_zone(location.get("timezone"))):
        response = render(request, "accounts/academy/settings_logs.html", {
            **data, "notice": notice, "panel_url": reverse("done_ui_settings_panel", args=[panel]),
        })
    response["Cache-Control"] = "private, no-store"
    return response


def customize_certificate_settings(request, brand, location, panel):
    if not academy_settings.can_list_users(request.user):
        return HttpResponseForbidden("You do not have permission to customize certificates.")
    service = academy_certificate_settings
    notice = ""
    stored = []
    if request.method == "POST":
        try:
            service.save(brand, location, panel, request.POST, request.FILES, stored)
        except ValidationError as error:
            academy_template_settings.delete_assets(stored)
            return JsonResponse({"error": " ".join(error.messages)}, status=422)
        except (DatabaseError, BotoCoreError, ClientError, OSError):
            academy_template_settings.delete_assets(stored)
            logger.exception("Unable to save certificate settings for location %s", location["id"])
            return JsonResponse({"error": "Certificate settings could not be saved."}, status=503)
        notice = "Certificate settings saved."
    current = service.settings_at(brand, location).first()
    if current is None:
        current = LocationCertificateSettings(signatories=service.legacy_signatories(brand, location))
    response = render(request, "accounts/academy/settings_certificate.html", {
        "panel": panel, "settings": current, "notice": notice,
        "design": service.design(brand, location, current), "slots": service.signatory_slots(current),
        "milestones": [(key, label, getattr(current, key)) for key, label in service.MILESTONES],
        "expiry_choices": service.EXPIRY, "recipient": "Sally Rowe", "program_title": "Sequence of Service",
        "issued": timezone.localdate(timezone=academy_birthday.location_zone(location.get("timezone"))),
        "panel_url": reverse("done_ui_settings_panel", args=[panel]),
    })
    response["Cache-Control"] = "private, no-store"
    return response


def evaluation_hr_settings(request, brand, location):
    if not academy_settings.can_list_users(request.user):
        return HttpResponseForbidden("You do not have permission to manage Evaluation & HR.")
    tab = (request.POST if request.method == "POST" else request.GET).get("tab", "routing")
    if tab not in academy_hr_settings.TABS:
        raise Http404
    notice = ""
    try:
        if request.method == "POST":
            academy_hr_settings.save(request.user, brand, location, tab, request.POST)
            notice = "Evaluation & HR settings saved."
        selected = request.GET.get("evaluation", "") if request.method != "POST" else ""
        data = academy_hr_settings.context(request.user, brand, location, tab, selected)
    except ValueError as error:
        return JsonResponse({"error": str(error)}, status=422)
    except DatabaseError:
        logger.exception("Unable to load Evaluation & HR for location %s", location["id"])
        return JsonResponse({"error": "Evaluation & HR settings could not be loaded or saved."}, status=503)
    return render(request, "accounts/academy/settings_hr.html", {**data, "notice": notice})


def birthday_settings(request, brand, location, panel):
    if not academy_settings.can_list_users(request.user):
        return HttpResponseForbidden("You do not have permission to manage Birthday Card settings.")
    scope = {"location_id": location["id"], "brand_id": brand["id"]}
    card = LocationBirthdayCard.objects.filter(**scope).first()
    defaults = {} if card else academy_birthday.legacy_defaults(brand["id"])
    card = card or LocationBirthdayCard(**scope, **defaults)
    notice = ""
    if request.method == "POST":
        upload = ""
        if panel == "bdayschedule":
            schedule = request.POST.get("schedule")
            if schedule not in academy_birthday.SCHEDULES:
                return JsonResponse({"error": "Choose a send time."}, status=422)
            updates = {"schedule": schedule}
        else:
            form = academy_birthday.CardForm(request.POST)
            if not form.is_valid():
                return JsonResponse({"error": " ".join(str(error) for errors in form.errors.values() for error in errors)},
                                    status=422)
            values = form.cleaned_data
            updates = {key: values[key] for key in ("enabled", "message", "background", "text_color", "font")}
            try:
                upload = academy_birthday.uploaded_media(request.FILES)
            except ValidationError as error:
                return JsonResponse({"error": " ".join(error.messages)}, status=422)
            except (BotoCoreError, ClientError, OSError):
                logger.exception("Unable to upload birthday card media for location %s", location["id"])
                return JsonResponse({"error": "Birthday card media could not be uploaded."}, status=503)
            if upload or values["media_url"] or values["remove_media"]:
                updates["media"] = upload or values["media_url"]
        try:
            card, _ = LocationBirthdayCard.objects.update_or_create(
                **scope, defaults={**updates, "updated_by": request.user.pk},
                create_defaults={**defaults, **updates, "updated_by": request.user.pk},
            )
        except DatabaseError:
            logger.exception("Unable to save birthday card settings for location %s", location["id"])
            if upload:
                try:
                    default_storage.delete(upload)
                except (BotoCoreError, ClientError, OSError):
                    logger.warning("Unable to remove unsaved birthday upload %s", upload, exc_info=True)
            return JsonResponse({"error": "Birthday Card settings could not be saved."}, status=503)
        notice = "Birthday Card settings saved."
    response = render(request, "accounts/academy/settings_birthday.html", {
        "panel": panel, "card": card, "fonts": academy_birthday.FONTS, "schedules": academy_birthday.SCHEDULES,
        "preview_media": academy_birthday.preview_media(card.media), "preview_video": academy_birthday.is_video(card.media),
        "preview_style": academy_birthday.card_style(card.background, card.text_color, card.font),
        "preview_message": card.message.replace("{name}", "Sarah"), "notice": notice,
        "panel_url": reverse("done_ui_settings_panel", args=[panel]),
        "location_zone": academy_birthday.location_zone(location.get("timezone")),
    })
    response["Cache-Control"] = "private, no-store"
    return response


def system_audit_settings(request, brand, location, panel):
    if request.method == "POST":
        return HttpResponseNotAllowed(["GET", "HEAD"])
    if panel == "auditoverview":
        areas = [("Job Description", ""), ("Checklists", "checklists"), ("Had A Chat", "hadachat"),
                 ("Live Training", "livetraining"), ("Academy Wiki", "wiki"), ("Daily Briefing", "briefing"),
                 ("Master Dashboard", "masterdash")]
        return render(request, "accounts/academy/settings_system_audit.html", {"panel": panel, "areas": areas})
    sources = academy_orientation_sessions_settings
    visible_tracks = [track for track in sources.SESSION_PANELS.values() if sources.allowed(request.user, track)]
    gallery_names = {"videogallery": "Video Gallery", "docgallery": "Document Gallery", "photogallery": "Photo Gallery"}
    video = panel == "videogallery"
    suffixes = (".pdf",) if panel == "docgallery" else (".jpg", ".jpeg", ".png", ".webp", ".gif")
    fields = ("video_link",) if video else ("pdf_link", "pdf_link1", "pdf_link2", "pdf_link3")
    records = []
    for track in visible_tracks:
        sessions = sources.sessions_at(brand["id"], location["id"], track)
        for title, created, *links in sessions.values_list("title", "created_at", *fields).iterator():
            for value in dict.fromkeys(links):
                value = (value or "").strip()
                if value and (video or value.split("?", 1)[0].split("#", 1)[0].lower().endswith(suffixes)):
                    records.append((academy_home_labels.plain_text(title) or "Untitled session", track.label, created, value))
    if panel == "photogallery" and academy_settings.can_list_users(request.user):
        records.extend(academy_product_settings.gallery_photos(brand, location))
        users = academy_settings.scoped_users(request.user, brand, location).exclude(user_img__isnull=True).exclude(user_img="")
        for first, last, username, image in users.values_list("first_name", "last_name", "username", "user_img").iterator():
            image = image.strip()
            if image:
                name = " ".join(filter(None, (first, last))).strip() or username or "User profile"
                records.append((name, "User profile", None, image))
    records.sort(key=lambda row: (row[2] is not None, row[2], row[0].casefold()), reverse=True)
    page = Paginator(records, 25).get_page(request.GET.get("page"))
    rows = []
    for title, source, created, value in page:
        resolver = video_url if video else media_url
        if source.startswith("Product"):
            resolver = lambda image: academy_quiz.question_media(image, 1).get("image", "")
        elif source == "User profile" and value not in {".", ".."} and not any(c in value for c in "/\\:"):
            value = "https://done.fyi/app/assets/upload/" + quote(value, safe="")
        rows.append((title, source, created, academy_wiki.wiki_media_url(value, resolve=resolver)))
    response = render(request, "accounts/academy/settings_system_audit.html", {
        "panel": panel, "gallery": gallery_names[panel], "is_photo_gallery": panel == "photogallery", "rows": rows, "page": page,
        "panel_url": reverse("done_ui_settings_panel", args=[panel]),
    })
    response["Cache-Control"] = "private, no-store"
    return response


def reports_settings(request, brand, location):
    if not academy_reports.allowed(request.user):
        return HttpResponseForbidden("You do not have permission to view Academy reports.")
    if request.method == "POST" and request.POST.get("action") != "save_weighting":
        return HttpResponseNotAllowed(["GET", "HEAD"])
    if request.method == "POST" and not academy_reports.can_list_users(request.user):
        return HttpResponseForbidden("You do not have permission to edit Management Performance weights.")
    try:
        zone = ZoneInfo(location.get("timezone") or "UTC")
    except (ValueError, ZoneInfoNotFoundError):
        zone = timezone.get_default_timezone()
    params = request.GET
    notice = ""
    try:
        with timezone.override(zone):
            if request.method == "POST":
                selected = academy_reports.save_weighting(request.user, brand, location, request.POST)
                params = {"tab": "mgmt", "mgmt_view": "weights", "weighting": selected}
                notice = "Management Performance settings saved."
            export = params.get("export")
            report = academy_reports.report(request.user, brand, location, params, export=export in {"csv", "xlsx", "print"})
            if export == "print":
                return render(request, "accounts/academy/settings_reports_print.html", {**report, "location": location})
            if export not in {"csv", "xlsx"}:
                return render(request, "accounts/academy/settings_reports.html", {**report, "location": location, "notice": notice})
    except ValueError as error:
        return JsonResponse({"error": str(error)}, status=422)
    except DatabaseError:
        logger.exception("Unable to load reports at location %s", location["id"])
        return JsonResponse({"error": "Reports could not be loaded."}, status=503)
    if export == "xlsx":
        return FileResponse(academy_reports.excel_report(report["headers"], report["rows"]),
                            as_attachment=True, filename=f'academy-{report["tab"]}.xlsx')
    response = HttpResponse("\ufeff", content_type="text/csv; charset=utf-8")
    response["Content-Disposition"] = f'attachment; filename="academy-{report["tab"]}.csv"'
    response["Cache-Control"] = "private, no-store"
    writer = csv.writer(response)
    writer.writerow(report["headers"])
    for row in report["rows"]:
        writer.writerow(["'" + value if isinstance(value, str) and value.lstrip().startswith(("=", "+", "-", "@")) else value
                         for value in row])
    return response


def checklist_settings(request, location, selection, panel):
    service = academy_checklists
    if request.user.user_type not in service.REVIEW_ROLES:
        return HttpResponseForbidden("You do not have permission to manage checklists.")
    try:
        zone = ZoneInfo(location.get("timezone") or "UTC")
    except (ValueError, ZoneInfoNotFoundError):
        zone = timezone.get_default_timezone()
    try:
        with timezone.override(zone), transaction.atomic():
            params = request.GET.dict()
            notice = ""
            if request.method == "POST":
                if panel != "checklistsdepts":
                    return HttpResponseNotAllowed(["GET", "HEAD"])
                if request.POST.get("selection") != selection:
                    return JsonResponse({"error": "The selected location changed. Reopen Checklists."}, status=409)
                action = request.POST.get("action")
                if action not in {"create", "edit", "toggle"}:
                    raise ValueError("Choose a checklist action.")
                department = service.settings_department(request.user, location["id"], request.POST.get("scope_department"))
                if not department:
                    raise ValueError("Choose a department first.")
                service.manage(request, location["id"], department=department)
                notice = "Checklist status updated." if action == "toggle" else "Checklist saved."
            else:
                department = service.settings_department(request.user, location["id"], params.get("department"))
            context = service.settings_context(request, location["id"], panel, params, department)
            context.update(selection=selection, notice=notice)
            return render(request, "accounts/academy/settings_checklists.html", context)
    except ValueError as error:
        return JsonResponse({"error": str(error)}, status=422)
    except PermissionError as error:
        return HttpResponseForbidden(str(error))
    except DatabaseError:
        logger.exception("Unable to manage Checklists at location %s", location["id"])
        return JsonResponse({"error": "Checklists could not be loaded or saved."}, status=503)


def product_settings(request, brand, location, selection, panel):
    if not academy_settings.can_list_users(request.user):
        return HttpResponseForbidden("You do not have permission to manage Product Central.")
    service = academy_product_settings
    params = request.GET
    notice = ""
    stored = []
    committed = False
    template = "accounts/academy/settings_products.html"
    try:
        if request.method == "POST":
            action = request.POST.get("action")
            if panel != "menubuilder" and action not in {
                "delete_product", "archive_product", "restore_product",
                "delete_section", "archive_section", "restore_section",
                "delete_item", "archive_item", "restore_item",
            }:
                return HttpResponseNotAllowed(["GET", "HEAD"])
            if request.POST.get("selection") != selection:
                return JsonResponse({"error": "The selected location changed. Reopen Product Central."}, status=409)
            with transaction.atomic():
                state, notice = service.save(request.user, brand, location, request.POST, request.FILES, stored)
                params = {**service.listing_state(request.POST), **{key: str(value) for key, value in state.items()}}
                context = service.context(request.user, brand, location, panel, params, notice)
                response = render(request, template, {**context, "selection": selection})
            committed = True
            return response
        context = service.context(request.user, brand, location, panel, params, notice)
        return render(request, template, {**context, "selection": selection})
    except (ValueError, ValidationError) as error:
        return JsonResponse({"error": error.messages[0] if isinstance(error, ValidationError) else str(error)}, status=422)
    except (DatabaseError, BotoCoreError, ClientError, OSError):
        logger.exception("Unable to manage Product Central at location %s", location["id"])
        return JsonResponse({"error": "Product Central could not be loaded or saved."}, status=503)
    finally:
        if not committed:
            for filename in stored:
                try:
                    default_storage.delete(filename)
                except (BotoCoreError, ClientError, OSError):
                    logger.exception("Unable to remove an incomplete Product Central upload")


def how_it_works_settings(request, brand, location, selection):
    if not academy_settings.can_list_users(request.user):
        return HttpResponseForbidden("You do not have permission to manage How It Works guides.")
    params = request.POST if request.method == "POST" else request.GET
    guide_id, notice = params.get("guide"), ""
    query = params.get("q", "").strip()[:100]
    try:
        if request.method == "POST":
            if params.get("selection") != selection:
                return JsonResponse({"error": "The selected location changed. Reopen How It Works Builder."}, status=409)
            guide_id, notice = academy_how_it_works.save(request.user, brand, location, params, request.FILES)
        context = academy_how_it_works.context(request.user, brand, location, query, guide_id, notice)
    except (ValueError, ValidationError) as error:
        return JsonResponse({"error": error.messages[0] if isinstance(error, ValidationError) else str(error)}, status=422)
    except (DatabaseError, BotoCoreError, ClientError, OSError):
        logger.exception("Unable to manage How It Works guides at location %s", location["id"])
        return JsonResponse({"error": "Guides could not be loaded or saved."}, status=503)
    context.update(selection=selection, create=params.get("new") == "1")
    return render(request, "accounts/academy/settings_how_it_works.html", context)


def accreditation_settings(request, brand, location, selection):
    service = academy_accreditation_settings
    if not academy_orientation_sessions_settings.allowed(request.user, academy_orientation_sessions_settings.ACCREDITATION):
        return HttpResponseForbidden("You do not have permission to manage Accreditation.")
    params = request.POST if request.method == "POST" else request.GET
    token, tab, notice = params.get("accreditation"), params.get("tab"), ""
    query = params.get("q", "").strip()[:100]
    try:
        if request.method == "POST":
            if params.get("selection") != selection:
                return JsonResponse({"error": "The selected location changed. Reopen Accreditation."}, status=409)
            with transaction.atomic():
                token, tab, notice = service.save(request.user, brand, location, params)
                context = service.context(request.user, brand, location, query, token, tab)
                context.update(selection=selection, notice=notice)
                return render(request, "accounts/academy/settings_accreditation.html", context)
        context = service.context(request.user, brand, location, query, token, tab)
    except ValueError as error:
        return JsonResponse({"error": str(error)}, status=422)
    except DatabaseError:
        logger.exception("Unable to manage Accreditation at location %s", location["id"])
        return JsonResponse({"error": "Accreditation could not be loaded or saved."}, status=503)
    context.update(selection=selection, notice=notice)
    return render(request, "accounts/academy/settings_accreditation.html", context)


def advanced_programs_settings(request, brand, location, selection):
    service = academy_advanced_settings
    if not academy_settings.can_list_users(request.user):
        return HttpResponseForbidden("You do not have permission to manage Advanced Programs.")
    params = request.POST if request.method == "POST" else request.GET
    token, tab, notice = params.get("program"), params.get("tab"), ""
    query = params.get("q", "").strip()[:100]
    try:
        if request.method == "POST":
            if params.get("selection") != selection:
                return JsonResponse({"error": "The selected location changed. Reopen Advanced Programs."}, status=409)
            token, tab, notice = service.save(request.user, brand["id"], location["id"], params)
        context = service.context(brand["id"], location["id"], query, token, tab, actor=request.user)
    except ValueError as error:
        return JsonResponse({"error": str(error)}, status=422)
    except DatabaseError:
        logger.exception("Unable to manage Advanced Programs at location %s", location["id"])
        return JsonResponse({"error": "Advanced Programs could not be loaded or saved."}, status=503)
    context.update(selection=selection, notice=notice)
    return render(request, "accounts/academy/settings_advanced_programs.html", context)


def departments_settings(request, brand, location, selection):
    service = academy_departments_settings
    if not service.allowed(request.user):
        return HttpResponseForbidden("You do not have permission to manage Departments & Programs.")
    params = request.GET
    notice = ""
    try:
        if request.method == "POST":
            if request.POST.get("selection") != selection:
                return JsonResponse({"error": "The selected location changed. Reopen Departments & Programs."}, status=409)
            if request.POST.get("action") == "job_ai":
                key = f"academy-orientation-ai:{request.user.pk}"
                cache.add(key, 0, 60)
                if cache.incr(key) > 10:
                    return JsonResponse({"error": "Wait a minute before requesting another draft."}, status=429)
                scoped = service.context(request.user, brand, location, request.POST)
                if not scoped["job_program"]:
                    return JsonResponse({"error": "Choose a program first."}, status=422)
                return JsonResponse(service.draft_job(request.POST.get("prompt", "").strip()))
            params, notice = service.save(request.user, brand, location, request.POST)
        context = service.context(request.user, brand, location, params)
    except ValueError as error:
        return JsonResponse({"error": str(error)}, status=422)
    except RuntimeError as error:
        return JsonResponse({"error": str(error)}, status=503)
    except DatabaseError:
        logger.exception("Unable to manage Departments & Programs at location %s", location["id"])
        return JsonResponse({"error": "Departments & Programs could not be loaded or saved."}, status=503)
    context.update(selection=selection, notice=notice, location_name=location["name"])
    return render(request, "accounts/academy/settings_departments.html", context)


def onboarding_checklist_settings(request, brand, location, selection):
    service = academy_onboarding_settings
    quiz_service = academy_orientation_sessions_settings
    if not quiz_service.allowed(request.user):
        return HttpResponseForbidden("You do not have permission to manage Onboarding Checklists.")
    brand_id, location_id = brand["id"], location["id"]
    program_id, item_id = request.GET.get("program"), request.GET.get("session")
    notice = ""
    try:
        if request.method == "POST":
            data = request.POST
            if data.get("selection") != selection:
                return JsonResponse({"error": "The selected location changed. Reopen Onboarding Checklist."}, status=409)
            action = data.get("action")
            if action == "quiz_ai":
                _, item = service.get_item(brand_id, location_id, data.get("program"), data.get("session"))
                if item.verification_type != 1:
                    return JsonResponse({"error": "Choose a checklist item that uses a quiz."}, status=422)
                key = f"academy-orientation-ai:{request.user.pk}"
                cache.add(key, 0, 60)
                if cache.incr(key) > 10:
                    return JsonResponse({"error": "Wait a minute before requesting another draft."}, status=429)
                return JsonResponse({"drafts": quiz_service.generate_session_quiz(item, data)})
            notice = service.save(request.user, brand_id, location_id, data, request.FILES)
            if action and action.startswith("question"):
                program_id, item_id = data.get("program"), data.get("session")
        context = service.panel_context(brand_id, location_id, program_id, item_id)
    except (ValueError, ValidationError) as error:
        return JsonResponse({"error": error.messages[0] if isinstance(error, ValidationError) else str(error)}, status=422)
    except quiz_service.IncompleteQuizError as error:
        return JsonResponse({"error": str(error)}, status=502)
    except RuntimeError as error:
        return JsonResponse({"error": str(error)}, status=503)
    except (DatabaseError, BotoCoreError, ClientError, OSError):
        logger.exception("Unable to manage Onboarding Checklist for location %s", location_id)
        return JsonResponse({"error": "Onboarding Checklist could not be loaded or saved."}, status=503)
    context.update(selection=selection, notice=notice, location_name=location["name"])
    return render(request, "accounts/academy/settings_onboarding_checklist.html", context)


def training_sessions_settings(request, brand, location, selection, settings):
    service = academy_orientation_sessions_settings
    if not service.allowed(request.user, settings):
        return HttpResponseForbidden(f"You do not have permission to manage {settings.label}.")
    token, tab, notice = request.GET.get("session"), request.GET.get("tab"), ""
    params = request.GET
    try:
        if request.method == "POST":
            params = request.POST
            if params.get("selection") != selection:
                return JsonResponse({"error": f"The selected location changed. Reopen {settings.label}."}, status=409)
            upload = academy_orientation_video_upload
            action = params.get("action")
            if action == "video_start":
                return JsonResponse({"token": upload.start(request.user.pk, selection, params.get("size", "")),
                                     "chunk_size": upload.CHUNK_SIZE})
            if action == "video_part":
                upload.write_part(params.get("upload_token", ""), request.user.pk, selection,
                                  params.get("part_index", ""), request.FILES.get("part"))
                return JsonResponse({"saved": True})
            if action == "video_cancel":
                upload.clear(*upload.details(params.get("upload_token", ""), request.user.pk, selection))
                return JsonResponse({"saved": True})
            if params.get("action") in {"ai", "quiz_ai"}:
                key = f"academy-orientation-ai:{request.user.pk}"
                cache.add(key, 0, 60)
                if cache.incr(key) > 10:
                    return JsonResponse({"error": "Wait a minute before requesting another draft."}, status=429)
                if params.get("action") == "quiz_ai":
                    return JsonResponse({"drafts": service.generate_quiz(brand["id"], location["id"], params, settings)})
                return JsonResponse(service.generate_draft(params.get("prompt", "").strip()))
            staged = params.get("staged_video")
            if staged:
                if action not in {"create", "edit"} or "video" in request.FILES:
                    raise ValueError("Choose a single video for the session.")
                with upload.assemble(staged, request.user.pk, selection) as video:
                    files = request.FILES.copy()
                    files["video"] = video
                    token, tab, notice = service.save(request.user, brand["id"], location["id"], params, files, settings)
            else:
                token, tab, notice = service.save(request.user, brand["id"], location["id"], params, request.FILES, settings)
        export = request.method == "GET" and params.get("export") == "csv"
        context = service.context(brand["id"], location["id"], params, token, tab,
                                  settings=settings, actor=request.user, export=export)
        if export:
            response = HttpResponse("\ufeff", content_type="text/csv; charset=utf-8")
            response["Content-Disposition"] = f'attachment; filename="{settings.track}-sessions.csv"'
            writer = csv.writer(response)
            writer.writerow(["Ref", "Session", "Program", "Views", "Quiz questions", "Learning time", "Status"])
            for row in context["sessions"]:
                text = [str(value or "") for value in (row.ref, row.display_title, row.program_names, row.times)]
                ref, title, program, times = [f"'{value}" if value.lstrip().startswith(("=", "+", "-", "@")) else value
                                               for value in text]
                status = "Pending approval" if not row.admin_verify else "Active" if row.active else "Inactive"
                writer.writerow([ref, title, program, row.views, row.question_count, times, status])
            return response
    except (ValueError, ValidationError) as error:
        return JsonResponse({"error": error.messages[0] if isinstance(error, ValidationError) else str(error)}, status=422)
    except service.IncompleteQuizError as error:
        return JsonResponse({"error": str(error)}, status=502)
    except RuntimeError as error:
        return JsonResponse({"error": str(error)}, status=503)
    except (DatabaseError, BotoCoreError, ClientError, OSError):
        logger.exception("Unable to manage %s for location %s", settings.label, location["id"])
        return JsonResponse({"error": f"{settings.label} could not be loaded or saved."}, status=503)
    context.update(selection=selection, location_name=location["name"], notice=notice)
    return render(request, "accounts/academy/settings_orientation_sessions.html", context)


def franchise_settings(request, brand, location, selection):
    if request.user.user_type != 13 or not academy_settings.can_list_users(request.user):
        return HttpResponseForbidden("Only administrators can manage Franchise Manuals.")
    grant = [request.user.pk, selection]
    unlocked = request.session.get("academy_franchise_settings") == grant
    notice = ""
    folder_token = request.GET.get("folder")
    try:
        if request.method == "POST":
            if request.POST.get("selection") != selection:
                return JsonResponse({"error": "The selected location changed. Reopen Franchise Manuals."}, status=409)
            if request.POST.get("action") == "unlock":
                attempts_key = f"academy-franchise-settings-attempts:{request.user.pk}"
                cache.add(attempts_key, 0, 300)
                if cache.incr(attempts_key) > 5:
                    return JsonResponse({"error": "Too many attempts. Try again in a few minutes."}, status=429)
                if not verify_legacy_password(request.POST.get("password"), request.user.password):
                    return JsonResponse({"error": "Incorrect password. Enter your Academy sign-in password."}, status=422)
                cache.delete(attempts_key)
                request.session.cycle_key()
                request.session["academy_franchise_settings"] = grant
                unlocked = True
            elif not unlocked:
                return JsonResponse({"error": "Unlock Franchise Manuals first."}, status=403)
            else:
                users = academy_settings.scoped_users(request.user, brand, location)
                folder_token, notice = academy_manuals_settings.save(
                    request.user.pk, brand["id"], location["id"], users, request.POST, request.FILES.get("file_upload"),
                )
        if request.method != "POST" and "file" in request.GET:
            if not unlocked:
                return HttpResponseForbidden("Unlock Franchise Manuals first.")
            file = academy_manuals_settings.stored_file(location["id"], request.GET["file"])
            filename = file.original_name or file.name
            preview = request.GET.get("preview") == "1"
            preview_types = {
                ".pdf": "application/pdf", ".jpg": "image/jpeg", ".jpeg": "image/jpeg",
                ".png": "image/png", ".webp": "image/webp", ".gif": "image/gif",
                ".bmp": "image/bmp", ".avif": "image/avif", ".txt": "text/plain", ".csv": "text/plain",
            }
            content_type = preview_types.get(PurePosixPath(filename).suffix.lower()) if preview else "application/octet-stream"
            if not content_type:
                return JsonResponse({"error": "Preview is unavailable for this file type."}, status=415)
            try:
                stream = default_storage.open(academy_manuals.file_key(file.name), "rb")
            except FileNotFoundError as error:
                raise Http404("Document unavailable.") from error
            response = FileResponse(stream, as_attachment=not preview, filename=filename, content_type=content_type)
            response["Cache-Control"] = "private, no-store"
            response["X-Content-Type-Options"] = "nosniff"
            response["X-Frame-Options"] = "SAMEORIGIN"
            return response
        context = {}
        if unlocked:
            users = academy_settings.scoped_users(request.user, brand, location)
            context = academy_manuals_settings.context(brand["id"], location["id"], users, folder_token)
    except ValueError as error:
        return JsonResponse({"error": str(error)}, status=422)
    except (DatabaseError, BotoCoreError, ClientError, OSError):
        logger.exception("Unable to manage Franchise Manuals for location %s", location["id"])
        return JsonResponse({"error": "Franchise Manuals could not be loaded or saved."}, status=503)
    context.update(selection=selection, location_name=location["name"], unlocked=unlocked, notice=notice)
    response = render(request, "accounts/academy/settings_franchise.html", context)
    response["Cache-Control"] = "private, no-store"
    return response


@academy_access
@require_http_methods(["GET", "HEAD", "POST"])
def franchise_manuals(request):
    brands = assigned_brands(request.user)
    choices = location_choices(brands)
    selection = current_selection(request, choices)
    if selection is None:
        return redirect(reverse("done_ui") + "#brand")
    brand, location = choices[selection]
    user_id = request.user.pk
    handbook = academy_manuals.handbook_for(user_id, brand["id"], location["id"])
    if handbook is None:
        return HttpResponseForbidden("Franchise Manuals are unavailable for your account at this location.")
    grant = [user_id, selection, handbook.pk]
    unlocked = request.session.get("academy_manuals_access") == grant
    page = {"manuals_page": True, "track_key": "franchise", "manuals_unlocked": unlocked}
    action = request.POST.get("action")
    if request.method == "POST" and action == "unlock":
        attempts_key = f"academy-manuals-attempts:{user_id}"
        cache.add(attempts_key, 0, 300)
        if cache.incr(attempts_key) > 5:
            page["password_error"] = "Too many attempts. Try again in a few minutes."
        elif verify_legacy_password(request.POST.get("password"), request.user.password):
            cache.delete(attempts_key)
            request.session.cycle_key()
            request.session["academy_manuals_access"] = grant
            return redirect(academy_manuals.manuals_url())
        else:
            page["password_error"] = "Incorrect password. Enter your academy sign-in password."
    elif not unlocked:
        if "file" in request.GET or request.method == "POST":
            return HttpResponseForbidden("Unlock Franchise Manuals first.")
    else:
        folders = academy_manuals.folders_for(user_id, location["id"])
        folder_id = decode_id("folder", request.GET.get("folder"), academy_manuals.SCOPE)
        folder = folders.get(folder_id)
        if folder_id is not None and folder is None:
            raise Http404
        files = Files.objects.filter(folder_id__in=folders.keys(), deleted=0)
        if "file" in request.GET or request.method == "POST":
            file_id = decode_id("file", request.GET.get("file") if request.method != "POST" else request.POST.get("file"),
                                academy_manuals.SCOPE)
            file = files.filter(pk=file_id).first()
            if not file:
                raise Http404
            if request.method == "POST":
                if action != "accept" or file.is_read_accept != 1:
                    return HttpResponseForbidden("This document cannot be accepted.")
                academy_manuals.accept_file(user_id, file)
                return redirect(academy_manuals.manuals_url(folder=file.folder_id))
            filename = file.original_name or file.name
            extension = Path(filename).suffix.lower()
            inline_types = {".pdf": "application/pdf", ".png": "image/png", ".jpg": "image/jpeg",
                            ".jpeg": "image/jpeg", ".webp": "image/webp"}
            try:
                stream = default_storage.open(academy_manuals.file_key(file.name), "rb")
            except FileNotFoundError as error:
                raise Http404("Document unavailable.") from error
            response = FileResponse(stream, as_attachment=extension not in inline_types,
                                    filename=filename, content_type=inline_types.get(extension, "application/octet-stream"))
            response["X-Content-Type-Options"] = "nosniff"
            return response
        query = request.GET.get("q", "").strip()
        required = files.filter(is_read_accept=1)
        completed = UserFranchiseFileStatus.objects.filter(
            user_id=user_id, file_id__in=required.values("pk"), status=1,
        ).values("file_id").distinct().count()
        page.update(
            folder_roots=[entry for entry in folders.values() if entry.parent_id is None],
            folder=folder, query=query,
            children=[entry for entry in folders.values() if entry.parent_id == (folder.pk if folder else None)],
            folder_token=encode_id("folder", folder.pk, academy_manuals.SCOPE) if folder else "",
            files=academy_manuals.file_list(files, user_id, folder, query),
            total=required.count(), completed=completed,
        )
    return render_academy(request, brands, choices, selection, orientation_page=True, **page)


@academy_access
@require_http_methods(["GET", "HEAD", "POST"])
def menu(request):
    brands = assigned_brands(request.user)
    choices = location_choices(brands)
    selection = current_selection(request, choices)
    if selection is None:
        return redirect(reverse("done_ui") + "#brand")
    brand, location = choices[selection]
    dashboard = load_dashboard(request.user, brand["id"], location["id"])
    if any(course["key"] in REQUIRED and course["count_status"] != "done" for course in dashboard["courses"]):
        return redirect(reverse("done_ui") + "#home")
    page = academy_menu.menu_context(request, brand, location)
    if request.method == "GET" and request.headers.get("X-Menu-Detail") == "1" and page.get("item"):
        return render(request, "accounts/academy/menu_item.html", page)
    if request.method == "POST":
        if "quiz" not in page:
            return HttpResponseForbidden("Select a menu quiz before submitting.")
        if request.headers.get("Accept") == "application/json":
            return academy_menu.quiz_response(request, page)
    return render_academy(request, brands, choices, selection, dashboard=dashboard,
                          orientation_page=True, **page)


@academy_access
@require_http_methods(["GET", "HEAD", "POST"])
def orientation(request, advanced=False, accreditation=False):
    program_catalog = advanced or accreditation
    if not program_catalog and request.GET.get("track") == "menu":
        query = request.GET.copy()
        del query["track"]
        url = academy_menu.menu_url()
        if query:
            url += "?" + query.urlencode()
        return redirect(url, preserve_request=request.method == "POST")
    brands = assigned_brands(request.user)
    choices = location_choices(brands)
    selection = current_selection(request, choices)
    if selection is None:
        return redirect(reverse("done_ui") + "#brand")

    brand, location = choices[selection]
    track_key = "advance" if advanced else "accreditation" if accreditation else request.GET.get("track", "orientation")
    if not program_catalog and track_key not in {"orientation", "program", "onboarding"}:
        raise Http404
    dashboard = load_dashboard(request.user, brand["id"], location["id"])
    if any(course["key"] in REQUIRED and course["count_status"] != "done" for course in dashboard["courses"]):
        if "session" in request.GET:
            return HttpResponseForbidden("Complete the required courses before opening this session.")
        return redirect(reverse("done_ui") + "#home")
    checklist_id = decode_id("checklist", request.GET.get("checklist"), track_key) if track_key == "onboarding" else None
    catalog_url = academy_advanced.advanced_url() if advanced else academy_accreditation.accreditation_url() if accreditation else None
    id_scope = "advanced" if advanced else track_key
    note_type = "Accreditation" if accreditation else "Advance"

    def learning_page():
        if program_catalog:
            load_catalog = academy_advanced.load_advanced if advanced else academy_accreditation.load_accreditation
            data = load_catalog(request.user, brand["id"], location["id"])
            program = decode_id("program", request.GET.get("program"), id_scope)
            track = next((row for row in data["advanced" if advanced else "accreditation"] if str(row["id"]) == program), None)
            if program is not None and track is None:
                raise Http404
            return data, track
        if track_key != "onboarding":
            data = load_learning(request.user, brand["id"], location["id"])
            return data, data.get(track_key)
        data = load_onboarding(request.user, brand["id"], location_id)
        tracks = data["onboarding"]
        if checklist_id is None:
            return data, next(iter(tracks), None)
        track = next((item for item in tracks if str(item["id"]) == checklist_id), None)
        if track is None:
            raise Http404
        return data, track

    learning, track = learning_page()
    session = None
    media = {}
    quiz = {}
    live = {}
    note = None
    exam = False
    quiz_page = request.GET.get("quiz") == "1"
    quiz_ajax = request.method == "POST" and quiz_page and request.headers.get("Accept") == "application/json"
    if "session" in request.GET:
        session_key = request.GET["session"]
        if session_key not in academy_quiz.EXAMS.get(track_key, {}):
            session_key = decode_id("session", session_key, id_scope)
        session = next((row for row in (track or {}).get("rows", []) if row["key"] == session_key), None)
        if session is None:
            raise Http404
        if session["locked"]:
            return HttpResponseForbidden("Complete the earlier or flagged session first.")
    if program_catalog and track and request.method in {"GET", "HEAD"}:
        raw_ids = {"program": track["id"]}
        if session:
            raw_ids["session"] = session["key"]
        if any(request.GET.get(kind) == str(value) for kind, value in raw_ids.items()):
            query = request.GET.copy()
            for kind, value in raw_ids.items():
                query[kind] = encode_id(kind, value, id_scope)
            return redirect(f"{catalog_url}?{query.urlencode()}")
    if session:
        if program_catalog and request.method == "POST" and request.POST.get("action") == "save-note":
            description = request.POST.get("description", "").strip()
            if len(description) > 10000:
                return HttpResponseForbidden("Notes must be 10,000 characters or fewer.")
            academy_advanced.save_note(request.user.pk, session, description, note_type)
            return redirect(session["url"] + ("#advanced-notes" if advanced else "#accreditation-notes"))
        exam = session["key"] in academy_quiz.EXAMS.get(track_key, {})
        quiz_page = quiz_page or exam
        media = player_content(session)
        if track_key in {"orientation", "program"} and session["content"] is not None:
            content = session["content"]
            use_intro = getattr(content, "intro_video_check", False)
            use_outro = getattr(content, "outro_video_check", False)
            if use_intro or use_outro:
                videos = academy_template_settings.location_videos(location_id)
                if videos:
                    if use_intro:
                        media["intro_video"] = video_url(videos.intro_video)
                    if use_outro:
                        media["outro_video"] = video_url(videos.outro_video)
        self_completion = accreditation and session["content"].quiz == 1 and not media.get("live_verification")
        if accreditation and (self_completion or not media.get("live_verification")):
            media["has_quiz"] = not self_completion
        if track_key == "onboarding":
            if session["content"].quiz == 1 or session["pending_verification"]:
                media["live_verification"] = True
                media["has_quiz"] = False
            elif not media["live_verification"]:
                self_completion = session["content"].verification_type == 0 and session["content"].quiz == 0
                media["has_quiz"] = not self_completion and OnboardingQuestions.objects.filter(session_id=session["key"]).exists()
        if media.get("live_verification") or self_completion:
            if quiz_page:
                return redirect(session["url"])
            identity = academy_quiz.scope(request, location, track_key, session)
            video_required = bool((session["content"].video_link or "").strip())
            needs_completion = not session["complete"] or session["flagged"]
            unlocked = not needs_completion or not video_required or academy_quiz.watched(request, identity)
            trackable = bool(media.get("youtube") or media.get("inline_video"))
            if request.method == "POST" and needs_completion:
                if request.POST.get("action") == "watch":
                    if not trackable or not video_required or not academy_quiz.record_watch(request, identity):
                        return JsonResponse({"error": "Watch the full video before completing the session."}, status=400)
                    return JsonResponse({"unlocked": True})
                if request.POST.get("action") == "live-complete":
                    if not unlocked or request.POST.get("completed") != "yes":
                        return HttpResponseForbidden("Watch the full video and confirm completion.")
                    if self_completion:
                        academy_verification.complete_live_session(request.user.pk, track_key, session, learning, self_completion=True)
                    else:
                        academy_verification.complete_live_session(request.user.pk, track_key, session, learning)
                    return redirect(session["url"])
            live = {"needs_completion": needs_completion, "unlocked": unlocked, "trackable": trackable, "self_completion": self_completion,
                    "token": academy_quiz.playback_token(identity) if needs_completion and not unlocked else ""}
            if not self_completion and not needs_completion and session["reviewed"] == 1:
                token = academy_verification.verification_token(request.user.pk, selection, track_key, session)
                live["verify_url"] = request.build_absolute_uri(reverse("done_ui_verify", args=[token]))
                live["qr_image"] = reverse("done_ui_verify_qr", args=[token])
                live["show_qr"] = request.GET.get("show_qr") == "1"
        if (exam or media.get("has_quiz")) and (not session["complete"] or session["flagged"]):
            identity = academy_quiz.scope(request, location, track_key, session)
            video_required = not exam and bool((session["content"].video_link or "").strip())
            unlocked = not video_required or academy_quiz.watched(request, identity)
            if request.method == "POST" and request.POST.get("action") == "watch":
                if not video_required or not (media.get("youtube") or media.get("inline_video")):
                    return JsonResponse({"error": "This video cannot be tracked in this player."}, status=400)
                if not academy_quiz.record_watch(request, identity):
                    return JsonResponse({"error": "Watch the full video to unlock the quiz."}, status=400)
                return JsonResponse({"unlocked": True})
            quiz = {
                "url": session["url"] + "&quiz=1", "unlocked": unlocked,
                "token": academy_quiz.playback_token(identity) if not unlocked else "",
                "trackable": media.get("youtube") or media.get("inline_video"),
            }
            if quiz_page:
                if not unlocked:
                    return HttpResponseForbidden("Watch the full video to unlock the quiz.")
                definition = (
                    academy_quiz.quiz_definition(brand["id"], track_key, session["key"], rows=track["rows"])
                    if exam else academy_quiz.quiz_definition(brand["id"], track_key, session["key"])
                )
                if definition is None:
                    if request.method == "POST":
                        return HttpResponseForbidden("This quiz is available in the legacy academy.")
                    quiz["legacy"] = True
                elif request.method == "POST":
                    try:
                        result = academy_quiz.grade_quiz(
                            request, definition, identity, track_key, session, location["id"],
                            learning["orientation"]["id"], learning["program"]["id"],
                        )
                    except academy_quiz.QuizExpired:
                        quiz["expired"] = True
                        result = None
                    except academy_quiz.QuizVideoError as error:
                        if quiz_ajax:
                            return JsonResponse({"error": str(error)}, status=400)
                        quiz["error"] = str(error)
                        result = None
                    if result is None and not quiz.get("expired"):
                        if quiz_ajax:
                            return JsonResponse({"error": "Check your answers and try submitting again."}, status=400)
                        quiz.setdefault("error", "Answer every question and try again.")
                    elif result is not None:
                        quiz["result"] = result
                        if result["passed"]:
                            learning, track = learning_page()
                            session = {**session, "complete": True, "flagged": False}
                            dashboard = load_dashboard(request.user, brand["id"], location["id"])
                if definition and not quiz.get("expired") and not quiz.get("result"):
                    quiz["questions"], quiz["attempt"], quiz["seconds"] = academy_quiz.start_quiz(definition, identity)
    if request.method == "POST" and not (
        quiz_page and (quiz.get("attempt") or quiz.get("result") or quiz.get("expired"))
    ):
        return HttpResponseForbidden("This session does not accept that action.")

    if track_key == "onboarding" and session is None:
        for checklist in learning["onboarding"]:
            for row in checklist["rows"]:
                if row["pending_verification"] and not row["locked"] and not row["flagged"]:
                    token = academy_verification.verification_token(request.user.pk, selection, track_key, row)
                    row["qr_image"] = reverse("done_ui_verify_qr", args=[token])

    if program_catalog and session and not quiz_page:
        note = academy_advanced.notes_for(request.user.pk, session, note_type).first()
    landing_url = reverse("done_ui_orientation") + f"?track={track_key}"
    if program_catalog:
        landing_url = track["url"] if track else catalog_url
    elif track_key == "onboarding" and track:
        landing_url += "&" + urlencode({"checklist": encode_id("checklist", track["id"], track_key)})
    response = render_academy(
        request, brands, choices, selection, dashboard=dashboard, orientation_page=True, learning=learning,
        track=track, track_key=track_key, session=session, media=media, quiz=quiz, live=live,
        quiz_page=quiz_page, quiz_ajax=quiz_ajax, exam=exam, note=note,
        program_catalog=program_catalog, catalog_url=catalog_url,
        player_origin=f"{request.scheme}://{request.get_host()}" if media.get("youtube") else "",
        legacy_orientation_url={
            "onboarding": "https://done.fyi/app/onboarding/program",
            "advance": "https://done.fyi/app/advance",
            "accreditation": "https://done.fyi/app/accreditation/programs",
        }.get(track_key, LEGACY_ORIENTATION_URL),
        landing_url=landing_url,
    )
    if media.get("youtube") or any(question.get("youtube") for question in quiz.get("questions", [])):
        response["Referrer-Policy"] = "strict-origin-when-cross-origin"
    return response


def verification_scope(token):
    try:
        return signing.loads(token, salt=academy_verification.SALT, max_age=86400)
    except signing.BadSignature:
        raise Http404("Ask the learner to open a new verification QR code.")


@academy_access
@require_safe
def verify_qr(request, token):
    user_id, *_ = verification_scope(token)
    if request.user.pk != user_id:
        raise Http404
    url = request.build_absolute_uri(reverse("done_ui_verify", args=[token]))
    return HttpResponse(academy_verification.verification_qr(url), content_type="image/svg+xml")


def onboarding_verification_quiz(request, learner, session, learning, location, token):
    identity = ["onboarding-verification", request.user.pk, token]
    quiz = {"url": request.path}
    definition = academy_quiz.quiz_definition(session["brand_id"], "onboarding", session["key"])
    ajax = request.method == "POST" and request.headers.get("Accept") == "application/json"
    if definition is None:
        quiz["unavailable"] = True
    elif request.method == "POST":
        try:
            quiz["result"] = academy_quiz.grade_quiz(
                request, definition, identity, "onboarding", session, location["id"],
                learning["orientation"]["id"], learning["program"]["id"], learner_id=learner.pk,
            )
        except academy_quiz.QuizExpired:
            quiz["expired"] = True
        except academy_quiz.QuizVideoError as error:
            quiz["error"] = str(error)
        if not quiz.get("result") and not quiz.get("expired"):
            quiz.setdefault("error", "Check your answers and try submitting again.")
    if definition and not quiz.get("result") and not quiz.get("expired") and not ajax:
        quiz["questions"], quiz["attempt"], quiz["seconds"] = academy_quiz.start_quiz(definition, identity)
    context = {
        "learner": learner, "session": session, "location": location,
        "quiz": quiz, "verification_quiz": True,
        "landing_url": reverse("done_ui_orientation") + "?track=onboarding",
    }
    if ajax:
        if not quiz.get("result") and not quiz.get("expired"):
            return JsonResponse({"error": quiz.get("error", "This verification quiz is unavailable.")}, status=400)
        html = render_to_string("accounts/academy/quiz_panel.html", context, request=request)
        return JsonResponse({"html": html, "passed": (quiz.get("result") or {}).get("passed", False)})
    return render(request, "accounts/academy/verification.html", context)


@academy_access
@require_http_methods(["GET", "HEAD", "POST"])
def verify_session(request, token):
    user_id, selection, track_key, course_id, session_key = verification_scope(token)
    learner = Users.objects.filter(pk=user_id, active=1).first()
    if not learner or not academy_verification.may_verify(request.user, learner):
        return HttpResponseForbidden("You do not have permission to verify this learner.")

    scope = location_choices(assigned_brands(learner)).get(selection)
    if scope is None or (
        request.user.user_type != academy_verification.ACCOUNT_ADMIN
        and selection not in location_choices(assigned_brands(request.user))
    ):
        return HttpResponseForbidden("This learner's location is outside your verification access.")
    brand, location = scope
    if track_key == "onboarding":
        learning = load_onboarding(learner, brand["id"], location["id"])
        track = next((item for item in learning["onboarding"] if item["id"] == course_id), {})
    elif track_key == "advance":
        learning = academy_advanced.load_advanced(learner, brand["id"], location["id"])
        track = next((item for item in learning["advanced"] if item["id"] == course_id), {})
    elif track_key == "accreditation":
        learning = academy_accreditation.load_accreditation(learner, brand["id"], location["id"])
        track = next((item for item in learning["accreditation"] if item["id"] == course_id), {})
    else:
        learning = load_learning(learner, brand["id"], location["id"])
        track = learning.get(track_key) or {}
    session = next((row for row in track.get("rows", []) if row["key"] == session_key), None)
    if not session or not session["content"] or session["program_id"] != course_id:
        raise Http404
    content = session["content"]
    if content.verification_type != 2 and not (
        track_key == "onboarding" and (content.quiz == 1 or session["reviewed"] in (1, 2))
    ):
        raise Http404
    if not session["complete"] or session["flagged"]:
        return HttpResponseForbidden("The learner must complete the session first.")
    if track_key == "onboarding" and session["reviewed"] == 1 and OnboardingQuestions.objects.filter(session_id=session["key"]).exists():
        return onboarding_verification_quiz(request, learner, session, learning, location, token)
    questions = academy_verification.verification_questions(track_key, session)
    for question in questions:
        question.prompt_image = academy_quiz.question_media(question.image, 1).get("image")
    verified = session["reviewed"] == 2
    error = ""
    result = None
    if request.method == "POST" and not verified:
        try:
            ratings = [int(request.POST[f"rating-{question.pk}"]) for question in questions]
            responses = [request.POST.get(f"response-{question.pk}", "").strip() for question in questions]
            if request.POST.get("confirm") != "yes" or any(
                not 0 <= rating <= question.rating for question, rating in zip(questions, ratings)
            ) or any(len(response) > 2000 for response in responses):
                raise ValueError
        except (ValueError, KeyError):
            error = "Confirm verification and provide a valid rating for each question."
        else:
            result = academy_verification.record_verification(
                request.user, learner, track_key, session, learning, questions, ratings, responses,
            )
            if result is None:
                error = "Verification is unavailable. Refresh to check the current status."
    return render(request, "accounts/academy/verification.html", {
        "learner": learner, "session": session, "location": location, "questions": questions,
        "error": error, "result": result, "verified": verified,
    })


@academy_access
@require_safe
def dashboard_data(request):
    choices = location_choices(assigned_brands(request.user))
    selection = current_selection(request, choices)
    if selection is None:
        return JsonResponse({"error": "Choose an assigned location first."}, status=409)
    brand, location = choices[selection]
    return JsonResponse(load_dashboard(request.user, brand["id"], location["id"]))


@academy_access
@require_safe
def asset(request, name):
    if name in MODAL_SCRIPTS:
        return HttpResponse((UI / "scripts" / MODAL_SCRIPTS[name]).read_bytes(), content_type="text/javascript; charset=utf-8")
    if name == "app.js":
        scripts = sorted((UI / "scripts").glob("*.js"))
        content = "\n".join(script.read_text(encoding="utf-8") for script in scripts if script.name not in MODAL_SCRIPTS.values())
        return HttpResponse(content, content_type="text/javascript; charset=utf-8")
    if name == "session-quiz.js":
        content = (UI / "scripts" / "81-session-quiz.js").read_bytes()
        return HttpResponse(content, content_type="text/javascript")
    if name not in ASSETS:
        raise Http404
    content = (UI / "static" / name).read_bytes()
    return HttpResponse(content, content_type=f"{ASSETS[name]}; charset=utf-8")


@academy_access
@require_safe
def handbook_pdf_asset(request, name):
    if not re.fullmatch(
        r"(?:pdf\.(?:min|worker\.min|renderer\.min)\.mjs|(?:cmaps|standard_fonts|wasm)/[\w.-]+)", name,
    ):
        raise Http404
    path = UI / "static" / "pdfjs" / name
    if not path.is_file():
        raise Http404
    mime = {".mjs": "text/javascript", ".js": "text/javascript", ".wasm": "application/wasm"}
    return FileResponse(path.open("rb"), content_type=mime.get(path.suffix, "application/octet-stream"))
