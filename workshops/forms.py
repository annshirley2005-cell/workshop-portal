from django import forms
from django.contrib.auth.forms import UserCreationForm
from django.contrib.auth.models import User
from django.utils import timezone

from .models import (
    Profile,
    Workshop,
    WorkshopProposal,
    validate_avatar_file,
    validate_not_past_date,
    validate_positive_hours,
)


class SignUpForm(UserCreationForm):
    email = forms.EmailField(required=True)
    first_name = forms.CharField(max_length=100, required=False)
    last_name = forms.CharField(max_length=100, required=False)

    class Meta:
        model = User
        fields = ('username', 'email', 'first_name', 'last_name', 'password1', 'password2')

    def clean_email(self):
        email = self.cleaned_data.get('email', '').strip()
        if User.objects.filter(email__iexact=email).exists():
            raise forms.ValidationError('An account with this email already exists.')
        return email


class UserUpdateForm(forms.ModelForm):
    email = forms.EmailField(required=True)

    class Meta:
        model = User
        fields = ('first_name', 'last_name', 'email')


class ProfileUpdateForm(forms.ModelForm):
    class Meta:
        model = Profile
        fields = ('avatar',)
        widgets = {
            'avatar': forms.FileInput(attrs={'accept': '.jpg,.jpeg,.png,.webp'}),
        }

    def clean_avatar(self):
        avatar = self.cleaned_data.get('avatar')
        if avatar:
            validate_avatar_file(avatar)
        return avatar


class WorkshopForm(forms.ModelForm):
    class Meta:
        model = Workshop
        fields = (
            'title',
            'speaker_name',
            'speaker_email',
            'session_date',
            'duration_hours',
            'venue',
            'seat_limit',
            'description',
        )
        widgets = {
            'title': forms.TextInput(attrs={'required': True, 'placeholder': 'e.g., Intro to Django & REST APIs'}),
            'speaker_name': forms.TextInput(attrs={'required': True, 'placeholder': 'Dr. Jane Doe'}),
            'speaker_email': forms.EmailInput(attrs={'required': True, 'placeholder': 'speaker@university.edu'}),
            'session_date': forms.DateInput(attrs={'type': 'date', 'required': True}),
            'duration_hours': forms.NumberInput(attrs={'required': True, 'min': '0.5', 'step': '0.5'}),
            'venue': forms.TextInput(attrs={'required': True, 'placeholder': 'Auditorium B / Room 204'}),
            'seat_limit': forms.NumberInput(attrs={'required': True, 'min': '1', 'step': '1'}),
            'description': forms.Textarea(attrs={'required': True, 'rows': 4, 'placeholder': 'Workshop agenda and prerequisites...'}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['session_date'].widget.attrs['min'] = timezone.localdate().isoformat()

    def clean_session_date(self):
        session_date = self.cleaned_data.get('session_date')
        validate_not_past_date(session_date)
        return session_date

    def clean_duration_hours(self):
        duration = self.cleaned_data.get('duration_hours')
        validate_positive_hours(duration)
        return duration

    def clean_seat_limit(self):
        seat_limit = self.cleaned_data.get('seat_limit')
        if seat_limit is not None and seat_limit <= 0:
            raise forms.ValidationError('Seat limit must be greater than 0.')
        return seat_limit


class WorkshopProposalForm(forms.ModelForm):
    class Meta:
        model = WorkshopProposal
        fields = (
            'topic',
            'proposed_speaker',
            'email',
            'preferred_date',
            'duration_hours',
            'abstract',
        )
        widgets = {
            'topic': forms.TextInput(attrs={'required': True, 'placeholder': 'Proposed workshop topic'}),
            'proposed_speaker': forms.TextInput(attrs={'required': True, 'placeholder': 'Your name or speaker name'}),
            'email': forms.EmailInput(attrs={'required': True, 'placeholder': 'contact@university.edu'}),
            'preferred_date': forms.DateInput(attrs={'type': 'date', 'required': True}),
            'duration_hours': forms.NumberInput(attrs={'required': True, 'min': '0.5', 'step': '0.5'}),
            'abstract': forms.Textarea(attrs={'required': True, 'rows': 4, 'placeholder': 'Describe the session outline and learning goals...'}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['preferred_date'].widget.attrs['min'] = timezone.localdate().isoformat()

    def clean_preferred_date(self):
        preferred_date = self.cleaned_data.get('preferred_date')
        validate_not_past_date(preferred_date)
        return preferred_date

    def clean_duration_hours(self):
        duration = self.cleaned_data.get('duration_hours')
        validate_positive_hours(duration)
        return duration
