"""
URL configuration for config project.

The `urlpatterns` list routes URLs to views. For more information please see:
    https://docs.djangoproject.com/en/6.1/topics/http/urls/
Examples:
Function views
    1. Add an import:  from my_app import views
    2. Add a URL to urlpatterns:  path('', views.home, name='home')
Class-based views
    1. Add an import:  from other_app.views import Home
    2. Add a URL to urlpatterns:  path('', Home.as_view(), name='home')
Including another URLconf
    1. Import the include() function: from django.urls import include, path
    2. Add a URL to urlpatterns:  path('blog/', include('blog.urls'))
"""
from django.contrib import admin
from django.urls import path, include
from accounts import done_ui

urlpatterns = [
    path("app/", done_ui.home, name="done_ui"),
    path("app/orientation/", done_ui.orientation, name="done_ui_orientation"),
    path("app/advanced-programs/", done_ui.orientation, {"advanced": True}, name="done_ui_advanced"),
    path("app/accreditation/", done_ui.orientation, {"accreditation": True}, name="done_ui_accreditation"),
    path("app/franchise-manuals/", done_ui.franchise_manuals, name="done_ui_manuals"),
    path("app/mission-vision-values/", done_ui.mission_vision, name="done_ui_mvv"),
    path("app/handbook/", done_ui.employee_handbook, name="done_ui_handbook"),
    path("app/job-description/", done_ui.job_description, name="done_ui_job_description"),
    path("app/feed/", done_ui.feed, name="done_ui_feed"),
    path("app/checklists/", done_ui.checklists, name="done_ui_checklists"),
    path("app/hadachat/", done_ui.hadachat, name="done_ui_hadachat"),
    path("app/commendations/", done_ui.commendations, name="done_ui_commendations"),
    path("app/ideas/", done_ui.ideas, name="done_ui_ideas"),
    path("app/notes/", done_ui.notes, name="done_ui_notes"),
    path("app/wiki/", done_ui.wiki, name="done_ui_wiki"),
    path("app/settings/<slug:panel>/", done_ui.settings_panel, name="done_ui_settings_panel"),
    path("app/api/location-theme/", done_ui.location_theme, name="done_ui_location_theme"),
    path("app/flag-session/", done_ui.flag_session, name="done_ui_flag_session"),
    path("app/certification/status/", done_ui.certification, name="done_ui_certification"),
    path("app/menu/", done_ui.menu, name="done_ui_menu"),
    path("app/orientation/verify/<str:token>/", done_ui.verify_session, name="done_ui_verify"),
    path("app/orientation/verify/<str:token>/qr.svg", done_ui.verify_qr, name="done_ui_verify_qr"),
    path("app/api/home/", done_ui.dashboard_data, name="done_ui_home_data"),
    path("app/api/live-training/", done_ui.live_training, name="done_ui_live_training"),
    path("app/live-training/attendance/<str:token>/", done_ui.live_attendance, name="done_ui_live_attendance"),
    path("app/live-training/quiz/<str:token>/", done_ui.live_instant_play, name="done_ui_instant_play"),
    path("app/live-training/session/<int:identifier>/assessment/<int:kind>/", done_ui.live_assessment, name="done_ui_live_assessment"),
    path("app/assets/<str:name>", done_ui.asset, name="done_ui_asset"),
    path("app/assets/handbook-pdf/<path:name>", done_ui.handbook_pdf_asset, name="done_ui_handbook_pdf_asset"),
    path("admin/", admin.site.urls),
    path("accounts/", include("accounts.urls")),
    path("taskmanager/", include("taskmanager.urls")),
    path("", include("dashboard.urls")),
    path('teamaccounts/',include('teamaccounts.urls')),
    path('timeoff/api/',include('timeoff.urls')),
]
