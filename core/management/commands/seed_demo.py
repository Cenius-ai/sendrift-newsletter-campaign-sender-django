"""Seed a demo workspace so every screen renders real content on first boot.

Idempotent: safe to re-run. Parents are always inserted before children and no id is
ever hardcoded - each child row is linked through the object the ORM returned.
"""
from datetime import timedelta

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

from core.models import (
    Campaign,
    CampaignRecipient,
    CampaignStatus,
    QueueJob,
    MessageTemplate,
    QueueJobStatus,
    Subscriber,
    SubscriberList,
    SubscriberStatus,
)

DEMO_EMAIL = "cenius@cenius.ai"
DEMO_USERNAME = "cenius"
DEMO_PASSWORD = "cenius"
SECOND_EMAIL = "marta@fernwoodstudio.example"
SECOND_USERNAME = "marta"


class Command(BaseCommand):
    help = "Create the demo operator, subscriber lists, templates and campaigns."

    @transaction.atomic
    def handle(self, *args, **options):
        self.verbosity = options.get("verbosity", 1)
        now = timezone.now()
        user_model = get_user_model()

        owner, created = user_model.objects.get_or_create(
            email=DEMO_EMAIL,
            defaults={"username": DEMO_USERNAME, "first_name": "Cenius", "last_name": "Operator"},
        )
        owner.username = DEMO_USERNAME
        owner.first_name = owner.first_name or "Cenius"
        owner.is_staff = True
        owner.is_superuser = True
        owner.set_password(DEMO_PASSWORD)
        owner.save()
        self._say(f"demo operator {'created' if created else 'updated'}: {DEMO_EMAIL}")

        # A second operator proves data isolation between workspaces.
        second, _ = user_model.objects.get_or_create(
            email=SECOND_EMAIL,
            defaults={"username": SECOND_USERNAME, "first_name": "Marta", "last_name": "Reyes"},
        )
        second.username = SECOND_USERNAME
        second.set_password(DEMO_PASSWORD)
        second.save()

        lists = {
            "field-notes": self._seed_list(
                owner,
                "Field Notes Weekly",
                "Friday dispatch for the field-notes readership: one essay, three notes, no filler.",
                now,
            ),
            "studio": self._seed_list(
                owner,
                "Studio Dispatch",
                "Monthly studio letter for clients and collaborators of Fernwood Studio.",
                now,
            ),
        }

        subscriber_specs = {
            "field-notes": [
                ("ada.lindqvist@northlight.example", "Ada Lindqvist", SubscriberStatus.CONFIRMED, 74),
                ("reginald.okafor@meridian.example", "Reginald Okafor", SubscriberStatus.CONFIRMED, 61),
                ("hana.sato@paperkite.example", "Hana Sato", SubscriberStatus.CONFIRMED, 55),
                ("ilse.brandt@velt.example", "Ilse Brandt", SubscriberStatus.CONFIRMED, 38),
                ("tomas.ferreira@orla.example", "Tomás Ferreira", SubscriberStatus.CONFIRMED, 21),
                ("june.park@harborline.example", "June Park", SubscriberStatus.PENDING, 6),
                ("sam.whitaker@fieldnote.example", "Sam Whitaker", SubscriberStatus.PENDING, 2),
                ("noor.haddad@levantpress.example", "Noor Haddad", SubscriberStatus.UNSUBSCRIBED, 45),
            ],
            "studio": [
                ("camille.dubois@atelier9.example", "Camille Dubois", SubscriberStatus.CONFIRMED, 66),
                ("peter.novak@novakprint.example", "Peter Novák", SubscriberStatus.CONFIRMED, 40),
                ("lucy.chen@brightwater.example", "Lucy Chen", SubscriberStatus.CONFIRMED, 12),
                ("devi.raman@studioarc.example", "Devi Raman", SubscriberStatus.PENDING, 3),
            ],
        }

        subscribers = {}
        for key, specs in subscriber_specs.items():
            for email, name, status, days_ago in specs:
                subscribers[email] = self._seed_subscriber(
                    lists[key], email, name, status, now - timedelta(days=days_ago)
                )

        templates = {
            "field-notes": self._seed_template(
                owner,
                "Field Notes — weekly issue",
                "{{first_name}}, this week in the field",
                (
                    "Hi {{first_name}},\n\n"
                    "You are reading Field Notes, written for {{list_name}} and sent to {{email}}.\n\n"
                    "This week: a slow walk through the flood meadows, three tools that survived the "
                    "season, and a short argument for printing things you might otherwise bookmark.\n\n"
                    "1. The meadows after the flood — what came back first, and what did not.\n"
                    "2. Three tools worth the weight: the brass compass, the waxed notebook, the "
                    "hand-cranked sharpener.\n"
                    "3. A note on keeping paper records when the network is down.\n\n"
                    "Reply to this note if you want the longer version of any of it.\n\n"
                    "— Cenius\n\n"
                    "Unsubscribe any time: {{unsubscribe_url}}"
                ),
                now - timedelta(days=52),
            ),
            "studio-monthly": self._seed_template(
                owner,
                "Studio Dispatch — monthly letter",
                "{{first_name}}, the studio letter for this month",
                (
                    "Hello {{first_name}},\n\n"
                    "News from the studio for everyone on {{list_name}}.\n\n"
                    "Commissions: two letterpress runs finished, one risograph job still drying.\n"
                    "Open studio: the first Thursday of the month, 17:00–20:00, no booking needed.\n"
                    "Reading shelf: three books on colour separations that are worth the shelf space.\n\n"
                    "— Fernwood Studio\n\n"
                    "You can leave this list at {{unsubscribe_url}}"
                ),
                now - timedelta(days=26),
            ),
            "launch": self._seed_template(
                owner,
                "Course launch — thank you note",
                "{{first_name}}, your seat is saved",
                (
                    "Hi {{first_name}},\n\n"
                    "Thanks for staying on {{list_name}}. The next cohort of the field-notebook course "
                    "opens on Monday and seats are capped at thirty.\n\n"
                    "What is inside: six weeks of assignments, one live review each week, and a printed "
                    "anthology at the end.\n\n"
                    "Save your seat from the campaign page, or reply to this note with questions.\n\n"
                    "— Cenius\n\n"
                    "Leave the list: {{unsubscribe_url}}"
                ),
                now - timedelta(days=9),
            ),
        }

        # --- Sent campaigns with real engagement -----------------------------
        sent_recent = self._seed_campaign(
            owner,
            "Field Notes #34 — the flood meadows",
            "{{first_name}}, this week in the field",
            lists["field-notes"],
            templates["field-notes"],
            CampaignStatus.SENT,
            created=now - timedelta(days=12),
            sent_at=now - timedelta(days=11),
        )
        self._materialise(sent_recent, now - timedelta(days=11), opened=4, clicked=2)

        sent_older = self._seed_campaign(
            owner,
            "Field Notes #33 — tools that survived",
            "{{first_name}}, three tools worth the weight",
            lists["field-notes"],
            templates["field-notes"],
            CampaignStatus.SENT,
            created=now - timedelta(days=26),
            sent_at=now - timedelta(days=25),
        )
        self._materialise(sent_older, now - timedelta(days=25), opened=3, clicked=1)

        sent_studio = self._seed_campaign(
            owner,
            "Studio Dispatch — February letter",
            "{{first_name}}, the studio letter for this month",
            lists["studio"],
            templates["studio-monthly"],
            CampaignStatus.SENT,
            created=now - timedelta(days=33),
            sent_at=now - timedelta(days=32),
        )
        self._materialise(sent_studio, now - timedelta(days=32), opened=2, clicked=1)

        # --- One scheduled campaign waiting in the queue ---------------------
        scheduled = self._seed_campaign(
            owner,
            "Field Notes #35 — meadow restoration",
            "{{first_name}}, what the meadow taught us",
            lists["field-notes"],
            templates["field-notes"],
            CampaignStatus.SCHEDULED,
            created=now - timedelta(days=1),
            scheduled_at=now + timedelta(days=2, hours=6),
        )
        QueueJob.objects.get_or_create(
            campaign=scheduled,
            defaults={
                "status": QueueJobStatus.PENDING,
                "scheduled_at": scheduled.scheduled_at,
            },
        )

        # --- One draft, ready to compose or send ----------------------------
        self._seed_campaign(
            owner,
            "Studio Dispatch — spring letter",
            "{{first_name}}, the studio letter for this month",
            lists["studio"],
            templates["studio-monthly"],
            CampaignStatus.DRAFT,
            created=now - timedelta(hours=9),
        )

        # --- Second workspace (isolation demo) ------------------------------
        second_list = self._seed_list(
            second,
            "Fernwood Client Notes",
            "Client updates for Fernwood Studio commissions.",
            now,
        )
        self._seed_subscriber(
            second_list,
            "owen.hale@northgate.example",
            "Owen Hale",
            SubscriberStatus.CONFIRMED,
            now - timedelta(days=18),
        )
        self._seed_subscriber(
            second_list,
            "priya.nair@slowpress.example",
            "Priya Nair",
            SubscriberStatus.PENDING,
            now - timedelta(days=4),
        )
        self._seed_template(
            second,
            "Client note — proof approval",
            "{{first_name}}, your proofs are ready",
            "Hi {{first_name}},\n\nProofs for your commission are ready for review.\n\n"
            "— Fernwood Studio\n\nUnsubscribe: {{unsubscribe_url}}",
            now - timedelta(days=20),
        )

        self._say(
                f"seed complete: {SubscriberList.objects.filter(owner=owner).count()} lists, "
                f"{Subscriber.objects.filter(subscriber_list__owner=owner).count()} subscribers, "
                f"{MessageTemplate.objects.filter(owner=owner).count()} templates, "
                f"{Campaign.objects.filter(owner=owner).count()} campaigns"
        )

    # -- helpers ---------------------------------------------------------
    def _say(self, message):
        """Quiet by default when the caller asked for verbosity 0."""
        if getattr(self, "verbosity", 1):
            self.stdout.write(self.style.SUCCESS(message))

    def _seed_list(self, owner, name, description, now):
        subscriber_list, _ = SubscriberList.objects.get_or_create(
            owner=owner,
            name=name,
            defaults={"description": description, "created_at": now - timedelta(days=90)},
        )
        if subscriber_list.description != description:
            subscriber_list.description = description
            subscriber_list.save(update_fields=["description"])
        return subscriber_list

    def _seed_subscriber(self, subscriber_list, email, name, status, created_at):
        subscriber, _ = Subscriber.objects.get_or_create(
            subscriber_list=subscriber_list,
            email=email,
            defaults={
                "name": name,
                "status": status,
                "created_at": created_at,
                "confirmed_at": created_at + timedelta(hours=3)
                if status == SubscriberStatus.CONFIRMED
                else None,
            },
        )
        return subscriber

    def _seed_template(self, owner, name, subject, body, created_at):
        template, _ = MessageTemplate.objects.get_or_create(
            owner=owner,
            name=name,
            defaults={
                "subject": subject,
                "body": body,
                "created_at": created_at,
                "updated_at": created_at,
            },
        )
        return template

    def _seed_campaign(
        self,
        owner,
        name,
        subject,
        subscriber_list,
        template,
        status,
        created,
        sent_at=None,
        scheduled_at=None,
    ):
        campaign, _ = Campaign.objects.get_or_create(
            owner=owner,
            name=name,
            defaults={
                "subject": subject,
                "subscriber_list": subscriber_list,
                "template": template,
                "status": status,
                "created_at": created,
                "sent_at": sent_at,
                "scheduled_at": scheduled_at,
            },
        )
        return campaign

    def _materialise(self, campaign, sent_at, opened=0, clicked=0):
        """Create one recipient per confirmed subscriber, with deterministic engagement."""
        confirmed = list(
            campaign.subscriber_list.subscribers.filter(status=SubscriberStatus.CONFIRMED).order_by(
                "email"
            )
        )
        for index, subscriber in enumerate(confirmed):
            recipient, created = CampaignRecipient.objects.get_or_create(
                campaign=campaign,
                subscriber=subscriber,
                defaults={
                    "email_snapshot": subscriber.email,
                    "name_snapshot": subscriber.name,
                    "sent_at": sent_at,
                },
            )
            if not created:
                continue
            if index < opened:
                recipient.opened_at = sent_at + timedelta(hours=2 + index)
            if index < clicked:
                recipient.clicked_at = sent_at + timedelta(hours=5 + index)
            if recipient.opened_at or recipient.clicked_at:
                recipient.save(update_fields=["opened_at", "clicked_at"])
