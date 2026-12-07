"""Public routes for app.done.fyi."""

from django.urls import path

from accounts import done_ui, views


urlpatterns = [
    path("", done_ui.home, name="done_ui"),
    path("assets/<str:name>", done_ui.asset, name="done_ui_asset"),
    path("accounts/login/", views.superadmin_login, {"academy_only": True}, name="superadmin_login"),
    path("accounts/logout/", views.superadmin_logout, name="superadmin_logout"),
]
