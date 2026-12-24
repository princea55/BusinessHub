"""Local development Django settings."""

from .base import *  # noqa: F403
from .base import ALLOWED_HOSTS, WAGTAILADMIN_BASE_URL

DEBUG = True

if not ALLOWED_HOSTS:
    ALLOWED_HOSTS = ["localhost", "127.0.0.1"]

if not WAGTAILADMIN_BASE_URL:
    WAGTAILADMIN_BASE_URL = "http://localhost:8000"

EMAIL_BACKEND = "django.core.mail.backends.console.EmailBackend"

SESSION_COOKIE_SECURE = False
CSRF_COOKIE_SECURE = False
