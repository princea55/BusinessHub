"""Application configuration for the members app."""

from django.apps import AppConfig


class MembersConfig(AppConfig):
    """Register the BusinessHub members app."""

    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.members"
    verbose_name = "Members"
