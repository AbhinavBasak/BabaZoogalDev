from django.urls import path
from . import views

app_name = 'accounts'

urlpatterns = [
    path('register/', views.register, name='register'),
    path('login/', views.login_view, name='login'),
    path('logout/', views.logout_view, name='logout'),
    path('dashboard/', views.account_dashboard, name='dashboard'),
    path('profile/', views.profile_view, name='profile'),
    path('settings/', views.settings_view, name='settings'),
    path('activity/', views.activity_log_view, name='activity_log'),
    path('search-history/', views.search_history_view, name='search_history'),
    path('api/clear-history/', views.clear_search_history, name='clear_history'),
    path('api/delete-account/', views.delete_account, name='delete_account'),
]
