"""Security floor: headers, CSRF, ownership isolation and safe rendering."""
from django.test import Client, TestCase
from django.urls import reverse

from core.models import Subscriber

from .factories import make_list, make_subscriber, make_user


class HeaderTests(TestCase):
    def test_html_responses_carry_security_headers(self):
        response = self.client.get(reverse("login_view"))
        self.assertEqual(response["X-Content-Type-Options"], "nosniff")
        self.assertEqual(response["X-Frame-Options"], "DENY")
        self.assertEqual(response["Referrer-Policy"], "strict-origin-when-cross-origin")
        csp = response["Content-Security-Policy"]
        self.assertIn("default-src 'self'", csp)
        self.assertIn("script-src 'self'", csp)
        self.assertNotIn("unsafe-inline", csp.split("script-src")[1].split(";")[0])

    def test_pages_ship_no_inline_scripts_or_styles(self):
        user = make_user(email="owner@example.com", username="owner")
        self.client.force_login(user)
        for reverse_name in ("dashboard", "list_index", "campaign_index"):
            body = self.client.get(reverse(reverse_name)).content.decode()
            with self.subTest(route=reverse_name):
                self.assertNotIn("<script>", body)
                self.assertNotIn(" onclick=", body)
                self.assertNotIn(" style=", body)

    def test_session_cookie_is_not_secure_over_http(self):
        user = make_user(email="owner@example.com", username="owner")
        response = self.client.post(
            reverse("login_view"),
            {"identifier": "owner@example.com", "password": "password123"},
        )
        cookie = response.cookies.get("sessionid")
        self.assertIsNotNone(cookie)
        self.assertFalse(cookie["secure"])


class CsrfTests(TestCase):
    def test_state_changing_post_without_csrf_token_is_rejected(self):
        client = Client(enforce_csrf_checks=True)
        user = make_user(email="owner@example.com", username="owner")
        client.force_login(user)
        response = client.post(reverse("list_index"), {"name": "Injected list"})
        self.assertEqual(response.status_code, 403)

    def test_post_with_csrf_token_succeeds(self):
        client = Client(enforce_csrf_checks=True)
        user = make_user(email="owner@example.com", username="owner")
        client.force_login(user)
        client.get(reverse("list_index"))  # sets the CSRF cookie
        token = client.cookies["csrftoken"].value
        response = client.post(
            reverse("list_index"),
            {"name": "Real list", "csrfmiddlewaretoken": token},
            HTTP_REFERER=reverse("list_index"),
        )
        self.assertEqual(response.status_code, 302)


class OwnershipTests(TestCase):
    def setUp(self):
        self.owner = make_user(email="owner@example.com", username="owner")
        self.intruder = make_user(email="intruder@example.com", username="intruder")
        self.list = make_list(self.owner, name="Owner list")
        self.subscriber = make_subscriber(self.list, email="private@example.com")
        self.client.force_login(self.intruder)

    def test_intruder_cannot_read_or_write_owned_rows(self):
        cases = [
            ("get", reverse("list_detail", args=[self.list.pk])),
            ("get", reverse("list_edit", args=[self.list.pk])),
            ("get", reverse("list_delete", args=[self.list.pk])),
            ("post", reverse("subscriber_create", args=[self.list.pk])),
            ("get", reverse("subscriber_edit", args=[self.subscriber.pk])),
            ("post", reverse("subscriber_delete", args=[self.subscriber.pk])),
        ]
        for method, url in cases:
            with self.subTest(url=url):
                response = getattr(self.client, method)(url, {})
                self.assertEqual(response.status_code, 404)
        self.assertTrue(Subscriber.objects.filter(pk=self.subscriber.pk).exists())

    def test_every_operator_route_requires_authentication(self):
        self.client.logout()
        routes = [
            reverse("dashboard"),
            reverse("list_index"),
            reverse("template_index"),
            reverse("template_new"),
            reverse("campaign_index"),
            reverse("campaign_new"),
            reverse("queue_index"),
        ]
        for url in routes:
            with self.subTest(url=url):
                response = self.client.get(url)
                self.assertEqual(response.status_code, 302)
                self.assertIn(reverse("login_view"), response["Location"])

    def test_public_routes_do_not_require_authentication(self):
        self.client.logout()
        for url in (reverse("login_view"), reverse("signup_view")):
            with self.subTest(url=url):
                self.assertEqual(self.client.get(url).status_code, 200)


class SafeRenderingTests(TestCase):
    def test_subscriber_names_are_escaped(self):
        user = make_user(email="owner@example.com", username="owner")
        self.client.force_login(user)
        subscriber_list = make_list(user)
        make_subscriber(
            subscriber_list,
            email="xss@example.com",
            name='<img src=x onerror="alert(1)">',
        )
        response = self.client.get(subscriber_list.get_absolute_url())
        self.assertNotContains(response, '<img src=x onerror="alert(1)">')
        self.assertContains(response, "&lt;img src=x onerror=")
