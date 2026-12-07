"""Serve the DONE academy prototype to authenticated academy users."""

import re
from functools import wraps
from pathlib import Path

from django.contrib.auth.decorators import login_required
from django.http import Http404, HttpResponse, HttpResponseForbidden
from django.middleware.csrf import get_token
from django.urls import reverse
from django.utils.html import format_html
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_safe


UI = Path(__file__).resolve().parents[1] / "shared-db-python" / "ui"
INCLUDE = re.compile(r"<!-- include:([a-z0-9/-]+\.html) -->")
ASSETS = {
    "app.css": "text/css",
    "cert-flag-style.css": "text/css",
    "browser-storage.js": "text/javascript",
}


def academy_access(view):
    @never_cache
    @login_required(login_url="superadmin_login")
    @require_safe
    @wraps(view)
    def gated(request, *args, **kwargs):
        if not request.user.is_active or request.user.user_type == 0:
            return HttpResponseForbidden("You do not have access to the DONE academy.")
        return view(request, *args, **kwargs)

    return gated


def render_template(name):
    source = (UI / name).read_text(encoding="utf-8")
    return INCLUDE.sub(lambda match: render_template(match[1]), source)


@academy_access
def home(request):
    logout_form = format_html(
        '<form id="done-logout" method="post" action="{}" data-user-id="{}" hidden>'
        '<input type="hidden" name="csrfmiddlewaretoken" value="{}"></form>',
        reverse("superadmin_logout"), request.user.pk, get_token(request),
    )
    page = render_template("index.html").replace("<!-- done-logout -->", logout_form)
    return HttpResponse(page)


@academy_access
def asset(request, name):
    if name == "app.js":
        scripts = sorted((UI / "scripts").glob("*.js"))
        content = "".join(script.read_text(encoding="utf-8") for script in scripts)
        return HttpResponse(content, content_type="text/javascript; charset=utf-8")
    if name not in ASSETS:
        raise Http404
    content = (UI / "static" / name).read_bytes()
    return HttpResponse(content, content_type=f"{ASSETS[name]}; charset=utf-8")
