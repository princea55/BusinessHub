"""Function-based view decorators enforcing BusinessHub role permissions."""

from collections.abc import Callable
from functools import wraps

from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.http import HttpRequest, HttpResponse

from .models import UserProfile
from .permissions import user_has_role


def role_required(*allowed_roles: str) -> Callable:
    """Require an authenticated active user holding at least one allowed role."""

    def decorator(view_func: Callable) -> Callable:
        @login_required
        @wraps(view_func)
        def wrapped(request: HttpRequest, *args, **kwargs) -> HttpResponse:
            if not user_has_role(request.user, allowed_roles):
                raise PermissionDenied("You do not have permission to access this resource.")
            return view_func(request, *args, **kwargs)

        return wrapped

    return decorator


def admin_required(view_func: Callable) -> Callable:
    """Restrict a function-based view strictly to admin users."""
    return role_required(UserProfile.Role.ADMIN)(view_func)


def staff_required(view_func: Callable) -> Callable:
    """Restrict a function-based view to staff and admin users."""
    return role_required(UserProfile.Role.ADMIN, UserProfile.Role.STAFF)(view_func)


def member_required(view_func: Callable) -> Callable:
    """Restrict a function-based view strictly to member users."""
    return role_required(UserProfile.Role.MEMBER)(view_func)
