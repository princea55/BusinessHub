"""Shared abstract base models for BusinessHub applications."""

from django.db import models


class TimeStampedModel(models.Model):
    """Abstract base model adding audit creation and update timestamps."""

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        abstract = True
