"""Staff-side member directory, profile management, and HTMX status views."""

from django.contrib import messages
from django.http import HttpRequest, HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views import View
from django.views.generic import CreateView, DetailView, ListView, UpdateView

from apps.accounts.mixins import StaffRequiredMixin
from apps.core.mixins import HtmxResponseMixin, SafePaginateMixin
from apps.core.utils import encode_query_params

from .forms import MemberForm
from .models import Member
from .selectors import (
    get_filtered_members_queryset,
    get_member_activities,
    resolve_member_sort,
)
from .services import save_member, toggle_member_status

_MEMBER_SORT_COLUMNS: tuple[tuple[str, str], ...] = (
    ("member_id", "Member ID"),
    ("name", "Member"),
    ("tier", "Tier"),
    ("status", "Status"),
    ("joined_date", "Joined Date"),
)


class StaffMemberDirectoryView(SafePaginateMixin, StaffRequiredMixin, HtmxResponseMixin, ListView):
    """Paginated staff member directory supporting HTMX search, filters, and sorting."""

    model = Member
    template_name = "members/staff_member_list.html"
    partial_template_name = "members/partials/staff_member_results.html"
    context_object_name = "members"
    paginate_by = 15

    def get_queryset(self):
        """Return filtered and sorted member records from request query params."""
        return get_filtered_members_queryset(
            search=self.request.GET.get("q", ""),
            status=self.request.GET.get("status", ""),
            membership_tier=self.request.GET.get("tier", ""),
            sort=self.request.GET.get("sort", "name"),
            direction=self.request.GET.get("dir", "asc"),
        )

    def get_context_data(self, **kwargs) -> dict:
        """Provide active filter state, sort metadata, and pagination query strings."""
        context = super().get_context_data(**kwargs)
        search_query = self.request.GET.get("q", "").strip()
        selected_status = self.request.GET.get("status", "").strip().lower()
        selected_tier = self.request.GET.get("tier", "").strip().lower()
        current_sort, current_dir = resolve_member_sort(
            self.request.GET.get("sort", "name"),
            self.request.GET.get("dir", "asc"),
        )

        base_params = {
            "q": search_query,
            "status": selected_status if selected_status in Member.Status.values else "",
            "tier": selected_tier if selected_tier in Member.Tier.values else "",
            "sort": current_sort,
            "dir": current_dir,
        }

        sort_columns = []
        for key, label in _MEMBER_SORT_COLUMNS:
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
                "selected_status": base_params["status"],
                "selected_tier": base_params["tier"],
                "current_sort": current_sort,
                "current_dir": current_dir,
                "has_active_filters": bool(
                    search_query or base_params["status"] or base_params["tier"]
                ),
                "status_choices": Member.Status.choices,
                "tier_choices": Member.Tier.choices,
                "sort_columns": sort_columns,
                "query_params_without_page": encode_query_params(base_params),
            }
        )
        return context


class StaffMemberDetailView(StaffRequiredMixin, DetailView):
    """Display full member profile, private address, and account activity timeline."""

    model = Member
    template_name = "members/staff_member_detail.html"
    context_object_name = "member"
    queryset = Member.objects.select_related("user", "user__profile")

    def get_context_data(self, **kwargs) -> dict:
        """Attach recent account history entries for staff review."""
        context = super().get_context_data(**kwargs)
        context["recent_activities"] = get_member_activities(self.object, limit=15)
        return context


class StaffMemberCreateView(StaffRequiredMixin, CreateView):
    """Create a new member record from the Staff Workspace."""

    model = Member
    form_class = MemberForm
    template_name = "members/staff_member_form.html"

    def form_valid(self, form: MemberForm) -> HttpResponse:
        """Persist the new member, log initial activity, and redirect to detail."""
        self.object = save_member(form=form, actor=self.request.user)
        messages.success(self.request, f"Member {self.object.full_name} created.")
        return redirect("staff_members:detail", pk=self.object.pk)


class StaffMemberUpdateView(StaffRequiredMixin, UpdateView):
    """Update an existing member's profile, contact, address, and membership details."""

    model = Member
    form_class = MemberForm
    template_name = "members/staff_member_form.html"
    queryset = Member.objects.select_related("user")

    def form_valid(self, form: MemberForm) -> HttpResponse:
        """Persist member edits, log change activity, and notify staff."""
        self.object = save_member(form=form, actor=self.request.user)
        messages.success(self.request, f"Member {self.object.full_name} updated.")
        return redirect("staff_members:detail", pk=self.object.pk)


class StaffMemberToggleStatusView(StaffRequiredMixin, HtmxResponseMixin, View):
    """POST-only endpoint for staff to activate or deactivate a member via HTMX."""

    def post(self, request: HttpRequest, pk: int) -> HttpResponse:
        """Toggle member active/inactive status and return partial + toast feedback."""
        member = get_object_or_404(Member.objects.select_related("user"), pk=pk)
        target = request.POST.get("target", "list")

        toggle_member_status(member=member, actor=request.user)
        status_label = member.get_status_display().lower()
        toast_message = f"{member.full_name} marked {status_label}."

        if self.is_htmx():
            template = (
                "members/partials/staff_member_detail_status.html"
                if target == "detail"
                else "members/partials/staff_member_toggle_oob.html"
            )
            response = render(request, template, {"member": member})
            return self.add_toast(response, toast_message, level="success")

        messages.success(request, toast_message)
        if target == "detail":
            return redirect("staff_members:detail", pk=member.pk)
        return redirect("staff_members:list")
