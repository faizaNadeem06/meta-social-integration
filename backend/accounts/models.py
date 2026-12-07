from django.contrib.auth.models import AbstractUser
from django.db import models


class User(AbstractUser):
    """App user identified primarily by email."""

    email = models.EmailField(unique=True)

    USERNAME_FIELD = "email"
    REQUIRED_FIELDS = ["username"]

    def __str__(self) -> str:
        return self.email
