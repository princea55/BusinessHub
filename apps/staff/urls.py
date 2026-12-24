"""URL routes for staff directory and department management."""

from django.urls import path

from . import views

app_name = "staff"

urlpatterns = [
    path("", views.StaffListView.as_view(), name="list"),
    path("create/", views.StaffCreateView.as_view(), name="create"),
    path("<int:pk>/", views.StaffDetailView.as_view(), name="detail"),
    path("<int:pk>/edit/", views.StaffUpdateView.as_view(), name="edit"),
    path("<int:pk>/toggle-status/", views.StaffToggleStatusView.as_view(), name="toggle_status"),
    path("departments/", views.DepartmentListView.as_view(), name="department_list"),
    path("departments/create/", views.DepartmentCreateView.as_view(), name="department_create"),
    path(
        "departments/<int:pk>/edit/",
        views.DepartmentUpdateView.as_view(),
        name="department_edit",
    ),
    path(
        "departments/<int:pk>/toggle-status/",
        views.DepartmentToggleStatusView.as_view(),
        name="department_toggle_status",
    ),
]
