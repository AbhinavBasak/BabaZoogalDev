from django.contrib import admin
from .models import EmailAccount, Email, EmailAttachment, EmailLabel, EmailFilter, Contact, ContactGroup


@admin.register(EmailAccount)
class EmailAccountAdmin(admin.ModelAdmin):
    list_display = ('user', 'email_address', 'unread_count', 'auto_reply_enabled', 'created_at')
    list_filter = ('auto_reply_enabled', 'created_at')
    search_fields = ('user__username', 'email_address')
    readonly_fields = ('created_at', 'unread_count')


class EmailAttachmentInline(admin.TabularInline):
    model = EmailAttachment
    extra = 0
    readonly_fields = ('file_size', 'content_type', 'uploaded_at')


@admin.register(Email)
class EmailAdmin(admin.ModelAdmin):
    list_display = ('subject', 'sender', 'get_recipients', 'is_read', 'is_starred', 'is_draft', 'is_spam', 'created_at')
    list_filter = ('is_read', 'is_starred', 'is_draft', 'is_spam', 'is_important', 'created_at', 'folder')
    search_fields = ('subject', 'body', 'sender__username')
    readonly_fields = ('message_id', 'thread_id', 'created_at', 'sent_at', 'read_at')
    filter_horizontal = ('recipients', 'cc', 'bcc', 'labels')
    inlines = [EmailAttachmentInline]
    
    def get_recipients(self, obj):
        return ', '.join([r.username for r in obj.recipients.all()[:3]])
    get_recipients.short_description = 'Recipients'


@admin.register(EmailAttachment)
class EmailAttachmentAdmin(admin.ModelAdmin):
    list_display = ('filename', 'email', 'file_size', 'content_type', 'uploaded_at')
    list_filter = ('content_type', 'uploaded_at')
    search_fields = ('filename', 'email__subject')
    readonly_fields = ('file_size', 'content_type', 'uploaded_at')


@admin.register(EmailLabel)
class EmailLabelAdmin(admin.ModelAdmin):
    list_display = ('name', 'user', 'color', 'created_at')
    list_filter = ('created_at',)
    search_fields = ('name', 'user__username')


@admin.register(EmailFilter)
class EmailFilterAdmin(admin.ModelAdmin):
    list_display = ('name', 'user', 'is_active', 'created_at')
    list_filter = ('is_active', 'created_at')
    search_fields = ('name', 'user__username', 'from_address', 'subject_contains')


@admin.register(Contact)
class ContactAdmin(admin.ModelAdmin):
    list_display = ('name', 'email', 'user', 'phone', 'created_at')
    list_filter = ('created_at',)
    search_fields = ('name', 'email', 'user__username')
    filter_horizontal = ('groups',)


@admin.register(ContactGroup)
class ContactGroupAdmin(admin.ModelAdmin):
    list_display = ('name', 'user', 'get_contact_count', 'created_at')
    list_filter = ('created_at',)
    search_fields = ('name', 'user__username')
    
    def get_contact_count(self, obj):
        return obj.contacts.count()
    get_contact_count.short_description = 'Contacts'
