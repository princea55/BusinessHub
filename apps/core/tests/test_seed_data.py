"""Integration tests for the idempotent seed_data management command."""

import pytest
from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.urls import reverse
from wagtail.images import get_image_model
from wagtail.models import Site

from apps.accounts.models import UserProfile
from apps.dashboard.selectors import (
    get_approval_activity_over_time_chart_data,
    get_dashboard_kpis,
    get_monthly_member_registrations_chart_data,
    get_requests_by_status_chart_data,
    get_staff_by_department_chart_data,
)
from apps.locations.models import Location
from apps.members.models import Member, MemberActivity
from apps.requests.models import ApprovalAction, ChangeRequest
from apps.staff.models import Department, StaffMember
from apps.website.models import (
    AboutPage,
    ContactPage,
    FAQPage,
    HomePage,
    NavigationMenu,
    ServicesPage,
    WebsiteSettings,
)

User = get_user_model()
WagtailImage = get_image_model()


def _snapshot_counts() -> dict[str, int]:
    return {
        "users": User.objects.count(),
        "profiles": UserProfile.objects.count(),
        "departments": Department.objects.count(),
        "staff": StaffMember.objects.count(),
        "members": Member.objects.count(),
        "activities": MemberActivity.objects.count(),
        "requests": ChangeRequest.objects.count(),
        "approvals": ApprovalAction.objects.count(),
        "locations": Location.objects.count(),
        "images": WagtailImage.objects.count(),
        "home_pages": HomePage.objects.count(),
        "about_pages": AboutPage.objects.count(),
        "services_pages": ServicesPage.objects.count(),
        "faq_pages": FAQPage.objects.count(),
        "contact_pages": ContactPage.objects.count(),
        "menus": NavigationMenu.objects.count(),
        "settings": WebsiteSettings.objects.count(),
    }


@pytest.mark.django_db
def test_seed_data_populates_minimum_counts_and_is_idempotent(tmp_path, settings):
    """seed_data creates all expected domain records and produces identical counts on re-run."""
    settings.MEDIA_ROOT = tmp_path

    call_command("seed_data")
    first_counts = _snapshot_counts()

    assert first_counts["departments"] >= 6
    assert Department.objects.filter(is_active=True).exists()
    assert Department.objects.filter(is_active=False).exists()

    assert first_counts["staff"] >= 30
    assert StaffMember.objects.filter(status=StaffMember.Status.ACTIVE).exists()
    assert StaffMember.objects.filter(status=StaffMember.Status.INACTIVE).exists()
    assert StaffMember.objects.filter(role=StaffMember.Role.ADMIN).exists()
    assert StaffMember.objects.filter(role=StaffMember.Role.STAFF).exists()

    assert first_counts["members"] >= 100
    for member_status in Member.Status.values:
        assert Member.objects.filter(status=member_status).exists()
    for member_tier in Member.Tier.values:
        assert Member.objects.filter(membership_tier=member_tier).exists()

    assert first_counts["requests"] >= 20
    for req_status in ChangeRequest.Status.values:
        assert ChangeRequest.objects.filter(status=req_status).exists()
    assert first_counts["approvals"] >= 15

    assert Location.objects.filter(location_type=Location.LocationType.OFFICE).count() >= 5
    assert Location.objects.filter(location_type=Location.LocationType.MEMBER_LOCATION).count() >= 8
    for location in Location.objects.all():
        location.full_clean()

    assert first_counts["images"] >= 5
    assert first_counts["home_pages"] == 1
    assert first_counts["about_pages"] == 1
    assert first_counts["services_pages"] == 1
    assert first_counts["faq_pages"] == 1
    assert first_counts["contact_pages"] == 1
    assert first_counts["menus"] == 2
    assert first_counts["settings"] == 1

    call_command("seed_data")
    second_counts = _snapshot_counts()
    assert second_counts == first_counts


@pytest.mark.django_db
def test_seed_data_populates_current_month_kpis_and_six_month_charts(tmp_path, settings):
    """Dashboard KPIs and all 4 Chart.js selectors return populated current & 6-month data."""
    settings.MEDIA_ROOT = tmp_path

    call_command("seed_data")

    kpis = get_dashboard_kpis()
    assert kpis["staff"]["total"] >= 30
    assert kpis["members"]["total"] >= 100
    assert kpis["members"]["new_registrations"] > 0
    assert kpis["requests"]["total"] >= 20
    assert kpis["requests"]["pending"] > 0
    assert kpis["monthly_activity_count"] > 0

    staff_chart = get_staff_by_department_chart_data()
    assert staff_chart["has_data"] is True
    assert len(staff_chart["labels"]) >= 6

    reg_chart = get_monthly_member_registrations_chart_data()
    assert reg_chart["has_data"] is True
    assert len(reg_chart["labels"]) == 6
    assert all(count > 0 for count in reg_chart["datasets"][0]["data"])

    req_chart = get_requests_by_status_chart_data()
    assert req_chart["has_data"] is True
    assert all(count > 0 for count in req_chart["datasets"][0]["data"])

    approval_chart = get_approval_activity_over_time_chart_data()
    assert approval_chart["has_data"] is True
    assert len(approval_chart["labels"]) == 6
    assert approval_chart["datasets"][0]["data"][-1] > 0
    assert approval_chart["datasets"][1]["data"][-1] > 0


@pytest.mark.django_db
def test_seed_data_demo_accounts_authenticate_and_route_by_role(client, tmp_path, settings):
    """Seeded Admin, Staff, and Member demo accounts log in and reach their role portals."""
    settings.MEDIA_ROOT = tmp_path

    call_command("seed_data")

    expectations = (
        ("admin_demo", "DemoAdmin123!", UserProfile.Role.ADMIN, reverse("dashboard:index")),
        ("staff_demo", "DemoStaff123!", UserProfile.Role.STAFF, reverse("dashboard:index")),
        ("member_demo", "DemoMember123!", UserProfile.Role.MEMBER, reverse("members:dashboard")),
    )

    for username, password, expected_role, expected_url in expectations:
        user = User.objects.get(username=username)
        assert user.profile.role == expected_role
        assert user.is_active is True

        login_res = client.post(
            reverse("accounts:login"),
            {"username": username, "password": password},
        )
        assert login_res.status_code == 302
        assert login_res.url == expected_url

        portal_res = client.get(expected_url)
        assert portal_res.status_code == 200
        client.logout()

    admin_user = User.objects.get(username="admin_demo")
    staff_user = User.objects.get(username="staff_demo")
    member_user = User.objects.get(username="member_demo")
    assert admin_user.staff_member.employee_id == "EMP-1001"
    assert staff_user.staff_member.employee_id == "EMP-1002"
    assert member_user.member.member_id == "MEM-1001"


@pytest.mark.django_db
def test_seed_data_preserves_existing_demo_accounts_and_restores_domain_records(tmp_path, settings):
    """Re-running seed_data leaves demo accounts untouched while restoring domain records."""
    settings.MEDIA_ROOT = tmp_path

    call_command("seed_data")

    staff_user = User.objects.get(username="staff_demo")
    staff_user.set_password("CustomLocalPass999!")
    staff_user.is_active = False
    staff_user.save()
    staff_user.profile.role = UserProfile.Role.ADMIN
    staff_user.profile.save(update_fields=["role", "updated_at"])

    dept = Department.objects.get(code="OPS")
    dept.name = "Temporary Name"
    dept.save()

    member = Member.objects.get(member_id="MEM-1005")
    member.first_name = "EditedName"
    member.status = Member.Status.SUSPENDED
    member.save()

    office = Location.objects.get(code="OFF-AUS-01")
    office.name = "Renamed Office"
    office.save()

    about = AboutPage.objects.get(slug="about")
    about.title = "Modified About"
    about.save()

    call_command("seed_data")

    staff_user.refresh_from_db()
    staff_user.profile.refresh_from_db()
    assert staff_user.check_password("CustomLocalPass999!") is True
    assert staff_user.is_active is False
    assert staff_user.profile.role == UserProfile.Role.ADMIN

    dept.refresh_from_db()
    assert dept.name == "Operations"

    member.refresh_from_db()
    assert member.first_name != "EditedName"

    office.refresh_from_db()
    assert office.name == "Austin Headquarters"

    about.refresh_from_db()
    assert about.title == "About Us"


@pytest.mark.django_db
def test_seed_data_respects_pending_request_constraint_on_rerun(tmp_path, settings):
    """Re-running seed_data does not fail when a member already has another pending request."""
    settings.MEDIA_ROOT = tmp_path

    call_command("seed_data")

    demo_member = Member.objects.get(member_id="MEM-1001")
    pending_req = ChangeRequest.objects.get(
        member=demo_member,
        request_type=ChangeRequest.RequestType.ADDRESS_CHANGE,
        status=ChangeRequest.Status.PENDING,
    )
    pending_req.status = ChangeRequest.Status.APPROVED
    pending_req.save()

    replacement_pending = ChangeRequest.objects.create(
        member=demo_member,
        submitted_by=demo_member.user,
        request_type=ChangeRequest.RequestType.ADDRESS_CHANGE,
        status=ChangeRequest.Status.PENDING,
        proposed_changes={"city": "Dallas"},
        previous_snapshot={"city": "Austin"},
        reason="Manual pending address request created after approval.",
    )

    call_command("seed_data")

    replacement_pending.refresh_from_db()
    pending_req.refresh_from_db()
    assert replacement_pending.status == ChangeRequest.Status.PENDING
    assert pending_req.status == ChangeRequest.Status.APPROVED
    assert (
        ChangeRequest.objects.filter(
            member=demo_member,
            request_type=ChangeRequest.RequestType.ADDRESS_CHANGE,
            status=ChangeRequest.Status.PENDING,
        ).count()
        == 1
    )


@pytest.mark.django_db
def test_seed_data_wagtail_pages_and_contact_form_render(client, tmp_path, settings):
    """Wagtail Site root points to HomePage and all public pages & contact form render 200."""
    settings.MEDIA_ROOT = tmp_path

    call_command("seed_data")

    default_site = Site.objects.get(is_default_site=True)
    assert isinstance(default_site.root_page.specific, HomePage)

    header_menu = NavigationMenu.objects.get(slug="main-header")
    assert list(header_menu.items.values_list("label", flat=True)) == [
        "Home",
        "About Us",
        "Services",
        "FAQ",
        "Contact",
    ]

    for path in ("/", "/about/", "/services/", "/faq/", "/contact/"):
        response = client.get(path)
        assert response.status_code == 200

    home_html = client.get("/").content.decode()
    assert "Unified Operations &amp; Member Portal" in home_html
    assert "About Us" in home_html
    assert "Services" in home_html

    contact_res = client.post(
        "/contact/",
        {
            "full_name": "Taylor Morgan",
            "email_address": "taylor@example.org",
            "topic": "Membership",
            "message": "Requesting onboarding details.",
        },
    )
    assert contact_res.status_code == 200
    assert "Thank you for contacting BusinessHub" in contact_res.content.decode()
