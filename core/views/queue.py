"""Send queue page and the on-demand processing action."""
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from ..models import QueueJob, QueueJobStatus
from ..services.delivery import process_due_jobs


@login_required
def index(request):
    jobs = (
        QueueJob.objects.filter(campaign__owner=request.user)
        .select_related("campaign", "campaign__subscriber_list")
        .order_by("-scheduled_at")
    )
    pending = [job for job in jobs if job.status == QueueJobStatus.PENDING]
    due_count = len([job for job in pending if job.scheduled_at <= timezone.now()])

    return render(
        request,
        "queue/index.html",
        {
            "jobs": jobs,
            "pending_count": len(pending),
            "due_count": due_count,
            "now": timezone.now(),
            "page_title": "Send queue",
            "active_nav": "queue",
        },
    )


@login_required
@require_POST
def process(request):
    report = process_due_jobs(owner=request.user)
    sent = report["sent"]
    failed = report["failed"]
    waiting = report["waiting"]

    if sent:
        total = sum(item["recipients"] for item in sent)
        names = ", ".join(item["campaign"].name for item in sent)
        messages.success(
            request,
            f"Delivered {len(sent)} campaign(s) to {total} recipient(s): {names}.",
        )
    if failed:
        for item in failed:
            messages.error(request, f"{item['campaign'].name}: {item['reason']}")
    if not sent and not failed:
        messages.info(
            request,
            f"No jobs were due. {waiting} job(s) are still waiting for their scheduled time.",
        )
    return redirect("queue_index")
