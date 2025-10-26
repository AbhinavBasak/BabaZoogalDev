from django.urls import path

from .views import *

app_name = 'search'

urlpatterns = [
    path('', index, name='index'),
    path('search', SearchView.as_view(), name="local-search-view"),
    
    # Original API endpoints (public)
    path('api/discover-websites', discover_websites, name='discover-websites'),
    path('api/start-crawl', start_crawl, name='start-crawl'),
    path('api/add-website', add_website_view, name='add-website'),
    path('api/status/', network_status, name='status'),
    path('api/suggestions', search_suggestions, name='search-suggestions'),
]
