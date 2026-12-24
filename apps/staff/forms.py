"""Model forms and input validation for staff members and departments."""

import re

from django import forms
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.db.models import Q

from apps.accounts.models import UserProfile

from .models import Department, StaffMember

User = get_user_model()
_CODE_PATTERN = re.compile(r"^[A-Z0-9_-]+$")


class DepartmentForm(forms.ModelForm):
    """Create and edit form for organizational departments."""

    class Meta:
        model = Department
        fields = ["name", "code", "description", "is_active"]
        widgets = {
            "name": forms.TextInput(attrs={"placeholder": "Operations"}),
            "code": forms.TextInput(attrs={"placeholder": "OPS"}),
            "description": forms.Textarea(
                attrs={"rows": 3, "placeholder": "Department scope and responsibilities"}
            ),
        }
        help_texts = {
            "code": "Short unique identifier (letters, numbers, hyphens, or underscores).",
            "is_active": (
                "Inactive departments stay visible for history but are hidden on new staff forms."
            ),
        }

    def clean_name(self) -> str:
        """Trim department name and enforce case-insensitive uniqueness."""
        name = (self.cleaned_data.get("name") or "").strip()
        if not name:
            raise ValidationError("Department name is required.")
        qs = Department.objects.filter(name__iexact=name)
        if self.instance.pk:
            qs = qs.exclude(pk=self.instance.pk)
        if qs.exists():
            raise ValidationError("A department with this name already exists.")
        return name

    def clean_code(self) -> str:
        """Normalize department code to uppercase and enforce uniqueness."""
        code = (self.cleaned_data.get("code") or "").strip().upper()
        if not code:
            raise ValidationError("Department code is required.")
        if not _CODE_PATTERN.match(code):
            raise ValidationError(
                "Code may contain only letters, numbers, hyphens, and underscores."
            )
        qs = Department.objects.filter(code__iexact=code)
        if self.instance.pk:
            qs = qs.exclude(pk=self.instance.pk)
        if qs.exists():
            raise ValidationError("A department with this code already exists.")
        return code

    def clean_description(self) -> str:
        """Trim optional department description."""
        return (self.cleaned_data.get("description") or "").strip()


class StaffMemberForm(forms.ModelForm):
    """Create and edit form for staff profile, department, and contact info."""

    class Meta:
        model = StaffMember
        fields = [
            "employee_id",
            "first_name",
            "last_name",
            "email",
            "phone",
            "department",
            "role",
            "job_title",
            "status",
            "hire_date",
            "office_location",
            "user",
            "bio",
        ]
        widgets = {
            "employee_id": forms.TextInput(attrs={"placeholder": "EMP-1001"}),
            "first_name": forms.TextInput(attrs={"placeholder": "Jane"}),
            "last_name": forms.TextInput(attrs={"placeholder": "Doe"}),
            "email": forms.EmailInput(attrs={"placeholder": "jane.doe@businesshub.local"}),
            "phone": forms.TextInput(attrs={"placeholder": "+1 (555) 234-5678"}),
            "job_title": forms.TextInput(attrs={"placeholder": "Operations Manager"}),
            "hire_date": forms.DateInput(attrs={"type": "date"}),
            "office_location": forms.TextInput(attrs={"placeholder": "HQ - Floor 3"}),
            "bio": forms.Textarea(
                attrs={"rows": 3, "placeholder": "Role responsibilities or contact notes"}
            ),
        }

    def __init__(self, *args, actor=None, **kwargs) -> None:
        super().__init__(*args, **kwargs)
        self.actor = actor

        dept_qs = Department.objects.filter(is_active=True)
        if self.instance.pk and self.instance.department_id:
            dept_qs = Department.objects.filter(
                Q(is_active=True) | Q(pk=self.instance.department_id)
            )
        self.fields["department"].queryset = dept_qs.order_by("name")
        self.fields["department"].empty_label = "Select a department"

        eligible_users = User.objects.filter(
            profile__role__in=[UserProfile.Role.ADMIN, UserProfile.Role.STAFF]
        )
        if self.instance.pk and self.instance.user_id:
            eligible_users = eligible_users.filter(
                Q(staff_member__isnull=True) | Q(pk=self.instance.user_id)
            )
        else:
            eligible_users = eligible_users.filter(staff_member__isnull=True)

        self.fields["user"].queryset = eligible_users.order_by("username")
        self.fields["user"].required = False
        self.fields["user"].empty_label = "No linked login account"
        self.fields["user"].label = "Linked user account"
        self.fields[
            "user"
        ].help_text = "Optional internal user account. Active status stays synced when linked."

    def clean_employee_id(self) -> str:
        """Trim employee ID and enforce case-insensitive uniqueness."""
        employee_id = (self.cleaned_data.get("employee_id") or "").strip()
        if not employee_id:
            raise ValidationError("Employee ID is required.")
        qs = StaffMember.objects.filter(employee_id__iexact=employee_id)
        if self.instance.pk:
            qs = qs.exclude(pk=self.instance.pk)
        if qs.exists():
            raise ValidationError("A staff member with this employee ID already exists.")
        return employee_id

    def clean_email(self) -> str:
        """Normalize email to lowercase and enforce uniqueness."""
        email = (self.cleaned_data.get("email") or "").strip().lower()
        if not email:
            raise ValidationError("Email address is required.")
        qs = StaffMember.objects.filter(email__iexact=email)
        if self.instance.pk:
            qs = qs.exclude(pk=self.instance.pk)
        if qs.exists():
            raise ValidationError("A staff member with this email address already exists.")
        return email

    def clean_first_name(self) -> str:
        """Trim first name and reject whitespace-only values."""
        value = (self.cleaned_data.get("first_name") or "").strip()
        if not value:
            raise ValidationError("First name is required.")
        return value

    def clean_last_name(self) -> str:
        """Trim last name and reject whitespace-only values."""
        value = (self.cleaned_data.get("last_name") or "").strip()
        if not value:
            raise ValidationError("Last name is required.")
        return value

    def clean_job_title(self) -> str:
        """Trim job title and reject whitespace-only values."""
        value = (self.cleaned_data.get("job_title") or "").strip()
        if not value:
            raise ValidationError("Job title is required.")
        return value

    def clean_phone(self) -> str:
        """Trim optional phone number."""
        return (self.cleaned_data.get("phone") or "").strip()

    def clean_office_location(self) -> str:
        """Trim optional office location."""
        return (self.cleaned_data.get("office_location") or "").strip()

    def clean_bio(self) -> str:
        """Trim optional bio or notes."""
        return (self.cleaned_data.get("bio") or "").strip()

    def clean(self) -> dict:
        """Prevent an internal user from deactivating their own linked staff record."""
        cleaned_data = super().clean()
        linked_user = cleaned_data.get("user")
        status = cleaned_data.get("status")
        if (
            self.actor
            and self.actor.pk
            and linked_user
            and linked_user.pk == self.actor.pk
            and status == StaffMember.Status.INACTIVE
        ):
            self.add_error("status", "You cannot deactivate your own active staff account.")
        return cleaned_data
