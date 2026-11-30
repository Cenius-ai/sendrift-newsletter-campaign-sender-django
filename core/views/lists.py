"""Subscriber list CRUD."""
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db.models import Count, Q
from django.shortcuts import redirect, render
from django.views.decorators.http import require_POST

from ..forms import ListForm, SubscriberFilterForm, SubscriberForm
from ..models import SubscriberList, SubscriberStatus
from .common import owned_or_404

STATUS_VALUES = [choice.value for choice in SubscriberStatus]


def _lists_with_counts(user):
    return (
        SubscriberList.objects.filter(owner=user)
        .annotate(
            total_count=Count("subscribers", distinct=True),
            confirmed_count=Count(
                "subscribers",
                filter=Q(subscribers__status=SubscriberStatus.CONFIRMED),
                distinct=True,
            ),
            pending_count=Count(
                "subscribers",
                filter=Q(subscribers__status=SubscriberStatus.PENDING),
                distinct=True,
            ),
            campaign_count=Count("campaigns", distinct=True),
        )
        .order_by("name")
    )


def _detail_context(request, subscriber_list, *, add_form=None, edit_form=None):
    """Shared context builder so failed POSTs can re-render the detail page."""
    status_filter = request.GET.get("status", "").strip()
    if status_filter not in STATUS_VALUES:
        status_filter = ""
    query = request.GET.get("q", "").strip()

    subscribers = subscriber_list.subscribers.all()
    if status_filter:
        subscribers = subscribers.filter(status=status_filter)
    if query:
        subscribers = subscribers.filter(email__icontains=query)

    all_subscribers = subscriber_list.subscribers.all()
    counts = {
        "total": all_subscribers.count(),
        "confirmed": all_subscribers.filter(status=SubscriberStatus.CONFIRMED).count(),
        "pending": all_subscribers.filter(status=SubscriberStatus.PENDING).count(),
        "unsubscribed": all_subscribers.filter(status=SubscriberStatus.UNSUBSCRIBED).count(),
    }

    add_form = add_form or SubscriberForm(subscriber_list=subscriber_list)
    if counts["total"] == 0:
        add_form.fields["email"].widget.attrs["autofocus"] = True

    return {
        "subscriber_list": subscriber_list,
        "subscribers": subscribers,
        "counts": counts,
        "status_filter": status_filter,
        "query": query,
        "add_form": add_form,
        "edit_form": edit_form or ListForm(instance=subscriber_list, owner=request.user),
        "filter_form": SubscriberFilterForm(
            initial={"status": status_filter, "q": query}
        ),
        "status_choices": SubscriberStatus.choices,
        "page_title": subscriber_list.name,
        "active_nav": "lists",
    }


@login_required
def index(request):
    owner = request.user
    if request.method == "POST":
        form = ListForm(request.POST, owner=owner)
        if form.is_valid():
            subscriber_list = form.save(commit=False)
            subscriber_list.owner = owner
            subscriber_list.save()
            messages.success(request, f"“{subscriber_list.name}” created. Add your first subscriber.")
            return redirect(subscriber_list.get_absolute_url())
        messages.error(request, "The list was not created. Check the highlighted field.")
    else:
        form = ListForm(owner=owner)

    return render(
        request,
        "lists/index.html",
        {
            "lists": _lists_with_counts(owner),
            "form": form,
            "page_title": "Lists",
            "active_nav": "lists",
        },
        status=200 if request.method == "GET" or form.is_valid() else 400,
    )


@login_required
def detail(request, pk):
    subscriber_list = owned_or_404(SubscriberList, request.user, pk=pk)
    return render(request, "lists/detail.html", _detail_context(request, subscriber_list))


@login_required
def edit(request, pk):
    subscriber_list = owned_or_404(SubscriberList, request.user, pk=pk)
    if request.method == "POST":
        form = ListForm(request.POST, instance=subscriber_list, owner=request.user)
        if form.is_valid():
            form.save()
            messages.success(request, "List details saved.")
            return redirect(subscriber_list.get_absolute_url())
        return render(
            request,
            "lists/detail.html",
            _detail_context(request, subscriber_list, edit_form=form),
            status=400,
        )

    return render(
        request,
        "lists/edit.html",
        {
            "subscriber_list": subscriber_list,
            "form": ListForm(instance=subscriber_list, owner=request.user),
            "page_title": f"Edit {subscriber_list.name}",
            "active_nav": "lists",
        },
    )


@login_required
def delete(request, pk):
    subscriber_list = owned_or_404(SubscriberList, request.user, pk=pk)
    if request.method == "POST":
        name = subscriber_list.name
        subscriber_list.delete()
        messages.success(request, f"“{name}” and its subscribers were deleted.")
        return redirect("list_index")

    return render(
        request,
        "lists/delete.html",
        {
            "subscriber_list": subscriber_list,
            "subscriber_total": subscriber_list.subscribers.count(),
            "campaign_total": subscriber_list.campaigns.count(),
            "page_title": f"Delete {subscriber_list.name}",
            "active_nav": "lists",
        },
    )
