from django.contrib import admin
from .models import UserProfile, ActivityLog, SearchHistory


@admin.register(UserProfile)
class UserProfileAdmin(admin.ModelAdmin):
    list_display = ('user', 'storage_used_gb', 'storage_quota_gb', 'storage_percentage', 'is_verified', 'created_at')
    list_filter = ('is_verified', 'email_notifications', 'created_at')
    search_fields = ('user__username', 'user__email', 'phone', 'location')
    readonly_fields = ('storage_used', 'created_at', 'updated_at')
    
    fieldsets = (
        ('User Information', {
            'fields': ('user', 'avatar', 'bio', 'phone', 'date_of_birth', 'location', 'website')
        }),
        ('Account Settings', {
            'fields': ('email_notifications', 'storage_notifications', 'search_history_enabled')
        }),
        ('Storage', {
            'fields': ('storage_quota', 'storage_used')
        }),
        ('Verification', {
            'fields': ('is_verified', 'verification_token')
        }),
        ('Timestamps', {
            'fields': ('created_at', 'updated_at'),
            'classes': ('collapse',)
        }),
    )


@admin.register(ActivityLog)
class ActivityLogAdmin(admin.ModelAdmin):
    list_display = ('user', 'activity_type', 'description', 'ip_address', 'timestamp')
    list_filter = ('activity_type', 'timestamp')
    search_fields = ('user__username', 'description', 'ip_address')
    readonly_fields = ('user', 'activity_type', 'description', 'ip_address', 'user_agent', 'timestamp')
    date_hierarchy = 'timestamp'


@admin.register(SearchHistory)
class SearchHistoryAdmin(admin.ModelAdmin):
    list_display = ('user', 'query', 'results_count', 'timestamp')
    list_filter = ('timestamp',)
    search_fields = ('user__username', 'query')
    readonly_fields = ('user', 'query', 'results_count', 'timestamp')
    date_hierarchy = 'timestamp'
