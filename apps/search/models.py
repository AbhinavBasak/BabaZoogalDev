from django.db import models
from django.utils import timezone
import hashlib


class Website(models.Model):
    """Model to store information about discovered websites"""
    domain = models.CharField(max_length=255, unique=True)
    base_url = models.URLField()
    last_crawled = models.DateTimeField(null=True, blank=True)
    is_active = models.BooleanField(default=True)
    crawl_frequency_hours = models.IntegerField(default=24)  # How often to crawl
    created_at = models.DateTimeField(auto_now_add=True)
    
    def __str__(self):
        return self.domain


class WebPage(models.Model):
    """Model to store individual web pages"""
    url = models.URLField(unique=True, max_length=2000)
    website = models.ForeignKey(Website, on_delete=models.CASCADE, related_name='pages')
    title = models.CharField(max_length=500, blank=True)
    content = models.TextField()
    content_hash = models.CharField(max_length=64)  # SHA256 hash to detect changes
    description = models.TextField(blank=True)
    keywords = models.TextField(blank=True)
    
    # HTTP response info
    status_code = models.IntegerField(default=200)
    content_type = models.CharField(max_length=100, blank=True)
    content_length = models.IntegerField(default=0)
    
    # Crawl info
    first_crawled = models.DateTimeField(auto_now_add=True)
    last_crawled = models.DateTimeField(auto_now=True)
    crawl_count = models.IntegerField(default=1)
    
    # SEO and structure
    h1_tags = models.TextField(blank=True)  # JSON array of H1 tags
    h2_tags = models.TextField(blank=True)  # JSON array of H2 tags
    links_outbound = models.TextField(blank=True)  # JSON array of outbound links
    links_internal = models.TextField(blank=True)  # JSON array of internal links
    
    # Search ranking factors
    page_rank_score = models.FloatField(default=0.0)
    word_count = models.IntegerField(default=0)
    
    class Meta:
        indexes = [
            models.Index(fields=['url']),
            models.Index(fields=['title']),
            models.Index(fields=['last_crawled']),
            models.Index(fields=['page_rank_score']),
        ]
    
    def save(self, *args, **kwargs):
        # Generate content hash
        if self.content:
            self.content_hash = hashlib.sha256(self.content.encode('utf-8')).hexdigest()
            self.word_count = len(self.content.split())
        super().save(*args, **kwargs)
    
    def __str__(self):
        return f"{self.title or 'Untitled'} ({self.url})"


class SearchIndex(models.Model):
    """Full-text search index for web pages"""
    page = models.ForeignKey(WebPage, on_delete=models.CASCADE, related_name='search_indexes')
    word = models.CharField(max_length=100, db_index=True)
    frequency = models.IntegerField(default=1)
    position = models.TextField()  # JSON array of word positions in content
    
    class Meta:
        unique_together = ('page', 'word')
        indexes = [
            models.Index(fields=['word', 'frequency']),
        ]
    
    def __str__(self):
        return f"{self.word} in {self.page.title}"


class CrawlJob(models.Model):
    """Model to track crawling jobs"""
    STATUS_CHOICES = [
        ('pending', 'Pending'),
        ('running', 'Running'),
        ('completed', 'Completed'),
        ('failed', 'Failed'),
    ]
    
    website = models.ForeignKey(Website, on_delete=models.CASCADE, related_name='crawl_jobs')
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='pending')
    started_at = models.DateTimeField(null=True, blank=True)
    completed_at = models.DateTimeField(null=True, blank=True)
    pages_discovered = models.IntegerField(default=0)
    pages_crawled = models.IntegerField(default=0)
    pages_failed = models.IntegerField(default=0)
    error_message = models.TextField(blank=True)
    
    created_at = models.DateTimeField(auto_now_add=True)
    
    def __str__(self):
        return f"Crawl job for {self.website.domain} - {self.status}"


class CrawlError(models.Model):
    """Model to store crawling errors for debugging"""
    crawl_job = models.ForeignKey(CrawlJob, on_delete=models.CASCADE, related_name='errors')
    url = models.URLField(max_length=2000)
    error_type = models.CharField(max_length=100)
    error_message = models.TextField()
    timestamp = models.DateTimeField(auto_now_add=True)
    
    def __str__(self):
        return f"Error crawling {self.url}: {self.error_type}"
