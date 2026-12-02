
from django.urls import path
from . import views

urlpatterns = [
    path(
        'api/list/',
        views.team_accounts_list,
        name='team_accounts_list'
    ),

    path(
        'api/search-users/',
        views.search_team_users,
        name='search_team_users'
    ),

    path(
        'api/add/',
        views.add_team_member,
        name='add_team_member'
    ),
    path(
        'api/managers/',
        views.team_account_managers,
        name='team_account_managers'
    ),
    path(
        'api/permissions/',
        views.permissions_list,
        name='permissions_list'
    ),

    path(
        'api/permissions/save/',
        views.permissions_save,
        name='permissions_save'
    ),
]
