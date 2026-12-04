from django.contrib.auth.views import LoginView, LogoutView
from django.urls import path, reverse_lazy

from . import account_health, notification_views, pricing, program_views, suggestion_views, support_views, views, wiki_views

website_chat = support_views.allow_website_chat_frame(support_views.live_help)
website_chat_login = support_views.allow_website_chat_frame(LoginView.as_view(
    template_name='dashboard/support_login.html',
    next_page=reverse_lazy('support_home'),
    redirect_authenticated_user=True,
))
website_chat_logout = support_views.allow_website_chat_frame(LogoutView.as_view(
    next_page=reverse_lazy('support_login'),
))

urlpatterns = [
    path('superadmin/programs/', program_views.program_list, name='advanced_program_list'),
    path('superadmin/programs/options/', program_views.program_options, name='advanced_program_options'),
    path('superadmin/programs/copy/', program_views.program_copy, name='advanced_program_copy'),
    path('superadmin/programs/<int:program_id>/status/', program_views.program_status, name='advanced_program_status'),
    path('superadmin/notifications/', notification_views.notification_rules, name='notification_rules'),
    path('superadmin/notifications/<int:rule_id>/', notification_views.notification_rules, name='notification_rule_detail'),
    path('superadmin/suggestions/', suggestion_views.suggestions_list, name='suggestions_list'),
    path('superadmin/suggestions/<int:suggestion_id>/status/', suggestion_views.suggestion_status, name='suggestion_status'),
    path('superadmin/wiki/categories/', wiki_views.wiki_categories, name='wiki_categories'),
    path('superadmin/wiki/articles/', wiki_views.wiki_articles, name='wiki_articles'),
    path('superadmin/wiki/create/', wiki_views.create_wiki, name='create_wiki'),
    path('superadmin/account-health/data/', account_health.account_health_api, name='account_health_api'),
    path('superadmin/account-health/<int:account_id>/locations/', account_health.account_health_locations_api, name='account_health_locations_api'),
    path('superadmin/master-pricing/save/', pricing.save_master_pricing, name='save_master_pricing'),
    path('support/images/<int:message_id>/', support_views.support_image, name='support_image'),
    path('support/', website_chat, name='support_home'),
    path('support/sign-in/', website_chat_login, name='support_login'),
    path('support/sign-out/', website_chat_logout, name='support_logout'),
    path('support/<int:conversation_id>/', website_chat, name='support_thread'),
    path('superadmin/live-help/', support_views.live_help, {'staff': True}, name='support_inbox'),
    path('superadmin/live-help/<int:conversation_id>/', support_views.live_help, {'staff': True}, name='support_inbox_thread'),
    path('', views.index, name='index'),
    path('superadmin/', views.superadmin_dashboard, name='superadmin_dashboard'),
]
