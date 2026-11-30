"""Recipient open and click tracking.

Every state change is a POST protected by Django's CSRF middleware and scoped to the
signed-in operator. The 1x1 pixel URL stays a pure GET asset: it always returns the GIF
and never writes, so visiting a URL cannot inflate a campaign's counters.
"""
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_POST

from ..models import CampaignRecipient

# 1x1 transparent GIF.
PIXEL_GIF = (
    b"GIF89a\x01\x00\x01\x00\x80\x00\x00\x00\x00\x00\xff\xff\xff!"
    b"\xf9\x04\x01\x00\x00\x00\x00,\x00\x00\x00\x00\x01\x00\x01\x00"
    b"\x00\x02\x02D\x01\x00;"
)


def _owned_recipient(user, token):
    return get_object_or_404(
        CampaignRecipient.objects.select_related("campaign"),
        token=token,
        campaign__owner=user,
    )


@never_cache
def open_pixel(request, token):
    """Return the tracking image. Read-only: an open is recorded by `record_open`."""
    response = HttpResponse(PIXEL_GIF, content_type="image/gif")
    response["Content-Length"] = str(len(PIXEL_GIF))
    response["Cache-Control"] = "no-store, no-cache, must-revalidate, max-age=0"
    return response


@login_required
@require_POST
def record_open(request, token):
    recipient = _owned_recipient(request.user, token)
    if recipient.record_open():
        messages.success(request, f"First open recorded for {recipient.email_snapshot}.")
    else:
        messages.info(
            request, f"{recipient.email_snapshot} had already opened this campaign."
        )
    return redirect(
        "campaign_message", pk=recipient.campaign_id, recipient_id=recipient.pk
    )


@login_required
@require_POST
def click(request, token):
    recipient = _owned_recipient(request.user, token)
    recipient.record_click()
    messages.success(
        request,
        f"Click recorded for {recipient.email_snapshot} — opened "
        f"\u201c{recipient.campaign.name}\u201d.",
    )
    return redirect(recipient.campaign.get_absolute_url())
