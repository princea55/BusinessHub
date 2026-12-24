"""Member Portal and public self-registration views with strict ownership checks."""

from django.contrib import messages
from django.contrib.auth import login
from django.http import HttpRequest, HttpResponse
from django.shortcuts import redirect
from django.views.generic import CreateView, DetailView, ListView, TemplateView

from apps.accounts.mixins import MemberRequiredMixin
from apps.accounts.services import get_post_login_redirect_url
from apps.core.mixins import HtmxResponseMixin, SafePaginateMixin
from apps.requests.selectors import get_member_change_requests

from .forms import MemberRegistrationForm
from .models import MemberActivity
from .selectors import (
    get_member_activities,
    get_member_activity_queryset_for_user,
    get_member_for_user,
)
from .services import register_member


class MemberRegisterView(CreateView):
    """Public self-registration view creating a user and Pending member record."""

    form_class = MemberRegistrationForm
    template_name = "members/portal_register.html"

    def dispatch(self, request: HttpRequest, *args, **kwargs) -> HttpResponse:
        """Redirect already signed-in users to their role-appropriate landing page."""
        if request.user.is_authenticated:
            return redirect(get_post_login_redirect_url(request.user))
        return super().dispatch(request, *args, **kwargs)

    def form_valid(self, form: MemberRegistrationForm) -> HttpResponse:
        """Create the member account, start a session, and redirect to the Member Portal."""
        user, _member = register_member(form=form)
        login(self.request, user, backend="django.contrib.auth.backends.ModelBackend")
        messages.success(
            self.request,
            "Welcome to BusinessHub! Your member account has been created and is pending review.",
        )
        return redirect("members:dashboard")


class MemberDashboardView(MemberRequiredMixin, TemplateView):
    """Member Portal home showing personal summary, status, and recent activity."""

    template_name = "members/portal_dashboard.html"

    def _get_member(self):
        if not hasattr(self, "_cached_member"):
            self._cached_member = get_member_for_user(self.request.user)
        return self._cached_member

    def get_template_names(self) -> list[str]:
        """Render a friendly unlinked notice when no Member row exists for this login."""
        if self._get_member() is None:
            return ["members/portal_unlinked.html"]
        return [self.template_name]

    def get_context_data(self, **kwargs) -> dict:
        """Attach the signed-in user's own Member record, latest activities, and recent requests."""
        context = super().get_context_data(**kwargs)
        member = self._get_member()
        context["member"] = member
        context["recent_activities"] = (
            get_member_activities(member, limit=5) if member is not None else []
        )
        context["recent_requests"] = (
            get_member_change_requests(member, limit=5) if member is not None else []
        )
        return context


class MemberRecordsView(SafePaginateMixin, MemberRequiredMixin, HtmxResponseMixin, ListView):
    """Member Portal record overview with paginated, ownership-scoped account history."""

    model = MemberActivity
    template_name = "members/portal_records.html"
    partial_template_name = "members/partials/portal_activity_results.html"
    context_object_name = "activities"
    paginate_by = 10

    def _get_member(self):
        if not hasattr(self, "_cached_member"):
            self._cached_member = get_member_for_user(self.request.user)
        return self._cached_member

    def get_template_names(self) -> list[str]:
        """Return unlinked state when no Member exists, otherwise standard/HTMX template."""
        if self._get_member() is None and not self.is_htmx():
            return ["members/portal_unlinked.html"]
        return super().get_template_names()

    def get_queryset(self):
        """Return account activity strictly scoped to the signed-in member."""
        member = self._get_member()
        if member is None:
            return MemberActivity.objects.none()
        return get_member_activities(member)

    def get_context_data(self, **kwargs) -> dict:
        """Include the signed-in user's own Member profile details."""
        context = super().get_context_data(**kwargs)
        context["member"] = self._get_member()
        return context


class MemberActivityDetailView(MemberRequiredMixin, DetailView):
    """Display a single account activity entry strictly owned by the signed-in member."""

    model = MemberActivity
    template_name = "members/portal_activity_detail.html"
    context_object_name = "activity"

    def get_queryset(self):
        """Scope queryset to activities owned by request.user to prevent PK enumeration."""
        return get_member_activity_queryset_for_user(self.request.user)
