from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth import login, authenticate, logout, update_session_auth_hash
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import User
from django.contrib.auth.forms import UserCreationForm, PasswordChangeForm
from django.contrib import messages
from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_http_methods
from django.db.models import Q
from django.utils import timezone
from .models import UserProfile, ActivityLog, SearchHistory
import uuid


def register(request):
    """User registration"""
    if request.method == 'POST':
        username = request.POST.get('username')
        email = request.POST.get('email')
        password = request.POST.get('password')
        password_confirm = request.POST.get('password_confirm')
        
        # Validation
        if password != password_confirm:
            messages.error(request, 'Passwords do not match')
            return render(request, 'accounts/register.html')
        
        if User.objects.filter(username=username).exists():
            messages.error(request, 'Username already exists')
            return render(request, 'accounts/register.html')
        
        if User.objects.filter(email=email).exists():
            messages.error(request, 'Email already registered')
            return render(request, 'accounts/register.html')
        
        # Create user
        user = User.objects.create_user(username=username, email=email, password=password)
        user.first_name = request.POST.get('first_name', '')
        user.last_name = request.POST.get('last_name', '')
        user.save()
        
        # Log activity
        ActivityLog.objects.create(
            user=user,
            activity_type='login',
            description='Account created',
            ip_address=get_client_ip(request)
        )
        
        # Login user
        login(request, user)
        messages.success(request, f'Welcome {username}! Your account has been created.')
        return redirect('accounts:dashboard')
    
    return render(request, 'accounts/register.html')


def login_view(request):
    """User login"""
    if request.user.is_authenticated:
        return redirect('accounts:dashboard')
    
    if request.method == 'POST':
        username = request.POST.get('username')
        password = request.POST.get('password')
        
        user = authenticate(request, username=username, password=password)
        
        if user is not None:
            login(request, user)
            
            # Log activity
            ActivityLog.objects.create(
                user=user,
                activity_type='login',
                description='User logged in',
                ip_address=get_client_ip(request),
                user_agent=request.META.get('HTTP_USER_AGENT', '')
            )
            
            next_url = request.GET.get('next')
            if next_url:
                return redirect(next_url)
            return redirect('accounts:dashboard')
        else:
            messages.error(request, 'Invalid username or password')
    
    return render(request, 'accounts/login.html')


@login_required
def logout_view(request):
    """User logout"""
    ActivityLog.objects.create(
        user=request.user,
        activity_type='logout',
        description='User logged out',
        ip_address=get_client_ip(request)
    )
    
    logout(request)
    messages.success(request, 'You have been logged out successfully')
    return redirect('search:index')


@login_required
def account_dashboard(request):
    """Main account dashboard"""
    profile = request.user.profile
    
    # Get recent activities
    recent_activities = ActivityLog.objects.filter(user=request.user)[:10]
    
    # Get storage stats
    from apps.babamegh.models import File, Folder
    files = File.objects.filter(owner=request.user, is_deleted=False)
    file_count = files.count()
    folder_count = Folder.objects.filter(owner=request.user, is_deleted=False).count()
    
    # Get email stats
    from apps.babamail.models import EmailAccount
    email_account, _ = EmailAccount.objects.get_or_create(
        user=request.user,
        defaults={'email_address': f"{request.user.username}@babazoogal.local"}
    )
    unread_emails = email_account.unread_count
    total_emails = email_account.inbox_count
    
    # File type distribution
    file_types = {}
    for file in files:
        file_types[file.file_type] = file_types.get(file.file_type, 0) + 1
    
    context = {
        'profile': profile,
        'recent_activities': recent_activities,
        'file_count': file_count,
        'folder_count': folder_count,
        'unread_emails': unread_emails,
        'total_emails': total_emails,
        'file_types': file_types,
    }
    
    return render(request, 'accounts/dashboard.html', context)


@login_required
def profile_view(request):
    """User profile view"""
    profile = request.user.profile
    
    if request.method == 'POST':
        # Update profile
        request.user.first_name = request.POST.get('first_name', '')
        request.user.last_name = request.POST.get('last_name', '')
        request.user.email = request.POST.get('email', '')
        request.user.save()
        
        profile.bio = request.POST.get('bio', '')
        profile.phone = request.POST.get('phone', '')
        profile.location = request.POST.get('location', '')
        profile.website = request.POST.get('website', '')
        
        # Handle avatar upload
        if 'avatar' in request.FILES:
            profile.avatar = request.FILES['avatar']
        
        profile.save()
        
        # Log activity
        ActivityLog.objects.create(
            user=request.user,
            activity_type='profile_update',
            description='Profile updated',
            ip_address=get_client_ip(request)
        )
        
        messages.success(request, 'Profile updated successfully')
        return redirect('accounts:profile')
    
    context = {
        'profile': profile,
    }
    
    return render(request, 'accounts/profile.html', context)


@login_required
def settings_view(request):
    """Account settings"""
    profile = request.user.profile
    password_form = PasswordChangeForm(request.user)
    
    if request.method == 'POST':
        action = request.POST.get('action')
        
        if action == 'update_preferences':
            profile.email_notifications = request.POST.get('email_notifications') == 'on'
            profile.storage_notifications = request.POST.get('storage_notifications') == 'on'
            profile.search_history_enabled = request.POST.get('search_history_enabled') == 'on'
            profile.save()
            messages.success(request, 'Preferences updated successfully')
            return redirect('accounts:settings')
        
        elif action == 'change_password':
            form = PasswordChangeForm(request.user, request.POST)
            if form.is_valid():
                user = form.save()
                update_session_auth_hash(request, user)
                
                # Log activity
                ActivityLog.objects.create(
                    user=request.user,
                    activity_type='password_change',
                    description='Password changed',
                    ip_address=get_client_ip(request)
                )
                
                messages.success(request, 'Password changed successfully')
                return redirect('accounts:settings')
            else:
                messages.error(request, 'Please correct the errors below')
                password_form = form
    
    context = {
        'profile': profile,
        'password_form': password_form,
    }
    
    return render(request, 'accounts/settings.html', context)


@login_required
def activity_log_view(request):
    """View activity log"""
    activities = ActivityLog.objects.filter(user=request.user)
    
    # Filter by type if specified
    activity_type = request.GET.get('type')
    if activity_type:
        activities = activities.filter(activity_type=activity_type)
    
    context = {
        'activities': activities[:100],  # Limit to last 100
    }
    
    return render(request, 'accounts/activity_log.html', context)


@login_required
def search_history_view(request):
    """View search history"""
    if not request.user.profile.search_history_enabled:
        messages.info(request, 'Search history is disabled. Enable it in settings.')
        return redirect('accounts:settings')
    
    history = SearchHistory.objects.filter(user=request.user)
    
    context = {
        'history': history[:100],  # Limit to last 100
    }
    
    return render(request, 'accounts/search_history.html', context)


@login_required
@csrf_exempt
@require_http_methods(["DELETE"])
def clear_search_history(request):
    """Clear search history"""
    SearchHistory.objects.filter(user=request.user).delete()
    return JsonResponse({'success': True, 'message': 'Search history cleared'})


@login_required
@csrf_exempt
@require_http_methods(["DELETE"])
def delete_account(request):
    """Delete user account"""
    # This should be more sophisticated with confirmation
    user = request.user
    
    # Log activity before deletion
    ActivityLog.objects.create(
        user=user,
        activity_type='logout',
        description='Account deleted',
        ip_address=get_client_ip(request)
    )
    
    # Delete user (cascade will delete related objects)
    user.delete()
    
    return JsonResponse({'success': True, 'message': 'Account deleted successfully'})


def get_client_ip(request):
    """Get client IP address"""
    x_forwarded_for = request.META.get('HTTP_X_FORWARDED_FOR')
    if x_forwarded_for:
        ip = x_forwarded_for.split(',')[0]
    else:
        ip = request.META.get('REMOTE_ADDR')
    return ip
