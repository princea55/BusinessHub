"""Member Portal views for submitting and tracking change requests."""

from django.contrib import messages
from django.core.exceptions import ValidationError
from django.http import HttpRequest, HttpResponse
from django.shortcuts import redirect, render
from django.views import View
from django.views.generic import DetailView, ListView

from apps.accounts.mixins import MemberRequiredMixin
from apps.core.mixins import HtmxResponseMixin, SafePaginateMixin
from apps.core.utils import encode_query_params
from apps.members.selectors import get_member_for_user

from .forms import ChangeRequestCreateForm
from .models import ChangeRequest
from .selectors import (
    build_comparison_rows,
    get_existing_pending_request,
    get_member_change_request_queryset_for_user,
    get_member_change_requests,
)
from .services import submit_change_request
from .specs import resolve_request_type


class MemberChangeRequestListView(
    SafePaginateMixin, MemberRequiredMixin, HtmxResponseMixin, ListView
):
    """List change requests owned by the signed-in member with HTMX status/type filters."""

    model = ChangeRequest
    template_name = "requests/portal_request_list.html"
    partial_template_name = "requests/partials/portal_request_results.html"
    context_object_name = "change_requests"
    paginate_by = 10

    def _get_member(self):
        if not hasattr(self, "_cached_member"):
            self._cached_member = get_member_for_user(self.request.user)
        return self._cached_member

    def get_template_names(self) -> list[str]:
        """Render the unlinked notice when no Member row exists for this login."""
        if self._get_member() is None and not self.is_htmx():
            return ["members/portal_unlinked.html"]
        return super().get_template_names()

    def get_queryset(self):
        """Return change requests strictly scoped to the signed-in member."""
        member = self._get_member()
        if member is None:
            return ChangeRequest.objects.none()
        return get_member_change_requests(
            member,
            status=self.request.GET.get("status", ""),
            request_type=self.request.GET.get("type", ""),
        )

    def get_context_data(self, **kwargs) -> dict:
        """Provide filter state and pagination query string context."""
        context = super().get_context_data(**kwargs)
        selected_status = self.request.GET.get("status", "").strip().lower()
        selected_type = self.request.GET.get("type", "").strip().lower()
        clean_status = selected_status if selected_status in ChangeRequest.Status.values else ""
        clean_type = selected_type if selected_type in ChangeRequest.RequestType.values else ""

        base_params = {
            "status": clean_status,
            "type": clean_type,
        }
        context.update(
            {
                "member": self._get_member(),
                "selected_status": clean_status,
                "selected_type": clean_type,
                "status_choices": ChangeRequest.Status.choices,
                "type_choices": ChangeRequest.RequestType.choices,
                "has_active_filters": bool(clean_status or clean_type),
                "query_params_without_page": encode_query_params(base_params),
            }
        )
        return context


class MemberChangeRequestCreateView(MemberRequiredMixin, HtmxResponseMixin, View):
    """Allow an authenticated member to submit a change request for their own record."""

    def _build_context(
        self,
        *,
        member,
        request_type: str,
        form: ChangeRequestCreateForm,
    ) -> dict:
        return {
            "member": member,
            "selected_type": request_type,
            "type_choices": ChangeRequest.RequestType.choices,
            "form": form,
            "existing_pending": get_existing_pending_request(member, request_type),
        }

    def get(self, request: HttpRequest) -> HttpResponse:
        """Render the change request submission form or HTMX fields partial."""
        member = get_member_for_user(request.user)
        if member is None:
            return render(request, "members/portal_unlinked.html")

        request_type = resolve_request_type(request.GET.get("type"))
        form = ChangeRequestCreateForm(member=member, request_type=request_type)
        context = self._build_context(member=member, request_type=request_type, form=form)

        if self.is_htmx() and request.GET.get("partial") == "fields":
            return render(request, "requests/partials/portal_request_fields.html", context)
        return render(request, "requests/portal_request_form.html", context)

    def post(self, request: HttpRequest) -> HttpResponse:
        """Validate and persist a new change request strictly for the signed-in member."""
        member = get_member_for_user(request.user)
        if member is None:
            messages.error(
                request,
                "Your login account does not have a linked member profile yet.",
            )
            return redirect("members:dashboard")

        request_type = resolve_request_type(
            request.POST.get("request_type") or request.GET.get("type")
        )
        form = ChangeRequestCreateForm(
            request.POST,
            member=member,
            request_type=request_type,
        )
        if form.is_valid():
            try:
                change_request = submit_change_request(
                    member=member,
                    actor=request.user,
                    request_type=request_type,
                    form=form,
                )
            except ValidationError as exc:
                form.add_error(None, exc)
            else:
                messages.success(
                    request,
                    f"Change request {change_request.reference_code} submitted for staff review.",
                )
                return redirect("portal_requests:detail", pk=change_request.pk)

        context = self._build_context(member=member, request_type=request_type, form=form)
        return render(request, "requests/portal_request_form.html", context)


class MemberChangeRequestDetailView(MemberRequiredMixin, DetailView):
    """Display one change request and its review history strictly owned by the member."""

    model = ChangeRequest
    template_name = "requests/portal_request_detail.html"
    context_object_name = "change_request"

    def get_queryset(self):
        """Restrict lookup strictly to requests belonging to request.user."""
        return get_member_change_request_queryset_for_user(self.request.user)

    def get_context_data(self, **kwargs) -> dict:
        """Attach field comparison rows and staff approval history entries."""
        context = super().get_context_data(**kwargs)
        context["comparison_rows"] = build_comparison_rows(self.object)
        context["approval_actions"] = self.object.approval_actions.select_related(
            "approver"
        ).order_by("-acted_at", "-id")
        return context
