"""Small object factories shared by the test modules."""
from datetime import timedelta

from django.contrib.auth import get_user_model
from django.utils import timezone

from core.models import (
    Campaign,
    CampaignRecipient,
    CampaignStatus,
    Subscriber,
    SubscriberList,
    SubscriberStatus,
    MessageTemplate,
)

PASSWORD = "password123"


def make_user(email="operator@example.com", password=PASSWORD, username=None):
    User = get_user_model()
    return User.objects.create_user(
        email=email,
        username=username or email.split("@")[0].replace(".", "-"),
        password=password,
    )


def make_list(owner, name="Field Notes Weekly", description="Weekly dispatch."):
    return SubscriberList.objects.create(
        owner=owner, name=name, description=description
    )


def make_subscriber(
    subscriber_list,
    email="ada@example.com",
    name="Ada Lindqvist",
    status=SubscriberStatus.CONFIRMED,
):
    return Subscriber.objects.create(
        subscriber_list=subscriber_list,
        email=email,
        name=name,
        status=status,
        confirmed_at=timezone.now() if status == SubscriberStatus.CONFIRMED else None,
    )


def make_template(owner, name="Field Notes — weekly", subject="{{first_name}}, this week"):
    return MessageTemplate.objects.create(
        owner=owner,
        name=name,
        subject=subject,
        body="Hi {{first_name}},\n\nNews for {{list_name}}.\n\nUnsubscribe: {{unsubscribe_url}}",
    )


def make_campaign(
    owner,
    subscriber_list,
    template,
    name="Field Notes #34",
    status=CampaignStatus.DRAFT,
    scheduled_at=None,
    sent_at=None,
):
    return Campaign.objects.create(
        owner=owner,
        name=name,
        subject=template.subject,
        subscriber_list=subscriber_list,
        template=template,
        status=status,
        scheduled_at=scheduled_at,
        sent_at=sent_at,
    )


def make_recipient(campaign, subscriber, opened=False, clicked=False, sent_at=None):
    sent_at = sent_at or timezone.now() - timedelta(hours=2)
    return CampaignRecipient.objects.create(
        campaign=campaign,
        subscriber=subscriber,
        email_snapshot=subscriber.email,
        name_snapshot=subscriber.name,
        sent_at=sent_at,
        opened_at=sent_at + timedelta(minutes=30) if opened else None,
        clicked_at=sent_at + timedelta(hours=1) if clicked else None,
    )
