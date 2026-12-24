"""Staff Approval Management views for reviewing member change requests."""

from django.contrib import messages
from django.core.exceptions import ValidationError
from django.http import HttpRequest, HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views import View
from django.views.generic import DetailView, ListView

from apps.accounts.mixins import StaffRequiredMixin
from apps.core.mixins import HtmxResponseMixin, SafePaginateMixin
from apps.core.utils import encode_query_params

from .forms import ApprovalDecisionForm
from .models import ChangeRequest
from .selectors import (
    build_comparison_rows,
    get_filtered_staff_requests_queryset,
    get_pending_request_count,
    resolve_request_sort,
)
from .services import approve_change_request, reject_change_request

_REQUEST_SORT_COLUMNS: tuple[tuple[str, str], ...] = (
    ("created_at", "Submitted"),
    ("member", "Member"),
    ("request_type", "Request Type"),
    ("status", "Status"),
    ("reviewed_at", "Reviewed"),
)


def _build_staff_detail_context(
    change_request: ChangeRequest,
    *,
    approve_form: ApprovalDecisionForm | None = None,
    reject_form: ApprovalDecisionForm | None = None,
    decision_error: str = "",
    status_feedback: dict[str, str] | None = None,
) -> dict:
    return {
        "change_request": change_request,
        "comparison_rows": build_comparison_rows(change_request),
        "approval_actions": change_request.approval_actions.select_related("approver").order_by(
            "-acted_at", "-id"
        ),
        "approve_form": approve_form
        or ApprovalDecisionForm(require_reason=False, auto_id="approve_%s"),
        "reject_form": reject_form
        or ApprovalDecisionForm(require_reason=True, auto_id="reject_%s"),
        "decision_error": decision_error,
        "status_feedback": status_feedback,
    }


def _get_staff_request_object(pk: int) -> ChangeRequest:
    return get_object_or_404(
        ChangeRequest.objects.select_related(
            "member",
            "member__user",
            "submitted_by",
            "reviewed_by",
        ).prefetch_related("approval_actions__approver"),
        pk=pk,
    )


class StaffChangeRequestListView(
    SafePaginateMixin, StaffRequiredMixin, HtmxResponseMixin, ListView
):
    """Paginated staff approval queue supporting HTMX search, filters, and sorting."""

    model = ChangeRequest
    template_name = "requests/staff_request_list.html"
    partial_template_name = "requests/partials/staff_request_results.html"
    context_object_name = "change_requests"
    paginate_by = 15

    def get_queryset(self):
        """Return filtered and sorted change requests from request query params."""
        return get_filtered_staff_requests_queryset(
            search=self.request.GET.get("q", ""),
            status=self.request.GET.get("status", ""),
            request_type=self.request.GET.get("type", ""),
            sort=self.request.GET.get("sort", "created_at"),
            direction=self.request.GET.get("dir", "desc"),
        )

    def get_context_data(self, **kwargs) -> dict:
        """Provide filter state, sort column metadata, pending count, and pagination links."""
        context = super().get_context_data(**kwargs)
        search_query = self.request.GET.get("q", "").strip()
        selected_status = self.request.GET.get("status", "").strip().lower()
        selected_type = self.request.GET.get("type", "").strip().lower()
        current_sort, current_dir = resolve_request_sort(
            self.request.GET.get("sort", "created_at"),
            self.request.GET.get("dir", "desc"),
        )

        clean_status = selected_status if selected_status in ChangeRequest.Status.values else ""
        clean_type = selected_type if selected_type in ChangeRequest.RequestType.values else ""
        base_params = {
            "q": search_query,
            "status": clean_status,
            "type": clean_type,
            "sort": current_sort,
            "dir": current_dir,
        }

        sort_columns = []
        for key, label in _REQUEST_SORT_COLUMNS:
            is_active = current_sort == key
            aria_sort = (
                "ascending"
                if is_active and current_dir == "asc"
                else ("descending" if is_active and current_dir == "desc" else "none")
            )
            next_dir = "desc" if is_active and current_dir == "asc" else "asc"
            col_params = {**base_params, "sort": key, "dir": next_dir}
            sort_columns.append(
                {
                    "key": key,
                    "label": label,
                    "is_active": is_active,
                    "aria_sort": aria_sort,
                    "next_dir": next_dir,
                    "query_string": encode_query_params(col_params),
                }
            )

        context.update(
            {
                "search_query": search_query,
                "selected_status": clean_status,
                "selected_type": clean_type,
                "current_sort": current_sort,
                "current_dir": current_dir,
                "has_active_filters": bool(search_query or clean_status or clean_type),
                "status_choices": ChangeRequest.Status.choices,
                "type_choices": ChangeRequest.RequestType.choices,
                "sort_columns": sort_columns,
                "pending_count": get_pending_request_count(),
                "query_params_without_page": encode_query_params(base_params),
            }
        )
        return context


class StaffChangeRequestDetailView(StaffRequiredMixin, DetailView):
    """Display current vs proposed comparison, approval controls, and decision history."""

    model = ChangeRequest
    template_name = "requests/staff_request_detail.html"
    context_object_name = "change_request"
    queryset = ChangeRequest.objects.select_related(
        "member",
        "member__user",
        "submitted_by",
        "reviewed_by",
    ).prefetch_related("approval_actions__approver")

    def get_context_data(self, **kwargs) -> dict:
        """Build comparison rows, decision forms, and audit timeline."""
        context = super().get_context_data(**kwargs)
        context.update(_build_staff_detail_context(self.object))
        return context


class StaffChangeRequestApproveView(StaffRequiredMixin, HtmxResponseMixin, View):
    """POST-only endpoint approving a change request and updating the member atomically."""

    def post(self, request: HttpRequest, pk: int) -> HttpResponse:
        """Approve a pending change request and return HTMX panel or redirect."""
        change_request = _get_staff_request_object(pk)
        approve_form = ApprovalDecisionForm(
            request.POST,
            require_reason=False,
            auto_id="approve_%s",
        )
        comment = approve_form.cleaned_data["comment"] if approve_form.is_valid() else ""

        try:
            change_request = approve_change_request(
                change_request_id=change_request.pk,
                approver=request.user,
                comment=comment,
            )
        except ValidationError as exc:
            error_message = " ".join(exc.messages)
            refreshed = _get_staff_request_object(pk)
            if self.is_htmx():
                response = render(
                    request,
                    "requests/partials/staff_request_detail_panel.html",
                    _build_staff_detail_context(
                        refreshed,
                        approve_form=approve_form,
                        decision_error=error_message,
                    ),
                )
                return self.add_toast(response, error_message, level="error")
            messages.error(request, error_message)
            return redirect("staff_requests:detail", pk=pk)

        toast_message = (
            f"Change request {change_request.reference_code} approved and member record updated."
        )
        refreshed = _get_staff_request_object(pk)
        if self.is_htmx():
            response = render(
                request,
                "requests/partials/staff_request_detail_panel.html",
                _build_staff_detail_context(
                    refreshed,
                    status_feedback={"level": "success", "message": toast_message},
                ),
            )
            return self.add_toast(response, toast_message, level="success")

        messages.success(request, toast_message)
        return redirect("staff_requests:detail", pk=pk)


class StaffChangeRequestRejectView(StaffRequiredMixin, HtmxResponseMixin, View):
    """POST-only endpoint rejecting a change request with a required reason."""

    def post(self, request: HttpRequest, pk: int) -> HttpResponse:
        """Reject a pending change request and return HTMX panel or inline errors."""
        change_request = _get_staff_request_object(pk)
        reject_form = ApprovalDecisionForm(
            request.POST,
            require_reason=True,
            auto_id="reject_%s",
        )

        if not reject_form.is_valid():
            error_message = "Please provide a reason when rejecting a change request."
            if self.is_htmx():
                response = render(
                    request,
                    "requests/partials/staff_request_detail_panel.html",
                    _build_staff_detail_context(change_request, reject_form=reject_form),
                )
                return self.add_toast(response, error_message, level="error")
            return render(
                request,
                "requests/staff_request_detail.html",
                _build_staff_detail_context(change_request, reject_form=reject_form),
            )

        try:
            change_request = reject_change_request(
                change_request_id=change_request.pk,
                approver=request.user,
                reason=reject_form.cleaned_data["comment"],
            )
        except ValidationError as exc:
            error_message = " ".join(exc.messages)
            refreshed = _get_staff_request_object(pk)
            if self.is_htmx():
                response = render(
                    request,
                    "requests/partials/staff_request_detail_panel.html",
                    _build_staff_detail_context(
                        refreshed,
                        reject_form=reject_form,
                        decision_error=error_message,
                    ),
                )
                return self.add_toast(response, error_message, level="error")
            messages.error(request, error_message)
            return redirect("staff_requests:detail", pk=pk)

        toast_message = f"Change request {change_request.reference_code} rejected."
        refreshed = _get_staff_request_object(pk)
        if self.is_htmx():
            response = render(
                request,
                "requests/partials/staff_request_detail_panel.html",
                _build_staff_detail_context(
                    refreshed,
                    status_feedback={"level": "warning", "message": toast_message},
                ),
            )
            return self.add_toast(response, toast_message, level="warning")

        messages.warning(request, toast_message)
        return redirect("staff_requests:detail", pk=pk)
