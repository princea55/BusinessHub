"""App configuration for BusinessHub Wagtail public website."""

from django.apps import AppConfig


class WebsiteConfig(AppConfig):
    """Configuration for the Wagtail-managed public website."""

    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.website"
    verbose_name = "Public Website"
