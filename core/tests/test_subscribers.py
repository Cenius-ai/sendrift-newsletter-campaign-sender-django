"""Subscriber add / edit / delete / search and duplicate rejection."""
from django.test import TestCase
from django.urls import reverse

from core.models import Subscriber, SubscriberStatus

from .factories import make_list, make_subscriber, make_user


class SubscriberCreateTests(TestCase):
    def setUp(self):
        self.user = make_user(email="owner@example.com", username="owner")
        self.client.force_login(self.user)
        self.subscriber_list = make_list(self.user)

    def test_new_subscriber_starts_pending_with_a_confirmation_link(self):
        response = self.client.post(
            reverse("subscriber_create", args=[self.subscriber_list.pk]),
            {"email": "Ada@Example.com", "name": "Ada Lindqvist"},
            follow=True,
        )
        self.assertEqual(response.status_code, 200)
        subscriber = Subscriber.objects.get(subscriber_list=self.subscriber_list)
        self.assertEqual(subscriber.status, SubscriberStatus.PENDING)
        self.assertEqual(subscriber.email, "ada@example.com")
        self.assertIsNone(subscriber.confirmed_at)
        self.assertContains(response, subscriber.confirm_path())
        self.assertContains(response, "Pending")

    def test_duplicate_email_is_an_inline_error_and_keeps_values(self):
        make_subscriber(self.subscriber_list, email="ada@example.com")
        response = self.client.post(
            reverse("subscriber_create", args=[self.subscriber_list.pk]),
            {"email": "ada@example.com", "name": "Ada Again"},
            follow=True,
        )
        self.assertEqual(response.status_code, 400)
        self.assertContains(
            response,
            "That email is already on this list",
            status_code=400,
        )
        self.assertContains(response, 'value="Ada Again"', status_code=400)
        self.assertEqual(Subscriber.objects.filter(subscriber_list=self.subscriber_list).count(), 1)

    def test_same_email_on_another_list_is_allowed(self):
        other_list = make_list(self.user, name="Studio Dispatch")
        make_subscriber(other_list, email="ada@example.com")
        response = self.client.post(
            reverse("subscriber_create", args=[self.subscriber_list.pk]),
            {"email": "ada@example.com", "name": "Ada"},
        )
        self.assertEqual(response.status_code, 302)
        self.assertEqual(Subscriber.objects.filter(email="ada@example.com").count(), 2)


class SubscriberEditDeleteTests(TestCase):
    def setUp(self):
        self.user = make_user(email="owner@example.com", username="owner")
        self.client.force_login(self.user)
        self.subscriber_list = make_list(self.user)
        self.subscriber = make_subscriber(self.subscriber_list, email="ada@example.com")

    def test_edit_updates_name_and_email(self):
        response = self.client.post(
            reverse("subscriber_edit", args=[self.subscriber.pk]),
            {"email": "ada.new@example.com", "name": "Ada N. Lindqvist"},
            follow=True,
        )
        self.assertEqual(response.status_code, 200)
        self.subscriber.refresh_from_db()
        self.assertEqual(self.subscriber.name, "Ada N. Lindqvist")
        self.assertEqual(self.subscriber.email, "ada.new@example.com")
        self.assertContains(response, "Ada N. Lindqvist")

    def test_edit_rejects_duplicate_email(self):
        make_subscriber(self.subscriber_list, email="other@example.com", name="Other")
        response = self.client.post(
            reverse("subscriber_edit", args=[self.subscriber.pk]),
            {"email": "other@example.com", "name": "Ada"},
        )
        self.assertEqual(response.status_code, 400)
        self.assertContains(response, "already on this list", status_code=400)

    def test_edit_shows_status_read_only(self):
        response = self.client.get(reverse("subscriber_edit", args=[self.subscriber.pk]))
        self.assertContains(response, "Confirmed")
        self.assertNotContains(response, 'name="status"')

    def test_delete_removes_the_row_and_lowers_the_count(self):
        response = self.client.post(
            reverse("subscriber_delete", args=[self.subscriber.pk]), follow=True
        )
        self.assertEqual(response.status_code, 200)
        self.assertFalse(Subscriber.objects.filter(pk=self.subscriber.pk).exists())
        self.assertEqual(self.subscriber_list.subscriber_count(), 0)


class SubscriberSearchTests(TestCase):
    def setUp(self):
        self.user = make_user(email="owner@example.com", username="owner")
        self.client.force_login(self.user)
        self.subscriber_list = make_list(self.user)
        make_subscriber(self.subscriber_list, email="ada@example.com", status="confirmed")
        make_subscriber(self.subscriber_list, email="reg@meridian.example", status="pending")

    def test_search_by_email_filters_the_table(self):
        response = self.client.get(self.subscriber_list.get_absolute_url() + "?q=meridian")
        self.assertEqual(response.status_code, 200)
        emails = [s.email for s in response.context["subscribers"]]
        self.assertEqual(emails, ["reg@meridian.example"])

    def test_status_filter_shows_only_pending(self):
        response = self.client.get(self.subscriber_list.get_absolute_url() + "?status=pending")
        subscribers = list(response.context["subscribers"])
        self.assertEqual(len(subscribers), 1)
        self.assertEqual(subscribers[0].status, SubscriberStatus.PENDING)

    def test_status_counts_are_reported_on_the_detail_page(self):
        response = self.client.get(self.subscriber_list.get_absolute_url())
        self.assertEqual(response.context["counts"]["total"], 2)
        self.assertEqual(response.context["counts"]["confirmed"], 1)
        self.assertEqual(response.context["counts"]["pending"], 1)


class SubscriberIsolationTests(TestCase):
    def setUp(self):
        self.owner = make_user(email="owner@example.com", username="owner")
        self.other = make_user(email="other@example.com", username="other")
        other_list = make_list(self.other)
        self.other_subscriber = make_subscriber(other_list, email="secret@example.com")
        self.client.force_login(self.owner)

    def test_other_operators_subscriber_is_404(self):
        self.assertEqual(
            self.client.get(
                reverse("subscriber_edit", args=[self.other_subscriber.pk])
            ).status_code,
            404,
        )
        self.assertEqual(
            self.client.post(
                reverse("subscriber_delete", args=[self.other_subscriber.pk])
            ).status_code,
            404,
        )

    def test_cannot_add_a_subscriber_to_someone_elses_list(self):
        response = self.client.post(
            reverse("subscriber_create", args=[self.other_subscriber.subscriber_list_id]),
            {"email": "injected@example.com"},
        )
        self.assertEqual(response.status_code, 404)
        self.assertFalse(Subscriber.objects.filter(email="injected@example.com").exists())
