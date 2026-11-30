"""The send queue: scheduling, due-time processing and simulated delivery."""
from datetime import timedelta
from io import StringIO

from django.core.management import call_command
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from core.models import (
    Campaign,
    CampaignRecipient,
    CampaignStatus,
    QueueJob,
    QueueJobStatus,
)

from .factories import make_campaign, make_list, make_subscriber, make_template, make_user


class QueueProcessingTests(TestCase):
    def setUp(self):
        self.user = make_user(email="owner@example.com", username="owner")
        self.client.force_login(self.user)
        self.subscriber_list = make_list(self.user)
        self.template = make_template(self.user)
        self.confirmed = [
            make_subscriber(self.subscriber_list, email="ada@example.com", name="Ada"),
            make_subscriber(self.subscriber_list, email="reg@example.com", name="Reg"),
            make_subscriber(self.subscriber_list, email="hana@example.com", name="Hana"),
        ]
        make_subscriber(self.subscriber_list, email="pending@example.com", status="pending")

    def _scheduled_campaign(self, when, name="Field Notes #35"):
        campaign = make_campaign(self.user, self.subscriber_list, self.template, name=name)
        campaign.schedule(when)
        return campaign

    def test_queue_page_lists_the_pending_job(self):
        self._scheduled_campaign(timezone.now() + timedelta(hours=4))
        response = self.client.get(reverse("queue_index"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Field Notes #35")
        self.assertContains(response, "Not due yet")

    def test_queue_page_empty_state(self):
        response = self.client.get(reverse("queue_index"))
        self.assertContains(response, "The queue is empty")

    def test_processing_a_due_job_materialises_recipients_and_marks_sent(self):
        campaign = self._scheduled_campaign(timezone.now() - timedelta(minutes=5))
        response = self.client.post(reverse("queue_process"), follow=True)
        self.assertEqual(response.status_code, 200)

        campaign.refresh_from_db()
        self.assertEqual(campaign.status, CampaignStatus.SENT)
        self.assertIsNotNone(campaign.sent_at)
        self.assertEqual(
            CampaignRecipient.objects.filter(campaign=campaign).count(), len(self.confirmed)
        )
        # Pending subscribers never receive anything.
        self.assertFalse(
            campaign.recipients.filter(email_snapshot="pending@example.com").exists()
        )
        self.assertEqual(
            QueueJob.objects.get(campaign=campaign).status, QueueJobStatus.DONE
        )
        self.assertContains(response, "Delivered 1 campaign")

    def test_processing_before_the_due_time_is_refused(self):
        campaign = self._scheduled_campaign(timezone.now() + timedelta(hours=6))
        response = self.client.post(reverse("queue_process"), follow=True)
        self.assertContains(response, "No jobs were due")
        campaign.refresh_from_db()
        self.assertEqual(campaign.status, CampaignStatus.SCHEDULED)
        self.assertEqual(CampaignRecipient.objects.count(), 0)

    def test_send_now_delivers_immediately(self):
        campaign = make_campaign(self.user, self.subscriber_list, self.template)
        response = self.client.post(
            reverse("campaign_send_now", args=[campaign.pk]), follow=True
        )
        self.assertEqual(response.status_code, 200)
        campaign.refresh_from_db()
        self.assertEqual(campaign.status, CampaignStatus.SENT)
        self.assertEqual(campaign.recipients.count(), 3)
        self.assertContains(response, "Sent to 3 confirmed recipient(s)")

    def test_send_now_is_refused_without_confirmed_recipients(self):
        empty_list = make_list(self.user, name="Empty List")
        campaign = make_campaign(self.user, empty_list, self.template, name="Empty #1")
        response = self.client.post(
            reverse("campaign_send_now", args=[campaign.pk]), follow=True
        )
        self.assertContains(response, "has no confirmed subscribers")
        campaign.refresh_from_db()
        self.assertEqual(campaign.status, CampaignStatus.DRAFT)

    def test_processing_twice_never_duplicates_recipients(self):
        campaign = self._scheduled_campaign(timezone.now() - timedelta(minutes=1))
        self.client.post(reverse("queue_process"))
        self.client.post(reverse("queue_process"))
        self.assertEqual(campaign.recipients.count(), 3)

    def test_management_command_processes_due_jobs(self):
        campaign = self._scheduled_campaign(timezone.now() - timedelta(minutes=1))
        out = StringIO()
        call_command("process_queue", stdout=out)
        campaign.refresh_from_db()
        self.assertEqual(campaign.status, CampaignStatus.SENT)
        self.assertIn("sent Field Notes #35", out.getvalue())

    def test_management_command_reports_waiting_jobs(self):
        self._scheduled_campaign(timezone.now() + timedelta(hours=2))
        out = StringIO()
        call_command("process_queue", stdout=out)
        self.assertIn("1 still waiting", out.getvalue())
        self.assertEqual(CampaignRecipient.objects.count(), 0)

    def test_queue_is_scoped_to_the_signed_in_operator(self):
        other = make_user(email="other@example.com", username="other")
        other_list = make_list(other, name="Their list")
        other_template = make_template(other, name="Their template")
        make_subscriber(other_list, email="theirs@example.com")
        other_campaign = make_campaign(
            other, other_list, other_template, name="Their campaign"
        )
        other_campaign.schedule(timezone.now() - timedelta(minutes=2))

        self.client.post(reverse("queue_process"))
        other_campaign.refresh_from_db()
        self.assertEqual(other_campaign.status, CampaignStatus.SCHEDULED)
        self.assertNotContains(self.client.get(reverse("queue_index")), "Their campaign")
