"""Public routes for app.done.fyi."""

from django.urls import path

from accounts import admin_onboarding, done_ui, views


urlpatterns = [
    path("", done_ui.home, name="done_ui"),
    path("orientation/", done_ui.orientation, name="done_ui_orientation"),
    path("advanced-programs/", done_ui.orientation, {"advanced": True}, name="done_ui_advanced"),
    path("accreditation/", done_ui.orientation, {"accreditation": True}, name="done_ui_accreditation"),
    path("franchise-manuals/", done_ui.franchise_manuals, name="done_ui_manuals"),
    path("mission-vision-values/", done_ui.mission_vision, name="done_ui_mvv"),
    path("handbook/", done_ui.employee_handbook, name="done_ui_handbook"),
    path("job-description/", done_ui.job_description, name="done_ui_job_description"),
    path("feed/", done_ui.feed, name="done_ui_feed"),
    path("checklists/", done_ui.checklists, name="done_ui_checklists"),
    path("hadachat/", done_ui.hadachat, name="done_ui_hadachat"),
    path("commendations/", done_ui.commendations, name="done_ui_commendations"),
    path("ideas/", done_ui.ideas, name="done_ui_ideas"),
    path("notes/", done_ui.notes, name="done_ui_notes"),
    path("wiki/", done_ui.wiki, name="done_ui_wiki"),
    path("settings/<slug:panel>/", done_ui.settings_panel, name="done_ui_settings_panel"),
    path("api/location-theme/", done_ui.location_theme, name="done_ui_location_theme"),
    path("flag-session/", done_ui.flag_session, name="done_ui_flag_session"),
    path("certification/status/", done_ui.certification, name="done_ui_certification"),
    path("menu/", done_ui.menu, name="done_ui_menu"),
    path("orientation/verify/<str:token>/", done_ui.verify_session, name="done_ui_verify"),
    path("orientation/verify/<str:token>/qr.svg", done_ui.verify_qr, name="done_ui_verify_qr"),
    path("api/home/", done_ui.dashboard_data, name="done_ui_home_data"),
    path("api/live-training/", done_ui.live_training, name="done_ui_live_training"),
    path("live-training/attendance/<str:token>/", done_ui.live_attendance, name="done_ui_live_attendance"),
    path("live-training/quiz/<str:token>/", done_ui.live_instant_play, name="done_ui_instant_play"),
    path("live-training/session/<int:identifier>/assessment/<int:kind>/", done_ui.live_assessment, name="done_ui_live_assessment"),
    path("assets/<str:name>", done_ui.asset, name="done_ui_asset"),
    path("assets/handbook-pdf/<path:name>", done_ui.handbook_pdf_asset, name="done_ui_handbook_pdf_asset"),
    path("accounts/login/", views.superadmin_login, {"academy_only": True}, name="superadmin_login"),
    path("accounts/users/<int:user_id>/set-password/<str:token>/",
         admin_onboarding.administrator_set_password, {"administrator": False}, name="account_user_set_password"),
    path("accounts/logout/", views.superadmin_logout, name="superadmin_logout"),
]
