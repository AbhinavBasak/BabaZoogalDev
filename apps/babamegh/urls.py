from django.urls import path
from . import views

app_name = 'babamegh'

urlpatterns = [
    # Coming soon - these views need to be implemented
    path('', views.my_drive, name='home'),
    path('folder/<uuid:folder_id>/', views.folder_view, name='folder'),
    path('file/<uuid:file_id>/', views.file_view, name='file'),
    path('upload/', views.upload_file, name='upload'),
    path('shared/', views.shared_with_me, name='shared'),
    path('starred/', views.starred, name='starred'),
    path('trash/', views.trash, name='trash'),
    path('search/', views.search_files, name='search'),
    path('settings/', views.storage_settings, name='settings'),
]
