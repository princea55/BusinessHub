"""URL routes for account authentication, password reset, and profile views."""

from django.urls import path

from . import views

app_name = "accounts"

urlpatterns = [
    path("login/", views.BusinessHubLoginView.as_view(), name="login"),
    path("logout/", views.BusinessHubLogoutView.as_view(), name="logout"),
    path("profile/", views.AccountProfileView.as_view(), name="profile"),
    path(
        "password-reset/",
        views.BusinessHubPasswordResetView.as_view(),
        name="password_reset",
    ),
    path(
        "password-reset/done/",
        views.BusinessHubPasswordResetDoneView.as_view(),
        name="password_reset_done",
    ),
    path(
        "reset/<uidb64>/<token>/",
        views.BusinessHubPasswordResetConfirmView.as_view(),
        name="password_reset_confirm",
    ),
    path(
        "reset/done/",
        views.BusinessHubPasswordResetCompleteView.as_view(),
        name="password_reset_complete",
    ),
    path(
        "password-change/",
        views.BusinessHubPasswordChangeView.as_view(),
        name="password_change",
    ),
    path(
        "password-change/done/",
        views.BusinessHubPasswordChangeDoneView.as_view(),
        name="password_change_done",
    ),
]
