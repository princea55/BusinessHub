"""URL routes for staff-side member directory and record management."""

from django.urls import path

from . import staff_views

app_name = "staff_members"

urlpatterns = [
    path("", staff_views.StaffMemberDirectoryView.as_view(), name="list"),
    path("create/", staff_views.StaffMemberCreateView.as_view(), name="create"),
    path("<int:pk>/", staff_views.StaffMemberDetailView.as_view(), name="detail"),
    path("<int:pk>/edit/", staff_views.StaffMemberUpdateView.as_view(), name="edit"),
    path(
        "<int:pk>/toggle-status/",
        staff_views.StaffMemberToggleStatusView.as_view(),
        name="toggle_status",
    ),
]
