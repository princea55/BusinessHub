"""Shared template tags and filters for navigation, forms, and badges."""

from django import template
from django.forms import BoundField
from django.utils.safestring import SafeString

register = template.Library()

_STATUS_METADATA: dict[str, dict[str, str]] = {
    "active": {
        "label": "Active",
        "icon": "check-circle",
        "classes": "bg-emerald-50 text-emerald-800 ring-emerald-600/20",
    },
    "approved": {
        "label": "Approved",
        "icon": "check-circle",
        "classes": "bg-emerald-50 text-emerald-800 ring-emerald-600/20",
    },
    "pending": {
        "label": "Pending",
        "icon": "clock",
        "classes": "bg-amber-50 text-amber-800 ring-amber-600/20",
    },
    "inactive": {
        "label": "Inactive",
        "icon": "minus-circle",
        "classes": "bg-slate-100 text-slate-700 ring-slate-500/20",
    },
    "rejected": {
        "label": "Rejected",
        "icon": "x-circle",
        "classes": "bg-rose-50 text-rose-800 ring-rose-600/20",
    },
    "suspended": {
        "label": "Suspended",
        "icon": "exclamation-triangle",
        "classes": "bg-rose-50 text-rose-800 ring-rose-600/20",
    },
}

_BASE_INPUT_CLASSES = (
    "block w-full rounded-lg border px-3 py-2 text-sm shadow-sm "
    "focus:outline-none focus:ring-2 focus:ring-offset-1"
)
_VALID_INPUT_CLASSES = (
    "border-slate-300 bg-white text-slate-900 placeholder:text-slate-400 "
    "focus:border-indigo-600 focus:ring-indigo-600"
)
_ERROR_INPUT_CLASSES = (
    "border-rose-500 bg-rose-50/30 text-rose-900 placeholder:text-rose-400 "
    "focus:border-rose-600 focus:ring-rose-600"
)
_CHECKBOX_CLASSES = (
    "h-4 w-4 rounded border-slate-300 text-indigo-600 "
    "focus:ring-2 focus:ring-indigo-600 focus:ring-offset-1"
)
_BUTTON_BASE_CLASSES = (
    "inline-flex items-center justify-center gap-2 rounded-lg border text-sm "
    "shadow-sm transition focus:outline-none focus:ring-2 focus:ring-offset-2"
)
_BUTTON_VARIANT_CLASSES: dict[str, str] = {
    "primary": (
        "px-4 py-2 font-semibold bg-indigo-600 text-white "
        "hover:bg-indigo-700 focus:ring-indigo-600 border-transparent"
    ),
    "secondary": (
        "px-4 py-2 font-semibold bg-white text-slate-700 border-slate-300 "
        "hover:bg-slate-50 focus:ring-indigo-600"
    ),
    "danger": (
        "px-4 py-2 font-semibold bg-rose-600 text-white "
        "hover:bg-rose-700 focus:ring-rose-600 border-transparent"
    ),
    "ghost": (
        "px-3 py-2 font-medium bg-transparent text-slate-700 border-transparent "
        "hover:bg-slate-100 focus:ring-indigo-600 shadow-none"
    ),
}


@register.simple_tag(takes_context=True)
def is_nav_active(context: dict, url_names: str) -> bool:
    """Return True when the current request view name matches any given target."""
    request = context.get("request")
    resolver_match = getattr(request, "resolver_match", None)
    if not resolver_match or not resolver_match.view_name:
        return False
    targets = {name.strip() for name in url_names.split(",") if name.strip()}
    return resolver_match.view_name in targets


@register.filter
def status_meta(status: str) -> dict[str, str]:
    """Return accessible label, icon key, and badge classes for a status string."""
    cleaned = (status or "").strip().lower()
    if cleaned in _STATUS_METADATA:
        return _STATUS_METADATA[cleaned]
    return {
        "label": cleaned.replace("_", " ").title() or "Unknown",
        "icon": "dot",
        "classes": "bg-slate-100 text-slate-700 ring-slate-500/20",
    }


@register.simple_tag
def field_widget(field: BoundField, extra_classes: str = "") -> SafeString:
    """Render a form BoundField with accessible ARIA attributes and Tailwind styling."""
    input_type = getattr(field.field.widget, "input_type", "")
    if input_type == "checkbox":
        base_classes = _CHECKBOX_CLASSES
    elif field.errors:
        base_classes = f"{_BASE_INPUT_CLASSES} {_ERROR_INPUT_CLASSES}"
    else:
        base_classes = f"{_BASE_INPUT_CLASSES} {_VALID_INPUT_CLASSES}"

    existing_class = field.field.widget.attrs.get("class", "")
    combined_classes = " ".join(
        part for part in (existing_class, base_classes, extra_classes) if part
    )
    attrs: dict[str, str] = {"class": combined_classes}

    described_by: list[str] = []
    if field.help_text:
        described_by.append(f"{field.id_for_label}-help")
    if field.errors:
        attrs["aria-invalid"] = "true"
        described_by.append(f"{field.id_for_label}-error")
    if described_by:
        attrs["aria-describedby"] = " ".join(described_by)

    return field.as_widget(attrs=attrs)


@register.filter
def button_classes(variant: str) -> str:
    """Return base and variant Tailwind classes for button components."""
    cleaned = (variant or "primary").strip().lower()
    variant_classes = _BUTTON_VARIANT_CLASSES.get(
        cleaned,
        _BUTTON_VARIANT_CLASSES["primary"],
    )
    return f"{_BUTTON_BASE_CLASSES} {variant_classes}"
