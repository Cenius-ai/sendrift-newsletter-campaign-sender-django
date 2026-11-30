"""Subscriber add / edit / delete."""
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from ..forms import SubscriberForm
from ..models import Subscriber, SubscriberList
from . import lists as list_views
from .common import owned_or_404


@login_required
@require_POST
def create(request, pk):
    subscriber_list = owned_or_404(SubscriberList, request.user, pk=pk)
    form = SubscriberForm(request.POST, subscriber_list=subscriber_list)
    if form.is_valid():
        subscriber = form.save(commit=False)
        subscriber.subscriber_list = subscriber_list
        subscriber.save()
        messages.success(
            request,
            f"{subscriber.email} added as pending. Copy the confirmation link from the row "
            "to complete the double opt-in.",
        )
        return redirect(subscriber_list.get_absolute_url())

    return render(
        request,
        "lists/detail.html",
        list_views._detail_context(request, subscriber_list, add_form=form),
        status=400,
    )


@login_required
def edit(request, pk):
    subscriber = get_object_or_404(
        Subscriber.objects.select_related("subscriber_list"),
        pk=pk,
        subscriber_list__owner=request.user,
    )
    if request.method == "POST":
        form = SubscriberForm(
            request.POST, instance=subscriber, subscriber_list=subscriber.subscriber_list
        )
        if form.is_valid():
            form.save()
            messages.success(request, "Subscriber updated.")
            return redirect(subscriber.subscriber_list.get_absolute_url())
        return render(
            request,
            "subscribers/edit.html",
            {
                "subscriber": subscriber,
                "form": form,
                "page_title": f"Edit {subscriber.email}",
                "active_nav": "lists",
            },
            status=400,
        )

    return render(
        request,
        "subscribers/edit.html",
        {
            "subscriber": subscriber,
            "form": SubscriberForm(instance=subscriber, subscriber_list=subscriber.subscriber_list),
            "page_title": f"Edit {subscriber.email}",
            "active_nav": "lists",
        },
    )


@login_required
@require_POST
def delete(request, pk):
    subscriber = get_object_or_404(
        Subscriber.objects.select_related("subscriber_list"),
        pk=pk,
        subscriber_list__owner=request.user,
    )
    subscriber_list = subscriber.subscriber_list
    email = subscriber.email
    subscriber.delete()
    messages.success(request, f"{email} removed from “{subscriber_list.name}”.")
    return redirect(subscriber_list.get_absolute_url())
