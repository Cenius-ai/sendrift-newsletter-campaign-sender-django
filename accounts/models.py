"""Operator accounts: email is the login identity, username is a stable handle."""
from django.contrib.auth.models import AbstractUser
from django.db import models


class User(AbstractUser):
    """An operator. Email is unique and used as the login identifier."""

    email = models.EmailField(unique=True)
    first_name = models.CharField(max_length=80, blank=True)
    last_name = models.CharField(max_length=80, blank=True)

    USERNAME_FIELD = "email"
    REQUIRED_FIELDS = ["username"]

    class Meta:
        ordering = ["email"]

    def __str__(self):
        return self.email

    @property
    def display_name(self):
        full = f"{self.first_name} {self.last_name}".strip()
        return full or self.email
