from django.urls import path
from . import views

app_name = 'babamail'

urlpatterns = [
    # Main views
    path('', views.inbox, name='inbox'),
    path('compose/', views.compose, name='compose'),
    path('sent/', views.sent, name='sent'),
    path('drafts/', views.drafts, name='drafts'),
    path('spam/', views.spam, name='spam'),
    path('trash/', views.trash, name='trash'),
    path('email/<uuid:message_id>/', views.view_email, name='view_email'),
    path('contacts/', views.contacts, name='contacts'),
    path('settings/', views.email_settings, name='settings'),
    
    # API endpoints
    path('api/mark-read/', views.mark_read, name='api_mark_read'),
    path('api/star/', views.star_email, name='api_star'),
    path('api/delete/', views.delete_email, name='api_delete'),
    path('api/spam/', views.mark_spam, name='api_spam'),
]
