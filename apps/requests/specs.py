"""Field specifications and serialization helpers for member change requests."""

from datetime import date

from django.utils import formats

from apps.members.models import Member

from .models import ChangeRequest

REQUEST_TYPE_FIELDS: dict[str, tuple[str, ...]] = {
    ChangeRequest.RequestType.PROFILE_UPDATE: (
        "first_name",
        "last_name",
        "date_of_birth",
    ),
    ChangeRequest.RequestType.ADDRESS_CHANGE: (
        "address_line_1",
        "address_line_2",
        "city",
        "state_province",
        "postal_code",
        "country",
    ),
    ChangeRequest.RequestType.CONTACT_INFO: (
        "email",
        "phone",
        "preferred_contact_method",
        "emergency_contact_name",
        "emergency_contact_phone",
    ),
}

FIELD_LABELS: dict[str, str] = {
    "first_name": "First name",
    "last_name": "Last name",
    "date_of_birth": "Date of birth",
    "address_line_1": "Address line 1",
    "address_line_2": "Address line 2",
    "city": "City",
    "state_province": "State / Province",
    "postal_code": "Postal code",
    "country": "Country",
    "email": "Email address",
    "phone": "Phone number",
    "preferred_contact_method": "Preferred contact method",
    "emergency_contact_name": "Emergency contact name",
    "emergency_contact_phone": "Emergency contact phone",
}


def resolve_request_type(raw_type: str | None) -> str:
    """Normalize a request type string to an allowlisted ChangeRequest.RequestType value."""
    cleaned = (raw_type or "").strip().lower()
    if cleaned in ChangeRequest.RequestType.values:
        return cleaned
    return ChangeRequest.RequestType.PROFILE_UPDATE


def serialize_value(field_name: str, value: object) -> str:
    """Normalize a Member field value into a JSON-safe string representation."""
    if value is None:
        return ""
    if field_name == "date_of_birth" and isinstance(value, date):
        return value.isoformat()
    return str(value).strip()


def serialize_member_field(member: Member, field_name: str) -> str:
    """Read and serialize a single Member field into a JSON-safe string."""
    return serialize_value(field_name, getattr(member, field_name, ""))


def deserialize_value(field_name: str, raw_value: str | None) -> object:
    """Convert a serialized JSON field value back into the Member model's Python type."""
    cleaned = (raw_value or "").strip()
    if field_name == "date_of_birth":
        return date.fromisoformat(cleaned) if cleaned else None
    return cleaned


def format_display_value(field_name: str, raw_value: str | None) -> str:
    """Format a serialized field value for human-readable UI comparison."""
    cleaned = (raw_value or "").strip()
    if not cleaned:
        return ""
    if field_name == "preferred_contact_method":
        try:
            return Member.ContactMethod(cleaned).label
        except ValueError:
            return cleaned
    if field_name == "date_of_birth":
        try:
            return formats.date_format(date.fromisoformat(cleaned), "M j, Y")
        except ValueError:
            return cleaned
    return cleaned
