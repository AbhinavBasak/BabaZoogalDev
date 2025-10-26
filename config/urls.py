from django.contrib import admin
from django.urls import path, include
from django.conf import settings
from django.conf.urls.static import static
from apps.search.admin import admin_site

urlpatterns = [
    path('admin/', admin.site.urls),
    path('search-admin/', admin_site.urls),  # Custom admin with dashboard
    path('', include('apps.search.urls')),
    path('account/', include('apps.accounts.urls')),
    path('mail/', include('apps.babamail.urls')),
    path('drive/', include('apps.babamegh.urls')),
]

# Serve static and media files during development
if settings.DEBUG:
    urlpatterns += static(settings.STATIC_URL, document_root=settings.STATIC_ROOT)
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
