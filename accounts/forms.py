"""Forms for operator sign-up and sign-in."""
import re

from django import forms
from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError

from sendrift.formutils import AriaInvalidMixin

EMAIL_OR_HANDLE_ERROR = (
    "Those credentials were not accepted. Check your email and password, then try again."
)


class LoginForm(AriaInvalidMixin, forms.Form):
    identifier = forms.CharField(
        label="Email or username",
        max_length=254,
        widget=forms.EmailInput(
            attrs={
                "autocomplete": "username",
                "autofocus": True,
                "placeholder": "you@example.com",
                "class": "input",
            }
        ),
    )
    password = forms.CharField(
        label="Password",
        widget=forms.PasswordInput(
            attrs={"autocomplete": "current-password", "class": "input"}
        ),
    )

    def clean(self):
        cleaned = super().clean()
        # A single non-enumerating message is added by the view; nothing to leak here.
        return cleaned


class SignupForm(AriaInvalidMixin, forms.Form):
    email = forms.EmailField(
        label="Work email",
        max_length=254,
        widget=forms.EmailInput(
            attrs={
                "autocomplete": "email",
                "autofocus": True,
                "placeholder": "you@example.com",
                "class": "input",
            }
        ),
    )
    password = forms.CharField(
        label="Password",
        help_text="At least 8 characters. Avoid common or all-numeric passwords.",
        widget=forms.PasswordInput(
            attrs={"autocomplete": "new-password", "class": "input"}
        ),
    )
    password_confirm = forms.CharField(
        label="Confirm password",
        widget=forms.PasswordInput(
            attrs={"autocomplete": "new-password", "class": "input"}
        ),
    )

    def clean_email(self):
        email = self.cleaned_data["email"].strip().lower()
        if get_user_model().objects.filter(email__iexact=email).exists():
            raise ValidationError("An account with that email already exists. Sign in instead.")
        return email

    def clean_password(self):
        password = self.cleaned_data["password"]
        try:
            validate_password(password)
        except ValidationError as exc:
            raise ValidationError(list(exc.messages)) from exc
        return password

    def clean(self):
        cleaned = super().clean()
        password = cleaned.get("password")
        confirm = cleaned.get("password_confirm")
        if password and confirm and password != confirm:
            self.add_error("password_confirm", "The two passwords do not match.")
        return cleaned

    def build_username(self, email):
        """Derive a unique handle from the email local part."""
        User = get_user_model()
        base = re.sub(r"[^A-Za-z0-9_.+-]", "", email.split("@")[0]) or "operator"
        candidate = base[:30]
        suffix = 1
        while User.objects.filter(username__iexact=candidate).exists():
            suffix += 1
            candidate = f"{base[:26]}{suffix}"
        return candidate
