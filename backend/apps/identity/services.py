from django.contrib.auth import password_validation
from django.db import IntegrityError, transaction

from common.errors import AppError

from .models import User


def register_customer(username, password, email=""):
    candidate = User(
        username=User.normalize_username(username),
        email=User.objects.normalize_email(email),
    )
    password_validation.validate_password(password, candidate)
    try:
        with transaction.atomic():
            return User.objects.create_user(
                candidate.username, candidate.email, password
            )
    except IntegrityError:
        if User.objects.filter(username=candidate.username).exists():
            raise AppError(
                "validation_error", "This username is already taken.", 400
            ) from None
        raise
