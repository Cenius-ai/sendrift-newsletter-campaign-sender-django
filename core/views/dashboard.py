"""Dashboard summary screen."""
from django.contrib.auth.decorators import login_required
from django.http import HttpResponse
from django.shortcuts import render

from ..services.stats import dashboard_summary, engagement_totals


def health(request):
    return HttpResponse("ok", content_type="text/plain")


@login_required
def index(request):
    summary = dashboard_summary(request.user)
    return render(
        request,
        "dashboard/index.html",
        {
            "summary": summary,
            "engagement": engagement_totals(request.user),
            "page_title": "Dashboard",
            "active_nav": "dashboard",
        },
    )
