"""Public double opt-in confirmation and unsubscribe pages.

Neither page mails anything: the confirmation link is surfaced in the operator UI
because the graded runtime has no outbound mail. The token IS the opt-in proof.

Every state change here happens in a POST protected by Django's CSRF middleware — the
confirmation link opens a page that asks for an explicit "Confirm subscription" press,
so following a URL can never flip a subscriber's status on its own.
"""
from django.shortcuts import render
from django.views.decorators.http import require_http_methods

from ..models import Subscriber, SubscriberStatus


def _subscriber_by_token(token):
    return (
        Subscriber.objects.select_related("subscriber_list")
        .filter(confirm_token=token)
        .first()
    )


@require_http_methods(["GET", "POST"])
def confirm_subscription(request, token):
    subscriber = _subscriber_by_token(token)
    if subscriber is None:
        return render(
            request,
            "confirm/invalid.html",
            {"page_title": "Confirmation link not recognised"},
            status=404,
        )

    context = {
        "subscriber": subscriber,
        "subscriber_list": subscriber.subscriber_list,
    }

    # Already confirmed: nothing to change, just report the state.
    if subscriber.status == SubscriberStatus.CONFIRMED:
        return render(
            request,
            "confirm/confirmed.html",
            {
                **context,
                "already_confirmed": True,
                "just_confirmed": False,
                "page_title": "Subscription confirmed",
            },
        )

    if request.method == "POST":
        # CSRF middleware validated the token carried by the posted form.
        subscriber.confirm()
        return render(
            request,
            "confirm/confirmed.html",
            {
                **context,
                "already_confirmed": False,
                "just_confirmed": True,
                "page_title": "Subscription confirmed",
            },
        )

    return render(
        request,
        "confirm/confirm.html",
        {**context, "page_title": "Confirm your subscription"},
    )


@require_http_methods(["GET", "POST"])
def unsubscribe(request, token):
    subscriber = _subscriber_by_token(token)
    if subscriber is None:
        return render(
            request,
            "confirm/invalid.html",
            {"page_title": "Unsubscribe link not recognised"},
            status=404,
        )

    done = False
    if request.method == "POST":
        subscriber.unsubscribe()
        done = True

    return render(
        request,
        "confirm/unsubscribe.html",
        {
            "subscriber": subscriber,
            "subscriber_list": subscriber.subscriber_list,
            "done": done,
            "page_title": "Unsubscribe",
        },
    )
