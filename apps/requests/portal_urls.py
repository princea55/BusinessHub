"""URL routes for Member Portal change requests."""

from django.urls import path

from . import portal_views

app_name = "portal_requests"

urlpatterns = [
    path("", portal_views.MemberChangeRequestListView.as_view(), name="list"),
    path("new/", portal_views.MemberChangeRequestCreateView.as_view(), name="create"),
    path("<int:pk>/", portal_views.MemberChangeRequestDetailView.as_view(), name="detail"),
]
