"""Django application configuration for accounts."""

from django.apps import AppConfig


class AccountsConfig(AppConfig):
    """Register accounts application metadata and signal receivers."""

    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.accounts"

    def ready(self) -> None:
        from . import signals  # noqa: F401
