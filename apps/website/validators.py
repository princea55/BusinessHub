"""Shared link and URL validators for Wagtail website models and blocks."""

from django.core.exceptions import ValidationError
from django.core.validators import URLValidator

_HTTP_URL_VALIDATOR = URLValidator(schemes=["http", "https"])


def validate_safe_link_url(value: str) -> None:
    """Allow safe relative paths starting with '/' or valid http/https URLs."""
    cleaned = (value or "").strip()
    if not cleaned:
        return
    if cleaned.startswith("/"):
        if cleaned.startswith("//"):
            raise ValidationError("Relative paths cannot start with '//'.")
        return
    _HTTP_URL_VALIDATOR(cleaned)
