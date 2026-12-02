from django.urls import path
from . import views

urlpatterns = [
    path(
        'dashboard/',
        views.time_off_dashboard_api,
        name='time_off_dashboard_api'
    ),
     path(
        'leave/<int:leave_id>/decision/',
        views.decide_leave_request_api,
        name='decide_leave_request'
    ),
    path(
        'leave/request/',
        views.submit_leave_request_api,
        name='submit_leave_request'
    ),
    path(
        'calendar/',
        views.time_off_calendar_api,
        name='time_off_calendar'
    ),
]