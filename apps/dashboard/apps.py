"""App configuration for the internal BusinessHub staff analytics dashboard."""

from django.apps import AppConfig


class DashboardConfig(AppConfig):
    """Configuration for the dashboard application."""

    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.dashboard"
    verbose_name = "Dashboard"
