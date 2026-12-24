"""Authentication, password management, and account profile views."""

from django.contrib import messages
from django.contrib.auth import views as auth_views
from django.contrib.auth.mixins import LoginRequiredMixin
from django.http import HttpRequest, HttpResponse
from django.urls import reverse_lazy
from django.views.generic import TemplateView

from .forms import (
    LoginForm,
    StyledPasswordChangeForm,
    StyledPasswordResetForm,
    StyledSetPasswordForm,
)
from .permissions import get_user_role
from .services import get_account_layout_template, get_post_login_redirect_url


class BusinessHubLoginView(auth_views.LoginView):
    """Sign-in view with role-aware default post-login redirects."""

    template_name = "accounts/login.html"
    authentication_form = LoginForm
    redirect_authenticated_user = True

    def get_default_redirect_url(self) -> str:
        """Redirect to the user's role landing page when no safe next target is set."""
        return get_post_login_redirect_url(self.request.user)


class BusinessHubLogoutView(auth_views.LogoutView):
    """POST-only logout view adding a confirmation message on redirect."""

    next_page = reverse_lazy("accounts:login")

    def post(self, request: HttpRequest, *args, **kwargs) -> HttpResponse:
        """Clear the session and notify the user on the sign-in screen."""
        messages.info(request, "You have been signed out.")
        return super().post(request, *args, **kwargs)


class AccountProfileView(LoginRequiredMixin, TemplateView):
    """Authenticated account summary page showing role and security actions."""

    template_name = "accounts/profile.html"

    def get_context_data(self, **kwargs) -> dict:
        """Attach the portal layout and current role metadata."""
        context = super().get_context_data(**kwargs)
        context["base_layout"] = get_account_layout_template(self.request.user)
        context["user_role"] = get_user_role(self.request.user)
        return context


class BusinessHubPasswordResetView(auth_views.PasswordResetView):
    """Initiate password reset via email."""

    template_name = "accounts/password_reset_form.html"
    email_template_name = "accounts/password_reset_email.txt"
    subject_template_name = "accounts/password_reset_subject.txt"
    form_class = StyledPasswordResetForm
    success_url = reverse_lazy("accounts:password_reset_done")


class BusinessHubPasswordResetDoneView(auth_views.PasswordResetDoneView):
    """Confirm password reset instructions were queued without leaking user existence."""

    template_name = "accounts/password_reset_done.html"


class BusinessHubPasswordResetConfirmView(auth_views.PasswordResetConfirmView):
    """Validate reset token and set a new password."""

    template_name = "accounts/password_reset_confirm.html"
    form_class = StyledSetPasswordForm
    success_url = reverse_lazy("accounts:password_reset_complete")


class BusinessHubPasswordResetCompleteView(auth_views.PasswordResetCompleteView):
    """Display confirmation after completing a password reset."""

    template_name = "accounts/password_reset_complete.html"


class BusinessHubPasswordChangeView(auth_views.PasswordChangeView):
    """Allow an authenticated user to change their own password."""

    template_name = "accounts/password_change_form.html"
    form_class = StyledPasswordChangeForm
    success_url = reverse_lazy("accounts:password_change_done")

    def get_context_data(self, **kwargs) -> dict:
        """Render password change inside the user's portal layout."""
        context = super().get_context_data(**kwargs)
        context["base_layout"] = get_account_layout_template(self.request.user)
        return context


class BusinessHubPasswordChangeDoneView(auth_views.PasswordChangeDoneView):
    """Confirm password update inside the user's portal layout."""

    template_name = "accounts/password_change_done.html"

    def get_context_data(self, **kwargs) -> dict:
        """Render confirmation inside the user's portal layout."""
        context = super().get_context_data(**kwargs)
        context["base_layout"] = get_account_layout_template(self.request.user)
        return context
