"""Class-based view mixins enforcing BusinessHub role permissions."""

from django.contrib.auth.mixins import LoginRequiredMixin
from django.core.exceptions import PermissionDenied
from django.http import HttpRequest, HttpResponse

from .models import UserProfile
from .permissions import user_has_role


class RoleRequiredMixin(LoginRequiredMixin):
    """Require authentication and membership in one of the configured roles."""

    allowed_roles: tuple[str, ...] = ()

    def dispatch(self, request: HttpRequest, *args, **kwargs) -> HttpResponse:
        """Redirect anonymous users to login and deny authenticated users lacking the role."""
        if not request.user.is_authenticated:
            return self.handle_no_permission()
        if not user_has_role(request.user, self.allowed_roles):
            raise PermissionDenied("You do not have permission to access this resource.")
        return super().dispatch(request, *args, **kwargs)


class AdminRequiredMixin(RoleRequiredMixin):
    """Restrict view access strictly to users with the admin role."""

    allowed_roles = (UserProfile.Role.ADMIN,)


class StaffRequiredMixin(RoleRequiredMixin):
    """Restrict view access to internal staff and admin users."""

    allowed_roles = (UserProfile.Role.ADMIN, UserProfile.Role.STAFF)


class MemberRequiredMixin(RoleRequiredMixin):
    """Restrict view access strictly to users with the member role."""

    allowed_roles = (UserProfile.Role.MEMBER,)
