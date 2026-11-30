"""Sign-in, sign-up, sign-out and the login-required guard."""
from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from .factories import PASSWORD, make_user


class LoginTests(TestCase):
    def setUp(self):
        self.user = make_user(email="operator@example.com", username="operator")

    def test_login_page_shows_demo_credentials_and_signup_link(self):
        response = self.client.get(reverse("login_view"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Demo: cenius@cenius.ai / cenius")
        self.assertContains(response, reverse("signup_view"))
        self.assertContains(response, 'autocomplete="username"')
        self.assertContains(response, 'autocomplete="current-password"')

    def test_protected_route_redirects_anonymous_to_login(self):
        response = self.client.get(reverse("list_index"))
        self.assertEqual(response.status_code, 302)
        self.assertIn(reverse("login_view"), response["Location"])
        self.assertIn("next=", response["Location"])

    def test_wrong_password_uses_one_non_enumerating_message(self):
        response = self.client.post(
            reverse("login_view"),
            {"identifier": "operator@example.com", "password": "wrong-password"},
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(
            response,
            "Those credentials were not accepted. Check your email and password",
        )
        # The typed identifier is preserved.
        self.assertContains(response, 'value="operator@example.com"')
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_unknown_email_gets_the_same_message(self):
        response = self.client.post(
            reverse("login_view"),
            {"identifier": "nobody@example.com", "password": "wrong-password"},
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(
            response,
            "Those credentials were not accepted. Check your email and password",
        )

    def test_login_with_email_redirects_to_dashboard(self):
        response = self.client.post(
            reverse("login_view"),
            {"identifier": "operator@example.com", "password": PASSWORD},
        )
        self.assertRedirects(response, reverse("dashboard"), fetch_redirect_response=False)

    def test_login_with_username_also_works(self):
        response = self.client.post(
            reverse("login_view"),
            {"identifier": "operator", "password": PASSWORD},
        )
        self.assertRedirects(response, reverse("dashboard"), fetch_redirect_response=False)

    def test_next_parameter_is_honoured_after_login(self):
        url = reverse("login_view") + "?next=" + reverse("list_index")
        response = self.client.post(
            url, {"identifier": "operator@example.com", "password": PASSWORD}
        )
        self.assertRedirects(response, reverse("list_index"), fetch_redirect_response=False)

    def test_external_next_is_ignored(self):
        response = self.client.post(
            reverse("login_view") + "?next=https://evil.example/steal",
            {"identifier": "operator@example.com", "password": PASSWORD},
        )
        self.assertRedirects(response, reverse("dashboard"), fetch_redirect_response=False)

    def test_logout_ends_the_session(self):
        self.client.force_login(self.user)
        response = self.client.post(reverse("logout_view"))
        self.assertRedirects(response, reverse("login_view"), fetch_redirect_response=False)
        response = self.client.get(reverse("dashboard"))
        self.assertEqual(response.status_code, 302)
        self.assertIn(reverse("login_view"), response["Location"])

    def test_logout_requires_post(self):
        self.client.force_login(self.user)
        response = self.client.get(reverse("logout_view"))
        self.assertEqual(response.status_code, 405)


class SignupTests(TestCase):
    def test_signup_creates_and_signs_in_the_operator(self):
        response = self.client.post(
            reverse("signup_view"),
            {
                "email": "new.operator@example.com",
                "password": "fieldnotes2024",
                "password_confirm": "fieldnotes2024",
            },
        )
        self.assertRedirects(response, reverse("dashboard"), fetch_redirect_response=False)
        user = get_user_model().objects.get(email="new.operator@example.com")
        self.assertTrue(user.check_password("fieldnotes2024"))
        self.assertNotEqual(user.password, "fieldnotes2024")

    def test_signup_rejects_duplicate_email_and_keeps_values(self):
        make_user(email="taken@example.com")
        response = self.client.post(
            reverse("signup_view"),
            {
                "email": "taken@example.com",
                "password": "fieldnotes2024",
                "password_confirm": "fieldnotes2024",
            },
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "An account with that email already exists")
        self.assertContains(response, 'value="taken@example.com"')

    def test_signup_rejects_mismatched_confirmation(self):
        response = self.client.post(
            reverse("signup_view"),
            {
                "email": "mismatch@example.com",
                "password": "fieldnotes2024",
                "password_confirm": "fieldnotes2025",
            },
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "The two passwords do not match.")
        self.assertFalse(
            get_user_model().objects.filter(email="mismatch@example.com").exists()
        )
