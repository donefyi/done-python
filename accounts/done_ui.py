"""Serve the DONE academy prototype to authenticated academy users."""

import re
from functools import wraps
from pathlib import Path

from django.contrib.auth.decorators import login_required
from django.http import Http404, HttpResponse, HttpResponseForbidden, JsonResponse
from django.shortcuts import redirect
from django.template.loader import render_to_string
from django.urls import reverse
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods, require_safe

from legacydb.models import Accounts

from .academy_dashboard import REQUIRED, load_dashboard
from .academy_locations import assigned_brands, load_location
from .academy_orientation import LEGACY_ORIENTATION_URL, load_learning, player_content
from . import academy_quiz


UI = Path(__file__).resolve().parents[1] / "shared-db-python" / "ui"
INCLUDE = re.compile(r"<!-- include:([a-z0-9/-]+\.html) -->")
DYNAMIC_FRAGMENTS = {
    "views/brand.html": "accounts/academy/brand.html",
    "views/home.html": "accounts/academy/home.html",
    "views/orientation.html": "accounts/academy/orientation.html",
    "layout/session.html": "accounts/academy/session.html",
}
ASSETS = {
    "app.css": "text/css",
    "cert-flag-style.css": "text/css",
    "browser-storage.js": "text/javascript",
}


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
    if name in DYNAMIC_FRAGMENTS:
        return render_to_string(DYNAMIC_FRAGMENTS[name], context, request=request)
    source = (UI / name).read_text(encoding="utf-8")
    if name == "index.html":
        for asset_name in (*ASSETS, "app.js"):
            source = source.replace(f'"assets/{asset_name}"', f'"{reverse("done_ui_asset", args=[asset_name])}"')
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


def render_academy(request, brands, choices, selection, dashboard=None, **page):
    selected = load_location(*choices[selection]) if selection else None
    if selected and dashboard is None:
        dashboard = load_dashboard(request.user, selected["brand"]["id"], selected["location"]["id"])
    account_name = ""
    if request.user.account_id:
        account_name = Accounts.objects.filter(pk=request.user.account_id).values_list("company", flat=True).first()
    name = " ".join(filter(None, (request.user.first_name, request.user.last_name)))
    profile_name = name or request.user.username or "Your profile"
    context = {
        "brands": brands, "selection": selection, "selected": selected,
        "dashboard": dashboard, "can_change_location": len(choices) > 1,
        "account_name": account_name, "profile_name": profile_name,
        "profile_initials": "".join(part[0] for part in profile_name.split()[:2]).upper(),
        **page,
    }
    if page.get("quiz_ajax"):
        result = page["quiz"].get("result", {})
        return JsonResponse({
            "html": render_to_string("accounts/academy/quiz_panel.html", context, request=request),
            "passed": result.get("passed", False),
            "home": render_to_string(DYNAMIC_FRAGMENTS["views/home.html"], context, request=request)
            if result.get("passed") else "",
        })
    return HttpResponse(render_template("index.html", context, request))


@academy_access
@require_http_methods(["GET", "HEAD", "POST"])
def orientation(request):
    brands = assigned_brands(request.user)
    choices = location_choices(brands)
    selection = current_selection(request, choices)
    if selection is None:
        return redirect(reverse("done_ui") + "#brand")

    brand, location = choices[selection]
    track_key = request.GET.get("track", "orientation")
    if track_key not in {"orientation", "program"}:
        raise Http404
    dashboard = load_dashboard(request.user, brand["id"], location["id"])
    if any(course["key"] in REQUIRED and course["count_status"] != "done" for course in dashboard["courses"]):
        if "session" in request.GET:
            return HttpResponseForbidden("Complete the required courses before opening this session.")
        return redirect(reverse("done_ui") + "#home")
    learning = load_learning(request.user, brand["id"], location["id"])
    track = learning.get(track_key)
    session = None
    media = {}
    quiz = {}
    quiz_page = request.GET.get("quiz") == "1"
    quiz_ajax = request.method == "POST" and quiz_page and request.headers.get("Accept") == "application/json"
    if "session" in request.GET:
        session = next((row for row in (track or {}).get("rows", []) if row["key"] == request.GET["session"]), None)
        if session is None:
            raise Http404
        if session["locked"]:
            return HttpResponseForbidden("Complete the earlier or flagged session first.")
        media = player_content(session)
        if media.get("has_quiz") and (not session["complete"] or session["flagged"]):
            identity = academy_quiz.scope(request, location, track_key, session)
            video_required = bool((session["content"].video_link or "").strip())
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
                definition = academy_quiz.quiz_definition(brand["id"], track_key, session["key"])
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
                            learning = load_learning(request.user, brand["id"], location["id"])
                            track = learning.get(track_key)
                            session = {**session, "complete": True, "flagged": False}
                            dashboard = load_dashboard(request.user, brand["id"], location["id"])
                if definition and not quiz.get("expired") and not quiz.get("result"):
                    quiz["questions"], quiz["attempt"], quiz["seconds"] = academy_quiz.start_quiz(definition, identity)
    if request.method == "POST" and not (
        quiz_page and (quiz.get("attempt") or quiz.get("result") or quiz.get("expired"))
    ):
        return HttpResponseForbidden("This session does not accept that action.")

    response = render_academy(
        request, brands, choices, selection, dashboard=dashboard, orientation_page=True, learning=learning,
        track=track, track_key=track_key, session=session, media=media, quiz=quiz,
        quiz_page=quiz_page, quiz_ajax=quiz_ajax,
        player_origin=f"{request.scheme}://{request.get_host()}" if media.get("youtube") else "",
        legacy_orientation_url=LEGACY_ORIENTATION_URL,
    )
    if media.get("youtube") or any(question.get("youtube") for question in quiz.get("questions", [])):
        response["Referrer-Policy"] = "strict-origin-when-cross-origin"
    return response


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
    if name == "app.js":
        scripts = sorted((UI / "scripts").glob("*.js"))
        content = "".join(script.read_text(encoding="utf-8") for script in scripts)
        return HttpResponse(content, content_type="text/javascript; charset=utf-8")
    if name not in ASSETS:
        raise Http404
    content = (UI / "static" / name).read_bytes()
    return HttpResponse(content, content_type=f"{ASSETS[name]}; charset=utf-8")
