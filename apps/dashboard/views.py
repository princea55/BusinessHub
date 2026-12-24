"""Staff-only dashboard views and JSON analytics endpoints."""

from django.http import HttpRequest, JsonResponse
from django.views import View
from django.views.generic import TemplateView

from apps.accounts.mixins import StaffRequiredMixin

from .selectors import (
    get_approval_activity_over_time_chart_data,
    get_dashboard_kpis,
    get_monthly_member_registrations_chart_data,
    get_recent_dashboard_activities,
    get_requests_by_status_chart_data,
    get_staff_by_department_chart_data,
)


class StaffDashboardView(StaffRequiredMixin, TemplateView):
    """Render the internal Staff Dashboard with KPIs, activity feed, and chart cards."""

    template_name = "dashboard/index.html"

    def get_context_data(self, **kwargs) -> dict:
        """Provide real DB KPIs, recent activities, and accessible chart summaries."""
        context = super().get_context_data(**kwargs)
        context.update(
            {
                "kpis": get_dashboard_kpis(),
                "recent_activities": get_recent_dashboard_activities(limit=10),
                "staff_dept_summary": get_staff_by_department_chart_data(),
                "registrations_summary": get_monthly_member_registrations_chart_data(),
                "request_status_summary": get_requests_by_status_chart_data(),
                "approval_activity_summary": get_approval_activity_over_time_chart_data(),
            }
        )
        return context


class _BaseChartJsonView(StaffRequiredMixin, View):
    """Base GET-only JSON endpoint protected by StaffRequiredMixin."""

    http_method_names = ["get", "head", "options"]

    def get_chart_data(self) -> dict[str, object]:
        """Return chart payload dictionary for JSON serialization."""
        raise NotImplementedError

    def get(self, request: HttpRequest, *args, **kwargs) -> JsonResponse:
        """Return aggregated chart data as JSON."""
        return JsonResponse(self.get_chart_data())


class StaffByDepartmentChartView(_BaseChartJsonView):
    """JSON endpoint serving active and inactive staff counts per department."""

    def get_chart_data(self) -> dict[str, object]:
        return get_staff_by_department_chart_data()


class MemberRegistrationsChartView(_BaseChartJsonView):
    """JSON endpoint serving monthly member registration counts over the last 6 months."""

    def get_chart_data(self) -> dict[str, object]:
        return get_monthly_member_registrations_chart_data()


class RequestsByStatusChartView(_BaseChartJsonView):
    """JSON endpoint serving change request totals grouped by status."""

    def get_chart_data(self) -> dict[str, object]:
        return get_requests_by_status_chart_data()


class ApprovalActivityChartView(_BaseChartJsonView):
    """JSON endpoint serving monthly approved vs rejected decision counts."""

    def get_chart_data(self) -> dict[str, object]:
        return get_approval_activity_over_time_chart_data()
