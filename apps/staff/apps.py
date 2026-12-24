"""Django application configuration for staff management and departments."""

from django.apps import AppConfig


class StaffConfig(AppConfig):
    """Register staff management application metadata."""

    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.staff"
    verbose_name = "Staff"
