"""URLs for the newsletter core. All operator routes require a signed-in session."""
from django.urls import path

from .views import campaigns, confirm, dashboard, lists, queue, subscribers, tracking
from .views import templates as template_views

urlpatterns = [
    # Dashboard
    path("", dashboard.index, name="dashboard"),
    path("health/", dashboard.health, name="health"),
    # Lists
    path("lists/", lists.index, name="list_index"),
    path("lists/<int:pk>/", lists.detail, name="list_detail"),
    path("lists/<int:pk>/edit/", lists.edit, name="list_edit"),
    path("lists/<int:pk>/delete/", lists.delete, name="list_delete"),
    path("lists/<int:pk>/subscribers/", subscribers.create, name="subscriber_create"),
    # Subscribers
    path("subscribers/<int:pk>/edit/", subscribers.edit, name="subscriber_edit"),
    path("subscribers/<int:pk>/delete/", subscribers.delete, name="subscriber_delete"),
    # Public opt-in / opt-out
    path("confirm/<uuid:token>/", confirm.confirm_subscription, name="confirm_subscription"),
    path("u/<uuid:token>/", confirm.unsubscribe, name="unsubscribe"),
    # Templates
    path("templates/", template_views.index, name="template_index"),
    path("templates/new/", template_views.create, name="template_new"),
    path("templates/preview/", template_views.preview, name="template_preview"),
    path("templates/<int:pk>/edit/", template_views.edit, name="template_edit"),
    path("templates/<int:pk>/delete/", template_views.delete, name="template_delete"),
    # Campaigns
    path("campaigns/", campaigns.index, name="campaign_index"),
    path("campaigns/new/", campaigns.create, name="campaign_new"),
    path("campaigns/<int:pk>/", campaigns.detail, name="campaign_detail"),
    path("campaigns/<int:pk>/preview/", campaigns.preview, name="campaign_preview"),
    path("campaigns/<int:pk>/schedule/", campaigns.schedule, name="campaign_schedule"),
    path("campaigns/<int:pk>/send-now/", campaigns.send_now, name="campaign_send_now"),
    path(
        "campaigns/<int:pk>/recipients/<int:recipient_id>/",
        campaigns.message,
        name="campaign_message",
    ),
    # Queue
    path("queue/", queue.index, name="queue_index"),
    path("queue/process/", queue.process, name="queue_process"),
    # Public tracking
    path("t/<uuid:token>/open.gif", tracking.open_pixel, name="track_open"),
    path("t/<uuid:token>/open/", tracking.record_open, name="track_open_record"),
    path("c/<uuid:token>/click/", tracking.click, name="track_click"),
]
