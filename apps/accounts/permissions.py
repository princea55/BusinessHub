"""Role resolution and permission check helpers."""

from collections.abc import Iterable

from django.contrib.auth.models import AbstractBaseUser, AnonymousUser
from django.core.exceptions import ObjectDoesNotExist


def get_user_role(user: AbstractBaseUser | AnonymousUser | None) -> str | None:
    """Return the active user's role value, or None when unauthenticated or missing."""
    if (
        not user
        or not getattr(user, "is_authenticated", False)
        or not getattr(user, "is_active", False)
    ):
        return None
    try:
        profile = user.profile
    except (AttributeError, ObjectDoesNotExist):
        return None
    return profile.role


def user_has_role(
    user: AbstractBaseUser | AnonymousUser | None,
    allowed_roles: Iterable[str],
) -> bool:
    """Return True when the user is active and holds one of the allowed roles."""
    role = get_user_role(user)
    if role is None:
        return False
    return role in set(allowed_roles)
