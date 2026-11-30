import os
from decimal import Decimal

from django.contrib.auth.models import User
from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator
from django.db import models
from django.db.models.signals import post_save
from django.dispatch import receiver
from django.templatetags.static import static
from django.utils import timezone


ALLOWED_IMAGE_EXTENSIONS = {'.jpg', '.jpeg', '.png', '.webp'}
MAX_AVATAR_SIZE_BYTES = 2 * 1024 * 1024  # 2 MB


def validate_avatar_file(value):
    """Validate profile image extension and max file size (2MB)."""
    if not value:
        return
    ext = os.path.splitext(value.name)[1].lower()
    if ext not in ALLOWED_IMAGE_EXTENSIONS:
        raise ValidationError(
            'Unsupported file format. Allowed formats: .jpg, .jpeg, .png, .webp.'
        )
    if value.size > MAX_AVATAR_SIZE_BYTES:
        raise ValidationError(
            'Profile picture must not exceed 2 MB.'
        )


def validate_not_past_date(value):
    """Ensure the chosen date is today or in the future."""
    if value and value < timezone.localdate():
        raise ValidationError('Date cannot be in the past.')


def validate_positive_hours(value):
    """Ensure duration_hours is strictly greater than zero."""
    if value is not None and value <= Decimal('0'):
        raise ValidationError('Duration must be greater than 0 hours.')


class Profile(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='profile')
    avatar = models.ImageField(
        upload_to='profiles/',
        blank=True,
        null=True,
        validators=[validate_avatar_file],
    )

    def __str__(self):
        return f'{self.user.username} Profile'

    @property
    def avatar_url(self):
        if self.avatar and hasattr(self.avatar, 'url'):
            return self.avatar.url
        return static('img/default-avatar.svg')


@receiver(post_save, sender=User)
def create_or_save_user_profile(sender, instance, created, **kwargs):
    if created:
        Profile.objects.create(user=instance)
    else:
        Profile.objects.get_or_create(user=instance)


class Workshop(models.Model):
    title = models.CharField(max_length=200)
    speaker_name = models.CharField(max_length=120)
    speaker_email = models.EmailField()
    session_date = models.DateField(validators=[validate_not_past_date])
    duration_hours = models.DecimalField(
        max_digits=4,
        decimal_places=1,
        validators=[validate_positive_hours],
    )
    venue = models.CharField(max_length=200)
    seat_limit = models.PositiveIntegerField(
        validators=[MinValueValidator(1, message='Seat limit must be greater than 0.')]
    )
    description = models.TextField()
    created_by = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name='workshops',
    )
    attendees = models.ManyToManyField(
        User,
        related_name='registered_workshops',
        blank=True,
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['session_date', 'title']

    def __str__(self):
        return self.title

    @property
    def is_upcoming(self):
        return self.session_date >= timezone.localdate()

    @property
    def seats_taken(self):
        return self.attendees.count()

    @property
    def seats_remaining(self):
        return max(0, self.seat_limit - self.seats_taken)

    @property
    def is_full(self):
        return self.seats_taken >= self.seat_limit


class WorkshopProposal(models.Model):
    topic = models.CharField(max_length=200)
    proposed_speaker = models.CharField(max_length=120)
    email = models.EmailField()
    preferred_date = models.DateField(validators=[validate_not_past_date])
    duration_hours = models.DecimalField(
        max_digits=4,
        decimal_places=1,
        validators=[validate_positive_hours],
    )
    abstract = models.TextField()
    submitted_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-submitted_at']

    def __str__(self):
        return f'{self.topic} ({self.proposed_speaker})'
