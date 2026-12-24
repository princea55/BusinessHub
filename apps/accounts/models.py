"""Account profile and role definitions extending Django's built-in User."""

from django.conf import settings
from django.db import models

from apps.core.models import TimeStampedModel


class UserProfile(TimeStampedModel):
    """Store BusinessHub role metadata for each Django User."""

    class Role(models.TextChoices):
        ADMIN = "admin", "Admin"
        STAFF = "staff", "Staff"
        MEMBER = "member", "Member"

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="profile",
    )
    role = models.CharField(
        max_length=20,
        choices=Role.choices,
        default=Role.MEMBER,
        db_index=True,
    )

    class Meta:
        ordering = ["user_id"]

    def __str__(self) -> str:
        return f"{self.user.get_username()} ({self.get_role_display()})"

    @property
    def is_admin(self) -> bool:
        """Return True when the profile grants administrator access."""
        return self.role == self.Role.ADMIN

    @property
    def is_staff_role(self) -> bool:
        """Return True when the profile grants internal staff or admin access."""
        return self.role in {self.Role.ADMIN, self.Role.STAFF}

    @property
    def is_member(self) -> bool:
        """Return True when the profile represents a portal member."""
        return self.role == self.Role.MEMBER
