from django.urls import path
from . import views
from . import add_user, admin_onboarding, create_views, edit_views, owner_views, partner_views, region_views, revenue_views, user_directory


urlpatterns = [
    path('users/add/', add_user.add_user_api, name='add_user_api'),
    path('users/<int:user_id>/set-password/<str:token>/', admin_onboarding.administrator_set_password, {'administrator': False}, name='account_user_set_password'),
    path('users/<int:user_id>/resend-invitation/', admin_onboarding.resend_administrator_invite, {'administrator': False}, name='resend_account_user_invite'),
    path('users/', user_directory.users_directory_api, name='users_directory_api'),
    path('revenue-report/', revenue_views.revenue_report_api, name='revenue_report_api'),
    path('revenue-report/renewals.csv', revenue_views.revenue_renewals_csv, name='revenue_renewals_csv'),
    path('partners/', partner_views.partners_api, name='account_partners_api'),
    path('partners/<int:partner_id>/agreement/', partner_views.partner_agreement, name='partner_agreement'),
    path('regions/', region_views.regions_api, name='account_regions_api'),
    path('owners/', owner_views.account_owners_api, name='account_owners_api'),
    path('administrator/<int:user_id>/set-password/<str:token>/', admin_onboarding.administrator_set_password, name='administrator_set_password'),
    path('administrator/<int:user_id>/resend-invitation/', admin_onboarding.resend_administrator_invite, name='resend_administrator_invite'),
    path('login/', views.superadmin_login, name='superadmin_login'),
    path('logout/', views.superadmin_logout, name='superadmin_logout'),
    path('attendance/clock-in/',views.attendance_clock_in,name='attendance_clock_in'),
    path('attendance/clock-out/', views.attendance_clock_out,name='attendance_clock_out'),
    path('dashboard/', views.accounts_dashboard_api,name='accounts_dashboard'),
    path('<int:account_id>/',views.account_detail_api,name='account_detail'),
    path('<int:account_id>/view/', edit_views.edit_account, {'readonly': True}, name='view_account'),
    path('<int:account_id>/edit/', edit_views.edit_account, name='edit_account'),
]

urlpatterns += [
    path(
        'create/',
        create_views.create_account_api,
        name='create_account_api'
    ),
]