"""URL routes for Staff Approval Management change requests."""

from django.urls import path

from . import staff_views

app_name = "staff_requests"

urlpatterns = [
    path("", staff_views.StaffChangeRequestListView.as_view(), name="list"),
    path("<int:pk>/", staff_views.StaffChangeRequestDetailView.as_view(), name="detail"),
    path(
        "<int:pk>/approve/",
        staff_views.StaffChangeRequestApproveView.as_view(),
        name="approve",
    ),
    path(
        "<int:pk>/reject/",
        staff_views.StaffChangeRequestRejectView.as_view(),
        name="reject",
    ),
]
