from django.db import models
from django.contrib.auth.models import User
from django.utils import timezone
from django.core.validators import FileExtensionValidator
import uuid
import os
import mimetypes


def user_directory_path(instance, filename):
    """Generate file path for user uploads"""
    return f'babamegh/{instance.owner.username}/{instance.folder.path if instance.folder else "root"}/{filename}'


class Folder(models.Model):
    """Folder structure for organizing files"""
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    owner = models.ForeignKey(User, on_delete=models.CASCADE, related_name='folders')
    name = models.CharField(max_length=255)
    parent = models.ForeignKey('self', null=True, blank=True, on_delete=models.CASCADE, related_name='subfolders')
    
    # Sharing
    is_shared = models.BooleanField(default=False)
    shared_with = models.ManyToManyField(User, related_name='shared_folders', blank=True)
    share_link = models.UUIDField(default=uuid.uuid4, editable=False, unique=True)
    
    # Metadata
    color = models.CharField(max_length=7, default='#1a73e8')
    is_starred = models.BooleanField(default=False)
    is_deleted = models.BooleanField(default=False)
    
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        unique_together = ('owner', 'parent', 'name')
        ordering = ['name']
        indexes = [
            models.Index(fields=['owner', 'parent']),
            models.Index(fields=['is_deleted', 'owner']),
        ]
    
    def __str__(self):
        return f"{self.owner.username}/{self.path}"
    
    @property
    def path(self):
        """Get full path of folder"""
        if self.parent:
            return f"{self.parent.path}/{self.name}"
        return self.name
    
    @property
    def file_count(self):
        """Count files in this folder (non-recursive)"""
        return self.files.filter(is_deleted=False).count()
    
    @property
    def total_size(self):
        """Get total size of all files in folder"""
        return sum(f.file_size for f in self.files.filter(is_deleted=False))
    
    def get_all_files(self):
        """Get all files recursively"""
        files = list(self.files.filter(is_deleted=False))
        for subfolder in self.subfolders.filter(is_deleted=False):
            files.extend(subfolder.get_all_files())
        return files


class File(models.Model):
    """File storage model"""
    FILE_TYPES = [
        ('document', 'Document'),
        ('image', 'Image'),
        ('video', 'Video'),
        ('audio', 'Audio'),
        ('archive', 'Archive'),
        ('code', 'Code'),
        ('other', 'Other'),
    ]
    
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    owner = models.ForeignKey(User, on_delete=models.CASCADE, related_name='files')
    folder = models.ForeignKey(Folder, null=True, blank=True, on_delete=models.CASCADE, related_name='files')
    
    # File info
    file = models.FileField(upload_to=user_directory_path, max_length=500)
    filename = models.CharField(max_length=255)
    original_filename = models.CharField(max_length=255)
    file_size = models.BigIntegerField()
    file_type = models.CharField(max_length=20, choices=FILE_TYPES, default='other')
    mime_type = models.CharField(max_length=100)
    extension = models.CharField(max_length=10)
    
    # Metadata
    description = models.TextField(blank=True)
    is_starred = models.BooleanField(default=False)
    is_deleted = models.BooleanField(default=False)
    deleted_at = models.DateTimeField(null=True, blank=True)
    
    # Sharing
    is_shared = models.BooleanField(default=False)
    shared_with = models.ManyToManyField(User, related_name='shared_files', blank=True)
    share_link = models.UUIDField(default=uuid.uuid4, editable=False, unique=True)
    share_link_active = models.BooleanField(default=False)
    
    # Timestamps
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    last_accessed = models.DateTimeField(null=True, blank=True)
    
    # Version control
    version = models.IntegerField(default=1)
    previous_version = models.ForeignKey('self', null=True, blank=True, on_delete=models.SET_NULL, related_name='next_versions')
    
    class Meta:
        ordering = ['-updated_at']
        indexes = [
            models.Index(fields=['owner', 'folder', '-updated_at']),
            models.Index(fields=['owner', 'is_deleted']),
            models.Index(fields=['file_type', 'owner']),
            models.Index(fields=['is_starred', 'owner']),
        ]
    
    def __str__(self):
        return f"{self.owner.username}/{self.filename}"
    
    def save(self, *args, **kwargs):
        if not self.pk:  # New file
            # Set file metadata
            if self.file:
                self.original_filename = self.file.name
                self.file_size = self.file.size
                self.mime_type = mimetypes.guess_type(self.file.name)[0] or 'application/octet-stream'
                self.extension = os.path.splitext(self.file.name)[1][1:].lower()
                self.file_type = self._determine_file_type()
                
                # Update user storage
                if hasattr(self.owner, 'profile'):
                    self.owner.profile.storage_used += self.file_size
                    self.owner.profile.save()
        
        super().save(*args, **kwargs)
    
    def delete(self, *args, **kwargs):
        # Soft delete
        if not self.is_deleted:
            self.is_deleted = True
            self.deleted_at = timezone.now()
            self.save()
        else:
            # Hard delete - update storage
            if hasattr(self.owner, 'profile'):
                self.owner.profile.storage_used -= self.file_size
                self.owner.profile.save()
            
            # Delete physical file
            if self.file:
                self.file.delete(save=False)
            
            super().delete(*args, **kwargs)
    
    def _determine_file_type(self):
        """Determine file type from extension"""
        doc_extensions = ['pdf', 'doc', 'docx', 'txt', 'odt', 'rtf', 'tex', 'md']
        image_extensions = ['jpg', 'jpeg', 'png', 'gif', 'bmp', 'svg', 'webp', 'ico']
        video_extensions = ['mp4', 'avi', 'mov', 'wmv', 'flv', 'mkv', 'webm']
        audio_extensions = ['mp3', 'wav', 'ogg', 'flac', 'aac', 'm4a', 'wma']
        archive_extensions = ['zip', 'rar', '7z', 'tar', 'gz', 'bz2', 'xz']
        code_extensions = ['py', 'js', 'html', 'css', 'java', 'cpp', 'c', 'h', 'php', 'rb', 'go', 'rs', 'ts', 'jsx', 'tsx', 'vue']
        
        ext = self.extension.lower()
        
        if ext in doc_extensions:
            return 'document'
        elif ext in image_extensions:
            return 'image'
        elif ext in video_extensions:
            return 'video'
        elif ext in audio_extensions:
            return 'audio'
        elif ext in archive_extensions:
            return 'archive'
        elif ext in code_extensions:
            return 'code'
        else:
            return 'other'
    
    @property
    def file_size_mb(self):
        return round(self.file_size / (1024**2), 2)
    
    @property
    def file_size_human(self):
        """Human readable file size"""
        size = self.file_size
        for unit in ['B', 'KB', 'MB', 'GB', 'TB']:
            if size < 1024.0:
                return f"{size:.2f} {unit}"
            size /= 1024.0
        return f"{size:.2f} PB"
    
    @property
    def icon_class(self):
        """Get Font Awesome icon class for file type"""
        icons = {
            'document': 'fa-file-alt',
            'image': 'fa-file-image',
            'video': 'fa-file-video',
            'audio': 'fa-file-audio',
            'archive': 'fa-file-archive',
            'code': 'fa-file-code',
            'other': 'fa-file',
        }
        return icons.get(self.file_type, 'fa-file')


class FileShare(models.Model):
    """Track file sharing"""
    file = models.ForeignKey(File, on_delete=models.CASCADE, related_name='shares')
    shared_by = models.ForeignKey(User, on_delete=models.CASCADE, related_name='file_shares_given')
    shared_with = models.ForeignKey(User, on_delete=models.CASCADE, related_name='file_shares_received')
    can_edit = models.BooleanField(default=False)
    can_download = models.BooleanField(default=True)
    can_share = models.BooleanField(default=False)
    expires_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    
    class Meta:
        unique_together = ('file', 'shared_with')
        ordering = ['-created_at']
    
    def __str__(self):
        return f"{self.file.filename} shared by {self.shared_by.username} with {self.shared_with.username}"
    
    @property
    def is_expired(self):
        if self.expires_at:
            return timezone.now() > self.expires_at
        return False


class FileActivity(models.Model):
    """Track file activities"""
    ACTIVITY_TYPES = [
        ('upload', 'Upload'),
        ('download', 'Download'),
        ('view', 'View'),
        ('edit', 'Edit'),
        ('delete', 'Delete'),
        ('share', 'Share'),
        ('rename', 'Rename'),
        ('move', 'Move'),
        ('copy', 'Copy'),
    ]
    
    file = models.ForeignKey(File, on_delete=models.CASCADE, related_name='activities')
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='file_activities')
    activity_type = models.CharField(max_length=20, choices=ACTIVITY_TYPES)
    description = models.TextField(blank=True)
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    timestamp = models.DateTimeField(auto_now_add=True)
    
    class Meta:
        ordering = ['-timestamp']
        verbose_name_plural = 'File Activities'
        indexes = [
            models.Index(fields=['file', '-timestamp']),
            models.Index(fields=['user', '-timestamp']),
        ]
    
    def __str__(self):
        return f"{self.user.username} {self.get_activity_type_display()} {self.file.filename}"


class Trash(models.Model):
    """Track deleted files in trash (30 day retention)"""
    file = models.OneToOneField(File, on_delete=models.CASCADE, related_name='trash_entry')
    deleted_at = models.DateTimeField(auto_now_add=True)
    auto_delete_at = models.DateTimeField()
    
    class Meta:
        verbose_name_plural = 'Trash'
        ordering = ['-deleted_at']
    
    def save(self, *args, **kwargs):
        if not self.pk:
            # Set auto-delete date to 30 days from now
            self.auto_delete_at = timezone.now() + timezone.timedelta(days=30)
        super().save(*args, **kwargs)
    
    def __str__(self):
        return f"{self.file.filename} - Deletes on {self.auto_delete_at.date()}"
    
    @property
    def days_remaining(self):
        delta = self.auto_delete_at - timezone.now()
        return max(0, delta.days)
