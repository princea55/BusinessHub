"""Tests for staff management, departments, RBAC, forms, and HTMX workflows."""

import json
from datetime import date

import pytest
from django.contrib.auth import get_user_model
from django.db.models import ProtectedError
from django.urls import reverse

from apps.accounts.models import UserProfile
from apps.staff.models import Department, StaffMember

User = get_user_model()


def _create_user(username: str, role: str, email: str = "", password: str = "Pass12345!") -> User:
    user = User.objects.create_user(
        username=username,
        email=email or f"{username}@businesshub.local",
        password=password,
    )
    user.profile.role = role
    user.profile.save(update_fields=["role", "updated_at"])
    return user


def _create_department(name: str = "Engineering", code: str = "ENG", **kwargs) -> Department:
    return Department.objects.create(name=name, code=code, **kwargs)


def _create_staff(
    *,
    employee_id: str,
    first_name: str,
    last_name: str,
    email: str,
    department: Department,
    role: str = StaffMember.Role.STAFF,
    status: str = StaffMember.Status.ACTIVE,
    job_title: str = "Specialist",
    **kwargs,
) -> StaffMember:
    return StaffMember.objects.create(
        employee_id=employee_id,
        first_name=first_name,
        last_name=last_name,
        email=email,
        department=department,
        role=role,
        status=status,
        job_title=job_title,
        **kwargs,
    )


@pytest.mark.django_db
def test_anonymous_and_member_rbac_enforced_across_staff_and_department_routes(client):
    """Anonymous users redirect to login and member users receive 403 on all staff routes."""
    dept = _create_department()
    staff = _create_staff(
        employee_id="EMP-100",
        first_name="Alex",
        last_name="Rivera",
        email="alex@businesshub.local",
        department=dept,
    )

    get_urls = [
        reverse("staff:list"),
        reverse("staff:create"),
        reverse("staff:detail", args=[staff.pk]),
        reverse("staff:edit", args=[staff.pk]),
        reverse("staff:department_list"),
        reverse("staff:department_create"),
        reverse("staff:department_edit", args=[dept.pk]),
    ]
    post_urls = [
        reverse("staff:toggle_status", args=[staff.pk]),
        reverse("staff:department_toggle_status", args=[dept.pk]),
    ]

    for url in get_urls:
        anon_res = client.get(url)
        assert anon_res.status_code == 302
        assert reverse("accounts:login") in anon_res.url

    for url in post_urls:
        anon_res = client.post(url)
        assert anon_res.status_code == 302
        assert reverse("accounts:login") in anon_res.url

    member = _create_user("member_user", UserProfile.Role.MEMBER)
    client.force_login(member)

    for url in get_urls:
        assert client.get(url).status_code == 403

    for url in post_urls:
        assert client.post(url).status_code == 403


@pytest.mark.django_db
def test_staff_and_admin_can_create_view_and_edit_staff_with_validation(client):
    """Both staff and admin roles can manage staff records and see inline form errors."""
    dept = _create_department()
    staff_user = _create_user("staff_operator", UserProfile.Role.STAFF)
    linkable_admin = _create_user("linkable_admin", UserProfile.Role.ADMIN)
    _create_user("member_excluded", UserProfile.Role.MEMBER)

    client.force_login(staff_user)

    list_res = client.get(reverse("staff:list"))
    assert list_res.status_code == 200
    assert "Staff Directory" in list_res.content.decode()
    assert "Departments" in list_res.content.decode()
    assert 'aria-current="page"' in list_res.content.decode()

    create_res = client.get(reverse("staff:create"))
    assert create_res.status_code == 200
    create_html = create_res.content.decode()
    assert "linkable_admin" in create_html
    assert "member_excluded" not in create_html

    invalid_res = client.post(
        reverse("staff:create"),
        {
            "employee_id": "   ",
            "first_name": "Priya",
            "last_name": "Patel",
            "email": "not-an-email",
            "department": dept.pk,
            "role": StaffMember.Role.STAFF,
            "job_title": "Lead Analyst",
            "status": StaffMember.Status.ACTIVE,
        },
    )
    assert invalid_res.status_code == 200
    invalid_html = invalid_res.content.decode()
    assert 'aria-invalid="true"' in invalid_html
    assert 'role="alert"' in invalid_html

    valid_res = client.post(
        reverse("staff:create"),
        {
            "employee_id": "EMP-201",
            "first_name": "Priya",
            "last_name": "Patel",
            "email": "Priya.Patel@BusinessHub.local",
            "phone": "+1 555 010 2020",
            "department": dept.pk,
            "role": StaffMember.Role.ADMIN,
            "job_title": "Operations Lead",
            "status": StaffMember.Status.ACTIVE,
            "hire_date": "2025-02-10",
            "office_location": "HQ Floor 4",
            "user": linkable_admin.pk,
            "bio": "Leads operations.",
        },
    )
    assert valid_res.status_code == 302
    created = StaffMember.objects.get(employee_id="EMP-201")
    assert created.email == "priya.patel@businesshub.local"
    assert created.user == linkable_admin

    detail_res = client.get(reverse("staff:detail", args=[created.pk]))
    assert detail_res.status_code == 200
    detail_html = detail_res.content.decode()
    assert "Priya Patel" in detail_html
    assert "+1 555 010 2020" in detail_html
    assert "HQ Floor 4" in detail_html

    admin_user = _create_user("admin_operator", UserProfile.Role.ADMIN)
    client.force_login(admin_user)
    dept.is_active = False
    dept.save(update_fields=["is_active", "updated_at"])

    edit_res = client.post(
        reverse("staff:edit", args=[created.pk]),
        {
            "employee_id": "EMP-201",
            "first_name": "Priya",
            "last_name": "Patel",
            "email": "priya.patel@businesshub.local",
            "phone": "+1 555 999 0000",
            "department": dept.pk,
            "role": StaffMember.Role.ADMIN,
            "job_title": "VP Operations",
            "status": StaffMember.Status.ACTIVE,
            "user": linkable_admin.pk,
        },
    )
    assert edit_res.status_code == 302
    created.refresh_from_db()
    assert created.job_title == "VP Operations"
    assert created.phone == "+1 555 999 0000"


@pytest.mark.django_db
def test_staff_form_rejects_duplicate_id_email_and_member_user(client):
    """Duplicate employee IDs, duplicate emails, and member-role links are rejected."""
    dept = _create_department()
    _create_staff(
        employee_id="EMP-301",
        first_name="Sam",
        last_name="Lee",
        email="sam.lee@businesshub.local",
        department=dept,
    )
    member_user = _create_user("member_only", UserProfile.Role.MEMBER)
    staff_user = _create_user("staff_editor", UserProfile.Role.STAFF)
    client.force_login(staff_user)

    res = client.post(
        reverse("staff:create"),
        {
            "employee_id": "emp-301",
            "first_name": "Other",
            "last_name": "Person",
            "email": "SAM.LEE@businesshub.local",
            "department": dept.pk,
            "role": StaffMember.Role.STAFF,
            "job_title": "Coordinator",
            "status": StaffMember.Status.ACTIVE,
            "user": member_user.pk,
        },
    )
    assert res.status_code == 200
    html = res.content.decode()
    assert "A staff member with this employee ID already exists." in html
    assert "A staff member with this email address already exists." in html
    assert StaffMember.objects.count() == 1


@pytest.mark.django_db
def test_htmx_search_filter_sort_and_pagination(client):
    """HTMX requests return partial results with working search, filters, sorting, and paging."""
    eng = _create_department("Engineering", "ENG")
    ops = _create_department("Operations", "OPS")
    staff_user = _create_user("staff_viewer", UserProfile.Role.STAFF)
    client.force_login(staff_user)

    _create_staff(
        employee_id="EMP-001",
        first_name="Jane",
        last_name="Doe",
        email="jane.doe@businesshub.local",
        department=eng,
        role=StaffMember.Role.ADMIN,
        status=StaffMember.Status.ACTIVE,
        hire_date=date(2024, 1, 15),
    )
    _create_staff(
        employee_id="EMP-002",
        first_name="Marcus",
        last_name="Reed",
        email="marcus.reed@businesshub.local",
        department=ops,
        role=StaffMember.Role.STAFF,
        status=StaffMember.Status.INACTIVE,
        hire_date=date(2023, 6, 1),
    )
    for idx in range(3, 19):
        _create_staff(
            employee_id=f"EMP-{idx:03d}",
            first_name=f"Staff{idx:02d}",
            last_name="Worker",
            email=f"worker{idx:02d}@businesshub.local",
            department=ops,
            role=StaffMember.Role.STAFF,
            status=StaffMember.Status.ACTIVE,
        )

    hx_res = client.get(
        reverse("staff:list"),
        {"q": "Jane Doe"},
        HTTP_HX_REQUEST="true",
    )
    assert hx_res.status_code == 200
    hx_html = hx_res.content.decode()
    assert "BusinessHub Staff" not in hx_html
    assert "Jane Doe" in hx_html
    assert "Marcus Reed" not in hx_html

    by_id = client.get(reverse("staff:list"), {"q": "EMP-002"}, HTTP_HX_REQUEST="true")
    assert "Marcus Reed" in by_id.content.decode()
    assert "Jane Doe" not in by_id.content.decode()

    filtered = client.get(
        reverse("staff:list"),
        {"department": ops.pk, "status": "inactive", "role": "staff"},
        HTTP_HX_REQUEST="true",
    )
    filtered_html = filtered.content.decode()
    assert "Marcus Reed" in filtered_html
    assert "Jane Doe" not in filtered_html

    bad_params = client.get(
        reverse("staff:list"),
        {"department": "not-an-int", "status": "bogus", "sort": "invalid", "page": "abc"},
        HTTP_HX_REQUEST="true",
    )
    assert bad_params.status_code == 200

    out_of_range_page = client.get(
        reverse("staff:list"),
        {"page": "999"},
        HTTP_HX_REQUEST="true",
    )
    assert out_of_range_page.status_code == 200

    sorted_desc = client.get(
        reverse("staff:list"),
        {"sort": "employee_id", "dir": "desc"},
        HTTP_HX_REQUEST="true",
    )
    sorted_html = sorted_desc.content.decode()
    assert 'aria-sort="descending"' in sorted_html
    assert "EMP-018" in sorted_html
    assert "EMP-001" not in sorted_html

    page_two = client.get(
        reverse("staff:list"),
        {"sort": "employee_id", "dir": "desc", "page": "2"},
        HTTP_HX_REQUEST="true",
    )
    page_two_html = page_two.content.decode()
    assert "EMP-001" in page_two_html
    assert "Page" in page_two_html

    empty_res = client.get(
        reverse("staff:list"),
        {"q": "nonexistent-person-xyz"},
        HTTP_HX_REQUEST="true",
    )
    assert "No matching staff members" in empty_res.content.decode()


@pytest.mark.django_db
def test_htmx_toggle_staff_status_syncs_user_and_blocks_self_deactivation(client):
    """Status toggle updates StaffMember + linked User atomically and prevents self-lockout."""
    dept = _create_department()
    actor_user = _create_user("actor_staff", UserProfile.Role.STAFF)
    actor_staff = _create_staff(
        employee_id="EMP-500",
        first_name="Actor",
        last_name="One",
        email="actor@businesshub.local",
        department=dept,
        user=actor_user,
    )
    target_user = _create_user("target_staff", UserProfile.Role.STAFF)
    target_staff = _create_staff(
        employee_id="EMP-501",
        first_name="Target",
        last_name="Two",
        email="target@businesshub.local",
        department=dept,
        user=target_user,
    )

    client.force_login(actor_user)

    get_res = client.get(reverse("staff:toggle_status", args=[target_staff.pk]))
    assert get_res.status_code == 405

    deactivate_res = client.post(
        reverse("staff:toggle_status", args=[target_staff.pk]),
        {"target": "list"},
        HTTP_HX_REQUEST="true",
    )
    assert deactivate_res.status_code == 200
    target_staff.refresh_from_db()
    target_user.refresh_from_db()
    assert target_staff.status == StaffMember.Status.INACTIVE
    assert target_user.is_active is False
    trigger_payload = json.loads(deactivate_res.headers["HX-Trigger"])
    assert trigger_payload["showToast"]["level"] == "success"
    assert f'id="staff-row-{target_staff.pk}"' in deactivate_res.content.decode()
    assert f'id="staff-card-{target_staff.pk}"' in deactivate_res.content.decode()

    activate_detail_res = client.post(
        reverse("staff:toggle_status", args=[target_staff.pk]),
        {"target": "detail"},
        HTTP_HX_REQUEST="true",
    )
    assert activate_detail_res.status_code == 200
    target_staff.refresh_from_db()
    target_user.refresh_from_db()
    assert target_staff.status == StaffMember.Status.ACTIVE
    assert target_user.is_active is True
    assert 'id="staff-detail-status"' in activate_detail_res.content.decode()

    self_deactivate = client.post(
        reverse("staff:toggle_status", args=[actor_staff.pk]),
        {"target": "detail"},
        HTTP_HX_REQUEST="true",
    )
    assert self_deactivate.status_code == 400
    actor_staff.refresh_from_db()
    actor_user.refresh_from_db()
    assert actor_staff.status == StaffMember.Status.ACTIVE
    assert actor_user.is_active is True
    err_payload = json.loads(self_deactivate.headers["HX-Trigger"])
    assert err_payload["showToast"]["level"] == "error"

    self_edit_res = client.post(
        reverse("staff:edit", args=[actor_staff.pk]),
        {
            "employee_id": actor_staff.employee_id,
            "first_name": actor_staff.first_name,
            "last_name": actor_staff.last_name,
            "email": actor_staff.email,
            "department": dept.pk,
            "role": actor_staff.role,
            "job_title": actor_staff.job_title,
            "status": StaffMember.Status.INACTIVE,
            "user": actor_user.pk,
        },
    )
    assert self_edit_res.status_code == 200
    assert "You cannot deactivate your own active staff account." in self_edit_res.content.decode()


@pytest.mark.django_db
def test_department_crud_htmx_toggle_and_protect_constraint(client):
    """Departments normalize codes, toggle status via HTMX, and protect assigned staff."""
    staff_user = _create_user("dept_manager", UserProfile.Role.STAFF)
    client.force_login(staff_user)

    create_res = client.post(
        reverse("staff:department_create"),
        {
            "name": "Customer Success",
            "code": "cs-01",
            "description": "Supports member onboarding.",
            "is_active": "on",
        },
    )
    assert create_res.status_code == 302
    dept = Department.objects.get(code="CS-01")
    assert dept.name == "Customer Success"

    bad_code_res = client.post(
        reverse("staff:department_create"),
        {"name": "Finance", "code": "FIN 01!", "is_active": "on"},
    )
    assert bad_code_res.status_code == 200
    assert "Code may contain only letters, numbers, hyphens, and underscores." in (
        bad_code_res.content.decode()
    )

    _create_staff(
        employee_id="EMP-900",
        first_name="Nina",
        last_name="Kaur",
        email="nina@businesshub.local",
        department=dept,
    )

    list_res = client.get(reverse("staff:department_list"), {"q": "CS-01"}, HTTP_HX_REQUEST="true")
    assert list_res.status_code == 200
    assert "1 active" in list_res.content.decode()

    toggle_res = client.post(
        reverse("staff:department_toggle_status", args=[dept.pk]),
        HTTP_HX_REQUEST="true",
    )
    assert toggle_res.status_code == 200
    dept.refresh_from_db()
    assert dept.is_active is False
    trigger_payload = json.loads(toggle_res.headers["HX-Trigger"])
    assert trigger_payload["showToast"]["level"] == "success"

    with pytest.raises(ProtectedError):
        dept.delete()
