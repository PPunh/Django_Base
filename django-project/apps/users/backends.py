# coding=utf-8
from django.contrib.auth.backends import ModelBackend

from .models import User


class MultiAuthBackend(ModelBackend):
    """
    Authenticate users with email and password only.

    The class name is kept for compatibility with AUTHENTICATION_BACKENDS.
    """

    def authenticate(self, request, username=None, password=None, **kwargs):
        email = kwargs.get("email") or username
        if not email or password is None:
            return None

        try:
            user = User.objects.get(email__iexact=email.strip())
        except (User.DoesNotExist, User.MultipleObjectsReturned):
            return None

        if not self.user_can_authenticate(user):
            return None

        if user.check_password(password):
            return user

        return None
