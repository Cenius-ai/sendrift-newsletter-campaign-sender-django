"""Simulated delivery: turn due queue jobs into recipient rows.

No mail leaves the process. A sent campaign is represented by one
``CampaignRecipient`` row per confirmed subscriber, each carrying its own opaque
tracking token.
"""
import logging

from django.db import transaction
from django.utils import timezone

from ..models import (
    Campaign,
    CampaignRecipient,
    CampaignStateError,
    CampaignStatus,
    QueueJob,
    QueueJobStatus,
    SubscriberStatus,
)

logger = logging.getLogger(__name__)


def _materialise_recipients(campaign, now):
    confirmed = list(
        campaign.subscriber_list.subscribers.filter(status=SubscriberStatus.CONFIRMED)
    )
    if not confirmed:
        raise CampaignStateError(
            f"{campaign.subscriber_list.name} has no confirmed subscribers."
        )

    campaign.status = CampaignStatus.SENDING
    campaign.save(update_fields=["status"])

    created = 0
    for subscriber in confirmed:
        _recipient, was_created = CampaignRecipient.objects.get_or_create(
            campaign=campaign,
            subscriber=subscriber,
            defaults={
                "email_snapshot": subscriber.email,
                "name_snapshot": subscriber.name,
                "sent_at": now,
            },
        )
        created += int(was_created)

    campaign.status = CampaignStatus.SENT
    campaign.sent_at = now
    campaign.save(update_fields=["status", "sent_at"])
    logger.info(
        "campaign %s sent: %s recipients materialised", campaign.pk, created
    )
    return created


@transaction.atomic
def process_due_jobs(now=None, owner=None):
    """Deliver every pending job whose time has passed.

    Returns a small report so the UI (and the management command) can show exactly
    what happened: how many campaigns were sent, which ones could not be delivered,
    and how many jobs are still waiting for their scheduled time.
    """
    now = now or timezone.now()
    due = (
        QueueJob.objects.select_for_update()
        .filter(status=QueueJobStatus.PENDING, scheduled_at__lte=now)
        .select_related("campaign", "campaign__subscriber_list")
        .order_by("scheduled_at")
    )
    if owner is not None:
        due = due.filter(campaign__owner=owner)

    sent = []
    failed = []
    for job in due:
        campaign = job.campaign
        if campaign.status != CampaignStatus.SCHEDULED:
            job.status = QueueJobStatus.DONE
            job.processed_at = now
            job.save(update_fields=["status", "processed_at"])
            failed.append(
                {"campaign": campaign, "reason": "Campaign was not in a scheduled state."}
            )
            continue
        try:
            count = _materialise_recipients(campaign, now)
        except CampaignStateError as exc:
            campaign.return_to_draft(str(exc))
            job.status = QueueJobStatus.DONE
            job.processed_at = now
            job.save(update_fields=["status", "processed_at"])
            failed.append({"campaign": campaign, "reason": str(exc)})
            continue

        job.status = QueueJobStatus.DONE
        job.processed_at = now
        job.save(update_fields=["status", "processed_at"])
        sent.append({"campaign": campaign, "recipients": count})

    waiting = QueueJob.objects.filter(status=QueueJobStatus.PENDING)
    if owner is not None:
        waiting = waiting.filter(campaign__owner=owner)

    return {
        "sent": sent,
        "failed": failed,
        "waiting": waiting.count(),
        "processed_at": now,
    }


def send_now(campaign, owner=None):
    """Queue a draft for immediate delivery and process it in the same request."""
    campaign.schedule(timezone.now())
    report = process_due_jobs(owner=owner or campaign.owner)
    return report
