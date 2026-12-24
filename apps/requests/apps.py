"""Application configuration for the requests app."""

from django.apps import AppConfig


class RequestsConfig(AppConfig):
    """Register the BusinessHub member change requests app."""

    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.requests"
    verbose_name = "Change Requests"
