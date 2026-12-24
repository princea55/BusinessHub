"""Forms and input validation for member management and self-registration."""

from django import forms
from django.contrib.auth import get_user_model
from django.contrib.auth.forms import UserCreationForm
from django.core.exceptions import ValidationError
from django.db.models import Q
from django.utils import timezone

from apps.accounts.models import UserProfile

from .models import Member

User = get_user_model()


class MemberForm(forms.ModelForm):
    """Staff form for creating and editing member records."""

    class Meta:
        model = Member
        fields = [
            "member_id",
            "first_name",
            "last_name",
            "date_of_birth",
            "email",
            "phone",
            "preferred_contact_method",
            "emergency_contact_name",
            "emergency_contact_phone",
            "address_line_1",
            "address_line_2",
            "city",
            "state_province",
            "postal_code",
            "country",
            "membership_tier",
            "status",
            "joined_date",
            "renewal_date",
            "user",
            "internal_notes",
        ]
        widgets = {
            "member_id": forms.TextInput(attrs={"placeholder": "MEM-1001"}),
            "first_name": forms.TextInput(attrs={"placeholder": "Alex"}),
            "last_name": forms.TextInput(attrs={"placeholder": "Rivera"}),
            "date_of_birth": forms.DateInput(attrs={"type": "date"}),
            "email": forms.EmailInput(attrs={"placeholder": "alex.rivera@example.com"}),
            "phone": forms.TextInput(attrs={"placeholder": "+1 (555) 345-6789"}),
            "emergency_contact_name": forms.TextInput(attrs={"placeholder": "Jordan Rivera"}),
            "emergency_contact_phone": forms.TextInput(attrs={"placeholder": "+1 (555) 987-6543"}),
            "address_line_1": forms.TextInput(attrs={"placeholder": "123 Main Street"}),
            "address_line_2": forms.TextInput(attrs={"placeholder": "Suite 4B"}),
            "city": forms.TextInput(attrs={"placeholder": "Austin"}),
            "state_province": forms.TextInput(attrs={"placeholder": "TX"}),
            "postal_code": forms.TextInput(attrs={"placeholder": "78701"}),
            "country": forms.TextInput(attrs={"placeholder": "United States"}),
            "joined_date": forms.DateInput(attrs={"type": "date"}),
            "renewal_date": forms.DateInput(attrs={"type": "date"}),
            "internal_notes": forms.Textarea(
                attrs={"rows": 3, "placeholder": "Internal staff notes (hidden from member)"}
            ),
        }

    def __init__(self, *args, **kwargs) -> None:
        super().__init__(*args, **kwargs)

        eligible_users = User.objects.filter(profile__role=UserProfile.Role.MEMBER)
        if self.instance.pk and self.instance.user_id:
            eligible_users = eligible_users.filter(
                Q(member__isnull=True) | Q(pk=self.instance.user_id)
            )
        else:
            eligible_users = eligible_users.filter(member__isnull=True)

        self.fields["user"].queryset = eligible_users.order_by("username")
        self.fields["user"].required = False
        self.fields["user"].empty_label = "No linked login account"
        self.fields["user"].label = "Linked member login"
        self.fields[
            "user"
        ].help_text = "Optional member-role login account for accessing the Member Portal."

    def _clean_required_text(self, field_name: str, label: str) -> str:
        value = (self.cleaned_data.get(field_name) or "").strip()
        if not value:
            raise ValidationError(f"{label} is required.")
        return value

    def _clean_optional_text(self, field_name: str) -> str:
        return (self.cleaned_data.get(field_name) or "").strip()

    def clean_member_id(self) -> str:
        """Trim member ID and enforce case-insensitive uniqueness."""
        member_id = self._clean_required_text("member_id", "Member ID")
        qs = Member.objects.filter(member_id__iexact=member_id)
        if self.instance.pk:
            qs = qs.exclude(pk=self.instance.pk)
        if qs.exists():
            raise ValidationError("A member with this member ID already exists.")
        return member_id

    def clean_email(self) -> str:
        """Normalize email to lowercase and enforce uniqueness."""
        email = self._clean_required_text("email", "Email address").lower()
        qs = Member.objects.filter(email__iexact=email)
        if self.instance.pk:
            qs = qs.exclude(pk=self.instance.pk)
        if qs.exists():
            raise ValidationError("A member with this email address already exists.")
        return email

    def clean_first_name(self) -> str:
        """Trim first name and reject whitespace-only values."""
        return self._clean_required_text("first_name", "First name")

    def clean_last_name(self) -> str:
        """Trim last name and reject whitespace-only values."""
        return self._clean_required_text("last_name", "Last name")

    def clean_phone(self) -> str:
        """Trim optional phone number."""
        return self._clean_optional_text("phone")

    def clean_emergency_contact_name(self) -> str:
        """Trim optional emergency contact name."""
        return self._clean_optional_text("emergency_contact_name")

    def clean_emergency_contact_phone(self) -> str:
        """Trim optional emergency contact phone."""
        return self._clean_optional_text("emergency_contact_phone")

    def clean_address_line_1(self) -> str:
        """Trim optional street address line 1."""
        return self._clean_optional_text("address_line_1")

    def clean_address_line_2(self) -> str:
        """Trim optional street address line 2."""
        return self._clean_optional_text("address_line_2")

    def clean_city(self) -> str:
        """Trim optional city."""
        return self._clean_optional_text("city")

    def clean_state_province(self) -> str:
        """Trim optional state or province."""
        return self._clean_optional_text("state_province")

    def clean_postal_code(self) -> str:
        """Trim optional postal code."""
        return self._clean_optional_text("postal_code")

    def clean_country(self) -> str:
        """Trim optional country."""
        return self._clean_optional_text("country")

    def clean_internal_notes(self) -> str:
        """Trim optional internal staff notes."""
        return self._clean_optional_text("internal_notes")

    def clean_date_of_birth(self):
        """Reject future dates of birth."""
        dob = self.cleaned_data.get("date_of_birth")
        if dob and dob > timezone.localdate():
            raise ValidationError("Date of birth cannot be in the future.")
        return dob

    def clean(self) -> dict:
        """Ensure renewal date does not precede joined date."""
        cleaned_data = super().clean()
        joined_date = cleaned_data.get("joined_date")
        renewal_date = cleaned_data.get("renewal_date")
        if joined_date and renewal_date and renewal_date < joined_date:
            self.add_error("renewal_date", "Renewal date cannot be earlier than joined date.")
        return cleaned_data


class MemberRegistrationForm(UserCreationForm):
    """Public self-registration form creating a member User and Pending Member record."""

    first_name = forms.CharField(
        max_length=100,
        required=True,
        widget=forms.TextInput(attrs={"autocomplete": "given-name", "placeholder": "Alex"}),
    )
    last_name = forms.CharField(
        max_length=100,
        required=True,
        widget=forms.TextInput(attrs={"autocomplete": "family-name", "placeholder": "Rivera"}),
    )
    email = forms.EmailField(
        required=True,
        widget=forms.EmailInput(
            attrs={"autocomplete": "email", "placeholder": "alex.rivera@example.com"}
        ),
    )
    phone = forms.CharField(
        max_length=30,
        required=False,
        widget=forms.TextInput(attrs={"autocomplete": "tel", "placeholder": "+1 (555) 345-6789"}),
    )

    class Meta(UserCreationForm.Meta):
        model = User
        fields = ("first_name", "last_name", "username", "email")

    def __init__(self, *args, **kwargs) -> None:
        super().__init__(*args, **kwargs)
        self.fields["username"].widget.attrs.update(
            {"autocomplete": "username", "placeholder": "alex.rivera"}
        )
        self.fields["password1"].widget.attrs.update({"autocomplete": "new-password"})
        self.fields["password2"].widget.attrs.update({"autocomplete": "new-password"})

    def clean_username(self) -> str:
        """Trim username and enforce case-insensitive uniqueness."""
        username = (self.cleaned_data.get("username") or "").strip()
        if not username:
            raise ValidationError("Username is required.")
        if User.objects.filter(username__iexact=username).exists():
            raise ValidationError("An account with this username already exists.")
        return username

    def clean_email(self) -> str:
        """Normalize email and enforce uniqueness across User and Member records."""
        email = (self.cleaned_data.get("email") or "").strip().lower()
        if not email:
            raise ValidationError("Email address is required.")
        if (
            User.objects.filter(email__iexact=email).exists()
            or Member.objects.filter(email__iexact=email).exists()
        ):
            raise ValidationError("An account with this email address already exists.")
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

    def clean_phone(self) -> str:
        """Trim optional phone number."""
        return (self.cleaned_data.get("phone") or "").strip()

    def save(self, commit: bool = True):
        """Populate normalized user identity fields while keeping account active."""
        user = super().save(commit=False)
        user.first_name = self.cleaned_data["first_name"]
        user.last_name = self.cleaned_data["last_name"]
        user.email = self.cleaned_data["email"]
        user.is_active = True
        if commit:
            user.save()
        return user
