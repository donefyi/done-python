from django.urls import path
from . import views
from . import create_views


urlpatterns = [
    path('login/', views.superadmin_login, name='superadmin_login'),
    path('logout/', views.superadmin_logout, name='superadmin_logout'),
    path('attendance/clock-in/',views.attendance_clock_in,name='attendance_clock_in'),
    path('attendance/clock-out/', views.attendance_clock_out,name='attendance_clock_out'),
    path('dashboard/', views.accounts_dashboard_api,name='accounts_dashboard'),
    path('<int:account_id>/',views.account_detail_api,name='account_detail'),
]

urlpatterns += [
    path(
        'create/',
        create_views.create_account_api,
        name='create_account_api'
    ),
]