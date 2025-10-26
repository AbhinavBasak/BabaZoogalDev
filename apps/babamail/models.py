from django.db import models
from django.contrib.auth.models import User
from django.utils import timezone
import uuid


class EmailAccount(models.Model):
    """Email account for each user - username@babazoogal.local"""
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='email_account')
    email_address = models.EmailField(unique=True)
    storage_used = models.BigIntegerField(default=0)
    
    # Email settings
    signature = models.TextField(max_length=500, blank=True)
    auto_reply_enabled = models.BooleanField(default=False)
    auto_reply_message = models.TextField(blank=True)
    
    created_at = models.DateTimeField(auto_now_add=True)
    
    class Meta:
        verbose_name = 'Email Account'
        verbose_name_plural = 'Email Accounts'
    
    def __str__(self):
        return self.email_address
    
    @property
    def inbox_count(self):
        return self.user.received_emails.filter(folder='inbox', is_deleted=False).count()
    
    @property
    def unread_count(self):
        return self.user.received_emails.filter(folder='inbox', is_read=False, is_deleted=False).count()
    
    @property
    def sent_count(self):
        return self.user.sent_emails.filter(is_deleted=False).count()
    
    @property
    def draft_count(self):
        return self.user.sent_emails.filter(is_draft=True, is_deleted=False).count()
    
    @property
    def spam_count(self):
        return self.user.received_emails.filter(folder='spam', is_deleted=False).count()


class Email(models.Model):
    """Email message model"""
    FOLDER_CHOICES = [
        ('inbox', 'Inbox'),
        ('sent', 'Sent'),
        ('drafts', 'Drafts'),
        ('spam', 'Spam'),
        ('trash', 'Trash'),
        ('archive', 'Archive'),
    ]
    
    # Message identifiers
    message_id = models.UUIDField(default=uuid.uuid4, editable=False, unique=True)
    thread_id = models.UUIDField(default=uuid.uuid4, editable=False)
    
    # Sender and recipients
    sender = models.ForeignKey(User, on_delete=models.CASCADE, related_name='sent_emails')
    recipients = models.ManyToManyField(User, related_name='received_emails')
    cc = models.ManyToManyField(User, related_name='cc_emails', blank=True)
    bcc = models.ManyToManyField(User, related_name='bcc_emails', blank=True)
    
    # Email content
    subject = models.CharField(max_length=500)
    body = models.TextField()
    html_body = models.TextField(blank=True)
    
    # Metadata
    folder = models.CharField(max_length=20, choices=FOLDER_CHOICES, default='inbox')
    is_read = models.BooleanField(default=False)
    is_starred = models.BooleanField(default=False)
    is_important = models.BooleanField(default=False)
    is_draft = models.BooleanField(default=False)
    is_deleted = models.BooleanField(default=False)
    is_spam = models.BooleanField(default=False)
    
    # Timestamps
    created_at = models.DateTimeField(auto_now_add=True)
    sent_at = models.DateTimeField(null=True, blank=True)
    read_at = models.DateTimeField(null=True, blank=True)
    
    # Reply info
    reply_to = models.ForeignKey('self', null=True, blank=True, on_delete=models.SET_NULL, related_name='replies')
    
    class Meta:
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['sender', '-created_at']),
            models.Index(fields=['folder', '-created_at']),
            models.Index(fields=['is_read', 'folder']),
        ]
    
    def __str__(self):
        return f"{self.subject} - From {self.sender.username}"
    
    @property
    def recipients_list(self):
        return ", ".join([u.email for u in self.recipients.all()])
    
    @property
    def size_bytes(self):
        size = len(self.subject) + len(self.body)
        if self.html_body:
            size += len(self.html_body)
        for attachment in self.attachments.all():
            size += attachment.file_size
        return size
    
    def mark_as_read(self):
        if not self.is_read:
            self.is_read = True
            self.read_at = timezone.now()
            self.save()
    
    def mark_as_unread(self):
        self.is_read = False
        self.read_at = None
        self.save()


class EmailAttachment(models.Model):
    """Email attachment model"""
    email = models.ForeignKey(Email, on_delete=models.CASCADE, related_name='attachments')
    file = models.FileField(upload_to='email_attachments/%Y/%m/%d/')
    filename = models.CharField(max_length=255)
    file_size = models.BigIntegerField()
    content_type = models.CharField(max_length=100)
    uploaded_at = models.DateTimeField(auto_now_add=True)
    
    class Meta:
        ordering = ['filename']
    
    def __str__(self):
        return self.filename
    
    @property
    def file_size_mb(self):
        return round(self.file_size / (1024**2), 2)


class EmailLabel(models.Model):
    """Custom labels for organizing emails"""
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='email_labels')
    name = models.CharField(max_length=50)
    color = models.CharField(max_length=7, default='#1a73e8')
    emails = models.ManyToManyField(Email, related_name='labels', blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    
    class Meta:
        unique_together = ('user', 'name')
        ordering = ['name']
    
    def __str__(self):
        return f"{self.user.username} - {self.name}"


class EmailFilter(models.Model):
    """Email filters for automatic organization"""
    CONDITION_CHOICES = [
        ('from', 'From'),
        ('to', 'To'),
        ('subject', 'Subject Contains'),
        ('body', 'Body Contains'),
    ]
    
    ACTION_CHOICES = [
        ('move', 'Move to Folder'),
        ('label', 'Apply Label'),
        ('star', 'Star'),
        ('mark_read', 'Mark as Read'),
        ('delete', 'Delete'),
        ('mark_spam', 'Mark as Spam'),
    ]
    
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='email_filters')
    name = models.CharField(max_length=100)
    condition_type = models.CharField(max_length=20, choices=CONDITION_CHOICES)
    condition_value = models.CharField(max_length=255)
    action_type = models.CharField(max_length=20, choices=ACTION_CHOICES)
    action_value = models.CharField(max_length=100, blank=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    
    class Meta:
        ordering = ['name']
    
    def __str__(self):
        return f"{self.user.username} - {self.name}"


class ContactGroup(models.Model):
    """Contact groups for organizing email contacts"""
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='contact_groups')
    name = models.CharField(max_length=100)
    description = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    
    class Meta:
        unique_together = ('user', 'name')
        ordering = ['name']
    
    def __str__(self):
        return f"{self.user.username} - {self.name}"


class Contact(models.Model):
    """Email contacts"""
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='contacts')
    email = models.EmailField()
    name = models.CharField(max_length=200)
    phone = models.CharField(max_length=20, blank=True)
    notes = models.TextField(blank=True)
    groups = models.ManyToManyField(ContactGroup, related_name='contacts', blank=True)
    is_favorite = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        unique_together = ('user', 'email')
        ordering = ['name']
    
    def __str__(self):
        return f"{self.name} <{self.email}>"
