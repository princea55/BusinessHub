"""Member change request and staff approval audit models."""

from django.conf import settings
from django.db import models
from django.utils import timezone

from apps.core.models import TimeStampedModel


class ChangeRequest(TimeStampedModel):
    """Member-submitted request to update profile, address, or contact fields."""

    class RequestType(models.TextChoices):
        PROFILE_UPDATE = "profile_update", "Profile Update"
        ADDRESS_CHANGE = "address_change", "Address Change"
        CONTACT_INFO = "contact_info", "Contact Info Change"

    class Status(models.TextChoices):
        PENDING = "pending", "Pending"
        APPROVED = "approved", "Approved"
        REJECTED = "rejected", "Rejected"

    member = models.ForeignKey(
        "members.Member",
        on_delete=models.CASCADE,
        related_name="change_requests",
    )
    submitted_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="submitted_change_requests",
    )
    request_type = models.CharField(
        max_length=30,
        choices=RequestType.choices,
        db_index=True,
    )
    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.PENDING,
        db_index=True,
    )
    proposed_changes = models.JSONField(default=dict)
    previous_snapshot = models.JSONField(default=dict, blank=True)
    reason = models.TextField()
    reviewed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="reviewed_change_requests",
    )
    reviewed_at = models.DateTimeField(null=True, blank=True, db_index=True)

    class Meta:
        ordering = ["-created_at", "-id"]
        constraints = [
            models.UniqueConstraint(
                fields=["member", "request_type"],
                condition=models.Q(status="pending"),
                name="unique_pending_request_per_member_and_type",
            )
        ]

    def __str__(self) -> str:
        return (
            f"{self.reference_code} ({self.member.member_id} - {self.get_request_type_display()})"
        )

    @property
    def reference_code(self) -> str:
        """Return a stable human-readable request reference identifier."""
        if self.pk is None:
            return "REQ-NEW"
        return f"REQ-{self.pk:04d}"

    @property
    def is_pending(self) -> bool:
        """Return True when the request is awaiting staff review."""
        return self.status == self.Status.PENDING


class ApprovalAction(TimeStampedModel):
    """Immutable staff decision record for a member change request."""

    class Decision(models.TextChoices):
        APPROVED = "approved", "Approved"
        REJECTED = "rejected", "Rejected"

    change_request = models.ForeignKey(
        ChangeRequest,
        on_delete=models.CASCADE,
        related_name="approval_actions",
    )
    approver = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="approval_actions",
    )
    decision = models.CharField(
        max_length=20,
        choices=Decision.choices,
        db_index=True,
    )
    comment = models.TextField(blank=True)
    acted_at = models.DateTimeField(default=timezone.now, db_index=True)

    class Meta:
        ordering = ["-acted_at", "-id"]

    def __str__(self) -> str:
        actor = self.approver.get_username() if self.approver else "System"
        return f"{self.get_decision_display()} by {actor} on {self.change_request.reference_code}"
