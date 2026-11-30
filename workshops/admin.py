from django.contrib import admin

from .models import Profile, Workshop, WorkshopProposal


@admin.register(Profile)
class ProfileAdmin(admin.ModelAdmin):
    list_display = ('user', 'avatar')


@admin.register(Workshop)
class WorkshopAdmin(admin.ModelAdmin):
    list_display = ('title', 'speaker_name', 'session_date', 'venue', 'seat_limit', 'created_by')
    list_filter = ('session_date', 'venue')
    search_fields = ('title', 'speaker_name', 'venue')


@admin.register(WorkshopProposal)
class WorkshopProposalAdmin(admin.ModelAdmin):
    list_display = ('topic', 'proposed_speaker', 'email', 'preferred_date', 'duration_hours', 'submitted_at')
    search_fields = ('topic', 'proposed_speaker', 'email')
