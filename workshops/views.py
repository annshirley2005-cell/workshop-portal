from django.contrib import messages
from django.contrib.auth import login, logout
from django.contrib.auth.decorators import login_required
from django.core.paginator import EmptyPage, PageNotAnInteger, Paginator
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_POST

from .forms import (
    ProfileUpdateForm,
    SignUpForm,
    UserUpdateForm,
    WorkshopForm,
    WorkshopProposalForm,
)
from .models import Profile, Workshop, WorkshopProposal


def workshop_list(request):
    today = timezone.localdate()
    all_workshops = Workshop.objects.select_related('created_by').prefetch_related('attendees')

    status_filter = request.GET.get('status', 'all')
    if status_filter == 'upcoming':
        workshops_qs = all_workshops.filter(session_date__gte=today)
    elif status_filter == 'past':
        workshops_qs = all_workshops.filter(session_date__lt=today)
    else:
        status_filter = 'all'
        workshops_qs = all_workshops

    paginator = Paginator(workshops_qs, 5)
    page_number = request.GET.get('page', 1)

    try:
        page_obj = paginator.page(page_number)
    except PageNotAnInteger:
        page_obj = paginator.page(1)
    except EmptyPage:
        page_obj = paginator.page(paginator.num_pages)

    upcoming_qs = all_workshops.filter(session_date__gte=today)
    context = {
        'page_obj': page_obj,
        'status_filter': status_filter,
        'total_workshops': all_workshops.count(),
        'upcoming_count': upcoming_qs.count(),
        'proposal_count': WorkshopProposal.objects.count(),
        'next_workshop': upcoming_qs.first(),
    }
    return render(request, 'workshops/workshop_list.html', context)


def workshop_detail(request, pk):
    workshop = get_object_or_404(
        Workshop.objects.select_related('created_by').prefetch_related('attendees'),
        pk=pk,
    )
    is_registered = (
        request.user.is_authenticated and workshop.attendees.filter(pk=request.user.pk).exists()
    )
    return render(
        request,
        'workshops/workshop_detail.html',
        {'workshop': workshop, 'is_registered': is_registered},
    )


@login_required
def workshop_create(request):
    if request.method == 'POST':
        form = WorkshopForm(request.POST)
        if form.is_valid():
            workshop = form.save(commit=False)
            workshop.created_by = request.user
            workshop.save()
            messages.success(request, f'Workshop "{workshop.title}" created successfully.')
            return redirect('workshop_detail', pk=workshop.pk)
    else:
        form = WorkshopForm()

    return render(
        request,
        'workshops/workshop_form.html',
        {'form': form, 'page_title': 'Create Workshop', 'submit_label': 'Create Workshop'},
    )


@login_required
def workshop_update(request, pk):
    workshop = get_object_or_404(Workshop, pk=pk)
    if workshop.created_by != request.user and not request.user.is_staff:
        messages.error(request, 'You do not have permission to edit this workshop.')
        return redirect('workshop_detail', pk=workshop.pk)

    if request.method == 'POST':
        form = WorkshopForm(request.POST, instance=workshop)
        if form.is_valid():
            form.save()
            messages.success(request, f'Workshop "{workshop.title}" updated successfully.')
            return redirect('workshop_detail', pk=workshop.pk)
    else:
        form = WorkshopForm(instance=workshop)

    return render(
        request,
        'workshops/workshop_form.html',
        {'form': form, 'workshop': workshop, 'page_title': 'Edit Workshop', 'submit_label': 'Save Changes'},
    )


@login_required
def workshop_delete(request, pk):
    workshop = get_object_or_404(Workshop, pk=pk)
    if workshop.created_by != request.user and not request.user.is_staff:
        messages.error(request, 'You do not have permission to delete this workshop.')
        return redirect('workshop_detail', pk=workshop.pk)

    if request.method == 'POST':
        title = workshop.title
        workshop.delete()
        messages.success(request, f'Workshop "{title}" deleted.')
        return redirect('workshop_list')

    return render(request, 'workshops/workshop_confirm_delete.html', {'workshop': workshop})


@login_required
@require_POST
def workshop_toggle_registration(request, pk):
    workshop = get_object_or_404(Workshop, pk=pk)
    if workshop.attendees.filter(pk=request.user.pk).exists():
        workshop.attendees.remove(request.user)
        messages.info(request, f'You have unregistered from "{workshop.title}".')
    elif not workshop.is_upcoming:
        messages.error(request, 'Cannot register for a past workshop.')
    elif workshop.is_full:
        messages.error(request, 'This workshop is already full.')
    else:
        workshop.attendees.add(request.user)
        messages.success(request, f'You are registered for "{workshop.title}".')
    return redirect('workshop_detail', pk=workshop.pk)


def proposal_create(request):
    if request.method == 'POST':
        form = WorkshopProposalForm(request.POST)
        if form.is_valid():
            proposal = form.save()
            messages.success(
                request,
                f'Thank you! Your proposal "{proposal.topic}" has been submitted for review.',
            )
            return redirect('workshop_list')
    else:
        form = WorkshopProposalForm()

    return render(request, 'workshops/proposal_form.html', {'form': form})


def signup_view(request):
    if request.user.is_authenticated:
        return redirect('workshop_list')

    if request.method == 'POST':
        form = SignUpForm(request.POST)
        if form.is_valid():
            user = form.save()
            login(request, user)
            messages.success(request, f'Welcome to the Campus Workshop Portal, {user.username}!')
            return redirect('workshop_list')
    else:
        form = SignUpForm()

    return render(request, 'workshops/signup.html', {'form': form})


def logout_view(request):
    logout(request)
    messages.info(request, 'You have been logged out.')
    return redirect('workshop_list')


@login_required
@never_cache
def profile_view(request):
    profile, _ = Profile.objects.get_or_create(user=request.user)
    old_avatar_name = profile.avatar.name if profile.avatar else None

    if request.method == 'POST':
        user_form = UserUpdateForm(request.POST, instance=request.user)
        profile_form = ProfileUpdateForm(request.POST, request.FILES, instance=profile)
        if user_form.is_valid() and profile_form.is_valid():
            user_form.save()
            updated_profile = profile_form.save()
            if 'avatar' in request.FILES and old_avatar_name and old_avatar_name != updated_profile.avatar.name:
                old_storage = updated_profile.avatar.storage
                if old_storage.exists(old_avatar_name):
                    old_storage.delete(old_avatar_name)
            messages.success(request, 'Your profile has been updated.')
            return redirect('profile')
    else:
        user_form = UserUpdateForm(instance=request.user)
        profile_form = ProfileUpdateForm(instance=profile)

    return render(
        request,
        'workshops/profile.html',
        {'user_form': user_form, 'profile_form': profile_form, 'profile': profile},
    )
