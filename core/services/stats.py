"""Engagement aggregation for campaigns and the dashboard summary."""
from django.db.models import Count, Q
from django.utils import timezone

from ..models import (
    Campaign,
    CampaignRecipient,
    CampaignStatus,
    QueueJob,
    QueueJobStatus,
    Subscriber,
    SubscriberList,
    SubscriberStatus,
)


def campaign_stats(campaign):
    """Counts recomputed from recipient rows so they can never double-count."""
    agg = campaign.recipients.aggregate(
        sent=Count("id"),
        opened=Count("id", filter=Q(opened_at__isnull=False)),
        clicked=Count("id", filter=Q(clicked_at__isnull=False)),
    )
    sent = agg["sent"] or 0
    opened = agg["opened"] or 0
    clicked = agg["clicked"] or 0
    return {
        "sent": sent,
        "opened": opened,
        "clicked": clicked,
        "open_rate": round(opened * 100 / sent, 1) if sent else 0.0,
        "click_rate": round(clicked * 100 / sent, 1) if sent else 0.0,
    }


def campaign_overview(user):
    """Campaign rows for the index and dashboard, annotated with live counts."""
    return (
        Campaign.objects.filter(owner=user)
        .select_related("subscriber_list", "template")
        .annotate(
            recipient_total=Count("recipients", distinct=True),
            open_total=Count(
                "recipients", filter=Q(recipients__opened_at__isnull=False), distinct=True
            ),
            click_total=Count(
                "recipients", filter=Q(recipients__clicked_at__isnull=False), distinct=True
            ),
        )
    )


def dashboard_summary(user):
    lists = SubscriberList.objects.filter(owner=user)
    subscribers = Subscriber.objects.filter(subscriber_list__owner=user)
    campaigns = campaign_overview(user)

    next_job = (
        QueueJob.objects.filter(status=QueueJobStatus.PENDING, campaign__owner=user)
        .select_related("campaign", "campaign__subscriber_list")
        .order_by("scheduled_at")
        .first()
    )

    confirmed = subscribers.filter(status=SubscriberStatus.CONFIRMED).count()
    total = subscribers.count()

    return {
        "list_count": lists.count(),
        "subscriber_count": total,
        "confirmed_count": confirmed,
        "pending_count": subscribers.filter(status=SubscriberStatus.PENDING).count(),
        "unsubscribed_count": subscribers.filter(
            status=SubscriberStatus.UNSUBSCRIBED
        ).count(),
        "confirmed_share": round(confirmed * 100 / total) if total else 0,
        "campaign_count": campaigns.count(),
        "sent_count": campaigns.filter(status=CampaignStatus.SENT).count(),
        "scheduled_count": campaigns.filter(status=CampaignStatus.SCHEDULED).count(),
        "draft_count": campaigns.filter(status=CampaignStatus.DRAFT).count(),
        "next_job": next_job,
        "next_scheduled": next_job.campaign if next_job else None,
        "recent_campaigns": campaigns[:5],
        "queue_pending": QueueJob.objects.filter(
            status=QueueJobStatus.PENDING, campaign__owner=user
        ).count(),
        "now": timezone.now(),
    }


def engagement_totals(user):
    """Aggregate engagement across every sent campaign for the dashboard."""
    agg = CampaignRecipient.objects.filter(
        campaign__owner=user, campaign__status=CampaignStatus.SENT
    ).aggregate(
        sent=Count("id"),
        opened=Count("id", filter=Q(opened_at__isnull=False)),
        clicked=Count("id", filter=Q(clicked_at__isnull=False)),
    )
    sent = agg["sent"] or 0
    opened = agg["opened"] or 0
    clicked = agg["clicked"] or 0
    return {
        "sent": sent,
        "opened": opened,
        "clicked": clicked,
        "open_rate": round(opened * 100 / sent, 1) if sent else 0.0,
        "click_rate": round(clicked * 100 / sent, 1) if sent else 0.0,
    }
