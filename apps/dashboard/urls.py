"""URL routes for the internal Staff Dashboard and Chart.js JSON endpoints."""

from django.urls import path

from . import views

app_name = "dashboard"

urlpatterns = [
    path("", views.StaffDashboardView.as_view(), name="index"),
    path(
        "charts/staff-by-department/",
        views.StaffByDepartmentChartView.as_view(),
        name="chart_staff_by_department",
    ),
    path(
        "charts/member-registrations/",
        views.MemberRegistrationsChartView.as_view(),
        name="chart_member_registrations",
    ),
    path(
        "charts/requests-by-status/",
        views.RequestsByStatusChartView.as_view(),
        name="chart_requests_by_status",
    ),
    path(
        "charts/approval-activity/",
        views.ApprovalActivityChartView.as_view(),
        name="chart_approval_activity",
    ),
]
