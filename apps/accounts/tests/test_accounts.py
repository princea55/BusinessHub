"""Unit and integration tests for accounts, authentication, and RBAC."""

import re

import pytest
from django.contrib.auth import get_user_model
from django.http import HttpResponse
from django.test import RequestFactory
from django.urls import reverse
from django.views import View

from apps.accounts.decorators import admin_required, member_required, staff_required
from apps.accounts.mixins import AdminRequiredMixin, MemberRequiredMixin, StaffRequiredMixin
from apps.accounts.models import UserProfile
from apps.accounts.permissions import get_user_role, user_has_role
from config.settings import base as base_settings

User = get_user_model()


class _AdminOnlyView(AdminRequiredMixin, View):
    def get(self, request, *args, **kwargs):
        return HttpResponse("admin-ok")


class _StaffOnlyView(StaffRequiredMixin, View):
    def get(self, request, *args, **kwargs):
        return HttpResponse("staff-ok")


class _MemberOnlyView(MemberRequiredMixin, View):
    def get(self, request, *args, **kwargs):
        return HttpResponse("member-ok")


@admin_required
def _admin_fbv(request):
    return HttpResponse("admin-fbv-ok")


@staff_required
def _staff_fbv(request):
    return HttpResponse("staff-fbv-ok")


@member_required
def _member_fbv(request):
    return HttpResponse("member-fbv-ok")


def _create_user_with_role(username: str, email: str, password: str, role: str, **extra) -> User:
    user = User.objects.create_user(username=username, email=email, password=password, **extra)
    user.profile.role = role
    user.profile.save(update_fields=["role", "updated_at"])
    return user


@pytest.mark.django_db
def test_signal_creates_role_aligned_user_profile():
    """User creation auto-creates a UserProfile aligned with staff/superuser flags."""
    member = User.objects.create_user(username="m1", password="Password123!")
    staff = User.objects.create_user(username="s1", password="Password123!", is_staff=True)
    admin = User.objects.create_superuser(
        username="a1",
        email="a1@example.com",
        password="Password123!",
    )

    assert member.profile.role == UserProfile.Role.MEMBER
    assert member.profile.is_member is True
    assert staff.profile.role == UserProfile.Role.STAFF
    assert staff.profile.is_staff_role is True
    assert admin.profile.role == UserProfile.Role.ADMIN
    assert admin.profile.is_admin is True
    assert admin.profile.is_staff_role is True
    assert str(admin.profile) == "a1 (Admin)"


@pytest.mark.django_db
def test_login_accepts_username_or_case_insensitive_email(client):
    """Users can sign in with either username or case-insensitive email."""
    _create_user_with_role(
        "staff_jane",
        "Jane.Staff@BusinessHub.local",
        "StrongPass123!",
        UserProfile.Role.STAFF,
    )

    res_username = client.post(
        reverse("accounts:login"),
        {"username": "staff_jane", "password": "StrongPass123!"},
    )
    assert res_username.status_code == 302
    assert res_username.url == reverse("dashboard:index")

    client.post(reverse("accounts:logout"))

    res_email = client.post(
        reverse("accounts:login"),
        {"username": "  jane.staff@businesshub.local  ", "password": "StrongPass123!"},
    )
    assert res_email.status_code == 302
    assert res_email.url == reverse("dashboard:index")


@pytest.mark.django_db
def test_login_rejects_duplicate_email_cleanly(client):
    """Ambiguous email addresses fail validation without raising 500."""
    _create_user_with_role("user_one", "shared@example.com", "Pass12345!", UserProfile.Role.MEMBER)
    _create_user_with_role("user_two", "SHARED@example.com", "Pass12345!", UserProfile.Role.MEMBER)

    response = client.post(
        reverse("accounts:login"),
        {"username": "shared@example.com", "password": "Pass12345!"},
    )

    assert response.status_code == 200
    assert "Multiple accounts share this email address" in response.content.decode()
    assert response.wsgi_request.user.is_authenticated is False


@pytest.mark.django_db
def test_login_rejects_inactive_user_and_renders_accessible_errors(client):
    """Inactive accounts and invalid credentials render accessible error alerts."""
    _create_user_with_role(
        "inactive_member",
        "inactive@example.com",
        "StrongPass123!",
        UserProfile.Role.MEMBER,
        is_active=False,
    )

    response = client.post(
        reverse("accounts:login"),
        {"username": "inactive@example.com", "password": "StrongPass123!"},
    )
    html = response.content.decode()
    assert response.status_code == 200
    assert 'role="alert"' in html

    empty_res = client.post(reverse("accounts:login"), {"username": "", "password": ""})
    empty_html = empty_res.content.decode()
    assert empty_res.status_code == 200
    assert 'aria-invalid="true"' in empty_html


@pytest.mark.django_db
def test_role_aware_post_login_redirects_and_next_safety(client):
    """Admin and staff redirect to dashboard, and member redirects to portal dashboard."""
    _create_user_with_role(
        "admin_user",
        "admin@example.com",
        "StrongPass123!",
        UserProfile.Role.ADMIN,
        is_staff=True,
        is_superuser=True,
    )
    _create_user_with_role(
        "staff_user",
        "staff@example.com",
        "StrongPass123!",
        UserProfile.Role.STAFF,
    )
    _create_user_with_role(
        "member_user",
        "member@example.com",
        "StrongPass123!",
        UserProfile.Role.MEMBER,
    )

    res_admin = client.post(
        reverse("accounts:login"),
        {"username": "admin_user", "password": "StrongPass123!"},
    )
    assert res_admin.status_code == 302
    assert res_admin.url == reverse("dashboard:index")

    res_already_logged_in = client.get(reverse("accounts:login"))
    assert res_already_logged_in.status_code == 302
    assert res_already_logged_in.url == reverse("dashboard:index")
    client.post(reverse("accounts:logout"))

    res_staff = client.post(
        reverse("accounts:login"),
        {"username": "staff_user", "password": "StrongPass123!"},
    )
    assert res_staff.status_code == 302
    assert res_staff.url == reverse("dashboard:index")
    client.post(reverse("accounts:logout"))

    res_unsafe_next = client.post(
        f"{reverse('accounts:login')}?next=//evil.example.com",
        {"username": "member_user", "password": "StrongPass123!"},
    )
    assert res_unsafe_next.status_code == 302
    assert res_unsafe_next.url == reverse("members:dashboard")
    client.post(reverse("accounts:logout"))

    res_safe_next = client.post(
        f"{reverse('accounts:login')}?next={reverse('accounts:password_change')}",
        {"username": "member_user", "password": "StrongPass123!"},
    )
    assert res_safe_next.status_code == 302
    assert res_safe_next.url == reverse("accounts:password_change")


@pytest.mark.django_db
def test_logout_requires_post_and_clears_session(client):
    """Logout rejects GET with 405 and clears the authenticated session on POST."""
    user = _create_user_with_role(
        "m_logout",
        "m@example.com",
        "StrongPass123!",
        UserProfile.Role.MEMBER,
    )
    client.force_login(user)

    get_res = client.get(reverse("accounts:logout"))
    assert get_res.status_code == 405

    post_res = client.post(reverse("accounts:logout"))
    assert post_res.status_code == 302
    assert post_res.url == reverse("accounts:login")

    profile_res = client.get(reverse("accounts:profile"))
    assert profile_res.status_code == 302
    assert reverse("accounts:login") in profile_res.url


@pytest.mark.django_db
def test_password_reset_full_flow_and_invalid_token(client, mailoutbox):
    """Password reset sends token email, updates password, and rejects invalid tokens."""
    _create_user_with_role(
        "reset_member",
        "reset@example.com",
        "OldPass123!",
        UserProfile.Role.MEMBER,
    )

    unknown_res = client.post(
        reverse("accounts:password_reset"),
        {"email": "missing@example.com"},
    )
    assert unknown_res.status_code == 302
    assert unknown_res.url == reverse("accounts:password_reset_done")
    assert len(mailoutbox) == 0

    reset_res = client.post(
        reverse("accounts:password_reset"),
        {"email": "reset@example.com"},
    )
    assert reset_res.status_code == 302
    assert reset_res.url == reverse("accounts:password_reset_done")
    assert len(mailoutbox) == 1

    match = re.search(r"/accounts/reset/([^/]+)/([^/]+)/", mailoutbox[0].body)
    assert match is not None
    uidb64, token = match.groups()

    confirm_url = reverse(
        "accounts:password_reset_confirm",
        kwargs={"uidb64": uidb64, "token": token},
    )
    confirm_get = client.get(confirm_url, follow=True)
    assert confirm_get.status_code == 200
    assert "Choose a new password" in confirm_get.content.decode()

    confirm_post = client.post(
        confirm_get.request["PATH_INFO"],
        {"new_password1": "NewStrongPass999!", "new_password2": "NewStrongPass999!"},
    )
    assert confirm_post.status_code == 302
    assert confirm_post.url == reverse("accounts:password_reset_complete")

    login_res = client.post(
        reverse("accounts:login"),
        {"username": "reset@example.com", "password": "NewStrongPass999!"},
    )
    assert login_res.status_code == 302
    assert login_res.url == reverse("members:dashboard")

    invalid_res = client.get(
        reverse("accounts:password_reset_confirm", kwargs={"uidb64": uidb64, "token": "bad-token"})
    )
    assert invalid_res.status_code == 200
    assert "invalid or has already expired" in invalid_res.content.decode()


@pytest.mark.django_db
def test_password_change_flow_for_authenticated_user(client):
    """Authenticated users can update their password via account security pages."""
    user = _create_user_with_role(
        "chg_user",
        "chg@example.com",
        "OldPass123!",
        UserProfile.Role.MEMBER,
    )
    client.force_login(user)

    response = client.post(
        reverse("accounts:password_change"),
        {
            "old_password": "OldPass123!",
            "new_password1": "UpdatedPass999!",
            "new_password2": "UpdatedPass999!",
        },
    )
    assert response.status_code == 302
    assert response.url == reverse("accounts:password_change_done")

    user.refresh_from_db()
    assert user.check_password("UpdatedPass999!") is True


@pytest.mark.django_db
def test_profile_view_uses_role_appropriate_layout(client):
    """Profile view renders staff layout for staff/admin and member layout for members."""
    staff = _create_user_with_role(
        "s_layout",
        "sl@example.com",
        "Pass12345!",
        UserProfile.Role.STAFF,
    )
    member = _create_user_with_role(
        "m_layout",
        "ml@example.com",
        "Pass12345!",
        UserProfile.Role.MEMBER,
    )

    client.force_login(staff)
    staff_html = client.get(reverse("accounts:profile")).content.decode()
    assert "BusinessHub Staff" in staff_html
    assert "s_layout" in staff_html

    client.force_login(member)
    member_html = client.get(reverse("accounts:profile")).content.decode()
    assert "BusinessHub Member" in member_html
    assert "m_layout" in member_html


@pytest.mark.django_db
@pytest.mark.parametrize(
    ("role", "expected_statuses"),
    [
        (UserProfile.Role.ADMIN, {"admin": 200, "staff": 200, "member": 403}),
        (UserProfile.Role.STAFF, {"admin": 403, "staff": 200, "member": 403}),
        (UserProfile.Role.MEMBER, {"admin": 403, "staff": 403, "member": 200}),
    ],
)
def test_rbac_mixins_and_decorators_enforce_strict_role_separation(role, expected_statuses):
    """Mixins and decorators enforce Admin-only, Staff+Admin, and Member-only rules."""
    from django.contrib.auth.models import AnonymousUser
    from django.core.exceptions import PermissionDenied

    factory = RequestFactory()
    user = _create_user_with_role(f"u_{role}", f"{role}@example.com", "Pass12345!", role)

    anon_req = factory.get("/protected/")
    anon_req.user = AnonymousUser()
    assert _AdminOnlyView.as_view()(anon_req).status_code == 302
    assert _admin_fbv(anon_req).status_code == 302

    checks = [
        ("admin", _AdminOnlyView.as_view(), _admin_fbv),
        ("staff", _StaffOnlyView.as_view(), _staff_fbv),
        ("member", _MemberOnlyView.as_view(), _member_fbv),
    ]
    for target_key, cbv, fbv in checks:
        req = factory.get("/protected/")
        req.user = user
        expected = expected_statuses[target_key]
        if expected == 200:
            assert cbv(req).status_code == 200
            assert fbv(req).status_code == 200
        else:
            with pytest.raises(PermissionDenied):
                cbv(req)
            with pytest.raises(PermissionDenied):
                fbv(req)


@pytest.mark.django_db
def test_missing_profile_or_inactive_user_fails_closed():
    """Users without a UserProfile or marked inactive are denied without 500 errors."""
    user = _create_user_with_role("no_prof", "np@example.com", "Pass12345!", UserProfile.Role.STAFF)
    user.profile.delete()
    user.refresh_from_db()

    assert get_user_role(user) is None
    assert user_has_role(user, [UserProfile.Role.STAFF]) is False

    inactive_staff = _create_user_with_role(
        "off_staff",
        "off@example.com",
        "Pass12345!",
        UserProfile.Role.STAFF,
        is_active=False,
    )
    assert get_user_role(inactive_staff) is None
    assert user_has_role(inactive_staff, [UserProfile.Role.STAFF]) is False


def test_session_security_defaults_in_base_settings():
    """Base settings enforce HttpOnly and SameSite session and CSRF cookie flags."""
    assert base_settings.SESSION_COOKIE_HTTPONLY is True
    assert base_settings.SESSION_COOKIE_SAMESITE == "Lax"
    assert base_settings.CSRF_COOKIE_SAMESITE == "Lax"
    assert base_settings.SESSION_COOKIE_AGE == 28800
    assert base_settings.LOGIN_URL == "accounts:login"
