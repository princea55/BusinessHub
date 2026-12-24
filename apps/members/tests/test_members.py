"""Integration and security tests for members, Member Portal, and staff management."""

import datetime
import json

import pytest
from django.contrib.auth import get_user_model
from django.urls import reverse

from apps.accounts.models import UserProfile
from apps.members.forms import MemberForm
from apps.members.models import Member, MemberActivity

User = get_user_model()


def _create_user(username: str, email: str, role: str, password: str = "Pass12345!") -> User:
    user = User.objects.create_user(username=username, email=email, password=password)
    user.profile.role = role
    user.profile.save(update_fields=["role", "updated_at"])
    return user


def _create_member(
    *,
    member_id: str,
    first_name: str,
    last_name: str,
    email: str,
    user: User | None = None,
    status: str = Member.Status.ACTIVE,
    tier: str = Member.Tier.STANDARD,
    city: str = "Austin",
    internal_notes: str = "",
) -> Member:
    return Member.objects.create(
        user=user,
        member_id=member_id,
        first_name=first_name,
        last_name=last_name,
        email=email,
        phone="+1 555-0100",
        address_line_1="100 Congress Ave",
        city=city,
        state_province="TX",
        postal_code="78701",
        membership_tier=tier,
        status=status,
        internal_notes=internal_notes,
    )


@pytest.mark.django_db
def test_member_portal_rbac_and_unlinked_member_fallback(client):
    """Portal enforces MemberRequiredMixin and handles unlinked member users cleanly."""
    staff_user = _create_user("staff_u", "staff@example.com", UserProfile.Role.STAFF)
    admin_user = _create_user("admin_u", "admin@example.com", UserProfile.Role.ADMIN)
    unlinked_member = _create_user("unlinked_m", "unlinked@example.com", UserProfile.Role.MEMBER)

    for url_name in ("members:dashboard", "members:records"):
        client.logout()
        anon_res = client.get(reverse(url_name))
        assert anon_res.status_code == 302
        assert reverse("accounts:login") in anon_res.url

        client.force_login(staff_user)
        assert client.get(reverse(url_name)).status_code == 403

        client.force_login(admin_user)
        assert client.get(reverse(url_name)).status_code == 403

        client.force_login(unlinked_member)
        ok_res = client.get(reverse(url_name))
        assert ok_res.status_code == 200
        assert "No member profile linked yet" in ok_res.content.decode()


@pytest.mark.django_db
def test_member_portal_enforces_strict_cross_member_ownership_isolation(client):
    """Members only see their own record and activities and cannot guess foreign PKs."""
    user_a = _create_user("member_a", "a@example.com", UserProfile.Role.MEMBER)
    user_b = _create_user("member_b", "b@example.com", UserProfile.Role.MEMBER)

    member_a = _create_member(
        member_id="MEM-2001",
        first_name="Alice",
        last_name="Anderson",
        email="alice@example.com",
        user=user_a,
        internal_notes="CONFIDENTIAL_STAFF_NOTE_A",
    )
    member_b = _create_member(
        member_id="MEM-2002",
        first_name="Bob",
        last_name="Baker",
        email="bob@example.com",
        user=user_b,
        city="Dallas",
        internal_notes="CONFIDENTIAL_STAFF_NOTE_B",
    )

    act_a = MemberActivity.objects.create(
        member=member_a,
        event_type=MemberActivity.EventType.ACCOUNT_CREATED,
        summary="Alice account created",
    )
    act_b = MemberActivity.objects.create(
        member=member_b,
        event_type=MemberActivity.EventType.ACCOUNT_CREATED,
        summary="Bob secret activity",
        details="Bob private detail",
    )

    client.force_login(user_a)

    dash_html = client.get(reverse("members:dashboard")).content.decode()
    assert "Alice Anderson" in dash_html
    assert "MEM-2001" in dash_html
    assert "Alice account created" in dash_html
    assert "Bob Baker" not in dash_html
    assert "MEM-2002" not in dash_html
    assert "Bob secret activity" not in dash_html
    assert "CONFIDENTIAL_STAFF_NOTE_A" not in dash_html

    records_html = client.get(reverse("members:records")).content.decode()
    assert "100 Congress Ave" in records_html
    assert "Alice account created" in records_html
    assert "Bob secret activity" not in records_html
    assert "CONFIDENTIAL_STAFF_NOTE_A" not in records_html

    own_act_res = client.get(reverse("members:activity_detail", kwargs={"pk": act_a.pk}))
    assert own_act_res.status_code == 200
    assert "Alice account created" in own_act_res.content.decode()

    foreign_act_res = client.get(reverse("members:activity_detail", kwargs={"pk": act_b.pk}))
    assert foreign_act_res.status_code == 404


@pytest.mark.django_db
def test_member_records_htmx_activity_pagination(client):
    """Member Records paginates account history and serves partial HTML on HTMX requests."""
    user = _create_user("paged_m", "paged@example.com", UserProfile.Role.MEMBER)
    member = _create_member(
        member_id="MEM-2010",
        first_name="Cara",
        last_name="Clark",
        email="cara@example.com",
        user=user,
    )
    for idx in range(12):
        MemberActivity.objects.create(
            member=member,
            event_type=MemberActivity.EventType.GENERAL,
            summary=f"Activity entry {idx}",
        )

    client.force_login(user)
    htmx_res = client.get(
        f"{reverse('members:records')}?page=2",
        HTTP_HX_REQUEST="true",
    )
    html = htmx_res.content.decode()
    assert htmx_res.status_code == 200
    assert "Page" in html
    assert "BusinessHub Member" not in html


@pytest.mark.django_db
def test_public_member_self_registration_creates_pending_member_and_logs_in(client):
    """Public registration creates active User, Pending Member, and initial activity."""
    login_html = client.get(reverse("accounts:login")).content.decode()
    assert reverse("members:register") in login_html

    reg_get = client.get(reverse("members:register"))
    assert reg_get.status_code == 200
    assert "Create a Member Account" in reg_get.content.decode()

    response = client.post(
        reverse("members:register"),
        {
            "first_name": "  Maya ",
            "last_name": " Lin ",
            "username": "maya.lin",
            "email": "Maya.Lin@Example.com",
            "phone": " +1 555-2222 ",
            "password1": "StrongMemberPass123!",
            "password2": "StrongMemberPass123!",
        },
    )
    assert response.status_code == 302
    assert response.url == reverse("members:dashboard")

    created_user = User.objects.get(username="maya.lin")
    assert created_user.is_active is True
    assert created_user.profile.role == UserProfile.Role.MEMBER
    assert created_user.email == "maya.lin@example.com"

    created_member = created_user.member
    assert created_member.status == Member.Status.PENDING
    assert created_member.member_id.startswith("MEM-")
    assert created_member.first_name == "Maya"
    assert created_member.last_name == "Lin"
    assert created_member.activities.filter(
        event_type=MemberActivity.EventType.ACCOUNT_CREATED
    ).exists()

    dash_res = client.get(reverse("members:dashboard"))
    assert dash_res.status_code == 200
    assert "Pending" in dash_res.content.decode()


@pytest.mark.django_db
def test_public_registration_rejects_duplicate_email_or_username_and_redirects_authed(client):
    """Registration enforces unique username/email across User and Member and blocks authed GET."""
    _create_user("existing_u", "taken@example.com", UserProfile.Role.MEMBER)
    _create_member(
        member_id="MEM-2099",
        first_name="Existing",
        last_name="Member",
        email="member_only@example.com",
    )

    dup_user_email = client.post(
        reverse("members:register"),
        {
            "first_name": "Test",
            "last_name": "User",
            "username": "EXISTING_U",
            "email": "TAKEN@example.com",
            "password1": "StrongMemberPass123!",
            "password2": "StrongMemberPass123!",
        },
    )
    assert dup_user_email.status_code == 200
    dup_html = dup_user_email.content.decode()
    assert "username already exists" in dup_html
    assert "email address already exists" in dup_html
    assert 'aria-invalid="true"' in dup_html

    dup_member_email = client.post(
        reverse("members:register"),
        {
            "first_name": "Test",
            "last_name": "User",
            "username": "fresh_user",
            "email": "MEMBER_ONLY@example.com",
            "password1": "StrongMemberPass123!",
            "password2": "StrongMemberPass123!",
        },
    )
    assert dup_member_email.status_code == 200
    assert "email address already exists" in dup_member_email.content.decode()

    staff_user = _create_user("staff_reg_redir", "srr@example.com", UserProfile.Role.STAFF)
    client.force_login(staff_user)
    authed_get = client.get(reverse("members:register"))
    assert authed_get.status_code == 302
    assert authed_get.url == reverse("dashboard:index")


@pytest.mark.django_db
def test_staff_member_directory_rbac_search_filter_sort_and_pagination(client):
    """Staff can search, filter, sort, and paginate members while member users get 403."""
    member_user = _create_user("m_blocked", "mb@example.com", UserProfile.Role.MEMBER)
    staff_user = _create_user("staff_dir", "sd@example.com", UserProfile.Role.STAFF)

    for idx in range(17):
        _create_member(
            member_id=f"MEM-{3000 + idx}",
            first_name=f"Member{idx:02d}",
            last_name="Tester",
            email=f"m{idx:02d}@example.com",
            status=Member.Status.SUSPENDED if idx == 0 else Member.Status.ACTIVE,
            tier=Member.Tier.ENTERPRISE if idx == 0 else Member.Tier.STANDARD,
            city="Seattle" if idx == 0 else "Austin",
        )

    client.force_login(member_user)
    assert client.get(reverse("staff_members:list")).status_code == 403

    client.force_login(staff_user)
    list_res = client.get(reverse("staff_members:list"))
    assert list_res.status_code == 200
    assert "BusinessHub Staff" in list_res.content.decode()

    htmx_search = client.get(
        f"{reverse('staff_members:list')}?q=Seattle&status=suspended&tier=enterprise",
        HTTP_HX_REQUEST="true",
    )
    search_html = htmx_search.content.decode()
    assert htmx_search.status_code == 200
    assert "Member00 Tester" in search_html
    assert "Member01 Tester" not in search_html
    assert "BusinessHub Staff" not in search_html

    bad_page = client.get(f"{reverse('staff_members:list')}?page=notanumber")
    assert bad_page.status_code == 200
    high_page = client.get(f"{reverse('staff_members:list')}?page=999")
    assert high_page.status_code == 200


@pytest.mark.django_db
def test_staff_member_create_update_and_form_validation(client):
    """Staff create/update persists member + activity and validates dates/uniqueness/users."""
    staff_user = _create_user("staff_crud", "sc@example.com", UserProfile.Role.STAFF)
    eligible_member_user = _create_user("m_eligible", "me@example.com", UserProfile.Role.MEMBER)

    form = MemberForm()
    eligible_pks = set(form.fields["user"].queryset.values_list("pk", flat=True))
    assert eligible_member_user.pk in eligible_pks
    assert staff_user.pk not in eligible_pks

    client.force_login(staff_user)
    create_res = client.post(
        reverse("staff_members:create"),
        {
            "member_id": "MEM-4001",
            "first_name": "Noah",
            "last_name": "Patel",
            "date_of_birth": "1992-05-10",
            "email": "Noah.Patel@Example.com",
            "phone": "+1 555-7777",
            "preferred_contact_method": Member.ContactMethod.EMAIL,
            "emergency_contact_name": "Priya Patel",
            "emergency_contact_phone": "+1 555-8888",
            "address_line_1": "500 Oak St",
            "address_line_2": "",
            "city": "Denver",
            "state_province": "CO",
            "postal_code": "80202",
            "country": "United States",
            "membership_tier": Member.Tier.PREMIUM,
            "status": Member.Status.ACTIVE,
            "joined_date": "2025-01-15",
            "renewal_date": "2026-01-15",
            "user": eligible_member_user.pk,
            "internal_notes": "VIP onboarding note",
        },
    )
    created = Member.objects.get(member_id="MEM-4001")
    assert create_res.status_code == 302
    assert create_res.url == reverse("staff_members:detail", kwargs={"pk": created.pk})
    assert created.email == "noah.patel@example.com"
    assert created.activities.filter(event_type=MemberActivity.EventType.ACCOUNT_CREATED).exists()

    edit_res = client.post(
        reverse("staff_members:edit", kwargs={"pk": created.pk}),
        {
            "member_id": "MEM-4001",
            "first_name": "Noah",
            "last_name": "Patel",
            "date_of_birth": "1992-05-10",
            "email": "noah.patel@example.com",
            "phone": "+1 555-7777",
            "preferred_contact_method": Member.ContactMethod.PHONE,
            "emergency_contact_name": "Priya Patel",
            "emergency_contact_phone": "+1 555-8888",
            "address_line_1": "500 Oak St",
            "address_line_2": "",
            "city": "Boulder",
            "state_province": "CO",
            "postal_code": "80302",
            "country": "United States",
            "membership_tier": Member.Tier.ENTERPRISE,
            "status": Member.Status.SUSPENDED,
            "joined_date": "2025-01-15",
            "renewal_date": "2026-01-15",
            "user": eligible_member_user.pk,
            "internal_notes": "Updated internal note",
        },
    )
    assert edit_res.status_code == 302
    created.refresh_from_db()
    assert created.status == Member.Status.SUSPENDED
    assert created.membership_tier == Member.Tier.ENTERPRISE
    assert created.activities.filter(event_type=MemberActivity.EventType.STATUS_CHANGED).exists()
    assert created.activities.filter(
        event_type=MemberActivity.EventType.MEMBERSHIP_UPDATED
    ).exists()
    assert created.activities.filter(event_type=MemberActivity.EventType.PROFILE_UPDATED).exists()

    invalid_form = MemberForm(
        data={
            "member_id": "MEM-4001",
            "first_name": "   ",
            "last_name": "Test",
            "date_of_birth": (datetime.date.today() + datetime.timedelta(days=5)).isoformat(),
            "email": "NOAH.PATEL@example.com",
            "preferred_contact_method": Member.ContactMethod.EMAIL,
            "membership_tier": Member.Tier.STANDARD,
            "status": Member.Status.ACTIVE,
            "joined_date": "2025-06-01",
            "renewal_date": "2025-01-01",
        }
    )
    assert invalid_form.is_valid() is False
    assert "member_id" in invalid_form.errors
    assert "first_name" in invalid_form.errors
    assert "date_of_birth" in invalid_form.errors
    assert "email" in invalid_form.errors
    assert "renewal_date" in invalid_form.errors


@pytest.mark.django_db
def test_staff_htmx_toggle_status_logs_activity_and_keeps_member_login_enabled(client):
    """Toggling member status returns OOB partial + toast and keeps User.is_active=True."""
    staff_user = _create_user("staff_tog", "st@example.com", UserProfile.Role.STAFF)
    member_user = _create_user("member_tog", "mt@example.com", UserProfile.Role.MEMBER)
    member = _create_member(
        member_id="MEM-5001",
        first_name="Elena",
        last_name="Gomez",
        email="elena@example.com",
        user=member_user,
        status=Member.Status.ACTIVE,
    )

    client.force_login(staff_user)
    toggle_res = client.post(
        reverse("staff_members:toggle_status", kwargs={"pk": member.pk}),
        {"target": "list"},
        HTTP_HX_REQUEST="true",
    )
    assert toggle_res.status_code == 200
    assert 'hx-swap-oob="outerHTML"' in toggle_res.content.decode()
    trigger_payload = json.loads(toggle_res.headers["HX-Trigger"])
    assert trigger_payload["showToast"]["level"] == "success"

    member.refresh_from_db()
    member_user.refresh_from_db()
    assert member.status == Member.Status.INACTIVE
    assert member_user.is_active is True
    assert member.activities.filter(event_type=MemberActivity.EventType.STATUS_CHANGED).exists()

    client.force_login(member_user)
    portal_res = client.get(reverse("members:dashboard"))
    assert portal_res.status_code == 200
    assert "Inactive" in portal_res.content.decode()
