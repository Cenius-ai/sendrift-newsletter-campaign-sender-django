"""Django forms: every write in Sendrift is validated here and re-checked server-side."""
from datetime import timedelta

from django import forms
from django.utils import timezone

from sendrift.formutils import AriaInvalidMixin

from .models import (
    Campaign,
    MessageTemplate,
    Subscriber,
    SubscriberList,
    SubscriberStatus,
)

INPUT = {"class": "input"}
TEXTAREA = {"class": "textarea", "rows": 12}
SELECT = {"class": "select"}


class ListForm(AriaInvalidMixin, forms.ModelForm):
    class Meta:
        model = SubscriberList
        fields = ["name", "description"]
        widgets = {
            "name": forms.TextInput(
                attrs={
                    **INPUT,
                    "placeholder": "Field Notes Weekly",
                    "maxlength": 120,
                    "autocomplete": "off",
                }
            ),
            "description": forms.Textarea(
                attrs={
                    "class": "textarea",
                    "rows": 3,
                    "placeholder": "Who reads this list, and what do they get?",
                }
            ),
        }

    def __init__(self, *args, owner=None, **kwargs):
        self.owner = owner
        super().__init__(*args, **kwargs)
        self.fields["description"].required = False
        self.fields["name"].help_text = "Shown everywhere this list appears. Must be unique to you."

    def clean_name(self):
        name = self.cleaned_data["name"].strip()
        if not name:
            raise forms.ValidationError("Give the list a name.")
        duplicates = SubscriberList.objects.filter(owner=self.owner, name__iexact=name)
        if self.instance.pk:
            duplicates = duplicates.exclude(pk=self.instance.pk)
        if duplicates.exists():
            raise forms.ValidationError("You already have a list with that name.")
        return name


class SubscriberForm(AriaInvalidMixin, forms.ModelForm):
    class Meta:
        model = Subscriber
        fields = ["email", "name"]
        widgets = {
            "email": forms.EmailInput(
                attrs={
                    **INPUT,
                    "placeholder": "reader@example.com",
                    "autocomplete": "off",
                }
            ),
            "name": forms.TextInput(
                attrs={**INPUT, "placeholder": "Reader name (optional)", "autocomplete": "off"}
            ),
        }

    def __init__(self, *args, subscriber_list=None, **kwargs):
        self.subscriber_list = subscriber_list
        super().__init__(*args, **kwargs)
        self.fields["name"].required = False

    def clean_email(self):
        email = self.cleaned_data["email"].strip().lower()
        if not email:
            raise forms.ValidationError("Enter an email address.")
        duplicates = Subscriber.objects.filter(
            subscriber_list=self.subscriber_list, email=email
        )
        if self.instance.pk:
            duplicates = duplicates.exclude(pk=self.instance.pk)
        if duplicates.exists():
            raise forms.ValidationError(
                "That email is already on this list. Edit the existing subscriber instead."
            )
        return email


class SubscriberFilterForm(AriaInvalidMixin, forms.Form):
    """Status + search facets shown in the rail on a list detail page."""

    status = forms.ChoiceField(
        required=False,
        choices=[("", "All")] + list(SubscriberStatus.choices),
        widget=forms.Select(attrs={"class": "select"}),
    )
    q = forms.CharField(
        required=False,
        label="Search email",
        widget=forms.SearchInput(
            attrs={"class": "input", "placeholder": "reader@example.com"}
        ),
    )


class MessageTemplateForm(AriaInvalidMixin, forms.ModelForm):
    class Meta:
        model = MessageTemplate
        fields = ["name", "subject", "body"]
        widgets = {
            "name": forms.TextInput(
                attrs={
                    **INPUT,
                    "placeholder": "Field Notes — monthly issue",
                    "autocomplete": "off",
                }
            ),
            "subject": forms.TextInput(
                attrs={**INPUT, "placeholder": "{{first_name}}, this month in the field"}
            ),
            "body": forms.Textarea(
                attrs={
                    **TEXTAREA,
                    "placeholder": "Hi {{first_name}},\n\nHere is what landed this month…",
                    "spellcheck": "true",
                }
            ),
        }

    def __init__(self, *args, owner=None, **kwargs):
        self.owner = owner
        super().__init__(*args, **kwargs)
        self.fields["name"].help_text = "Must be unique to you."
        self.fields["subject"].help_text = (
            "Merge tags work here too: {{first_name}}, {{email}}, {{list_name}}."
        )
        self.fields["body"].help_text = (
            "Plain text. Line breaks are preserved and merge tags fill in per recipient."
        )
        # Keep whitespace intact so clean_body can give a specific message.
        self.fields["body"].strip = False

    def clean_name(self):
        name = self.cleaned_data["name"].strip()
        duplicates = MessageTemplate.objects.filter(owner=self.owner, name__iexact=name)
        if self.instance.pk:
            duplicates = duplicates.exclude(pk=self.instance.pk)
        if duplicates.exists():
            raise forms.ValidationError("You already have a template with that name.")
        return name

    def clean_body(self):
        body = self.cleaned_data["body"]
        if not body.strip():
            raise forms.ValidationError("The message body cannot be blank.")
        return body


class CampaignForm(AriaInvalidMixin, forms.ModelForm):
    subject = forms.CharField(
        required=False,
        label="Subject override",
        help_text="Leave blank to use the template's subject.",
        widget=forms.TextInput(
            attrs={**INPUT, "placeholder": "Optional — defaults to the template subject"}
        ),
    )

    class Meta:
        model = Campaign
        fields = ["name", "subscriber_list", "template", "subject"]
        widgets = {
            "name": forms.TextInput(
                attrs={
                    **INPUT,
                    "placeholder": "Field Notes — March issue",
                    "autocomplete": "off",
                }
            ),
            "subscriber_list": forms.Select(attrs=SELECT),
            "template": forms.Select(attrs=SELECT),
        }

    def __init__(self, *args, owner=None, **kwargs):
        self.owner = owner
        super().__init__(*args, **kwargs)
        self.fields["subscriber_list"].queryset = SubscriberList.objects.filter(
            owner=owner
        ).order_by("name")
        self.fields["template"].queryset = MessageTemplate.objects.filter(owner=owner).order_by("name")
        self.fields["subscriber_list"].empty_label = "Choose a list"
        self.fields["template"].empty_label = "Choose a template"
        self.fields["subscriber_list"].help_text = (
            "Only confirmed subscribers on the chosen list will receive this campaign."
        )

    def clean_name(self):
        name = self.cleaned_data["name"].strip()
        duplicates = Campaign.objects.filter(owner=self.owner, name__iexact=name)
        if self.instance.pk:
            duplicates = duplicates.exclude(pk=self.instance.pk)
        if duplicates.exists():
            raise forms.ValidationError("You already have a campaign with that name.")
        return name


class ScheduleForm(AriaInvalidMixin, forms.Form):
    scheduled_at = forms.DateTimeField(
        label="Send at",
        input_formats=["%Y-%m-%dT%H:%M", "%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M"],
        widget=forms.DateTimeInput(
            attrs={"type": "datetime-local", "class": "input"},
            format="%Y-%m-%dT%H:%M",
        ),
        help_text="Times use the workspace timezone (UTC unless TIME_ZONE is set).",
    )

    def clean_scheduled_at(self):
        when = self.cleaned_data["scheduled_at"]
        if when <= timezone.now() - timedelta(seconds=60):
            raise forms.ValidationError(
                "Pick a time in the future. Use “Send now” to deliver immediately."
            )
        return when
