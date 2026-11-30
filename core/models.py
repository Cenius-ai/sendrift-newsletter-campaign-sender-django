"""Domain models for Sendrift.

Ownership is the tenant boundary: every query in the views is scoped by
``owner=request.user`` (or by the owning list), so one operator can never read or
mutate another operator's lists, subscribers, templates, campaigns or queue jobs.
"""
import uuid

from django.conf import settings
from django.db import models
from django.urls import reverse
from django.utils import timezone


class SubscriberStatus(models.TextChoices):
    PENDING = "pending", "Pending"
    CONFIRMED = "confirmed", "Confirmed"
    UNSUBSCRIBED = "unsubscribed", "Unsubscribed"


class CampaignStatus(models.TextChoices):
    DRAFT = "draft", "Draft"
    SCHEDULED = "scheduled", "Scheduled"
    SENDING = "sending", "Sending"
    SENT = "sent", "Sent"


class CampaignStateError(Exception):
    """Raised when a campaign status transition is not legal."""


class SubscriberList(models.Model):
    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="lists"
    )
    name = models.CharField(max_length=120)
    description = models.TextField(blank=True)
    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ["name", "id"]
        constraints = [
            models.UniqueConstraint(
                fields=["owner", "name"], name="unique_list_name_per_owner"
            )
        ]

    def __str__(self):
        return self.name

    def get_absolute_url(self):
        return reverse("list_detail", args=[self.pk])

    def subscriber_count(self):
        return self.subscribers.count()

    def confirmed_count(self):
        return self.subscribers.filter(status=SubscriberStatus.CONFIRMED).count()

    def pending_count(self):
        return self.subscribers.filter(status=SubscriberStatus.PENDING).count()


class Subscriber(models.Model):
    subscriber_list = models.ForeignKey(
        SubscriberList, on_delete=models.CASCADE, related_name="subscribers"
    )
    email = models.EmailField()
    name = models.CharField(max_length=120, blank=True)
    status = models.CharField(
        max_length=20,
        choices=SubscriberStatus.choices,
        default=SubscriberStatus.PENDING,
    )
    confirm_token = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    confirmed_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ["status", "email"]
        constraints = [
            models.UniqueConstraint(
                fields=["subscriber_list", "email"],
                name="unique_subscriber_email_per_list",
            ),
            models.CheckConstraint(
                condition=models.Q(status__in=[c.value for c in SubscriberStatus]),
                name="subscriber_status_valid",
            ),
        ]
        indexes = [
            models.Index(fields=["subscriber_list", "status"], name="sub_list_status_idx"),
            models.Index(fields=["email"], name="subscriber_email_idx"),
        ]

    def __str__(self):
        return f"{self.name or self.email} <{self.email}>"

    @property
    def display_name(self):
        return self.name or self.email.split("@")[0].replace(".", " ").title()

    @property
    def status_label(self):
        return SubscriberStatus(self.status).label

    def confirm(self):
        """Move a subscriber from pending to confirmed, stamping the time."""
        if self.status == SubscriberStatus.CONFIRMED:
            return False
        self.status = SubscriberStatus.CONFIRMED
        self.confirmed_at = timezone.now()
        self.save(update_fields=["status", "confirmed_at"])
        return True

    def unsubscribe(self):
        if self.status == SubscriberStatus.UNSUBSCRIBED:
            return False
        self.status = SubscriberStatus.UNSUBSCRIBED
        self.save(update_fields=["status"])
        return True

    def confirm_path(self):
        return reverse("confirm_subscription", args=[self.confirm_token])


class MessageTemplate(models.Model):
    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="templates"
    )
    name = models.CharField(max_length=120)
    subject = models.CharField(max_length=200)
    body = models.TextField()
    created_at = models.DateTimeField(default=timezone.now)
    updated_at = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ["-updated_at", "-id"]
        constraints = [
            models.UniqueConstraint(
                fields=["owner", "name"], name="unique_template_name_per_owner"
            )
        ]

    def __str__(self):
        return self.name

    def get_absolute_url(self):
        return reverse("template_edit", args=[self.pk])

    def save(self, *args, **kwargs):
        self.updated_at = timezone.now()
        super().save(*args, **kwargs)


class Campaign(models.Model):
    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="campaigns"
    )
    name = models.CharField(max_length=140)
    subject = models.CharField(max_length=200)
    status = models.CharField(
        max_length=20, choices=CampaignStatus.choices, default=CampaignStatus.DRAFT
    )
    scheduled_at = models.DateTimeField(null=True, blank=True)
    sent_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(default=timezone.now)
    subscriber_list = models.ForeignKey(
        SubscriberList, on_delete=models.CASCADE, related_name="campaigns"
    )
    template = models.ForeignKey(
        MessageTemplate, on_delete=models.PROTECT, related_name="campaigns"
    )

    class Meta:
        ordering = ["-created_at", "-id"]
        constraints = [
            models.UniqueConstraint(
                fields=["owner", "name"], name="unique_campaign_name_per_owner"
            ),
            models.CheckConstraint(
                condition=models.Q(status__in=[c.value for c in CampaignStatus]),
                name="campaign_status_valid",
            ),
        ]
        indexes = [models.Index(fields=["owner", "status"], name="campaign_owner_status_idx")]

    def __str__(self):
        return self.name

    def get_absolute_url(self):
        return reverse("campaign_detail", args=[self.pk])

    @property
    def status_label(self):
        return CampaignStatus(self.status).label

    @property
    def is_draft(self):
        return self.status == CampaignStatus.DRAFT

    @property
    def is_sent(self):
        return self.status == CampaignStatus.SENT

    def confirmed_subscribers(self):
        return self.subscriber_list.subscribers.filter(status=SubscriberStatus.CONFIRMED)

    def confirmed_recipient_count(self):
        return self.confirmed_subscribers().count()

    def schedule(self, when):
        """draft -> scheduled, enqueueing the delivery job. Guards the transition."""
        if self.status != CampaignStatus.DRAFT:
            raise CampaignStateError(
                f"Only draft campaigns can be scheduled; this one is {self.status_label.lower()}."
            )
        if when is None:
            raise CampaignStateError("Choose a date and time for the send.")
        if self.confirmed_recipient_count() == 0:
            raise CampaignStateError(
                f"{self.subscriber_list.name} has no confirmed subscribers yet. "
                "Confirm at least one subscriber before scheduling."
            )
        self.status = CampaignStatus.SCHEDULED
        self.scheduled_at = when
        self.sent_at = None
        self.save(update_fields=["status", "scheduled_at", "sent_at"])
        QueueJob.objects.update_or_create(
            campaign=self,
            defaults={"status": QueueJobStatus.PENDING, "scheduled_at": when, "processed_at": None},
        )
        return self

    def return_to_draft(self, reason=""):
        """Recovery path when a queued campaign can no longer be delivered."""
        self.status = CampaignStatus.DRAFT
        self.scheduled_at = None
        self.save(update_fields=["status", "scheduled_at"])
        return reason


class QueueJobStatus(models.TextChoices):
    PENDING = "pending", "Pending"
    DONE = "done", "Done"


class QueueJob(models.Model):
    campaign = models.OneToOneField(
        Campaign, on_delete=models.CASCADE, related_name="queue_job"
    )
    status = models.CharField(
        max_length=20, choices=QueueJobStatus.choices, default=QueueJobStatus.PENDING
    )
    scheduled_at = models.DateTimeField()
    processed_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ["scheduled_at", "id"]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(status__in=[c.value for c in QueueJobStatus]),
                name="queuejob_status_valid",
            )
        ]
        indexes = [models.Index(fields=["status", "scheduled_at"], name="queue_status_due_idx")]

    def __str__(self):
        return f"{self.campaign.name} ({self.status})"

    @property
    def is_due(self):
        return self.status == QueueJobStatus.PENDING and self.scheduled_at <= timezone.now()


class CampaignRecipient(models.Model):
    campaign = models.ForeignKey(
        Campaign, on_delete=models.CASCADE, related_name="recipients"
    )
    subscriber = models.ForeignKey(
        Subscriber,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="campaign_recipients",
    )
    token = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    email_snapshot = models.EmailField()
    name_snapshot = models.CharField(max_length=120, blank=True)
    sent_at = models.DateTimeField(default=timezone.now)
    opened_at = models.DateTimeField(null=True, blank=True)
    clicked_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["id"]
        constraints = [
            models.UniqueConstraint(
                fields=["campaign", "subscriber"], name="unique_recipient_per_campaign"
            )
        ]
        indexes = [
            models.Index(fields=["campaign"], name="recipient_campaign_idx"),
            models.Index(fields=["token"], name="recipient_token_idx"),
        ]

    def __str__(self):
        return f"{self.email_snapshot} in {self.campaign.name}"

    @property
    def display_name(self):
        return self.name_snapshot or self.email_snapshot.split("@")[0].replace(".", " ").title()

    def record_open(self):
        """Idempotent: only the first open is stamped."""
        if self.opened_at is not None:
            return False
        self.opened_at = timezone.now()
        self.save(update_fields=["opened_at"])
        return True

    def record_click(self):
        """A click implies an open; both timestamps are first-touch only."""
        changed = False
        fields = []
        if self.opened_at is None:
            self.opened_at = timezone.now()
            fields.append("opened_at")
            changed = True
        if self.clicked_at is None:
            self.clicked_at = timezone.now()
            fields.append("clicked_at")
            changed = True
        if fields:
            self.save(update_fields=fields)
        return changed
