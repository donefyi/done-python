from django.contrib.auth.views import LoginView, LogoutView
from django.urls import path, reverse_lazy
from . import support_views, views

urlpatterns = [
    path('support/', support_views.live_help, name='support_home'),
    path('support/sign-in/', LoginView.as_view(
        template_name='dashboard/support_login.html',
        next_page=reverse_lazy('support_home'),
        redirect_authenticated_user=True,
    ), name='support_login'),
    path('support/sign-out/', LogoutView.as_view(next_page=reverse_lazy('support_login')), name='support_logout'),
    path('support/<int:conversation_id>/', support_views.live_help, name='support_thread'),
    path('superadmin/live-help/', support_views.live_help, {'staff': True}, name='support_inbox'),
    path('superadmin/live-help/<int:conversation_id>/', support_views.live_help, {'staff': True}, name='support_inbox_thread'),

    path('', views.index, name='index'),
    path(
        'superadmin/',
        views.superadmin_dashboard,
        name='superadmin_dashboard'
    ),
]