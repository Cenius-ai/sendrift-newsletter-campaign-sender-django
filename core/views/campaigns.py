"""Campaign composition, detail, preview, scheduling and the recipient message view."""
from datetime import timedelta

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from ..forms import CampaignForm, ScheduleForm
from ..merge import render_merge_tags, recipient_values, sample_values, subscriber_values
from ..models import (
    Campaign,
    CampaignRecipient,
    CampaignStateError,
    CampaignStatus,
    MessageTemplate,
    SubscriberStatus,
)
from ..services.delivery import process_due_jobs
from ..services.stats import campaign_overview, campaign_stats
from .common import base_url, owned_or_404

STATUS_VALUES = [choice.value for choice in CampaignStatus]


def _preview_values(campaign, request):
    """Merge values resolved against the list's first confirmed subscriber."""
    first = (
        campaign.subscriber_list.subscribers.filter(status=SubscriberStatus.CONFIRMED)
        .order_by("email")
        .first()
    )
    if first is None:
        return sample_values(), None
    return subscriber_values(first, campaign.subscriber_list.name, base_url(request)), first


def _render_campaign_preview(request, campaign):
    values, _first = _preview_values(campaign, request)
    return render(
        request,
        "partials/message_preview.html",
        {
            "preview_subject": render_merge_tags(campaign.subject, values),
            "preview_body": render_merge_tags(campaign.template.body, values),
            "preview_reason": (
                f"Merge tags resolved for {values['first_name']} · {values['email']}"
            ),
        },
    )


def _detail_context(request, campaign, schedule_form=None):
    values, first = _preview_values(campaign, request)
    if schedule_form is None:
        schedule_initial = timezone.localtime(timezone.now() + timedelta(hours=1)).strftime(
            "%Y-%m-%dT%H:%M"
        )
        schedule_form = ScheduleForm(initial={"scheduled_at": schedule_initial})

    return {
        "campaign": campaign,
        "job": getattr(campaign, "queue_job", None),
        "stats": campaign_stats(campaign),
        "recipients": campaign.recipients.all() if campaign.is_sent else [],
        "schedule_form": schedule_form,
        "confirmed_count": campaign.confirmed_recipient_count(),
        "preview_subject": render_merge_tags(campaign.subject, values),
        "preview_body": render_merge_tags(campaign.template.body, values),
        "preview_reason": (
            f"Merge tags resolved for {values['first_name']} · {values['email']}"
            if first
            else "No confirmed subscriber yet — sample values shown."
        ),
        "page_title": campaign.name,
        "active_nav": "campaigns",
    }


@login_required
def index(request):
    status_filter = request.GET.get("status", "").strip()
    if status_filter not in STATUS_VALUES:
        status_filter = ""

    campaigns = campaign_overview(request.user)
    counts = {
        "all": campaigns.count(),
        "draft": campaigns.filter(status=CampaignStatus.DRAFT).count(),
        "scheduled": campaigns.filter(status=CampaignStatus.SCHEDULED).count(),
        "sent": campaigns.filter(status=CampaignStatus.SENT).count(),
    }
    if status_filter:
        campaigns = campaigns.filter(status=status_filter)

    return render(
        request,
        "campaigns/index.html",
        {
            "campaigns": campaigns,
            "status_filter": status_filter,
            "counts": counts,
            "status_choices": CampaignStatus.choices,
            "has_templates": MessageTemplate.objects.filter(owner=request.user).exists(),
            "page_title": "Campaigns",
            "active_nav": "campaigns",
        },
    )


def _compose_defaults(request):
    owner = request.user
    templates = list(MessageTemplate.objects.filter(owner=owner).order_by("name"))
    initial_preview = None
    if templates:
        values = sample_values()
        first_template = templates[0]
        initial_preview = {
            "preview_subject": render_merge_tags(first_template.subject, values),
            "preview_body": render_merge_tags(first_template.body, values),
            "preview_reason": (
                "Sample values shown until you save the draft. "
                "Open the campaign to preview against a real recipient."
            ),
        }
    return templates, initial_preview


@login_required
def create(request):
    owner = request.user
    templates, initial_preview = _compose_defaults(request)

    if request.method == "POST":
        form = CampaignForm(request.POST, owner=owner)
        if form.is_valid():
            campaign = form.save(commit=False)
            campaign.owner = owner
            campaign.status = CampaignStatus.DRAFT
            override = (form.cleaned_data.get("subject") or "").strip()
            campaign.subject = override or campaign.template.subject
            campaign.save()
            messages.success(
                request, "Draft saved. Preview it, then schedule it or send it now."
            )
            return redirect("campaign_detail", pk=campaign.pk)
        messages.error(request, "The draft was not saved. Check the highlighted fields.")
        return render(
            request,
            "campaigns/new.html",
            {
                "form": form,
                "templates": templates,
                "initial_preview": initial_preview,
                "page_title": "Compose campaign",
                "active_nav": "campaigns",
            },
            status=400,
        )

    return render(
        request,
        "campaigns/new.html",
        {
            "form": CampaignForm(owner=owner),
            "templates": templates,
            "initial_preview": initial_preview,
            "page_title": "Compose campaign",
            "active_nav": "campaigns",
        },
    )


@login_required
def detail(request, pk):
    campaign = owned_or_404(Campaign, request.user, pk=pk)
    return render(request, "campaigns/detail.html", _detail_context(request, campaign))


@login_required
@require_POST
def preview(request, pk):
    campaign = owned_or_404(Campaign, request.user, pk=pk)
    return _render_campaign_preview(request, campaign)


@login_required
@require_POST
def schedule(request, pk):
    campaign = owned_or_404(Campaign, request.user, pk=pk)
    form = ScheduleForm(request.POST)
    if not form.is_valid():
        return render(
            request,
            "campaigns/detail.html",
            _detail_context(request, campaign, schedule_form=form),
            status=400,
        )

    try:
        campaign.schedule(form.cleaned_data["scheduled_at"])
    except CampaignStateError as exc:
        messages.error(request, str(exc))
        return redirect("campaign_detail", pk=campaign.pk)

    messages.success(
        request,
        f"Scheduled for {timezone.localtime(campaign.scheduled_at).strftime('%d %b %Y, %H:%M')}. "
        "The job is waiting in the send queue.",
    )
    return redirect("campaign_detail", pk=campaign.pk)


@login_required
@require_POST
def send_now(request, pk):
    campaign = owned_or_404(Campaign, request.user, pk=pk)
    try:
        campaign.schedule(timezone.now())
    except CampaignStateError as exc:
        messages.error(request, str(exc))
        return redirect("campaign_detail", pk=campaign.pk)

    report = process_due_jobs(owner=request.user)
    delivered = [item for item in report["sent"] if item["campaign"].pk == campaign.pk]
    if delivered:
        messages.success(
            request,
            f"Sent to {delivered[0]['recipients']} confirmed recipient(s). "
            "Open a recipient message to exercise the open pixel and click tracking.",
        )
    else:
        failure = next(
            (item["reason"] for item in report["failed"] if item["campaign"].pk == campaign.pk),
            "The campaign could not be delivered.",
        )
        messages.error(request, failure)
    return redirect("campaign_detail", pk=campaign.pk)


@login_required
def message(request, pk, recipient_id):
    campaign = owned_or_404(Campaign, request.user, pk=pk)
    recipient = get_object_or_404(CampaignRecipient, pk=recipient_id, campaign=campaign)
    values = recipient_values(recipient, campaign.subscriber_list.name, base_url(request))

    return render(
        request,
        "campaigns/message.html",
        {
            "campaign": campaign,
            "recipient": recipient,
            "message_subject": render_merge_tags(campaign.subject, values),
            "message_body": render_merge_tags(campaign.template.body, values),
            "unsubscribe_url": values["unsubscribe_url"],
            "page_title": f"Message for {recipient.email_snapshot}",
            "active_nav": "campaigns",
        },
    )
