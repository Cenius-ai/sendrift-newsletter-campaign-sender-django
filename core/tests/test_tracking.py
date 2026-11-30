"""Open/click tracking: every state change is a CSRF-protected POST.

The 1x1 pixel URL is a pure GET asset — it always returns the GIF and never writes — while
recording an open or a click happens through explicit POSTs scoped to the owning operator.
"""
from datetime import timedelta

from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from core.models import CampaignRecipient, CampaignStatus

from .factories import (
    make_campaign,
    make_list,
    make_recipient,
    make_subscriber,
    make_template,
    make_user,
)


class TrackingTests(TestCase):
    def setUp(self):
        self.user = make_user(email="owner@example.com", username="owner")
        self.subscriber_list = make_list(self.user)
        self.template = make_template(self.user)
        self.campaign = make_campaign(
            self.user,
            self.subscriber_list,
            self.template,
            status=CampaignStatus.SENT,
            sent_at=timezone.now() - timedelta(hours=3),
        )
        subscriber = make_subscriber(self.subscriber_list, email="ada@example.com")
        self.recipient = make_recipient(
            self.campaign, subscriber, sent_at=timezone.now() - timedelta(hours=3)
        )
        self.client.force_login(self.user)

    # --- the pixel is a read ------------------------------------------------
    def test_open_pixel_returns_a_gif_without_recording_anything(self):
        response = self.client.get(reverse("track_open", args=[self.recipient.token]))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["Content-Type"], "image/gif")
        self.assertTrue(response.content.startswith(b"GIF89a"))
        self.recipient.refresh_from_db()
        self.assertIsNone(self.recipient.opened_at)

    def test_open_pixel_is_public_and_safe_for_unknown_tokens(self):
        self.client.logout()
        response = self.client.get(
            reverse("track_open", args=["00000000-0000-0000-0000-000000000000"])
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["Content-Type"], "image/gif")

    # --- recording an open is a POST ---------------------------------------
    def test_posting_an_open_stamps_the_first_open_once(self):
        url = reverse("track_open_record", args=[self.recipient.token])
        response = self.client.post(url)
        self.assertRedirects(
            response,
            reverse("campaign_message", args=[self.campaign.pk, self.recipient.pk]),
            fetch_redirect_response=False,
        )
        self.recipient.refresh_from_db()
        first = self.recipient.opened_at
        self.assertIsNotNone(first)

        self.client.post(url)
        self.recipient.refresh_from_db()
        self.assertEqual(self.recipient.opened_at, first)

    def test_get_on_the_recording_endpoint_is_not_allowed(self):
        response = self.client.get(
            reverse("track_open_record", args=[self.recipient.token])
        )
        self.assertEqual(response.status_code, 405)
        self.recipient.refresh_from_db()
        self.assertIsNone(self.recipient.opened_at)

    def test_recording_an_open_requires_authentication(self):
        self.client.logout()
        response = self.client.post(
            reverse("track_open_record", args=[self.recipient.token])
        )
        self.assertEqual(response.status_code, 302)
        self.assertIn(reverse("login_view"), response["Location"])
        self.recipient.refresh_from_db()
        self.assertIsNone(self.recipient.opened_at)

    # --- recording a click is a POST ---------------------------------------
    def test_posting_a_click_records_it_and_redirects_to_the_campaign(self):
        response = self.client.post(reverse("track_click", args=[self.recipient.token]))
        self.assertRedirects(
            response, self.campaign.get_absolute_url(), fetch_redirect_response=False
        )
        self.recipient.refresh_from_db()
        self.assertIsNotNone(self.recipient.clicked_at)
        # A click implies an open.
        self.assertIsNotNone(self.recipient.opened_at)

        first = self.recipient.clicked_at
        self.client.post(reverse("track_click", args=[self.recipient.token]))
        self.recipient.refresh_from_db()
        self.assertEqual(self.recipient.clicked_at, first)

    def test_get_on_the_click_endpoint_is_not_allowed(self):
        response = self.client.get(reverse("track_click", args=[self.recipient.token]))
        self.assertEqual(response.status_code, 405)
        self.recipient.refresh_from_db()
        self.assertIsNone(self.recipient.clicked_at)

    def test_unknown_token_post_is_a_404(self):
        response = self.client.post(
            reverse("track_click", args=["00000000-0000-0000-0000-000000000000"])
        )
        self.assertEqual(response.status_code, 404)

    # --- counters -----------------------------------------------------------
    def test_counters_aggregate_from_recipient_rows(self):
        make_recipient(
            self.campaign,
            make_subscriber(self.subscriber_list, email="reg@example.com"),
            opened=True,
        )
        make_recipient(
            self.campaign,
            make_subscriber(self.subscriber_list, email="hana@example.com"),
            opened=True,
            clicked=True,
        )
        self.client.post(reverse("track_open_record", args=[self.recipient.token]))

        response = self.client.get(self.campaign.get_absolute_url())
        stats = response.context["stats"]
        self.assertEqual(stats["sent"], 3)
        self.assertEqual(stats["opened"], 3)
        self.assertEqual(stats["clicked"], 1)
        self.assertEqual(stats["open_rate"], 100.0)
        self.assertAlmostEqual(stats["click_rate"], 33.3, places=1)
        self.assertContains(response, "Opened")

    # --- the simulated inbox ------------------------------------------------
    def test_message_view_renders_merge_tags_pixel_and_post_forms(self):
        response = self.client.get(
            reverse("campaign_message", args=[self.campaign.pk, self.recipient.pk])
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Ada")
        # The pixel is a pure asset request.
        self.assertContains(response, reverse("track_open", args=[self.recipient.token]))
        # Both state changes are POST forms carrying a CSRF token.
        self.assertContains(response, reverse("track_open_record", args=[self.recipient.token]))
        self.assertContains(response, reverse("track_click", args=[self.recipient.token]))
        self.assertContains(response, 'name="csrfmiddlewaretoken"')

    def test_message_view_rejects_a_foreign_recipient(self):
        other = make_user(email="other@example.com", username="other")
        other_list = make_list(other, name="Their list")
        other_template = make_template(other, name="Their template")
        other_campaign = make_campaign(other, other_list, other_template, name="Theirs")
        other_subscriber = make_subscriber(other_list, email="theirs@example.com")
        foreign = CampaignRecipient.objects.create(
            campaign=other_campaign,
            subscriber=other_subscriber,
            email_snapshot=other_subscriber.email,
        )
        response = self.client.get(
            reverse("campaign_message", args=[self.campaign.pk, foreign.pk])
        )
        self.assertEqual(response.status_code, 404)
