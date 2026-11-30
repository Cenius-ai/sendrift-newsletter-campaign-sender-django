"""Reusable message templates with merge tags and a rendered preview."""
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.http import HttpResponseBadRequest
from django.shortcuts import redirect, render
from django.views.decorators.http import require_POST

from ..forms import MessageTemplateForm
from ..merge import merge_tag_options, render_merge_tags, sample_values
from ..models import MessageTemplate
from .common import owned_or_404


def _preview_context(subject="", body=""):
    values = sample_values()
    return {
        "preview_subject": render_merge_tags(subject, values),
        "preview_body": render_merge_tags(body, values),
        "preview_reason": "Sample values: Marta · marta@fernwoodstudio.com · Field Notes Weekly",
    }


def _render_editor(request, form, template, status=200):
    return render(
        request,
        "templates/edit.html",
        {
            "form": form,
            "template": template,
            "merge_tags": merge_tag_options(),
            "initial_preview": _preview_context(
                subject=form["subject"].value() or "",
                body=form["body"].value() or "",
            ),
            "page_title": f"Edit {template.name}" if template else "New template",
            "active_nav": "templates",
        },
        status=status,
    )


@login_required
def index(request):
    templates = MessageTemplate.objects.filter(owner=request.user).order_by("-updated_at")
    return render(
        request,
        "templates/index.html",
        {
            "templates": templates,
            "merge_tags": merge_tag_options(),
            "page_title": "Templates",
            "active_nav": "templates",
        },
    )


@login_required
def create(request):
    owner = request.user
    if request.method == "POST":
        form = MessageTemplateForm(request.POST, owner=owner)
        if form.is_valid():
            template = form.save(commit=False)
            template.owner = owner
            template.save()
            messages.success(request, f"Template “{template.name}” saved.")
            return redirect("template_edit", pk=template.pk)
        return _render_editor(request, form, template=None, status=400)

    return _render_editor(request, MessageTemplateForm(owner=owner), template=None)


@login_required
def edit(request, pk):
    template = owned_or_404(MessageTemplate, request.user, pk=pk)
    if request.method == "POST":
        form = MessageTemplateForm(request.POST, instance=template, owner=request.user)
        if form.is_valid():
            form.save()
            messages.success(request, "Template saved.")
            return redirect("template_edit", pk=template.pk)
        return _render_editor(request, form, template=template, status=400)

    return _render_editor(
        request, MessageTemplateForm(instance=template, owner=request.user), template=template
    )


@login_required
def delete(request, pk):
    template = owned_or_404(MessageTemplate, request.user, pk=pk)
    if request.method == "POST":
        in_use = template.campaigns.count()
        if in_use:
            messages.error(
                request,
                f"“{template.name}” is used by {in_use} campaign(s), so it is kept "
                "to preserve their history. Rename or edit it instead.",
            )
            return redirect("template_edit", pk=template.pk)
        name = template.name
        template.delete()
        messages.success(request, f"Template “{name}” deleted.")
        return redirect("template_index")

    return render(
        request,
        "templates/delete.html",
        {
            "template": template,
            "campaign_total": template.campaigns.count(),
            "page_title": f"Delete {template.name}",
            "active_nav": "templates",
        },
    )


@login_required
@require_POST
def preview(request):
    """Return the rendered message fragment for the editor or the compose panel."""
    template_id = request.POST.get("template", "").strip()
    if template_id:
        template = owned_or_404(MessageTemplate, request.user, pk=template_id)
        body = request.POST.get("body", "")
        subject = request.POST.get("subject", "").strip() or template.subject
        html = render(
            request,
            "partials/message_preview.html",
            _preview_context(subject=subject, body=body or template.body),
        )
        return html

    body = request.POST.get("body", "")
    subject = request.POST.get("subject", "")
    if not body.strip() and not subject.strip():
        return HttpResponseBadRequest("Nothing to preview.")
    return render(
        request, "partials/message_preview.html", _preview_context(subject=subject, body=body)
    )
