"""Account service helpers for role-aware redirects and layout selection."""

from django.contrib.auth.models import AbstractBaseUser, AnonymousUser
from django.urls import reverse

from .models import UserProfile
from .permissions import get_user_role


def get_post_login_redirect_url(user: AbstractBaseUser | AnonymousUser | None) -> str:
    """Return the role-appropriate landing URL after successful login."""
    role = get_user_role(user)
    if role in {UserProfile.Role.ADMIN, UserProfile.Role.STAFF}:
        return reverse("dashboard:index")
    if role == UserProfile.Role.MEMBER:
        return reverse("members:dashboard")
    return reverse("accounts:profile")


def get_account_layout_template(user: AbstractBaseUser | AnonymousUser | None) -> str:
    """Return the base layout template matching the signed-in user's portal role."""
    role = get_user_role(user)
    if role in {UserProfile.Role.ADMIN, UserProfile.Role.STAFF}:
        return "layouts/staff.html"
    if role == UserProfile.Role.MEMBER:
        return "layouts/member.html"
    return "layouts/public.html"
