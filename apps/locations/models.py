"""Geospatial location models for office sites and anonymized member service areas."""

from decimal import Decimal

from django.core.exceptions import ValidationError
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models

from apps.core.models import TimeStampedModel


class Location(TimeStampedModel):
    """Office or anonymized member service location displayed on the staff map."""

    class LocationType(models.TextChoices):
        OFFICE = "office", "Office"
        MEMBER_LOCATION = "member_location", "Member Service Location"

    class Status(models.TextChoices):
        ACTIVE = "active", "Active"
        INACTIVE = "inactive", "Inactive"

    code = models.CharField(max_length=32, unique=True, db_index=True)
    name = models.CharField(max_length=120)
    location_type = models.CharField(
        max_length=24,
        choices=LocationType.choices,
        default=LocationType.OFFICE,
        db_index=True,
    )
    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.ACTIVE,
        db_index=True,
    )
    latitude = models.DecimalField(
        max_digits=9,
        decimal_places=6,
        validators=[
            MinValueValidator(Decimal("-90.000000")),
            MaxValueValidator(Decimal("90.000000")),
        ],
    )
    longitude = models.DecimalField(
        max_digits=9,
        decimal_places=6,
        validators=[
            MinValueValidator(Decimal("-180.000000")),
            MaxValueValidator(Decimal("180.000000")),
        ],
    )
    street_address = models.CharField(max_length=255, blank=True)
    city = models.CharField(max_length=100, db_index=True)
    region = models.CharField(max_length=100, blank=True, db_index=True)
    postal_code = models.CharField(max_length=20, blank=True)
    country = models.CharField(max_length=100, default="United States")
    contact_phone = models.CharField(max_length=30, blank=True)
    contact_email = models.EmailField(blank=True)
    operating_hours = models.CharField(max_length=120, blank=True)
    notes = models.TextField(blank=True)

    class Meta:
        ordering = ["location_type", "name", "code"]

    def __str__(self) -> str:
        return f"{self.name} ({self.code})"

    def clean(self) -> None:
        """Prevent private street addresses or contact details on member service locations."""
        super().clean()
        if self.location_type != self.LocationType.MEMBER_LOCATION:
            return

        errors: dict[str, str] = {}
        if (self.street_address or "").strip():
            errors["street_address"] = (
                "Member service locations must remain anonymized and cannot store a street address."
            )
        if (self.contact_phone or "").strip():
            errors["contact_phone"] = (
                "Member service locations cannot store private contact phone numbers."
            )
        if (self.contact_email or "").strip():
            errors["contact_email"] = (
                "Member service locations cannot store private contact email addresses."
            )
        if errors:
            raise ValidationError(errors)

    @property
    def is_active(self) -> bool:
        """Return True when the location status is active."""
        return self.status == self.Status.ACTIVE

    @property
    def is_office(self) -> bool:
        """Return True when the location represents a BusinessHub office."""
        return self.location_type == self.LocationType.OFFICE

    @property
    def area_summary(self) -> str:
        """Return a city, region, and country label safe for anonymized display."""
        return ", ".join(part for part in (self.city, self.region, self.country) if part)

    @property
    def display_address(self) -> str:
        """Return full office address for offices, or area-only summary for member locations."""
        if not self.is_office:
            return self.area_summary
        locality = ", ".join(part for part in (self.city, self.region) if part)
        locality_postal = " ".join(part for part in (locality, self.postal_code) if part)
        parts = [self.street_address, locality_postal, self.country]
        return ", ".join(part for part in parts if part)
