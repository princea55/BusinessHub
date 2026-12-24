"""URL routes for the Member Portal and public member self-registration."""

from django.urls import path

from . import portal_views

app_name = "members"

urlpatterns = [
    path("", portal_views.MemberDashboardView.as_view(), name="dashboard"),
    path("register/", portal_views.MemberRegisterView.as_view(), name="register"),
    path("records/", portal_views.MemberRecordsView.as_view(), name="records"),
    path(
        "activity/<int:pk>/",
        portal_views.MemberActivityDetailView.as_view(),
        name="activity_detail",
    ),
]
