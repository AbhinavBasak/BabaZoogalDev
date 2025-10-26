from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import User
from django.contrib import messages
from django.http import JsonResponse, HttpResponse
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_http_methods
from django.db.models import Q
from django.utils import timezone
from django.core.paginator import Paginator
from .models import Email, EmailAccount, EmailAttachment, EmailLabel, Contact, ContactGroup, EmailFilter
import json


@login_required
def inbox(request):
    """Display inbox emails"""
    # Get or create email account
    email_account, created = EmailAccount.objects.get_or_create(
        user=request.user,
        defaults={'email_address': f"{request.user.username}@babazoogal.local"}
    )
    
    # Get emails where user is recipient
    emails = Email.objects.filter(
        recipients=request.user,
        folder='inbox',
        is_deleted=False
    ).select_related('sender').prefetch_related('attachments', 'labels').order_by('-created_at')
    
    # Apply filters
    filter_type = request.GET.get('filter')
    if filter_type == 'unread':
        emails = emails.filter(is_read=False)
    elif filter_type == 'starred':
        emails = emails.filter(is_starred=True)
    elif filter_type == 'important':
        emails = emails.filter(is_important=True)
    
    # Search
    search_query = request.GET.get('q')
    if search_query:
        emails = emails.filter(
            Q(subject__icontains=search_query) |
            Q(body__icontains=search_query) |
            Q(sender__username__icontains=search_query)
        )
    
    # Pagination
    paginator = Paginator(emails, 50)
    page_number = request.GET.get('page', 1)
    page_obj = paginator.get_page(page_number)
    
    # Get labels for sidebar
    labels = EmailLabel.objects.filter(user=request.user)
    
    context = {
        'email_account': email_account,
        'emails': page_obj,
        'labels': labels,
        'current_folder': 'inbox',
        'unread_count': email_account.unread_count,
        'search_query': search_query,
        'today': timezone.now().date(),
    }
    
    return render(request, 'babamail/inbox.html', context)


@login_required
def compose(request):
    """Compose new email or save draft"""
    if request.method == 'POST':
        action = request.POST.get('action')
        
        # Get form data
        to_users = request.POST.get('to', '').strip()
        cc_users = request.POST.get('cc', '').strip()
        subject = request.POST.get('subject', '').strip()
        body = request.POST.get('body', '').strip()
        draft_id = request.POST.get('draft_id')
        
        # Parse recipients
        to_list = [u.strip() for u in to_users.split(',') if u.strip()]
        cc_list = [u.strip() for u in cc_users.split(',') if u.strip()]
        
        if action == 'send':
            # Send email
            if not to_list:
                messages.error(request, 'Please specify at least one recipient')
                return redirect('babamail:compose')
            
            # Create or update email
            if draft_id:
                email = get_object_or_404(Email, message_id=draft_id, sender=request.user)
                email.is_draft = False
                email.sent_at = timezone.now()
            else:
                email = Email.objects.create(
                    sender=request.user,
                    subject=subject or '(No Subject)',
                    body=body,
                    is_draft=False,
                    sent_at=timezone.now()
                )
            
            email.subject = subject or '(No Subject)'
            email.body = body
            email.save()
            
            # Add recipients
            for username in to_list:
                try:
                    user = User.objects.get(Q(username=username) | Q(email=username))
                    email.recipients.add(user)
                except User.DoesNotExist:
                    messages.warning(request, f'User {username} not found')
            
            # Add CC
            for username in cc_list:
                try:
                    user = User.objects.get(Q(username=username) | Q(email=username))
                    email.cc.add(user)
                except User.DoesNotExist:
                    pass
            
            # Handle attachments
            if request.FILES:
                for file in request.FILES.getlist('attachments'):
                    EmailAttachment.objects.create(
                        email=email,
                        file=file,
                        filename=file.name,
                        file_size=file.size,
                        content_type=file.content_type
                    )
            
            # Log activity
            from apps.accounts.models import ActivityLog
            ActivityLog.objects.create(
                user=request.user,
                activity_type='email_sent',
                description=f'Sent email: {subject}',
                ip_address=get_client_ip(request)
            )
            
            messages.success(request, 'Email sent successfully!')
            return redirect('babamail:sent')
        
        elif action == 'draft':
            # Save as draft
            if draft_id:
                email = get_object_or_404(Email, message_id=draft_id, sender=request.user)
            else:
                email = Email.objects.create(
                    sender=request.user,
                    is_draft=True
                )
            
            email.subject = subject or '(No Subject)'
            email.body = body
            email.save()
            
            # Add recipients to draft
            email.recipients.clear()
            for username in to_list:
                try:
                    user = User.objects.get(Q(username=username) | Q(email=username))
                    email.recipients.add(user)
                except User.DoesNotExist:
                    pass
            
            messages.success(request, 'Draft saved successfully!')
            return redirect('babamail:drafts')
    
    # GET request - show compose form
    draft_id = request.GET.get('draft')
    reply_to = request.GET.get('reply_to')
    
    draft = None
    reply_email = None
    
    if draft_id:
        draft = get_object_or_404(Email, message_id=draft_id, sender=request.user)
    
    if reply_to:
        reply_email = get_object_or_404(Email, message_id=reply_to)
    
    # Get contacts for autocomplete
    contacts = Contact.objects.filter(user=request.user).order_by('name')
    
    context = {
        'draft': draft,
        'reply_email': reply_email,
        'contacts': contacts,
    }
    
    return render(request, 'babamail/compose.html', context)


@login_required
def sent(request):
    """Display sent emails"""
    # Get email account for unread count in sidebar
    email_account, created = EmailAccount.objects.get_or_create(
        user=request.user,
        defaults={'email_address': f"{request.user.username}@babazoogal.local"}
    )
    
    emails = Email.objects.filter(
        sender=request.user,
        is_draft=False,
        is_deleted=False
    ).prefetch_related('recipients', 'attachments').order_by('-sent_at')
    
    # Pagination
    paginator = Paginator(emails, 50)
    page_number = request.GET.get('page', 1)
    page_obj = paginator.get_page(page_number)
    
    context = {
        'email_account': email_account,
        'emails': page_obj,
        'current_folder': 'sent',
        'unread_count': email_account.unread_count,
        'today': timezone.now().date(),
    }
    
    return render(request, 'babamail/sent.html', context)


@login_required
def drafts(request):
    """Display draft emails"""
    # Get email account for unread count in sidebar
    email_account, created = EmailAccount.objects.get_or_create(
        user=request.user,
        defaults={'email_address': f"{request.user.username}@babazoogal.local"}
    )
    
    emails = Email.objects.filter(
        sender=request.user,
        is_draft=True,
        is_deleted=False
    ).order_by('-created_at')
    
    context = {
        'email_account': email_account,
        'emails': emails,
        'current_folder': 'drafts',
        'unread_count': email_account.unread_count,
    }
    
    return render(request, 'babamail/drafts.html', context)


@login_required
def spam(request):
    """Display spam emails"""
    # Get email account for unread count in sidebar
    email_account, created = EmailAccount.objects.get_or_create(
        user=request.user,
        defaults={'email_address': f"{request.user.username}@babazoogal.local"}
    )
    
    emails = Email.objects.filter(
        recipients=request.user,
        is_spam=True,
        is_deleted=False
    ).select_related('sender').order_by('-created_at')
    
    # Pagination
    paginator = Paginator(emails, 50)
    page_number = request.GET.get('page', 1)
    page_obj = paginator.get_page(page_number)
    
    context = {
        'email_account': email_account,
        'emails': page_obj,
        'current_folder': 'spam',
        'unread_count': email_account.unread_count,
    }
    
    return render(request, 'babamail/spam.html', context)


@login_required
def trash(request):
    """Display deleted emails"""
    # Get email account for unread count in sidebar
    email_account, created = EmailAccount.objects.get_or_create(
        user=request.user,
        defaults={'email_address': f"{request.user.username}@babazoogal.local"}
    )
    
    emails = Email.objects.filter(
        Q(sender=request.user) | Q(recipients=request.user),
        is_deleted=True
    ).select_related('sender').order_by('-created_at')
    
    # Pagination
    paginator = Paginator(emails, 50)
    page_number = request.GET.get('page', 1)
    page_obj = paginator.get_page(page_number)
    
    context = {
        'email_account': email_account,
        'emails': page_obj,
        'current_folder': 'trash',
        'unread_count': email_account.unread_count,
    }
    
    return render(request, 'babamail/trash.html', context)


@login_required
def view_email(request, message_id):
    """View specific email"""
    email = get_object_or_404(
        Email,
        message_id=message_id
    )
    
    # Check if user has access
    if request.user != email.sender and request.user not in email.recipients.all():
        messages.error(request, 'You do not have access to this email')
        return redirect('babamail:inbox')
    
    # Mark as read if user is recipient
    if request.user in email.recipients.all() and not email.is_read:
        email.mark_as_read()
    
    # Get thread emails
    thread_emails = Email.objects.filter(
        thread_id=email.thread_id
    ).select_related('sender').order_by('created_at')
    
    context = {
        'email': email,
        'thread_emails': thread_emails,
    }
    
    return render(request, 'babamail/view_email.html', context)


@login_required
def contacts(request):
    """Manage contacts"""
    if request.method == 'POST':
        action = request.POST.get('action')
        
        if action == 'add':
            name = request.POST.get('name')
            email = request.POST.get('email')
            phone = request.POST.get('phone', '')
            notes = request.POST.get('notes', '')
            
            Contact.objects.create(
                user=request.user,
                name=name,
                email=email,
                phone=phone,
                notes=notes
            )
            messages.success(request, f'Contact {name} added successfully')
        
        elif action == 'delete':
            contact_id = request.POST.get('contact_id')
            Contact.objects.filter(id=contact_id, user=request.user).delete()
            messages.success(request, 'Contact deleted successfully')
        
        return redirect('babamail:contacts')
    
    # GET request
    contacts_list = Contact.objects.filter(user=request.user).order_by('name')
    groups = ContactGroup.objects.filter(user=request.user).prefetch_related('contacts')
    
    context = {
        'contacts': contacts_list,
        'groups': groups,
    }
    
    return render(request, 'babamail/contacts.html', context)


@login_required
def email_settings(request):
    """Email settings"""
    email_account = get_object_or_404(EmailAccount, user=request.user)
    
    if request.method == 'POST':
        email_account.signature = request.POST.get('signature', '')
        email_account.auto_reply_enabled = request.POST.get('auto_reply_enabled') == 'on'
        email_account.auto_reply_message = request.POST.get('auto_reply_message', '')
        email_account.save()
        
        messages.success(request, 'Email settings updated successfully')
        return redirect('babamail:settings')
    
    # Get labels and filters
    labels = EmailLabel.objects.filter(user=request.user)
    filters = EmailFilter.objects.filter(user=request.user)
    
    context = {
        'email_account': email_account,
        'labels': labels,
        'filters': filters,
    }
    
    return render(request, 'babamail/settings.html', context)


# API Endpoints

@login_required
@csrf_exempt
@require_http_methods(["POST"])
def mark_read(request):
    """Mark email as read/unread"""
    data = json.loads(request.body)
    message_id = data.get('message_id')
    is_read = data.get('is_read', True)
    
    email = get_object_or_404(Email, message_id=message_id)
    
    if request.user in email.recipients.all():
        if is_read:
            email.mark_as_read()
        else:
            email.mark_as_unread()
        
        return JsonResponse({'success': True})
    
    return JsonResponse({'success': False, 'error': 'Access denied'})


@login_required
@csrf_exempt
@require_http_methods(["POST"])
def star_email(request):
    """Star/unstar email"""
    data = json.loads(request.body)
    message_id = data.get('message_id')
    is_starred = data.get('is_starred', True)
    
    email = get_object_or_404(Email, message_id=message_id)
    email.is_starred = is_starred
    email.save()
    
    return JsonResponse({'success': True})


@login_required
@csrf_exempt
@require_http_methods(["POST"])
def delete_email(request):
    """Move email to trash"""
    data = json.loads(request.body)
    message_id = data.get('message_id')
    
    email = get_object_or_404(Email, message_id=message_id)
    email.is_deleted = True
    email.folder = 'trash'
    email.save()
    
    return JsonResponse({'success': True})


@login_required
@csrf_exempt
@require_http_methods(["POST"])
def mark_spam(request):
    """Mark email as spam"""
    data = json.loads(request.body)
    message_id = data.get('message_id')
    
    email = get_object_or_404(Email, message_id=message_id)
    email.is_spam = True
    email.folder = 'spam'
    email.save()
    
    return JsonResponse({'success': True})


def get_client_ip(request):
    """Get client IP address"""
    x_forwarded_for = request.META.get('HTTP_X_FORWARDED_FOR')
    if x_forwarded_for:
        ip = x_forwarded_for.split(',')[0]
    else:
        ip = request.META.get('REMOTE_ADDR')
    return ip
