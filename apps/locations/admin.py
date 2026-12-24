"""Django admin configuration for managing Location records."""

from django.contrib import admin

from .models import Location


@admin.register(Location)
class LocationAdmin(admin.ModelAdmin):
    """Admin interface for office and anonymized member service locations."""

    list_display = (
        "code",
        "name",
        "location_type",
        "status",
        "city",
        "region",
        "country",
        "updated_at",
    )
    list_filter = ("location_type", "status", "country")
    search_fields = ("code", "name", "city", "region")
    ordering = ("location_type", "name")
