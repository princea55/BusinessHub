"""Forms and validation for member change requests and staff approval actions."""

from django import forms
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.utils import timezone

from apps.members.models import Member

from .models import ChangeRequest
from .specs import (
    FIELD_LABELS,
    REQUEST_TYPE_FIELDS,
    resolve_request_type,
    serialize_member_field,
    serialize_value,
)

User = get_user_model()

_REQUIRED_TEXT_FIELDS = {"first_name", "last_name"}


def _build_field_for_name(field_name: str, initial: object) -> forms.Field:
    """Build a Django form field matching the corresponding Member attribute."""
    label = FIELD_LABELS[field_name]
    if field_name == "date_of_birth":
        return forms.DateField(
            label=label,
            required=False,
            initial=initial,
            widget=forms.DateInput(attrs={"type": "date"}),
        )
    if field_name == "email":
        return forms.EmailField(
            label=label,
            max_length=254,
            required=True,
            initial=initial,
            widget=forms.EmailInput(attrs={"placeholder": "alex.rivera@example.com"}),
        )
    if field_name == "preferred_contact_method":
        return forms.ChoiceField(
            label=label,
            choices=Member.ContactMethod.choices,
            required=True,
            initial=initial,
        )
    max_length = Member._meta.get_field(field_name).max_length or 255
    return forms.CharField(
        label=label,
        max_length=max_length,
        required=field_name in _REQUIRED_TEXT_FIELDS,
        initial=initial,
        widget=forms.TextInput(),
    )


class ChangeRequestCreateForm(forms.Form):
    """Member Portal form for submitting profile, address, or contact change requests."""

    reason = forms.CharField(
        label="Reason for change",
        required=True,
        error_messages={"required": "Please provide a reason for your change request."},
        widget=forms.Textarea(
            attrs={
                "rows": 3,
                "placeholder": "Briefly explain why you are requesting this update",
            }
        ),
    )

    def __init__(self, *args, member: Member, request_type: str, **kwargs) -> None:
        self.member = member
        self.request_type = resolve_request_type(request_type)
        self.proposed_changes: dict[str, str] = {}
        self.previous_snapshot: dict[str, str] = {}
        super().__init__(*args, **kwargs)

        dynamic_fields: dict[str, forms.Field] = {}
        for field_name in REQUEST_TYPE_FIELDS[self.request_type]:
            dynamic_fields[field_name] = _build_field_for_name(
                field_name,
                getattr(member, field_name),
            )
        reason_field = self.fields.pop("reason")
        self.fields = {**dynamic_fields, "reason": reason_field}

    def get_proposed_fields(self) -> list[forms.BoundField]:
        """Return bound fields belonging to the active request type in display order."""
        return [self[field_name] for field_name in REQUEST_TYPE_FIELDS[self.request_type]]

    def clean_reason(self) -> str:
        """Trim member reason and reject whitespace-only submissions."""
        reason = (self.cleaned_data.get("reason") or "").strip()
        if not reason:
            raise ValidationError("Please provide a reason for your change request.")
        return reason

    def clean(self) -> dict:
        """Validate type-specific fields, uniqueness, pending limits, and actual changes."""
        cleaned_data = super().clean()
        if ChangeRequest.objects.filter(
            member=self.member,
            request_type=self.request_type,
            status=ChangeRequest.Status.PENDING,
        ).exists():
            raise ValidationError(
                "You already have a pending request of this type. "
                "Please wait for staff review before submitting another.",
                code="duplicate_pending",
            )

        field_names = REQUEST_TYPE_FIELDS[self.request_type]
        for field_name in field_names:
            value = cleaned_data.get(field_name)
            if isinstance(value, str):
                value = value.strip()
                if field_name == "email":
                    value = value.lower()
                cleaned_data[field_name] = value

            if field_name in _REQUIRED_TEXT_FIELDS and not cleaned_data.get(field_name):
                self.add_error(field_name, f"{FIELD_LABELS[field_name]} is required.")

        if "date_of_birth" in field_names:
            dob = cleaned_data.get("date_of_birth")
            if dob and dob > timezone.localdate():
                self.add_error("date_of_birth", "Date of birth cannot be in the future.")

        if "email" in field_names and cleaned_data.get("email"):
            email = cleaned_data["email"]
            member_conflict = (
                Member.objects.filter(email__iexact=email).exclude(pk=self.member.pk).exists()
            )
            user_conflict = (
                self.member.user_id is not None
                and User.objects.filter(email__iexact=email)
                .exclude(pk=self.member.user_id)
                .exists()
            )
            if member_conflict or user_conflict:
                self.add_error("email", "An account with this email address already exists.")

        if self.errors:
            return cleaned_data

        snapshot: dict[str, str] = {}
        proposed: dict[str, str] = {}
        has_changes = False
        for field_name in field_names:
            old_val = serialize_member_field(self.member, field_name)
            new_val = serialize_value(field_name, cleaned_data.get(field_name))
            snapshot[field_name] = old_val
            proposed[field_name] = new_val
            if old_val != new_val:
                has_changes = True

        if not has_changes:
            raise ValidationError(
                "Please update at least one field compared to your current record "
                "before submitting."
            )

        self.previous_snapshot = snapshot
        self.proposed_changes = proposed
        return cleaned_data


class ApprovalDecisionForm(forms.Form):
    """Staff review form capturing optional approval comments or required rejection reason."""

    comment = forms.CharField(
        required=False,
        widget=forms.Textarea(
            attrs={
                "rows": 3,
                "placeholder": "Add a note for the member and audit log...",
            }
        ),
    )

    def __init__(self, *args, require_reason: bool = False, **kwargs) -> None:
        self.require_reason = require_reason
        super().__init__(*args, **kwargs)
        comment_field = self.fields["comment"]
        if require_reason:
            comment_field.required = True
            comment_field.error_messages["required"] = (
                "Please provide a reason when rejecting a change request."
            )
            comment_field.label = "Rejection reason"
            comment_field.widget.attrs["placeholder"] = (
                "Explain why this change request cannot be approved..."
            )
        else:
            comment_field.required = False
            comment_field.label = "Approval comment (optional)"
            comment_field.widget.attrs["placeholder"] = (
                "Optional note recorded in approval history..."
            )

    def clean_comment(self) -> str:
        """Trim decision comment and enforce a non-empty reason on rejections."""
        comment = (self.cleaned_data.get("comment") or "").strip()
        if self.require_reason and not comment:
            raise ValidationError("Please provide a reason when rejecting a change request.")
        return comment
