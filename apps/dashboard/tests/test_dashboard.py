"""Tests for Staff Dashboard KPIs, Chart.js JSON endpoints, and RBAC."""

from datetime import date, datetime, time, timedelta

import pytest
from django.contrib.auth import get_user_model
from django.urls import reverse
from django.utils import timezone

from apps.accounts.models import UserProfile
from apps.dashboard.selectors import (
    _shift_month_start,
    get_approval_activity_over_time_chart_data,
    get_dashboard_kpis,
    get_monthly_member_registrations_chart_data,
)
from apps.members.models import Member, MemberActivity
from apps.requests.models import ApprovalAction, ChangeRequest
from apps.staff.models import Department, StaffMember

User = get_user_model()

CHART_URL_NAMES = (
    "dashboard:chart_staff_by_department",
    "dashboard:chart_member_registrations",
    "dashboard:chart_requests_by_status",
    "dashboard:chart_approval_activity",
)


def _create_user(username: str, email: str, role: str) -> User:
    user = User.objects.create_user(
        username=username,
        email=email,
        password="StrongDashPass123!",
        is_staff=role in {UserProfile.Role.STAFF, UserProfile.Role.ADMIN},
        is_superuser=role == UserProfile.Role.ADMIN,
    )
    user.profile.role = role
    user.profile.save(update_fields=["role", "updated_at"])
    return user


def _make_local_dt(day: date, hour: int = 12) -> datetime:
    return timezone.make_aware(
        datetime.combine(day, time(hour, 0)),
        timezone.get_current_timezone(),
    )


@pytest.mark.django_db
def test_dashboard_and_chart_endpoints_enforce_staff_rbac(client):
    """Anonymous users redirect to login, members receive 403, and staff/admin receive 200."""
    member_user = _create_user("dash_member", "dash_member@example.com", UserProfile.Role.MEMBER)
    staff_user = _create_user("dash_staff", "dash_staff@example.com", UserProfile.Role.STAFF)
    admin_user = _create_user("dash_admin", "dash_admin@example.com", UserProfile.Role.ADMIN)

    protected_urls = [reverse("dashboard:index"), *(reverse(name) for name in CHART_URL_NAMES)]

    for url in protected_urls:
        anon_res = client.get(url)
        assert anon_res.status_code == 302
        assert reverse("accounts:login") in anon_res.url

    client.force_login(member_user)
    for url in protected_urls:
        assert client.get(url).status_code == 403

    for privileged_user in (staff_user, admin_user):
        client.force_login(privileged_user)
        for url in protected_urls:
            assert client.get(url).status_code == 200

    assert client.post(reverse("dashboard:chart_requests_by_status")).status_code == 405


@pytest.mark.django_db
def test_dashboard_handles_empty_database_cleanly(client):
    """Empty database renders zeroed KPIs, empty activity state, and empty chart payloads."""
    staff_user = _create_user("empty_staff", "empty_staff@example.com", UserProfile.Role.STAFF)
    client.force_login(staff_user)

    response = client.get(reverse("dashboard:index"))
    assert response.status_code == 200
    html = response.content.decode()
    assert "No recent activities yet" in html
    assert "chart.umd.min.js" in html
    assert "dashboard_charts.js" in html
    assert 'aria-current="page"' in html

    for name in CHART_URL_NAMES:
        chart_res = client.get(reverse(name))
        assert chart_res.status_code == 200
        payload = chart_res.json()
        assert payload["has_data"] is False
        assert "labels" in payload
        assert "datasets" in payload


@pytest.mark.django_db
def test_dashboard_kpis_and_recent_activities_use_real_db_data(client):
    """KPI cards and recent activities feed aggregate real DB rows for the current month."""
    staff_user = _create_user("kpi_staff", "kpi_staff@example.com", UserProfile.Role.STAFF)
    eng = Department.objects.create(name="Engineering", code="ENG")

    StaffMember.objects.create(
        employee_id="EMP-1001",
        first_name="Alice",
        last_name="Active",
        email="alice.staff@example.com",
        department=eng,
        job_title="Engineer",
        status=StaffMember.Status.ACTIVE,
    )
    StaffMember.objects.create(
        employee_id="EMP-1002",
        first_name="Ian",
        last_name="Inactive",
        email="ian.staff@example.com",
        department=eng,
        job_title="Analyst",
        status=StaffMember.Status.INACTIVE,
    )

    today = timezone.localdate()
    current_month_start = today.replace(day=1)
    prev_month_day = current_month_start - timedelta(days=2)

    m_active = Member.objects.create(
        member_id="MEM-1001",
        first_name="Mia",
        last_name="Current",
        email="mia@example.com",
        status=Member.Status.ACTIVE,
        joined_date=current_month_start,
    )
    m_inactive = Member.objects.create(
        member_id="MEM-1002",
        first_name="Noah",
        last_name="Old",
        email="noah@example.com",
        status=Member.Status.INACTIVE,
        joined_date=prev_month_day,
    )
    m_pending = Member.objects.create(
        member_id="MEM-1003",
        first_name="Paula",
        last_name="Pending",
        email="paula@example.com",
        status=Member.Status.PENDING,
        joined_date=today,
    )
    Member.objects.create(
        member_id="MEM-1004",
        first_name="Sam",
        last_name="Suspended",
        email="sam@example.com",
        status=Member.Status.SUSPENDED,
        joined_date=prev_month_day,
    )

    ChangeRequest.objects.create(
        member=m_active,
        request_type=ChangeRequest.RequestType.CONTACT_INFO,
        status=ChangeRequest.Status.PENDING,
        proposed_changes={"phone": "555-0100"},
        reason="Update phone",
    )
    ChangeRequest.objects.create(
        member=m_inactive,
        request_type=ChangeRequest.RequestType.ADDRESS_CHANGE,
        status=ChangeRequest.Status.APPROVED,
        proposed_changes={"city": "Austin"},
        reason="Moved",
    )
    ChangeRequest.objects.create(
        member=m_pending,
        request_type=ChangeRequest.RequestType.PROFILE_UPDATE,
        status=ChangeRequest.Status.REJECTED,
        proposed_changes={"first_name": "P"},
        reason="Typo",
    )

    MemberActivity.objects.create(
        member=m_active,
        event_type=MemberActivity.EventType.ACCOUNT_CREATED,
        summary="Registered this month",
        actor=staff_user,
        occurred_at=_make_local_dt(today, hour=14),
    )
    MemberActivity.objects.create(
        member=m_inactive,
        event_type=MemberActivity.EventType.PROFILE_UPDATED,
        summary="Updated last month",
        actor=staff_user,
        occurred_at=_make_local_dt(prev_month_day, hour=10),
    )

    kpis = get_dashboard_kpis()
    assert kpis["staff"] == {"total": 2, "active": 1, "inactive": 1}
    assert kpis["members"] == {
        "total": 4,
        "active": 1,
        "inactive": 1,
        "pending": 1,
        "suspended": 1,
        "new_registrations": 2,
    }
    assert kpis["requests"] == {"total": 3, "pending": 1, "approved": 1, "rejected": 1}
    assert kpis["monthly_activity_count"] == 1

    client.force_login(staff_user)
    response = client.get(reverse("dashboard:index"))
    html = response.content.decode()
    assert response.status_code == 200
    assert "Registered this month" in html
    assert "Mia Current" in html
    assert reverse("staff_members:detail", args=[m_active.pk]) in html


@pytest.mark.django_db
def test_chart_json_endpoints_return_real_db_aggregations(client):
    """All 4 chart JSON endpoints return accurate DB-aggregated series and labels."""
    staff_user = _create_user("chart_staff", "chart_staff@example.com", UserProfile.Role.STAFF)

    dept_active = Department.objects.create(name="Operations", code="OPS", is_active=True)
    dept_inactive_with_staff = Department.objects.create(
        name="Legacy",
        code="LEG",
        is_active=False,
    )
    Department.objects.create(name="Empty Retired", code="RET", is_active=False)

    StaffMember.objects.create(
        employee_id="EMP-2001",
        first_name="A",
        last_name="One",
        email="a1@example.com",
        department=dept_active,
        job_title="Ops",
        status=StaffMember.Status.ACTIVE,
    )
    StaffMember.objects.create(
        employee_id="EMP-2002",
        first_name="B",
        last_name="Two",
        email="b2@example.com",
        department=dept_active,
        job_title="Ops",
        status=StaffMember.Status.INACTIVE,
    )
    StaffMember.objects.create(
        employee_id="EMP-2003",
        first_name="C",
        last_name="Three",
        email="c3@example.com",
        department=dept_inactive_with_staff,
        job_title="Legacy",
        status=StaffMember.Status.ACTIVE,
    )

    ref_date = date(2026, 12, 15)
    month_dec = date(2026, 12, 1)
    month_oct = date(2026, 10, 1)
    month_old = _shift_month_start(month_dec, -7)

    m1 = Member.objects.create(
        member_id="MEM-2001",
        first_name="M1",
        last_name="User",
        email="m1@example.com",
        joined_date=month_dec,
    )
    m2 = Member.objects.create(
        member_id="MEM-2002",
        first_name="M2",
        last_name="User",
        email="m2@example.com",
        joined_date=month_dec + timedelta(days=5),
    )
    Member.objects.create(
        member_id="MEM-2003",
        first_name="M3",
        last_name="User",
        email="m3@example.com",
        joined_date=month_oct + timedelta(days=3),
    )
    Member.objects.create(
        member_id="MEM-2004",
        first_name="M4",
        last_name="Old",
        email="m4@example.com",
        joined_date=month_old,
    )

    req_pending = ChangeRequest.objects.create(
        member=m1,
        request_type=ChangeRequest.RequestType.CONTACT_INFO,
        status=ChangeRequest.Status.PENDING,
        proposed_changes={"phone": "111"},
        reason="Need update",
    )
    req_approved = ChangeRequest.objects.create(
        member=m1,
        request_type=ChangeRequest.RequestType.ADDRESS_CHANGE,
        status=ChangeRequest.Status.APPROVED,
        proposed_changes={"city": "Denver"},
        reason="Moved",
    )
    req_rejected = ChangeRequest.objects.create(
        member=m2,
        request_type=ChangeRequest.RequestType.PROFILE_UPDATE,
        status=ChangeRequest.Status.REJECTED,
        proposed_changes={"first_name": "X"},
        reason="Mismatch",
    )

    ApprovalAction.objects.create(
        change_request=req_approved,
        approver=staff_user,
        decision=ApprovalAction.Decision.APPROVED,
        acted_at=_make_local_dt(month_dec + timedelta(days=2)),
    )
    ApprovalAction.objects.create(
        change_request=req_rejected,
        approver=staff_user,
        decision=ApprovalAction.Decision.REJECTED,
        comment="Invalid",
        acted_at=_make_local_dt(month_oct + timedelta(days=4)),
    )
    ApprovalAction.objects.create(
        change_request=req_pending,
        approver=staff_user,
        decision=ApprovalAction.Decision.APPROVED,
        acted_at=_make_local_dt(month_old),
    )

    client.force_login(staff_user)

    dept_payload = client.get(reverse("dashboard:chart_staff_by_department")).json()
    assert dept_payload["has_data"] is True
    assert dept_payload["labels"] == ["Legacy (Inactive)", "Operations"]
    assert dept_payload["datasets"][0]["data"] == [1, 1]
    assert dept_payload["datasets"][1]["data"] == [0, 1]

    req_payload = client.get(reverse("dashboard:chart_requests_by_status")).json()
    assert req_payload["has_data"] is True
    assert req_payload["labels"] == ["Pending", "Approved", "Rejected"]
    assert req_payload["datasets"][0]["data"] == [1, 1, 1]

    reg_payload = get_monthly_member_registrations_chart_data(months=6, reference_date=ref_date)
    assert reg_payload["has_data"] is True
    assert reg_payload["labels"] == [
        "Jul 2026",
        "Aug 2026",
        "Sep 2026",
        "Oct 2026",
        "Nov 2026",
        "Dec 2026",
    ]
    assert reg_payload["datasets"][0]["data"] == [0, 0, 0, 1, 0, 2]

    approval_payload = get_approval_activity_over_time_chart_data(months=6, reference_date=ref_date)
    assert approval_payload["has_data"] is True
    assert approval_payload["labels"] == [
        "Jul 2026",
        "Aug 2026",
        "Sep 2026",
        "Oct 2026",
        "Nov 2026",
        "Dec 2026",
    ]
    assert approval_payload["datasets"][0]["data"] == [0, 0, 0, 0, 0, 1]
    assert approval_payload["datasets"][1]["data"] == [0, 0, 0, 1, 0, 0]

    live_reg_res = client.get(reverse("dashboard:chart_member_registrations"))
    assert live_reg_res.status_code == 200
    assert len(live_reg_res.json()["labels"]) == 6

    live_app_res = client.get(reverse("dashboard:chart_approval_activity"))
    assert live_app_res.status_code == 200
    assert len(live_app_res.json()["labels"]) == 6
