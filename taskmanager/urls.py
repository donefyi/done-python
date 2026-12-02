from django.urls import path
from . import views

app_name = 'taskmanager'

urlpatterns = [
    path('api/team-members/', views.search_team_members, name='search_team_members'),
    path('api/create-item/', views.create_item, name='create_item'),
    path('api/task/<int:task_id>/',views.task_detail,name='task_detail'),
    path( 'api/my-tasks/', views.my_tasks,name='my_tasks'),
    path('api/tracking/current/',views.current_tracking,name='current_tracking'),
    path('api/tracking/action/',views.tracking_action,name='tracking_action'),
    path('api/task-workspace/<int:dev_id>/',views.task_workspace_detail,name='task_workspace_detail'),
    path('api/task-workspace/<int:dev_id>/comments/',views.add_task_comment, name='add_task_comment'),
    path('api/task-workspace/<int:dev_id>/status/',views.update_task_status,name='update_task_status'),
    path('api/today-activity/',views.today_activity,name='today_activity'),
    path('api/list/',views.task_manager_list,name='task_manager_list'),
    path('api/delete/<int:task_id>/',views.delete_task,name='delete_task'),
    path('api/development-report/',views.development_report_api,name='development_report_api'),
    path('api/summary/',views.summary_api,name='summary_api'),
    path('api/weekly-meetings/',views.weekly_meetings_api,name='weekly_meetings_api'),
    path('api/weekly-meetings/<int:meeting_id>/',views.weekly_meeting_detail_api,name='weekly_meeting_detail_api'),
    path('api/weekly-meeting-users/',views.weekly_meeting_users_api,name='weekly_meeting_users_api'),
    path('api/weekly-meetings/create/',views.create_weekly_meeting_api,name='create_weekly_meeting_api'),
    path('api/weekly-meeting-topics/create/',views.create_meeting_topic_api,name='create_meeting_topic_api'),
]