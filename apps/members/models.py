"""Member profile, membership details, and account activity models."""

from django.conf import settings
from django.db import models
from django.utils import timezone

from apps.core.models import TimeStampedModel


class Member(TimeStampedModel):
    """Registered member record storing personal, contact, address, and tier details."""

    class Status(models.TextChoices):
        ACTIVE = "active", "Active"
        PENDING = "pending", "Pending"
        INACTIVE = "inactive", "Inactive"
        SUSPENDED = "suspended", "Suspended"

    class Tier(models.TextChoices):
        STANDARD = "standard", "Standard"
        PREMIUM = "premium", "Premium"
        ENTERPRISE = "enterprise", "Enterprise"

    class ContactMethod(models.TextChoices):
        EMAIL = "email", "Email"
        PHONE = "phone", "Phone"
        MAIL = "mail", "Postal Mail"

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="member",
    )
    member_id = models.CharField(max_length=32, unique=True, db_index=True)
    first_name = models.CharField(max_length=100)
    last_name = models.CharField(max_length=100)
    date_of_birth = models.DateField(null=True, blank=True)
    email = models.EmailField(unique=True, db_index=True)
    phone = models.CharField(max_length=30, blank=True)
    preferred_contact_method = models.CharField(
        max_length=20,
        choices=ContactMethod.choices,
        default=ContactMethod.EMAIL,
    )
    emergency_contact_name = models.CharField(max_length=120, blank=True)
    emergency_contact_phone = models.CharField(max_length=30, blank=True)
    address_line_1 = models.CharField(max_length=255, blank=True)
    address_line_2 = models.CharField(max_length=255, blank=True)
    city = models.CharField(max_length=100, blank=True)
    state_province = models.CharField(max_length=100, blank=True)
    postal_code = models.CharField(max_length=20, blank=True)
    country = models.CharField(max_length=100, blank=True, default="United States")
    membership_tier = models.CharField(
        max_length=20,
        choices=Tier.choices,
        default=Tier.STANDARD,
        db_index=True,
    )
    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.ACTIVE,
        db_index=True,
    )
    joined_date = models.DateField(default=timezone.localdate, db_index=True)
    renewal_date = models.DateField(null=True, blank=True)
    internal_notes = models.TextField(blank=True)

    class Meta:
        ordering = ["last_name", "first_name", "member_id"]

    def __str__(self) -> str:
        return f"{self.full_name} ({self.member_id})"

    @property
    def full_name(self) -> str:
        """Return the member's formatted full name."""
        return f"{self.first_name} {self.last_name}".strip()

    @property
    def is_active(self) -> bool:
        """Return True when the member's account status is active."""
        return self.status == self.Status.ACTIVE

    @property
    def formatted_address(self) -> str:
        """Return a comma-separated single-line address from populated fields."""
        locality = ", ".join(part for part in (self.city, self.state_province) if part)
        locality_postal = " ".join(part for part in (locality, self.postal_code) if part)
        parts = [
            self.address_line_1,
            self.address_line_2,
            locality_postal,
            self.country,
        ]
        return ", ".join(part for part in parts if part)


class MemberActivity(TimeStampedModel):
    """Immutable account history entry recorded for a member."""

    class EventType(models.TextChoices):
        ACCOUNT_CREATED = "account_created", "Account Created"
        PROFILE_UPDATED = "profile_updated", "Profile Updated"
        STATUS_CHANGED = "status_changed", "Status Changed"
        MEMBERSHIP_UPDATED = "membership_updated", "Membership Updated"
        ACCOUNT_LINKED = "account_linked", "Login Account Linked"
        GENERAL = "general", "General"

    member = models.ForeignKey(
        Member,
        on_delete=models.CASCADE,
        related_name="activities",
    )
    event_type = models.CharField(
        max_length=40,
        choices=EventType.choices,
        default=EventType.GENERAL,
        db_index=True,
    )
    summary = models.CharField(max_length=255)
    details = models.TextField(blank=True)
    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="member_activities_performed",
    )
    occurred_at = models.DateTimeField(default=timezone.now, db_index=True)

    class Meta:
        ordering = ["-occurred_at", "-id"]
        verbose_name_plural = "Member activities"

    def __str__(self) -> str:
        return f"{self.member.member_id}: {self.summary}"
