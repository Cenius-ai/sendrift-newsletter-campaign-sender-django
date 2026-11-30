"""Sign-in, sign-up and sign-out views."""
from django.contrib import messages
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth import get_user_model
from django.shortcuts import redirect, render
from django.urls import reverse
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST

from .forms import EMAIL_OR_HANDLE_ERROR, LoginForm, SignupForm


def _safe_redirect_target(request, candidate):
    if not candidate:
        return None
    if url_has_allowed_host_and_scheme(
        candidate,
        allowed_hosts={request.get_host()},
        require_https=request.is_secure(),
    ):
        return candidate
    return None


def login_view(request):
    if request.user.is_authenticated:
        return redirect("dashboard")

    next_url = request.POST.get("next") or request.GET.get("next") or ""
    form = LoginForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        user = authenticate(
            request,
            username=form.cleaned_data["identifier"],
            password=form.cleaned_data["password"],
        )
        if user is None:
            form.add_error(None, EMAIL_OR_HANDLE_ERROR)
        else:
            login(request, user)
            target = _safe_redirect_target(request, next_url)
            if target:
                return redirect(target)
            return redirect("dashboard")

    return render(
        request,
        "auth/login.html",
        {"form": form, "next": next_url, "page_title": "Sign in"},
    )


def signup_view(request):
    if request.user.is_authenticated:
        return redirect("dashboard")

    form = SignupForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        email = form.cleaned_data["email"]
        user = get_user_model().objects.create_user(
            email=email,
            username=form.build_username(email),
            password=form.cleaned_data["password"],
        )
        login(request, user)
        messages.success(
            request,
            "Account created. Start by building your first subscriber list.",
        )
        return redirect("dashboard")

    return render(
        request,
        "auth/signup.html",
        {"form": form, "page_title": "Create account"},
    )


@require_POST
def logout_view(request):
    if request.user.is_authenticated:
        logout(request)
        messages.info(request, "You have been signed out.")
    return redirect(reverse("login_view"))
