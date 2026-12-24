"""Authentication and password management forms for accounts."""

from django import forms
from django.contrib.auth import authenticate, get_user_model
from django.contrib.auth.forms import (
    AuthenticationForm,
    PasswordChangeForm,
    PasswordResetForm,
    SetPasswordForm,
)

User = get_user_model()


class LoginForm(AuthenticationForm):
    """Authentication form accepting either username or case-insensitive email."""

    def __init__(self, *args, **kwargs) -> None:
        super().__init__(*args, **kwargs)
        self.fields["username"].label = "Username or email"
        self.fields["username"].widget.attrs.update(
            {
                "autocomplete": "username",
                "placeholder": "Enter username or email",
            }
        )
        self.fields["password"].widget.attrs.update(
            {
                "autocomplete": "current-password",
                "placeholder": "Enter your password",
            }
        )

    def clean(self) -> dict:
        """Authenticate using username first, then unique case-insensitive email lookup."""
        identifier = (self.cleaned_data.get("username") or "").strip()
        password = self.cleaned_data.get("password")

        if identifier and password:
            self.user_cache = authenticate(self.request, username=identifier, password=password)
            if self.user_cache is None and "@" in identifier:
                matches = list(User.objects.filter(email__iexact=identifier)[:2])
                if len(matches) > 1:
                    raise forms.ValidationError(
                        "Multiple accounts share this email address. "
                        "Please sign in with your username.",
                        code="ambiguous_email",
                    )
                if len(matches) == 1:
                    self.user_cache = authenticate(
                        self.request,
                        username=matches[0].get_username(),
                        password=password,
                    )
            if self.user_cache is None:
                raise self.get_invalid_login_error()
            self.confirm_login_allowed(self.user_cache)

        return self.cleaned_data


class StyledPasswordResetForm(PasswordResetForm):
    """Password reset request form configured with accessible email attributes."""

    def __init__(self, *args, **kwargs) -> None:
        super().__init__(*args, **kwargs)
        self.fields["email"].widget.attrs.update(
            {
                "autocomplete": "email",
                "placeholder": "you@example.com",
            }
        )


class StyledSetPasswordForm(SetPasswordForm):
    """Password reset confirmation form with password manager autocomplete hints."""

    def __init__(self, *args, **kwargs) -> None:
        super().__init__(*args, **kwargs)
        self.fields["new_password1"].widget.attrs.update({"autocomplete": "new-password"})
        self.fields["new_password2"].widget.attrs.update({"autocomplete": "new-password"})


class StyledPasswordChangeForm(PasswordChangeForm):
    """Authenticated password change form with autocomplete hints."""

    def __init__(self, *args, **kwargs) -> None:
        super().__init__(*args, **kwargs)
        self.fields["old_password"].widget.attrs.update({"autocomplete": "current-password"})
        self.fields["new_password1"].widget.attrs.update({"autocomplete": "new-password"})
        self.fields["new_password2"].widget.attrs.update({"autocomplete": "new-password"})
