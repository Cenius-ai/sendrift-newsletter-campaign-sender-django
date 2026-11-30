"""Double opt-in: the pending -> confirmed state machine.

The confirmation link opens an explicit confirmation page; the status only changes on the
CSRF-protected POST, so merely visiting a URL can never opt somebody in.
"""
from django.test import Client, TestCase
from django.urls import reverse
from django.utils import timezone

from core.models import Subscriber, SubscriberStatus

from .factories import make_list, make_subscriber, make_user


class ConfirmSubscriptionTests(TestCase):
    def setUp(self):
        self.user = make_user(email="owner@example.com", username="owner")
        self.subscriber_list = make_list(self.user)
        self.subscriber = make_subscriber(
            self.subscriber_list,
            email="june@example.com",
            name="June Park",
            status=SubscriberStatus.PENDING,
        )
        self.confirm_url = reverse(
            "confirm_subscription", args=[self.subscriber.confirm_token]
        )

    def test_pending_row_exposes_its_confirmation_link(self):
        self.client.force_login(self.user)
        response = self.client.get(self.subscriber_list.get_absolute_url())
        self.assertContains(response, self.subscriber.confirm_path())
        self.assertContains(response, "Pending")

    def test_get_renders_the_confirmation_card_without_changing_state(self):
        response = self.client.get(self.confirm_url)
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Confirm june@example.com?")
        self.assertContains(response, "Confirm subscription")
        self.assertContains(response, 'name="csrfmiddlewaretoken"')
        self.subscriber.refresh_from_db()
        self.assertEqual(self.subscriber.status, SubscriberStatus.PENDING)
        self.assertIsNone(self.subscriber.confirmed_at)

    def test_confirming_is_a_post_that_thanks_by_name(self):
        response = self.client.post(self.confirm_url)
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "You're confirmed, June Park")
        self.subscriber.refresh_from_db()
        self.assertEqual(self.subscriber.status, SubscriberStatus.CONFIRMED)
        self.assertIsNotNone(self.subscriber.confirmed_at)

    def test_second_visit_reports_already_confirmed_without_restamping(self):
        self.client.post(self.confirm_url)
        self.subscriber.refresh_from_db()
        first_stamp = self.subscriber.confirmed_at

        response = self.client.get(self.confirm_url)
        self.assertContains(response, "Already confirmed")
        self.subscriber.refresh_from_db()
        self.assertEqual(self.subscriber.confirmed_at, first_stamp)
        self.assertLessEqual(self.subscriber.confirmed_at, timezone.now())

        # A repeated POST is idempotent and does not re-stamp either.
        again = self.client.post(self.confirm_url)
        self.assertContains(again, "Already confirmed")
        self.subscriber.refresh_from_db()
        self.assertEqual(self.subscriber.confirmed_at, first_stamp)

    def test_post_without_csrf_token_is_rejected_and_changes_nothing(self):
        strict = Client(enforce_csrf_checks=True)
        response = strict.post(self.confirm_url)
        self.assertEqual(response.status_code, 403)
        self.subscriber.refresh_from_db()
        self.assertEqual(self.subscriber.status, SubscriberStatus.PENDING)

    def test_unknown_token_renders_a_friendly_invalid_page(self):
        response = self.client.get(
            reverse("confirm_subscription", args=["00000000-0000-0000-0000-000000000000"])
        )
        self.assertEqual(response.status_code, 404)
        self.assertContains(
            response,
            "That confirmation link doesn't match a subscriber",
            status_code=404,
        )

    def test_confirm_page_is_public(self):
        response = self.client.get(self.confirm_url)
        self.assertEqual(response.status_code, 200)

    def test_unsubscribe_page_marks_the_subscriber_on_post_only(self):
        self.subscriber.confirm()
        url = reverse("unsubscribe", args=[self.subscriber.confirm_token])

        page = self.client.get(url)
        self.assertEqual(page.status_code, 200)
        self.subscriber.refresh_from_db()
        self.assertEqual(self.subscriber.status, SubscriberStatus.CONFIRMED)

        response = self.client.post(url)
        self.assertEqual(response.status_code, 200)
        self.subscriber.refresh_from_db()
        self.assertEqual(self.subscriber.status, SubscriberStatus.UNSUBSCRIBED)
        self.assertContains(response, "You're off the list")

    def test_confirmed_subscribers_are_excluded_from_pending_count(self):
        self.client.post(self.confirm_url)
        self.client.force_login(self.user)
        response = self.client.get(self.subscriber_list.get_absolute_url())
        self.assertEqual(response.context["counts"]["pending"], 0)
        self.assertEqual(response.context["counts"]["confirmed"], 1)
