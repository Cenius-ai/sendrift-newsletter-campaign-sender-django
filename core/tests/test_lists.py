"""Subscriber list CRUD, counts, empty states and tenant isolation."""
from django.test import TestCase
from django.urls import reverse

from core.models import Subscriber, SubscriberList

from .factories import make_list, make_subscriber, make_user


class ListIndexTests(TestCase):
    def setUp(self):
        self.user = make_user(email="owner@example.com", username="owner")
        self.client.force_login(self.user)

    def test_empty_state_invites_the_first_list(self):
        response = self.client.get(reverse("list_index"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "No lists yet")
        self.assertContains(response, 'id="id_name"')

    def test_create_list_shows_it_with_zero_counts(self):
        response = self.client.post(
            reverse("list_index"),
            {"name": "Field Notes Weekly", "description": "Friday dispatch."},
            follow=True,
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Field Notes Weekly")
        subscriber_list = SubscriberList.objects.get(name="Field Notes Weekly")
        self.assertEqual(subscriber_list.owner, self.user)
        self.assertEqual(subscriber_list.subscriber_count(), 0)
        self.assertContains(response, "0 confirmed")

    def test_duplicate_list_name_is_rejected_with_inline_error(self):
        make_list(self.user, name="Field Notes Weekly")
        response = self.client.post(
            reverse("list_index"), {"name": "field notes weekly", "description": ""}
        )
        self.assertEqual(response.status_code, 400)
        self.assertContains(response, "You already have a list with that name.", status_code=400)
        self.assertEqual(SubscriberList.objects.filter(owner=self.user).count(), 1)

    def test_index_shows_totals_and_confirmed_counts(self):
        subscriber_list = make_list(self.user)
        make_subscriber(subscriber_list, email="a@example.com", status="confirmed")
        make_subscriber(subscriber_list, email="b@example.com", status="pending")
        response = self.client.get(reverse("list_index"))
        self.assertContains(response, "Field Notes Weekly")
        self.assertEqual(response.context["lists"][0].total_count, 2)
        self.assertEqual(response.context["lists"][0].confirmed_count, 1)


class ListDetailTests(TestCase):
    def setUp(self):
        self.user = make_user(email="owner@example.com", username="owner")
        self.client.force_login(self.user)
        self.subscriber_list = make_list(self.user)

    def test_rename_reflects_on_index_and_detail(self):
        response = self.client.post(
            reverse("list_edit", args=[self.subscriber_list.pk]),
            {"name": "Renamed Dispatch", "description": "New description."},
            follow=True,
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Renamed Dispatch")
        self.subscriber_list.refresh_from_db()
        self.assertEqual(self.subscriber_list.name, "Renamed Dispatch")
        self.assertEqual(self.subscriber_list.description, "New description.")

    def test_edit_form_prefills_current_values(self):
        response = self.client.get(reverse("list_edit", args=[self.subscriber_list.pk]))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'value="Field Notes Weekly"')

    def test_delete_confirmation_page_lists_consequences(self):
        make_subscriber(self.subscriber_list, email="a@example.com")
        response = self.client.get(reverse("list_delete", args=[self.subscriber_list.pk]))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Delete “Field Notes Weekly”?")

    def test_delete_removes_list_and_subscribers(self):
        make_subscriber(self.subscriber_list, email="a@example.com")
        response = self.client.post(
            reverse("list_delete", args=[self.subscriber_list.pk]), follow=True
        )
        self.assertEqual(response.status_code, 200)
        self.assertFalse(SubscriberList.objects.filter(pk=self.subscriber_list.pk).exists())
        self.assertEqual(Subscriber.objects.count(), 0)

    def test_empty_list_detail_explains_pending_flow(self):
        response = self.client.get(self.subscriber_list.get_absolute_url())
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "No subscribers yet")
        self.assertContains(response, "pending")

    def test_list_detail_accepts_an_empty_filtered_search(self):
        response = self.client.get(self.subscriber_list.get_absolute_url() + "?q=missing@example.com")
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "No subscribers match")


class ListIsolationTests(TestCase):
    def setUp(self):
        self.owner = make_user(email="owner@example.com", username="owner")
        self.other = make_user(email="other@example.com", username="other")
        self.other_list = make_list(self.other, name="Someone Else's List")
        self.client.force_login(self.owner)

    def test_other_operators_list_is_404(self):
        for url in (
            reverse("list_detail", args=[self.other_list.pk]),
            reverse("list_edit", args=[self.other_list.pk]),
            reverse("list_delete", args=[self.other_list.pk]),
        ):
            with self.subTest(url=url):
                self.assertEqual(self.client.get(url).status_code, 404)

    def test_other_operators_list_never_appears_in_the_index(self):
        response = self.client.get(reverse("list_index"))
        self.assertNotContains(response, "Someone Else's List")
