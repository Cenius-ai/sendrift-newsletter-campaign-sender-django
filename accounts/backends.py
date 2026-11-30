"""Authentication backend that accepts either an email address or a username."""
from django.contrib.auth import get_user_model
from django.contrib.auth.backends import ModelBackend


class EmailOrUsernameBackend(ModelBackend):
    """Resolve the identifier to one user, then let ModelBackend verify the password.

    Both the seeded demo email (`cenius@cenius.ai`) and the handle (`cenius`) work, so
    the credential shown on the login card is always exactly what the form accepts.
    """

    def authenticate(self, request, username=None, password=None, **kwargs):
        UserModel = get_user_model()
        identifier = (username or kwargs.get("email") or kwargs.get("username") or "").strip()
        if not identifier or password is None:
            return None

        user = UserModel.objects.filter(email__iexact=identifier).first()
        if user is None:
            user = UserModel.objects.filter(username__iexact=identifier).first()
        if user is None:
            # Spend comparable time on a failed lookup to keep the response uniform.
            UserModel().set_password(password)
            return None

        if user.check_password(password) and self.user_can_authenticate(user):
            return user
        return None
