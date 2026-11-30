"""Dashboard summary: empty state and the populated seeded overview."""
from datetime import timedelta

from django.core.management import call_command
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from core.models import CampaignStatus

from .factories import make_campaign, make_list, make_recipient, make_subscriber, make_template, make_user


class DashboardEmptyStateTests(TestCase):
    def setUp(self):
        self.user = make_user(email="fresh@example.com", username="fresh")
        self.client.force_login(self.user)

    def test_empty_dashboard_invites_the_first_list(self):
        response = self.client.get(reverse("dashboard"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Create your first list")
        self.assertContains(response, reverse("list_index"))

    def test_root_requires_a_session(self):
        self.client.logout()
        response = self.client.get(reverse("dashboard"))
        self.assertEqual(response.status_code, 302)
        self.assertIn(reverse("login_view"), response["Location"])

    def test_health_endpoint_is_plain_and_fast(self):
        response = self.client.get(reverse("health"))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.content, b"ok")


class DashboardPopulatedTests(TestCase):
    def setUp(self):
        self.user = make_user(email="owner@example.com", username="owner")
        self.client.force_login(self.user)
        self.subscriber_list = make_list(self.user)
        self.template = make_template(self.user)
        make_subscriber(self.subscriber_list, email="ada@example.com")
        make_subscriber(self.subscriber_list, email="reg@example.com")
        make_subscriber(self.subscriber_list, email="june@example.com", status="pending")

        self.sent = make_campaign(
            self.user,
            self.subscriber_list,
            self.template,
            name="Sent issue",
            status=CampaignStatus.SENT,
            sent_at=timezone.now() - timedelta(days=3),
        )
        make_recipient(self.sent, self.subscriber_list.subscribers.first(), opened=True)
        self.scheduled = make_campaign(
            self.user,
            self.subscriber_list,
            self.template,
            name="Next issue",
        )
        self.scheduled.schedule(timezone.now() + timedelta(days=2))

    def test_dashboard_shows_counts_next_scheduled_and_recent_campaigns(self):
        response = self.client.get(reverse("dashboard"))
        self.assertEqual(response.status_code, 200)
        summary = response.context["summary"]
        self.assertEqual(summary["list_count"], 1)
        self.assertEqual(summary["subscriber_count"], 3)
        self.assertEqual(summary["confirmed_count"], 2)
        self.assertEqual(summary["pending_count"], 1)
        self.assertEqual(summary["next_scheduled"], self.scheduled)
        self.assertContains(response, "Next issue")
        self.assertContains(response, "Sent issue")

    def test_dashboard_engagement_totals_and_rates(self):
        response = self.client.get(reverse("dashboard"))
        engagement = response.context["engagement"]
        self.assertEqual(engagement["sent"], 1)
        self.assertEqual(engagement["opened"], 1)
        self.assertEqual(engagement["open_rate"], 100.0)

    def test_campaign_detail_counters_for_a_sent_campaign(self):
        response = self.client.get(self.sent.get_absolute_url())
        stats = response.context["stats"]
        self.assertEqual(stats["sent"], 1)
        self.assertEqual(stats["opened"], 1)
        self.assertEqual(stats["clicked"], 0)
        self.assertContains(response, "Recipients")


class SeedDemoTests(TestCase):
    def test_seed_is_idempotent_and_populates_every_screen(self):
        call_command("seed_demo", verbosity=0)
        from core.models import Campaign, MessageTemplate, Subscriber, SubscriberList

        counts = (
            SubscriberList.objects.count(),
            Subscriber.objects.count(),
            MessageTemplate.objects.count(),
            Campaign.objects.count(),
        )
        self.assertGreaterEqual(counts[0], 2)
        self.assertGreaterEqual(counts[1], 8)
        self.assertGreaterEqual(counts[2], 3)
        self.assertGreaterEqual(counts[3], 3)

        call_command("seed_demo", verbosity=0)
        self.assertEqual(
            counts,
            (
                SubscriberList.objects.count(),
                Subscriber.objects.count(),
                MessageTemplate.objects.count(),
                Campaign.objects.count(),
            ),
        )

    def test_demo_login_works_and_reaches_populated_screens(self):
        call_command("seed_demo", verbosity=0)
        response = self.client.post(
            reverse("login_view"),
            {"identifier": "cenius@cenius.ai", "password": "cenius"},
            follow=True,
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Field Notes Weekly")

        for route in ("list_index", "template_index", "campaign_index", "queue_index"):
            with self.subTest(route=route):
                page = self.client.get(reverse(route))
                self.assertEqual(page.status_code, 200)
                self.assertGreater(len(page.content), 1500)

    def test_seeded_engagement_counters_are_visible(self):
        call_command("seed_demo", verbosity=0)
        self.client.post(
            reverse("login_view"),
            {"identifier": "cenius", "password": "cenius"},
        )
        from core.models import Campaign

        sent = Campaign.objects.filter(status=CampaignStatus.SENT).first()
        self.assertIsNotNone(sent)
        response = self.client.get(sent.get_absolute_url())
        self.assertGreater(response.context["stats"]["opened"], 0)
        self.assertContains(response, "Recipients")
