"""Compose, preview, schedule and the guard rails around sending."""
from datetime import timedelta

from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from core.models import Campaign, CampaignStatus, QueueJob, QueueJobStatus

from .factories import (
    make_campaign,
    make_list,
    make_subscriber,
    make_template,
    make_user,
)


class CampaignComposeTests(TestCase):
    def setUp(self):
        self.user = make_user(email="owner@example.com", username="owner")
        self.client.force_login(self.user)
        self.subscriber_list = make_list(self.user)
        self.template = make_template(self.user)
        make_subscriber(self.subscriber_list, email="ada@example.com")

    def test_compose_form_offers_lists_and_templates(self):
        response = self.client.get(reverse("campaign_new"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Field Notes Weekly")
        self.assertContains(response, self.template.name)

    def test_compose_creates_a_draft_with_subject_override(self):
        response = self.client.post(
            reverse("campaign_new"),
            {
                "name": "Field Notes #35",
                "subscriber_list": self.subscriber_list.pk,
                "template": self.template.pk,
                "subject": "{{first_name}}, the meadow issue",
            },
            follow=True,
        )
        self.assertEqual(response.status_code, 200)
        campaign = Campaign.objects.get(name="Field Notes #35")
        self.assertEqual(campaign.status, CampaignStatus.DRAFT)
        self.assertEqual(campaign.subject, "{{first_name}}, the meadow issue")
        self.assertEqual(campaign.owner, self.user)

    def test_blank_subject_falls_back_to_the_template_subject(self):
        self.client.post(
            reverse("campaign_new"),
            {
                "name": "Field Notes #36",
                "subscriber_list": self.subscriber_list.pk,
                "template": self.template.pk,
                "subject": "",
            },
        )
        campaign = Campaign.objects.get(name="Field Notes #36")
        self.assertEqual(campaign.subject, self.template.subject)

    def test_campaign_index_lists_the_draft(self):
        make_campaign(self.user, self.subscriber_list, self.template, name="Draft one")
        response = self.client.get(reverse("campaign_index"))
        self.assertContains(response, "Draft one")
        self.assertContains(response, "Draft")


class CampaignDetailAndPreviewTests(TestCase):
    def setUp(self):
        self.user = make_user(email="owner@example.com", username="owner")
        self.client.force_login(self.user)
        self.subscriber_list = make_list(self.user)
        self.template = make_template(self.user)
        self.subscriber = make_subscriber(
            self.subscriber_list, email="ada@example.com", name="Ada Lindqvist"
        )
        self.campaign = make_campaign(self.user, self.subscriber_list, self.template)

    def test_detail_renders_draft_controls(self):
        response = self.client.get(self.campaign.get_absolute_url())
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Send now")
        self.assertContains(response, "Schedule campaign")
        self.assertContains(response, "This campaign has not been sent")

    def test_preview_resolves_merge_tags_against_the_first_confirmed_subscriber(self):
        response = self.client.post(
            reverse("campaign_preview", args=[self.campaign.pk])
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Ada Lindqvist")
        self.assertContains(response, "ada@example.com")
        self.assertContains(response, "Field Notes Weekly")

    def test_preview_falls_back_to_sample_values_without_confirmed_subscribers(self):
        self.subscriber.delete()
        make_subscriber(self.subscriber_list, email="pending@example.com", status="pending")
        response = self.client.post(
            reverse("campaign_preview", args=[self.campaign.pk])
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Marta")


class CampaignScheduleTests(TestCase):
    def setUp(self):
        self.user = make_user(email="owner@example.com", username="owner")
        self.client.force_login(self.user)
        self.subscriber_list = make_list(self.user)
        self.template = make_template(self.user)

    def test_scheduling_without_confirmed_recipients_is_refused(self):
        make_subscriber(self.subscriber_list, email="pending@example.com", status="pending")
        campaign = make_campaign(self.user, self.subscriber_list, self.template)
        when = (timezone.now() + timedelta(hours=5)).strftime("%Y-%m-%dT%H:%M")
        response = self.client.post(
            reverse("campaign_schedule", args=[campaign.pk]),
            {"scheduled_at": when},
            follow=True,
        )
        self.assertContains(response, "has no confirmed subscribers")
        campaign.refresh_from_db()
        self.assertEqual(campaign.status, CampaignStatus.DRAFT)
        self.assertFalse(QueueJob.objects.filter(campaign=campaign).exists())

    def test_scheduling_a_future_time_creates_a_pending_job(self):
        make_subscriber(self.subscriber_list, email="ada@example.com")
        campaign = make_campaign(self.user, self.subscriber_list, self.template)
        when = (timezone.now() + timedelta(hours=5)).strftime("%Y-%m-%dT%H:%M")
        response = self.client.post(
            reverse("campaign_schedule", args=[campaign.pk]),
            {"scheduled_at": when},
            follow=True,
        )
        self.assertEqual(response.status_code, 200)
        campaign.refresh_from_db()
        self.assertEqual(campaign.status, CampaignStatus.SCHEDULED)
        job = QueueJob.objects.get(campaign=campaign)
        self.assertEqual(job.status, QueueJobStatus.PENDING)
        self.assertContains(response, "Scheduled")

    def test_scheduling_a_past_time_is_rejected_by_the_form(self):
        make_subscriber(self.subscriber_list, email="ada@example.com")
        campaign = make_campaign(self.user, self.subscriber_list, self.template)
        when = (timezone.now() - timedelta(hours=2)).strftime("%Y-%m-%dT%H:%M")
        response = self.client.post(
            reverse("campaign_schedule", args=[campaign.pk]),
            {"scheduled_at": when},
        )
        self.assertEqual(response.status_code, 400)
        self.assertContains(response, "Pick a time in the future", status_code=400)
        campaign.refresh_from_db()
        self.assertEqual(campaign.status, CampaignStatus.DRAFT)

    def test_an_already_scheduled_campaign_cannot_be_scheduled_again(self):
        make_subscriber(self.subscriber_list, email="ada@example.com")
        campaign = make_campaign(self.user, self.subscriber_list, self.template)
        campaign.schedule(timezone.now() + timedelta(hours=3))
        when = (timezone.now() + timedelta(hours=9)).strftime("%Y-%m-%dT%H:%M")
        response = self.client.post(
            reverse("campaign_schedule", args=[campaign.pk]),
            {"scheduled_at": when},
            follow=True,
        )
        self.assertContains(response, "Only draft campaigns can be scheduled")


class CampaignIsolationTests(TestCase):
    def test_other_operators_campaign_is_404(self):
        owner = make_user(email="owner@example.com", username="owner")
        other = make_user(email="other@example.com", username="other")
        other_list = make_list(other)
        other_template = make_template(other, name="Theirs")
        campaign = make_campaign(other, other_list, other_template, name="Theirs #1")

        self.client.force_login(owner)
        for url in (
            reverse("campaign_detail", args=[campaign.pk]),
            reverse("campaign_preview", args=[campaign.pk]),
        ):
            with self.subTest(url=url):
                response = (
                    self.client.post(url)
                    if url.endswith("preview/")
                    else self.client.get(url)
                )
                self.assertEqual(response.status_code, 404)
