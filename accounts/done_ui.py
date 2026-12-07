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

from .academy_dashboard import load_dashboard
from .academy_locations import assigned_brands, load_location


UI = Path(__file__).resolve().parents[1] / "shared-db-python" / "ui"
INCLUDE = re.compile(r"<!-- include:([a-z0-9/-]+\.html) -->")
DYNAMIC_FRAGMENTS = {
    "views/brand.html": "accounts/academy/brand.html",
    "views/home.html": "accounts/academy/home.html",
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

    selection = current_selection(request, choices)
    selected = load_location(*choices[selection]) if selection else None
    dashboard = load_dashboard(
        request.user, selected["brand"]["id"], selected["location"]["id"],
    ) if selected else None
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
    }
    return HttpResponse(render_template("index.html", context, request))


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
