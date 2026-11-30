"""Reusable templates: CRUD, merge tags and the rendered preview fragment."""
from django.test import TestCase
from django.urls import reverse

from core.models import MessageTemplate

from .factories import make_campaign, make_list, make_subscriber, make_template, make_user


class MessageTemplateCrudTests(TestCase):
    def setUp(self):
        self.user = make_user(email="owner@example.com", username="owner")
        self.client.force_login(self.user)

    def test_index_empty_state_mentions_merge_tags(self):
        response = self.client.get(reverse("template_index"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "No templates yet")
        self.assertContains(response, "{{first_name}}")

    def test_editor_lists_every_merge_tag(self):
        response = self.client.get(reverse("template_new"))
        self.assertEqual(response.status_code, 200)
        for token in ("{{first_name}}", "{{email}}", "{{list_name}}", "{{unsubscribe_url}}"):
            self.assertContains(response, token)
        self.assertContains(response, "data-merge-tag")

    def test_create_from_editor_persists_the_template(self):
        response = self.client.post(
            reverse("template_new"),
            {
                "name": "Field Notes — weekly",
                "subject": "{{first_name}}, this week",
                "body": "Hi {{first_name}},\n\nNotes for {{list_name}}.",
            },
            follow=True,
        )
        self.assertEqual(response.status_code, 200)
        template = MessageTemplate.objects.get(name="Field Notes — weekly")
        self.assertEqual(template.owner, self.user)
        self.assertContains(response, "saved.")

    def test_blank_body_is_rejected_with_an_inline_error(self):
        response = self.client.post(
            reverse("template_new"),
            {"name": "Blank", "subject": "Subject", "body": "   "},
        )
        self.assertEqual(response.status_code, 400)
        self.assertContains(response, "The message body cannot be blank.", status_code=400)
        self.assertFalse(MessageTemplate.objects.filter(name="Blank").exists())

    def test_edit_saves_changes(self):
        template = make_template(self.user)
        response = self.client.post(
            reverse("template_edit", args=[template.pk]),
            {
                "name": template.name,
                "subject": "Updated subject",
                "body": "Updated body for {{first_name}}.",
            },
            follow=True,
        )
        self.assertEqual(response.status_code, 200)
        template.refresh_from_db()
        self.assertEqual(template.subject, "Updated subject")

    def test_delete_removes_unused_template(self):
        template = make_template(self.user)
        response = self.client.post(
            reverse("template_delete", args=[template.pk]), follow=True
        )
        self.assertEqual(response.status_code, 200)
        self.assertFalse(MessageTemplate.objects.filter(pk=template.pk).exists())

    def test_delete_is_blocked_when_a_campaign_uses_the_template(self):
        template = make_template(self.user)
        subscriber_list = make_list(self.user)
        make_campaign(self.user, subscriber_list, template)
        response = self.client.post(
            reverse("template_delete", args=[template.pk]), follow=True
        )
        self.assertContains(response, "is used by 1 campaign")
        self.assertTrue(MessageTemplate.objects.filter(pk=template.pk).exists())


class MessageTemplatePreviewTests(TestCase):
    def setUp(self):
        self.user = make_user(email="owner@example.com", username="owner")
        self.client.force_login(self.user)

    def test_preview_substitutes_sample_values(self):
        response = self.client.post(
            reverse("template_preview"),
            {
                "subject": "{{first_name}}, this week",
                "body": "Hi {{first_name}} — writing to {{email}} about {{list_name}}. "
                "Leave: {{unsubscribe_url}}",
            },
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Marta")
        self.assertContains(response, "marta@fernwoodstudio.com")
        self.assertContains(response, "Field Notes Weekly")
        self.assertContains(response, "/u/")
        self.assertNotContains(response, "{{first_name}}")

    def test_preview_of_a_saved_template_by_id(self):
        template = make_template(self.user)
        response = self.client.post(
            reverse("template_preview"), {"template": template.pk}
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Unsubscribe")

    def test_preview_escapes_user_content(self):
        response = self.client.post(
            reverse("template_preview"),
            {"subject": "Hi", "body": "<script>alert('xss')</script>"},
        )
        self.assertEqual(response.status_code, 200)
        self.assertNotContains(response, "<script>alert")
        self.assertContains(response, "&lt;script&gt;")

    def test_preview_rejects_another_operators_template(self):
        other = make_user(email="other@example.com", username="other")
        template = make_template(other, name="Private template")
        response = self.client.post(
            reverse("template_preview"), {"template": template.pk}
        )
        self.assertEqual(response.status_code, 404)

    def test_empty_preview_is_a_bad_request(self):
        response = self.client.post(reverse("template_preview"), {"body": "  "})
        self.assertEqual(response.status_code, 400)
