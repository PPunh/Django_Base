# coding=utf-8
from django.contrib.auth import get_user_model
from django.contrib.auth.models import AnonymousUser
from django.core.cache import cache
from django.template.loader import render_to_string
from django.test import RequestFactory, TestCase
from django.urls import reverse

from .context_processors import theme_context
from .models import Profile

User = get_user_model()


class ThemeTestCase(TestCase):
    def setUp(self):
        cache.clear()
        self.factory = RequestFactory()
        self.user = User.objects.create_user(
            email='theme_tester@example.com',
            password='secret12345',
        )
        self.profile = self.user.profile
        self.profile.theme_color = Profile.THEME_DARK
        self.profile.save(update_fields=['theme_color'])

    def test_profile_has_only_blue_and_dark_choices(self):
        choices = [value for value, _label in Profile.COLOR_CHOICES]
        self.assertEqual(choices, [Profile.THEME_BLUE, Profile.THEME_DARK])

    def test_authenticated_user_uses_profile_theme(self):
        request = self.factory.get('/')
        request.user = self.user
        request.session = {}

        context = theme_context(request)

        self.assertEqual(context['theme_color'], Profile.THEME_DARK)
        self.assertEqual(context['theme_name'], 'dark')

    def test_guest_uses_session_theme(self):
        request = self.factory.get('/')
        request.user = AnonymousUser()
        request.session = {'theme_color': Profile.THEME_DARK}

        context = theme_context(request)

        self.assertEqual(context['theme_color'], Profile.THEME_DARK)
        self.assertEqual(context['theme_name'], 'dark')

    def test_invalid_theme_falls_back_to_blue(self):
        request = self.factory.get('/')
        request.user = AnonymousUser()
        request.session = {'theme_color': 'w3-theme-red.css'}

        context = theme_context(request)

        self.assertEqual(context['theme_color'], Profile.THEME_BLUE)
        self.assertEqual(context['theme_name'], 'blue')

    def test_set_theme_updates_guest_session_and_rejects_unsafe_next(self):
        response = self.client.post(
            reverse('users:set_theme'),
            {
                'theme': Profile.THEME_DARK,
                'next': 'https://evil.example/phishing',
            },
        )

        self.assertRedirects(
            response,
            reverse('users:login'),
            fetch_redirect_response=False,
        )
        self.assertEqual(self.client.session['theme_color'], Profile.THEME_DARK)

    def test_set_theme_updates_authenticated_profile(self):
        self.client.force_login(self.user)

        response = self.client.post(
            reverse('users:set_theme'),
            {
                'theme': Profile.THEME_BLUE,
                'next': reverse('users:home'),
            },
        )

        self.assertRedirects(
            response,
            reverse('users:home'),
            fetch_redirect_response=False,
        )
        self.assertEqual(self.client.session['theme_color'], Profile.THEME_BLUE)
        self.profile.refresh_from_db()
        self.assertEqual(self.profile.theme_color, Profile.THEME_BLUE)

    def test_set_theme_ignores_invalid_theme_and_rejects_get(self):
        url = reverse('users:set_theme')

        response = self.client.post(url, {'theme': 'w3-theme-red.css'})
        self.assertRedirects(
            response,
            reverse('users:login'),
            fetch_redirect_response=False,
        )
        self.assertNotIn('theme_color', self.client.session)

        self.assertEqual(self.client.get(url).status_code, 405)

    def test_theme_switcher_renders_toggle_to_opposite_theme(self):
        request = self.factory.get('/')
        request.user = AnonymousUser()
        request.session = {'theme_color': Profile.THEME_DARK}

        html = render_to_string(
            'components/theme_switcher.html',
            {'theme_name': 'dark'},
            request=request,
        )

        self.assertIn('role="switch"', html)
        self.assertIn('aria-checked="true"', html)
        self.assertIn('value="w3-theme-blue.css"', html)
        self.assertIn(reverse('users:set_theme'), html)

    def test_home_page_renders_default_blue_theme(self):
        response = self.client.get(reverse('users:home'))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'data-theme="blue"')
        self.assertContains(response, 'w3-theme-blue.css')
        self.assertContains(response, 'custom.css')

    def test_home_page_renders_profile_dark_theme(self):
        self.client.force_login(self.user)

        response = self.client.get(reverse('users:home'))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'data-theme="dark"')
        self.assertContains(response, 'w3-theme-dark.css')
        self.assertContains(response, reverse('users:set_theme'))


class EmailOnlyAuthTestCase(TestCase):
    def setUp(self):
        cache.clear()

    def test_login_page_uses_email_only(self):
        User.objects.create_superuser(
            email='siteadmin@example.com',
            password='secret12345',
        )
        response = self.client.get(reverse('users:login'))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'name="email"')
        self.assertContains(response, 'type="email"')
        self.assertNotContains(response, 'name="username"')
        self.assertNotContains(response, 'Phone')

    def test_login_with_email_and_password(self):
        user = User.objects.create_user(
            email='member@example.com',
            password='secret12345',
        )

        response = self.client.post(
            reverse('users:login'),
            {'email': 'member@example.com', 'password': 'secret12345'},
        )

        self.assertRedirects(
            response,
            reverse('users:home'),
            fetch_redirect_response=False,
        )
        self.assertEqual(int(self.client.session['_auth_user_id']), user.pk)

    def test_login_is_case_insensitive_for_email(self):
        User.objects.create_user(
            email='member@example.com',
            password='secret12345',
        )

        response = self.client.post(
            reverse('users:login'),
            {'email': 'MEMBER@example.com', 'password': 'secret12345'},
        )

        self.assertRedirects(
            response,
            reverse('users:home'),
            fetch_redirect_response=False,
        )

    def test_suspended_user_cannot_login(self):
        User.objects.create_user(
            email='suspended@example.com',
            password='secret12345',
            status=User.Status.SUSPENDED,
        )

        response = self.client.post(
            reverse('users:login'),
            {'email': 'suspended@example.com', 'password': 'secret12345'},
        )

        self.assertEqual(response.status_code, 200)
        self.assertNotIn('_auth_user_id', self.client.session)

    def test_create_first_superuser_with_email_only(self):
        response = self.client.post(
            reverse('users:create_super'),
            {
                'email': 'admin@example.com',
                'password1': 'VerySecret12345',
                'password2': 'VerySecret12345',
            },
        )

        self.assertRedirects(
            response,
            reverse('users:login'),
            fetch_redirect_response=False,
        )
        superuser = User.objects.get(email='admin@example.com')
        self.assertTrue(superuser.is_superuser)
        self.assertTrue(superuser.is_staff)
        self.assertTrue(superuser.is_active)
        self.assertEqual(superuser.role, User.Role.ADMIN)
        self.assertEqual(superuser.status, User.Status.ACTIVE)

    def test_createsuperuser_template_has_no_username_or_phone(self):
        response = self.client.get(reverse('users:create_super'))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'name="email"')
        self.assertNotContains(response, 'name="username"')
        self.assertNotContains(response, 'Username')
        self.assertNotContains(response, 'Phone')
