from django.contrib import admin
from django.urls import path
from django.shortcuts import render, redirect
from django.contrib.admin.views.decorators import staff_member_required
from django.contrib.auth.decorators import login_required
from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.utils.decorators import method_decorator
from django.views.decorators.http import require_http_methods
from django.utils import timezone
from .models import Website, WebPage, CrawlJob
from .views import (
    ping_and_add_website, batch_ping_and_add, batch_progress_view,
    scan_network, discover_websites, crawl_website_view, 
    toggle_website_view, delete_website_view, bulk_crawl_view
)


class SearchEngineAdminSite(admin.AdminSite):
    """Custom admin site for the search engine"""
    site_header = 'Local Network Search Administration'
    site_title = 'Network Search Admin'
    index_title = 'Network Search Dashboard'
    
    def get_urls(self):
        """Add custom admin URLs"""
        urls = super().get_urls()
        custom_urls = [
            path('search-dashboard/', self.admin_view(self.search_dashboard_view), name='search-dashboard'),
            path('search-dashboard/ping-and-add/', self.admin_view(ping_and_add_website), name='admin-ping-and-add'),
            path('search-dashboard/batch-ping-and-add/', self.admin_view(batch_ping_and_add), name='admin-batch-ping-and-add'),
            path('search-dashboard/batch-progress/<str:batch_id>/', self.admin_view(batch_progress_view), name='admin-batch-progress'),
            path('search-dashboard/scan-network/', self.admin_view(scan_network), name='admin-scan-network'),
            path('search-dashboard/discover-websites/', self.admin_view(discover_websites), name='admin-discover-websites'),
            path('search-dashboard/crawl-website/<int:website_id>/', self.admin_view(crawl_website_view), name='admin-crawl-website'),
            path('search-dashboard/toggle-website/<int:website_id>/', self.admin_view(toggle_website_view), name='admin-toggle-website'),
            path('search-dashboard/delete-website/<int:website_id>/', self.admin_view(delete_website_view), name='admin-delete-website'),
            path('search-dashboard/bulk-crawl/', self.admin_view(bulk_crawl_view), name='admin-bulk-crawl'),
        ]
        return custom_urls + urls
    
    def search_dashboard_view(self, request):
        """Custom dashboard view within admin"""
        websites = Website.objects.all().order_by('-last_crawled')
        recent_jobs = CrawlJob.objects.all().order_by('-created_at')[:10]
        
        context = {
            'websites': websites,
            'recent_jobs': recent_jobs,
            'title': 'Network Search Dashboard',
            'site_title': self.site_title,
            'site_header': self.site_header,
            'site_url': '/',
            'has_permission': True,
        }
        return render(request, 'admin/search_dashboard.html', context)


# Create custom admin site instance
admin_site = SearchEngineAdminSite(name='search_admin')


@admin.register(Website, site=admin_site)
class WebsiteAdmin(admin.ModelAdmin):
    """Website admin configuration"""
    list_display = ('domain', 'base_url', 'is_active', 'last_crawled', 'pages_count')
    list_filter = ('is_active', 'last_crawled', 'created_at')
    search_fields = ('domain', 'base_url')
    readonly_fields = ('pages_count', 'created_at')
    
    def pages_count(self, obj):
        return obj.pages.count()
    pages_count.short_description = 'Pages Count'


@admin.register(WebPage, site=admin_site)
class WebPageAdmin(admin.ModelAdmin):
    """WebPage admin configuration"""
    list_display = ('title', 'website', 'url', 'last_crawled')
    list_filter = ('website', 'last_crawled', 'first_crawled')
    search_fields = ('title', 'url', 'content')
    readonly_fields = ('first_crawled', 'last_crawled', 'content_hash', 'word_count')


@admin.register(CrawlJob, site=admin_site)
class CrawlJobAdmin(admin.ModelAdmin):
    """CrawlJob admin configuration"""
    list_display = ('website', 'status', 'created_at', 'completed_at', 'pages_crawled')
    list_filter = ('status', 'created_at')
    readonly_fields = ('created_at', 'completed_at')


# Register models with default admin site as well (for fallback)
class DefaultWebsiteAdmin(admin.ModelAdmin):
    list_display = ('domain', 'base_url', 'is_active', 'last_crawled')
    list_filter = ('is_active', 'last_crawled')
    search_fields = ('domain', 'base_url')

class DefaultWebPageAdmin(admin.ModelAdmin):
    list_display = ('title', 'website', 'url', 'last_crawled')
    list_filter = ('website', 'last_crawled')
    search_fields = ('title', 'url', 'content')

class DefaultCrawlJobAdmin(admin.ModelAdmin):
    list_display = ('website', 'status', 'created_at', 'completed_at', 'pages_crawled')
    list_filter = ('status', 'created_at')

admin.site.register(Website, DefaultWebsiteAdmin)
admin.site.register(WebPage, DefaultWebPageAdmin)
admin.site.register(CrawlJob, DefaultCrawlJobAdmin)
