from django.shortcuts import render
from django.contrib.auth.decorators import login_required

# Placeholder views - to be implemented

@login_required
def my_drive(request):
    return render(request, 'babamegh/coming_soon.html', {'title': 'BabaMegh - My Drive'})

@login_required
def folder_view(request, folder_id):
    return render(request, 'babamegh/coming_soon.html', {'title': 'Folder'})

@login_required
def file_view(request, file_id):
    return render(request, 'babamegh/coming_soon.html', {'title': 'File'})

@login_required
def upload_file(request):
    return render(request, 'babamegh/coming_soon.html', {'title': 'Upload File'})

@login_required
def shared_with_me(request):
    return render(request, 'babamegh/coming_soon.html', {'title': 'Shared With Me'})

@login_required
def starred(request):
    return render(request, 'babamegh/coming_soon.html', {'title': 'Starred'})

@login_required
def trash(request):
    return render(request, 'babamegh/coming_soon.html', {'title': 'Trash'})

@login_required
def search_files(request):
    return render(request, 'babamegh/coming_soon.html', {'title': 'Search Files'})

@login_required
def storage_settings(request):
    return render(request, 'babamegh/coming_soon.html', {'title': 'Storage Settings'})
