"""Template filters and helpers for rendering change request summaries."""

from django import template

from apps.requests.models import ChangeRequest
from apps.requests.specs import FIELD_LABELS, REQUEST_TYPE_FIELDS

register = template.Library()


@register.filter
def changed_fields_summary(change_request: ChangeRequest) -> str:
    """Return a comma-separated summary of fields modified by a change request."""
    proposed = change_request.proposed_changes or {}
    previous = change_request.previous_snapshot or {}
    ordered_fields = REQUEST_TYPE_FIELDS.get(change_request.request_type, tuple(proposed.keys()))
    changed = [
        FIELD_LABELS.get(field_name, field_name.replace("_", " ").title())
        for field_name in ordered_fields
        if field_name in proposed and str(previous.get(field_name, "")) != str(proposed[field_name])
    ]
    return ", ".join(changed) if changed else "Requested update"
