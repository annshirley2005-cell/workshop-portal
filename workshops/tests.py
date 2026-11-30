import io
from datetime import timedelta

from django.contrib.auth.models import User
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone
from PIL import Image

from .models import Profile, Workshop, WorkshopProposal


def make_test_image(name='avatar.png', fmt='PNG', size=(50, 50)):
    buf = io.BytesIO()
    Image.new('RGB', size, color='blue').save(buf, format=fmt)
    buf.seek(0)
    return SimpleUploadedFile(name, buf.read(), content_type=f'image/{fmt.lower()}')


class WorkshopPortalTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            username='alice',
            email='alice@campus.edu',
            password='StrongPassword123!',
        )
        self.today = timezone.localdate()

    def test_profile_created_and_fallback_avatar(self):
        profile = Profile.objects.get(user=self.user)
        self.assertIn('default-avatar.svg', profile.avatar_url)

    def test_profile_avatar_validation_extension_and_size(self):
        self.client.login(username='alice', password='StrongPassword123!')

        # Invalid extension (.gif) with real image bytes
        bad_ext = make_test_image('bad.gif', 'GIF')
        res = self.client.post(
            reverse('profile'),
            {'first_name': 'Alice', 'last_name': '', 'email': 'alice@campus.edu', 'avatar': bad_ext},
        )
        self.assertEqual(res.status_code, 200)
        self.assertContains(res, 'Unsupported file format')

        # Oversized (>2MB) valid image
        big_img = make_test_image('big.png', 'PNG', size=(2000, 2000))
        # Pad PNG bytes with trailing data to exceed 2MB while remaining a valid PNG for Pillow
        big_bytes = big_img.read() + (b'\x00' * (2 * 1024 * 1024))
        oversized = SimpleUploadedFile('big.png', big_bytes, content_type='image/png')
        res = self.client.post(
            reverse('profile'),
            {'first_name': 'Alice', 'last_name': '', 'email': 'alice@campus.edu', 'avatar': oversized},
        )
        self.assertEqual(res.status_code, 200)
        self.assertContains(res, 'must not exceed 2 MB')

        # Valid PNG upload
        good_img = make_test_image('valid.png', 'PNG')
        res = self.client.post(
            reverse('profile'),
            {'first_name': 'Alice', 'last_name': '', 'email': 'alice@campus.edu', 'avatar': good_img},
            follow=True,
        )
        self.assertEqual(res.status_code, 200)
        self.user.profile.refresh_from_db()
        self.assertTrue(bool(self.user.profile.avatar))
        # Clean up uploaded test file
        self.user.profile.avatar.delete(save=True)

    def test_workshop_crud_and_validations(self):
        self.client.login(username='alice', password='StrongPassword123!')

        # Past date, 0 seats, 0 duration should fail
        res = self.client.post(
            reverse('workshop_create'),
            {
                'title': 'Bad Workshop',
                'speaker_name': 'Bob',
                'speaker_email': 'not-an-email',
                'session_date': (self.today - timedelta(days=1)).isoformat(),
                'duration_hours': '0',
                'venue': 'Hall A',
                'seat_limit': '0',
                'description': 'Test',
            },
        )
        self.assertEqual(res.status_code, 200)
        self.assertContains(res, 'Date cannot be in the past.')
        self.assertContains(res, 'Duration must be greater than 0 hours.')
        self.assertContains(res, 'Seat limit must be greater than 0.')

        # Valid create
        res = self.client.post(
            reverse('workshop_create'),
            {
                'title': 'Django Bootcamp',
                'speaker_name': 'Bob',
                'speaker_email': 'bob@campus.edu',
                'session_date': (self.today + timedelta(days=5)).isoformat(),
                'duration_hours': '2.5',
                'venue': 'Hall A',
                'seat_limit': '20',
                'description': 'Learn Django.',
            },
            follow=True,
        )
        self.assertEqual(res.status_code, 200)
        self.assertContains(res, 'Django Bootcamp')
        self.assertContains(res, 'Upcoming')
        self.assertContains(res, 'Seats Available')

        workshop = Workshop.objects.get(title='Django Bootcamp')

        # Update
        res = self.client.post(
            reverse('workshop_update', args=[workshop.pk]),
            {
                'title': 'Django Bootcamp Updated',
                'speaker_name': 'Bob',
                'speaker_email': 'bob@campus.edu',
                'session_date': (self.today + timedelta(days=5)).isoformat(),
                'duration_hours': '3.0',
                'venue': 'Hall B',
                'seat_limit': '1',
                'description': 'Updated desc.',
            },
            follow=True,
        )
        self.assertContains(res, 'Django Bootcamp Updated')

        # Register -> Full badge
        res = self.client.post(reverse('workshop_toggle_registration', args=[workshop.pk]), follow=True)
        self.assertContains(res, 'Full')

        # Delete
        res = self.client.post(reverse('workshop_delete', args=[workshop.pk]), follow=True)
        self.assertEqual(res.status_code, 200)
        self.assertFalse(Workshop.objects.filter(pk=workshop.pk).exists())

    def test_pagination_and_edge_cases(self):
        for i in range(7):
            Workshop.objects.create(
                title=f'Workshop {i + 1}',
                speaker_name='Speaker',
                speaker_email='speaker@campus.edu',
                session_date=self.today + timedelta(days=i + 1),
                duration_hours=2,
                venue='Room 101',
                seat_limit=10,
                description='Desc',
                created_by=self.user,
            )

        res1 = self.client.get(reverse('workshop_list'))
        self.assertEqual(res1.status_code, 200)
        self.assertEqual(len(res1.context['page_obj']), 5)

        res2 = self.client.get(reverse('workshop_list') + '?page=2')
        self.assertEqual(res2.status_code, 200)
        self.assertEqual(len(res2.context['page_obj']), 2)

        # Invalid & out-of-range page params
        res_nan = self.client.get(reverse('workshop_list') + '?page=abc')
        self.assertEqual(res_nan.status_code, 200)
        self.assertEqual(res_nan.context['page_obj'].number, 1)

        res_oob = self.client.get(reverse('workshop_list') + '?page=999')
        self.assertEqual(res_oob.status_code, 200)
        self.assertEqual(res_oob.context['page_obj'].number, 2)

    def test_workshop_proposal_validation(self):
        res = self.client.post(
            reverse('proposal_create'),
            {
                'topic': 'ML on Campus',
                'proposed_speaker': 'Carol',
                'email': 'carol@campus.edu',
                'preferred_date': (self.today + timedelta(days=10)).isoformat(),
                'duration_hours': '1.5',
                'abstract': 'Intro to ML.',
            },
            follow=True,
        )
        self.assertEqual(res.status_code, 200)
        self.assertTrue(WorkshopProposal.objects.filter(topic='ML on Campus').exists())
