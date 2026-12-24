"""Staff directory and department management views with HTMX support."""

from django.contrib import messages
from django.core.exceptions import ValidationError
from django.http import HttpRequest, HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse, reverse_lazy
from django.views import View
from django.views.generic import CreateView, DetailView, ListView, UpdateView

from apps.accounts.mixins import StaffRequiredMixin
from apps.core.mixins import HtmxResponseMixin, SafePaginateMixin
from apps.core.utils import encode_query_params

from .forms import DepartmentForm, StaffMemberForm
from .models import Department, StaffMember
from .selectors import (
    get_department_list_queryset,
    get_filtered_staff_queryset,
    resolve_sort,
)
from .services import save_staff_member, toggle_department_status, toggle_staff_status

_STAFF_SORT_COLUMNS: tuple[tuple[str, str], ...] = (
    ("employee_id", "Employee ID"),
    ("name", "Staff Member"),
    ("department", "Department"),
    ("role", "Role"),
    ("status", "Status"),
    ("hire_date", "Hire Date"),
)


class StaffListView(SafePaginateMixin, StaffRequiredMixin, HtmxResponseMixin, ListView):
    """Paginated staff directory supporting HTMX search, filters, and sorting."""

    model = StaffMember
    template_name = "staff/staff_list.html"
    partial_template_name = "staff/partials/staff_results.html"
    context_object_name = "staff_members"
    paginate_by = 15

    def get_queryset(self):
        """Return filtered and sorted staff records from request query params."""
        return get_filtered_staff_queryset(
            search=self.request.GET.get("q", ""),
            department_id=self.request.GET.get("department", ""),
            status=self.request.GET.get("status", ""),
            role=self.request.GET.get("role", ""),
            sort=self.request.GET.get("sort", "name"),
            direction=self.request.GET.get("dir", "asc"),
        )

    def get_context_data(self, **kwargs) -> dict:
        """Provide active filter state, sort metadata, and pagination query strings."""
        context = super().get_context_data(**kwargs)
        search_query = self.request.GET.get("q", "").strip()
        selected_department = self.request.GET.get("department", "").strip()
        selected_status = self.request.GET.get("status", "").strip().lower()
        selected_role = self.request.GET.get("role", "").strip().lower()
        current_sort, current_dir = resolve_sort(
            self.request.GET.get("sort", "name"),
            self.request.GET.get("dir", "asc"),
        )

        base_params = {
            "q": search_query,
            "department": selected_department if selected_department.isdigit() else "",
            "status": selected_status if selected_status in StaffMember.Status.values else "",
            "role": selected_role if selected_role in StaffMember.Role.values else "",
            "sort": current_sort,
            "dir": current_dir,
        }

        sort_columns = []
        for key, label in _STAFF_SORT_COLUMNS:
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
                "selected_department": base_params["department"],
                "selected_status": base_params["status"],
                "selected_role": base_params["role"],
                "current_sort": current_sort,
                "current_dir": current_dir,
                "has_active_filters": bool(
                    search_query
                    or base_params["department"]
                    or base_params["status"]
                    or base_params["role"]
                ),
                "departments": Department.objects.order_by("name"),
                "status_choices": StaffMember.Status.choices,
                "role_choices": StaffMember.Role.choices,
                "sort_columns": sort_columns,
                "query_params_without_page": encode_query_params(base_params),
            }
        )
        return context


class StaffDetailView(StaffRequiredMixin, DetailView):
    """Display full staff member profile, department, and contact information."""

    model = StaffMember
    template_name = "staff/staff_detail.html"
    context_object_name = "staff_member"
    queryset = StaffMember.objects.select_related("department", "user", "user__profile")


class StaffCreateView(StaffRequiredMixin, CreateView):
    """Create a new staff member record."""

    model = StaffMember
    form_class = StaffMemberForm
    template_name = "staff/staff_form.html"

    def get_form_kwargs(self) -> dict:
        """Pass the acting user to enforce self-deactivation rules."""
        kwargs = super().get_form_kwargs()
        kwargs["actor"] = self.request.user
        return kwargs

    def form_valid(self, form: StaffMemberForm) -> HttpResponse:
        """Persist the staff member and redirect to their detail profile."""
        self.object = save_staff_member(form=form)
        messages.success(self.request, f"Staff member {self.object.full_name} created.")
        return redirect("staff:detail", pk=self.object.pk)


class StaffUpdateView(StaffRequiredMixin, UpdateView):
    """Update an existing staff member's profile and contact details."""

    model = StaffMember
    form_class = StaffMemberForm
    template_name = "staff/staff_form.html"
    queryset = StaffMember.objects.select_related("department", "user")

    def get_form_kwargs(self) -> dict:
        """Pass the acting user to enforce self-deactivation rules."""
        kwargs = super().get_form_kwargs()
        kwargs["actor"] = self.request.user
        return kwargs

    def form_valid(self, form: StaffMemberForm) -> HttpResponse:
        """Persist updates, sync optional user active state, and notify user."""
        self.object = save_staff_member(form=form)
        messages.success(self.request, f"Staff member {self.object.full_name} updated.")
        return redirect("staff:detail", pk=self.object.pk)


class StaffToggleStatusView(StaffRequiredMixin, HtmxResponseMixin, View):
    """POST-only endpoint to activate or deactivate a staff member via HTMX."""

    def post(self, request: HttpRequest, pk: int) -> HttpResponse:
        """Flip staff active/inactive status and return partial + toast feedback."""
        staff_member = get_object_or_404(
            StaffMember.objects.select_related("department", "user"),
            pk=pk,
        )
        target = request.POST.get("target", "list")

        try:
            toggle_staff_status(staff_member=staff_member, actor=request.user)
        except ValidationError as exc:
            error_message = exc.messages[0]
            if self.is_htmx():
                response = HttpResponse(status=400)
                response.headers["HX-Reswap"] = "none"
                return self.add_toast(response, error_message, level="error")
            messages.error(request, error_message)
            return redirect("staff:detail", pk=staff_member.pk)

        status_label = staff_member.get_status_display().lower()
        toast_message = f"{staff_member.full_name} marked {status_label}."

        if self.is_htmx():
            template = (
                "staff/partials/staff_detail_status.html"
                if target == "detail"
                else "staff/partials/staff_toggle_oob.html"
            )
            response = render(request, template, {"staff_member": staff_member})
            return self.add_toast(response, toast_message, level="success")

        messages.success(request, toast_message)
        if target == "detail":
            return redirect("staff:detail", pk=staff_member.pk)
        return redirect("staff:list")


class DepartmentListView(SafePaginateMixin, StaffRequiredMixin, HtmxResponseMixin, ListView):
    """List departments with staff counts, status filtering, and HTMX updates."""

    model = Department
    template_name = "staff/department_list.html"
    partial_template_name = "staff/partials/department_results.html"
    context_object_name = "departments"
    paginate_by = 15

    def get_queryset(self):
        """Return departments annotated with active and total staff counts."""
        return get_department_list_queryset(
            search=self.request.GET.get("q", ""),
            status=self.request.GET.get("status", ""),
        )

    def get_context_data(self, **kwargs) -> dict:
        """Expose active filter values and query string for pagination links."""
        context = super().get_context_data(**kwargs)
        search_query = self.request.GET.get("q", "").strip()
        raw_status = self.request.GET.get("status", "").strip().lower()
        selected_status = raw_status if raw_status in {"active", "inactive"} else ""
        context.update(
            {
                "search_query": search_query,
                "selected_status": selected_status,
                "has_active_filters": bool(search_query or selected_status),
                "query_params_without_page": encode_query_params(
                    {"q": search_query, "status": selected_status}
                ),
            }
        )
        return context


class DepartmentCreateView(StaffRequiredMixin, CreateView):
    """Create a new organizational department."""

    model = Department
    form_class = DepartmentForm
    template_name = "staff/department_form.html"
    success_url = reverse_lazy("staff:department_list")

    def form_valid(self, form: DepartmentForm) -> HttpResponse:
        """Save the department and attach a confirmation flash message."""
        response = super().form_valid(form)
        messages.success(self.request, f"Department {self.object.name} created.")
        return response


class DepartmentUpdateView(StaffRequiredMixin, UpdateView):
    """Edit an existing organizational department."""

    model = Department
    form_class = DepartmentForm
    template_name = "staff/department_form.html"
    success_url = reverse_lazy("staff:department_list")

    def form_valid(self, form: DepartmentForm) -> HttpResponse:
        """Save department changes and attach a confirmation flash message."""
        response = super().form_valid(form)
        messages.success(self.request, f"Department {self.object.name} updated.")
        return response


class DepartmentToggleStatusView(StaffRequiredMixin, HtmxResponseMixin, View):
    """POST-only endpoint to activate or deactivate a department via HTMX."""

    def post(self, request: HttpRequest, pk: int) -> HttpResponse:
        """Flip department active status and return OOB partial + toast feedback."""
        department = get_object_or_404(Department, pk=pk)
        toggle_department_status(department=department)
        annotated = get_department_list_queryset().get(pk=department.pk)
        status_label = "active" if annotated.is_active else "inactive"
        toast_message = f"Department {annotated.name} marked {status_label}."

        if self.is_htmx():
            response = render(
                request,
                "staff/partials/department_toggle_oob.html",
                {"department": annotated},
            )
            return self.add_toast(response, toast_message, level="success")

        messages.success(request, toast_message)
        return redirect(reverse("staff:department_list"))
