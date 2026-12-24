"""Integration, workflow, and security tests for member change requests."""

import datetime
import json

import pytest
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.db import IntegrityError, connection
from django.test.utils import CaptureQueriesContext
from django.urls import reverse

from apps.accounts.models import UserProfile
from apps.members.models import Member, MemberActivity
from apps.requests.models import ApprovalAction, ChangeRequest
from apps.requests.services import approve_change_request, reject_change_request

User = get_user_model()


def _create_user(username: str, email: str, role: str, password: str = "Pass12345!") -> User:
    user = User.objects.create_user(
        username=username,
        email=email,
        password=password,
        first_name="Test",
        last_name="User",
    )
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
) -> Member:
    if user is not None:
        user.first_name = first_name
        user.last_name = last_name
        user.email = email
        user.save(update_fields=["first_name", "last_name", "email"])
    return Member.objects.create(
        user=user,
        member_id=member_id,
        first_name=first_name,
        last_name=last_name,
        email=email,
        phone="+1 555-0100",
        preferred_contact_method=Member.ContactMethod.EMAIL,
        address_line_1="100 Congress Ave",
        address_line_2="Suite 200",
        city="Austin",
        state_province="TX",
        postal_code="78701",
        country="United States",
        status=status,
    )


@pytest.mark.django_db
def test_requests_rbac_and_unlinked_member_handling(client):
    """Portal endpoints enforce MemberRequiredMixin; staff endpoints enforce StaffRequiredMixin."""
    staff_user = _create_user("staff_req", "staff_req@example.com", UserProfile.Role.STAFF)
    admin_user = _create_user("admin_req", "admin_req@example.com", UserProfile.Role.ADMIN)
    member_user = _create_user("member_unlinked", "unlinked@example.com", UserProfile.Role.MEMBER)
    linked_user = _create_user("member_linked", "linked@example.com", UserProfile.Role.MEMBER)
    linked_member = _create_member(
        member_id="MEM-5001",
        first_name="Alex",
        last_name="Rivera",
        email="linked@example.com",
        user=linked_user,
    )
    req = ChangeRequest.objects.create(
        member=linked_member,
        submitted_by=linked_user,
        request_type=ChangeRequest.RequestType.ADDRESS_CHANGE,
        previous_snapshot={"city": "Austin"},
        proposed_changes={"city": "Dallas"},
        reason="Moved",
    )

    for url in (reverse("portal_requests:list"), reverse("portal_requests:create")):
        client.logout()
        assert client.get(url).status_code == 302

        client.force_login(staff_user)
        assert client.get(url).status_code == 403

        client.force_login(admin_user)
        assert client.get(url).status_code == 403

        client.force_login(member_user)
        res = client.get(url)
        assert res.status_code == 200
        assert "No member profile linked yet" in res.content.decode()

    client.force_login(member_user)
    post_res = client.post(
        reverse("portal_requests:create"),
        {"request_type": "address_change", "city": "Dallas", "reason": "Move"},
    )
    assert post_res.status_code == 302
    assert post_res.url == reverse("members:dashboard")

    for url in (
        reverse("staff_requests:list"),
        reverse("staff_requests:detail", args=[req.pk]),
    ):
        client.logout()
        assert client.get(url).status_code == 302

        client.force_login(linked_user)
        assert client.get(url).status_code == 403

        client.force_login(staff_user)
        assert client.get(url).status_code == 200

        client.force_login(admin_user)
        assert client.get(url).status_code == 200


@pytest.mark.django_db
def test_member_portal_strict_ownership_isolation(client):
    """Members only see their own requests and receive 404 for another member's request."""
    user_a = _create_user("member_a", "a@example.com", UserProfile.Role.MEMBER)
    user_b = _create_user("member_b", "b@example.com", UserProfile.Role.MEMBER)
    member_a = _create_member(
        member_id="MEM-5010",
        first_name="Alice",
        last_name="Adams",
        email="a@example.com",
        user=user_a,
    )
    member_b = _create_member(
        member_id="MEM-5011",
        first_name="Bob",
        last_name="Baker",
        email="b@example.com",
        user=user_b,
    )
    req_a = ChangeRequest.objects.create(
        member=member_a,
        submitted_by=user_a,
        request_type=ChangeRequest.RequestType.ADDRESS_CHANGE,
        previous_snapshot={"city": "Austin"},
        proposed_changes={"city": "Houston"},
        reason="Alice move",
    )
    req_b = ChangeRequest.objects.create(
        member=member_b,
        submitted_by=user_b,
        request_type=ChangeRequest.RequestType.CONTACT_INFO,
        previous_snapshot={"phone": "+1 555-0100"},
        proposed_changes={"phone": "+1 555-0999"},
        reason="Bob private phone",
    )
    ApprovalAction.objects.create(
        change_request=req_b,
        decision=ApprovalAction.Decision.REJECTED,
        comment="Secret staff rejection note for Bob",
    )
    req_b.status = ChangeRequest.Status.REJECTED
    req_b.save(update_fields=["status"])

    client.force_login(user_a)
    list_html = client.get(reverse("portal_requests:list")).content.decode()
    assert req_a.reference_code in list_html
    assert req_b.reference_code not in list_html
    assert "Secret staff rejection note for Bob" not in list_html

    own_res = client.get(reverse("portal_requests:detail", args=[req_a.pk]))
    assert own_res.status_code == 200
    assert "Alice move" in own_res.content.decode()

    foreign_res = client.get(reverse("portal_requests:detail", args=[req_b.pk]))
    assert foreign_res.status_code == 404


@pytest.mark.django_db
@pytest.mark.parametrize(
    "member_status",
    [
        Member.Status.ACTIVE,
        Member.Status.PENDING,
        Member.Status.INACTIVE,
        Member.Status.SUSPENDED,
    ],
)
def test_all_member_statuses_can_submit_requests(client, member_status):
    """Linked members of any status can submit change requests in the Member Portal."""
    user = _create_user(
        f"user_{member_status}",
        f"{member_status}@example.com",
        UserProfile.Role.MEMBER,
    )
    member = _create_member(
        member_id=f"MEM-{member_status[:3].upper()}",
        first_name="Jordan",
        last_name="Lee",
        email=f"{member_status}@example.com",
        user=user,
        status=member_status,
    )

    client.force_login(user)
    res = client.post(
        reverse("portal_requests:create"),
        {
            "request_type": ChangeRequest.RequestType.ADDRESS_CHANGE,
            "address_line_1": "200 Market St",
            "address_line_2": "",
            "city": "San Francisco",
            "state_province": "CA",
            "postal_code": "94105",
            "country": "United States",
            "reason": "Relocated to San Francisco office.",
        },
    )
    assert res.status_code == 302
    created = ChangeRequest.objects.get(member=member)
    assert created.status == ChangeRequest.Status.PENDING
    assert created.proposed_changes["city"] == "San Francisco"
    assert created.proposed_changes["address_line_2"] == ""
    assert created.previous_snapshot["address_line_2"] == "Suite 200"


@pytest.mark.django_db
def test_member_request_validation_htmx_fields_and_single_pending_per_type(client):
    """Validate no-op, reason, future DOB, HTMX fields, and 1 pending per type constraint."""
    user = _create_user("member_val", "val@example.com", UserProfile.Role.MEMBER)
    member = _create_member(
        member_id="MEM-5020",
        first_name="Elena",
        last_name="Gomez",
        email="val@example.com",
        user=user,
    )
    client.force_login(user)

    htmx_res = client.get(
        reverse("portal_requests:create"),
        {"type": "address_change", "partial": "fields"},
        HTTP_HX_REQUEST="true",
    )
    assert htmx_res.status_code == 200
    assert "address_line_1" in htmx_res.content.decode()

    noop_res = client.post(
        reverse("portal_requests:create"),
        {
            "request_type": "profile_update",
            "first_name": "Elena",
            "last_name": "Gomez",
            "date_of_birth": "",
            "reason": "Testing unchanged submission",
        },
    )
    assert noop_res.status_code == 200
    assert "update at least one field" in noop_res.content.decode()

    future_dob = (datetime.date.today() + datetime.timedelta(days=5)).isoformat()
    bad_dob_res = client.post(
        reverse("portal_requests:create"),
        {
            "request_type": "profile_update",
            "first_name": "Elena",
            "last_name": "Gomez-Cruz",
            "date_of_birth": future_dob,
            "reason": "   ",
        },
    )
    assert bad_dob_res.status_code == 200
    content = bad_dob_res.content.decode()
    assert "Date of birth cannot be in the future." in content
    assert "Please provide a reason" in content

    ok_res = client.post(
        reverse("portal_requests:create"),
        {
            "request_type": "profile_update",
            "first_name": "Elena",
            "last_name": "Gomez-Cruz",
            "date_of_birth": "1992-05-14",
            "reason": "Updated surname after marriage.",
        },
    )
    assert ok_res.status_code == 302

    dup_res = client.post(
        reverse("portal_requests:create"),
        {
            "request_type": "profile_update",
            "first_name": "Elena",
            "last_name": "Cruz",
            "date_of_birth": "1992-05-14",
            "reason": "Second pending profile request.",
        },
    )
    assert dup_res.status_code == 200
    assert "already have a pending" in dup_res.content.decode()

    different_type_res = client.post(
        reverse("portal_requests:create"),
        {
            "request_type": "contact_info",
            "email": "val.new@example.com",
            "phone": "+1 555-0222",
            "preferred_contact_method": Member.ContactMethod.PHONE,
            "emergency_contact_name": "",
            "emergency_contact_phone": "",
            "reason": "New phone and email.",
        },
    )
    assert different_type_res.status_code == 302
    assert (
        ChangeRequest.objects.filter(member=member, status=ChangeRequest.Status.PENDING).count()
        == 2
    )

    with pytest.raises(IntegrityError):
        ChangeRequest.objects.create(
            member=member,
            request_type=ChangeRequest.RequestType.PROFILE_UPDATE,
            proposed_changes={"first_name": "Duplicate"},
            reason="DB constraint check",
        )


@pytest.mark.django_db
def test_staff_approve_updates_member_and_linked_user_atomically_and_allows_relogin(client):
    """Approving updates Member and linked User atomically, logs activity, and supports HTMX."""
    staff_user = _create_user("staff_app", "staff_app@example.com", UserProfile.Role.STAFF)
    member_user = _create_user("member_app", "old.contact@example.com", UserProfile.Role.MEMBER)
    member = _create_member(
        member_id="MEM-5030",
        first_name="Marcus",
        last_name="Chen",
        email="old.contact@example.com",
        user=member_user,
    )

    profile_req = ChangeRequest.objects.create(
        member=member,
        submitted_by=member_user,
        request_type=ChangeRequest.RequestType.PROFILE_UPDATE,
        previous_snapshot={
            "first_name": "Marcus",
            "last_name": "Chen",
            "date_of_birth": "",
        },
        proposed_changes={
            "first_name": "Marcus",
            "last_name": "Chen-Lin",
            "date_of_birth": "1990-08-20",
        },
        reason="Legal name update",
    )
    contact_req = ChangeRequest.objects.create(
        member=member,
        submitted_by=member_user,
        request_type=ChangeRequest.RequestType.CONTACT_INFO,
        previous_snapshot={
            "email": "old.contact@example.com",
            "phone": "+1 555-0100",
            "preferred_contact_method": "email",
            "emergency_contact_name": "",
            "emergency_contact_phone": "",
        },
        proposed_changes={
            "email": "new.contact@example.com",
            "phone": "+1 555-0777",
            "preferred_contact_method": "phone",
            "emergency_contact_name": "Pat Chen",
            "emergency_contact_phone": "+1 555-0888",
        },
        reason="Switched primary email and phone",
    )

    client.force_login(staff_user)

    htmx_res = client.post(
        reverse("staff_requests:approve", args=[profile_req.pk]),
        {"comment": "Verified identity documents."},
        HTTP_HX_REQUEST="true",
    )
    assert htmx_res.status_code == 200
    trigger = json.loads(htmx_res.headers["HX-Trigger"])
    assert trigger["showToast"]["level"] == "success"

    std_res = client.post(
        reverse("staff_requests:approve", args=[contact_req.pk]),
        {"comment": "Contact info confirmed."},
    )
    assert std_res.status_code == 302

    member.refresh_from_db()
    member_user.refresh_from_db()
    profile_req.refresh_from_db()
    contact_req.refresh_from_db()

    assert member.last_name == "Chen-Lin"
    assert member.date_of_birth == datetime.date(1990, 8, 20)
    assert member.email == "new.contact@example.com"
    assert member.phone == "+1 555-0777"
    assert member.preferred_contact_method == Member.ContactMethod.PHONE
    assert member.emergency_contact_name == "Pat Chen"

    assert member_user.last_name == "Chen-Lin"
    assert member_user.email == "new.contact@example.com"

    assert profile_req.status == ChangeRequest.Status.APPROVED
    assert contact_req.status == ChangeRequest.Status.APPROVED
    assert contact_req.reviewed_by == staff_user
    assert contact_req.reviewed_at is not None

    assert ApprovalAction.objects.filter(
        change_request=contact_req,
        approver=staff_user,
        decision=ApprovalAction.Decision.APPROVED,
        comment="Contact info confirmed.",
    ).exists()
    assert (
        MemberActivity.objects.filter(
            member=member,
            event_type=MemberActivity.EventType.PROFILE_UPDATED,
        ).count()
        == 2
    )

    with pytest.raises(ValidationError):
        approve_change_request(change_request_id=contact_req.pk, approver=staff_user)

    client.logout()
    login_res = client.post(
        reverse("accounts:login"),
        {"username": "new.contact@example.com", "password": "Pass12345!"},
    )
    assert login_res.status_code == 302
    assert login_res.url == reverse("members:dashboard")

    dashboard_html = client.get(reverse("members:dashboard")).content.decode()
    assert "Recent Change Requests" in dashboard_html
    assert contact_req.reference_code in dashboard_html
    assert "Contact info confirmed." in dashboard_html


@pytest.mark.django_db
def test_staff_reject_requires_reason_leaves_member_unchanged_and_blocks_redecide(client):
    """Rejecting requires a reason, preserves Member data, and records audit trail."""
    staff_user = _create_user("staff_rej", "staff_rej@example.com", UserProfile.Role.STAFF)
    member_user = _create_user("member_rej", "member_rej@example.com", UserProfile.Role.MEMBER)
    member = _create_member(
        member_id="MEM-5040",
        first_name="Nora",
        last_name="West",
        email="member_rej@example.com",
        user=member_user,
    )
    req = ChangeRequest.objects.create(
        member=member,
        submitted_by=member_user,
        request_type=ChangeRequest.RequestType.ADDRESS_CHANGE,
        previous_snapshot={"city": "Austin", "postal_code": "78701"},
        proposed_changes={"city": "Nowhere", "postal_code": "00000"},
        reason="Test address change",
    )

    client.force_login(staff_user)

    bad_res = client.post(
        reverse("staff_requests:reject", args=[req.pk]),
        {"comment": "   "},
    )
    assert bad_res.status_code == 200
    assert "Please provide a reason when rejecting" in bad_res.content.decode()
    req.refresh_from_db()
    assert req.status == ChangeRequest.Status.PENDING

    ok_res = client.post(
        reverse("staff_requests:reject", args=[req.pk]),
        {"comment": "Postal code 00000 is invalid."},
        HTTP_HX_REQUEST="true",
    )
    assert ok_res.status_code == 200
    trigger = json.loads(ok_res.headers["HX-Trigger"])
    assert trigger["showToast"]["level"] == "warning"

    req.refresh_from_db()
    member.refresh_from_db()
    assert req.status == ChangeRequest.Status.REJECTED
    assert member.city == "Austin"
    assert member.postal_code == "78701"
    assert ApprovalAction.objects.filter(
        change_request=req,
        decision=ApprovalAction.Decision.REJECTED,
        comment="Postal code 00000 is invalid.",
    ).exists()
    assert MemberActivity.objects.filter(
        member=member,
        summary__icontains="Rejected",
    ).exists()

    with pytest.raises(ValidationError):
        reject_change_request(change_request_id=req.pk, approver=staff_user, reason="Retry")

    client.force_login(member_user)
    detail_html = client.get(reverse("portal_requests:detail", args=[req.pk])).content.decode()
    assert "Postal code 00000 is invalid." in detail_html


@pytest.mark.django_db
def test_approve_blocks_when_email_taken_by_another_user_or_member(client):
    """Email conflict discovered at approval time rolls back cleanly without 500."""
    staff_user = _create_user("staff_conf", "staff_conf@example.com", UserProfile.Role.STAFF)
    user_a = _create_user("member_conf_a", "conf_a@example.com", UserProfile.Role.MEMBER)
    _create_user("other_user", "taken@example.com", UserProfile.Role.MEMBER)
    member_a = _create_member(
        member_id="MEM-5050",
        first_name="Sam",
        last_name="Patel",
        email="conf_a@example.com",
        user=user_a,
    )
    req = ChangeRequest.objects.create(
        member=member_a,
        submitted_by=user_a,
        request_type=ChangeRequest.RequestType.CONTACT_INFO,
        previous_snapshot={"email": "conf_a@example.com"},
        proposed_changes={"email": "taken@example.com"},
        reason="Use shared email",
    )

    client.force_login(staff_user)
    res = client.post(
        reverse("staff_requests:approve", args=[req.pk]),
        {"comment": ""},
        HTTP_HX_REQUEST="true",
    )
    assert res.status_code == 200
    assert "already uses this email address" in res.content.decode()

    req.refresh_from_db()
    member_a.refresh_from_db()
    assert req.status == ChangeRequest.Status.PENDING
    assert member_a.email == "conf_a@example.com"


@pytest.mark.django_db
def test_staff_queue_htmx_search_filters_sorting_and_pagination(client):
    """Staff approval queue supports HTMX search, status/type filters, sorting, and paging."""
    staff_user = _create_user("staff_q", "staff_q@example.com", UserProfile.Role.STAFF)
    for idx in range(18):
        member = _create_member(
            member_id=f"MEM-6{idx:03d}",
            first_name=f"Member{idx:02d}",
            last_name="Queue",
            email=f"queue{idx}@example.com",
        )
        req_type = (
            ChangeRequest.RequestType.ADDRESS_CHANGE
            if idx % 2 == 0
            else ChangeRequest.RequestType.PROFILE_UPDATE
        )
        status = ChangeRequest.Status.PENDING if idx < 16 else ChangeRequest.Status.APPROVED
        ChangeRequest.objects.create(
            member=member,
            request_type=req_type,
            status=status,
            previous_snapshot={"city": "Austin"},
            proposed_changes={"city": f"City{idx}"}
            if req_type == "address_change"
            else {"first_name": f"New{idx}"},
            reason=f"Queue reason {idx}",
        )

    client.force_login(staff_user)
    page1 = client.get(reverse("staff_requests:list"))
    assert page1.status_code == 200
    assert page1.context["page_obj"].number == 1
    assert page1.context["page_obj"].paginator.num_pages == 2

    page2 = client.get(reverse("staff_requests:list"), {"page": "2"}, HTTP_HX_REQUEST="true")
    assert page2.status_code == 200
    page2_html = page2.content.decode()
    assert page2.context["page_obj"].number == 2
    assert "<aside" not in page2_html
    assert "MEM-6000" in page2_html

    filtered = client.get(
        reverse("staff_requests:list"),
        {"q": "MEM-6016", "status": "approved", "type": "address_change"},
        HTTP_HX_REQUEST="true",
    )
    assert filtered.status_code == 200
    filtered_html = filtered.content.decode()
    assert "MEM-6016" in filtered_html
    assert "MEM-6001" not in filtered_html


@pytest.mark.django_db
def test_approve_and_reject_avoid_nullable_outer_joins_with_row_locks():
    """Lock rows without nullable outer joins and support unlinked members."""
    staff_user = _create_user("staff_pg", "staff_pg@example.com", UserProfile.Role.STAFF)
    unlinked_member = _create_member(
        member_id="MEM-7001",
        first_name="Taylor",
        last_name="Reed",
        email="taylor.unlinked@example.com",
        user=None,
    )
    linked_user = _create_user("linked_pg", "linked_pg@example.com", UserProfile.Role.MEMBER)
    linked_member = _create_member(
        member_id="MEM-7002",
        first_name="Morgan",
        last_name="Reed",
        email="linked_pg@example.com",
        user=linked_user,
    )

    approve_unlinked = ChangeRequest.objects.create(
        member=unlinked_member,
        request_type=ChangeRequest.RequestType.ADDRESS_CHANGE,
        previous_snapshot={"city": "Austin"},
        proposed_changes={"city": "Denver"},
        reason="Moved to Denver",
    )
    approve_linked = ChangeRequest.objects.create(
        member=linked_member,
        submitted_by=linked_user,
        request_type=ChangeRequest.RequestType.PROFILE_UPDATE,
        previous_snapshot={"first_name": "Morgan", "last_name": "Reed", "date_of_birth": ""},
        proposed_changes={"first_name": "Morgan", "last_name": "Reed-Hayes", "date_of_birth": ""},
        reason="Updated surname",
    )
    reject_linked = ChangeRequest.objects.create(
        member=linked_member,
        submitted_by=linked_user,
        request_type=ChangeRequest.RequestType.CONTACT_INFO,
        previous_snapshot={"phone": "+1 555-0100"},
        proposed_changes={"phone": "+1 555-0999"},
        reason="Test phone change",
    )

    with CaptureQueriesContext(connection) as approve_unlinked_queries:
        approve_change_request(change_request_id=approve_unlinked.pk, approver=staff_user)
    assert not any("OUTER JOIN" in q["sql"].upper() for q in approve_unlinked_queries)

    with CaptureQueriesContext(connection) as approve_linked_queries:
        approve_change_request(change_request_id=approve_linked.pk, approver=staff_user)
    assert not any("OUTER JOIN" in q["sql"].upper() for q in approve_linked_queries)

    with CaptureQueriesContext(connection) as reject_queries:
        reject_change_request(
            change_request_id=reject_linked.pk,
            approver=staff_user,
            reason="Cannot verify phone number",
        )
    assert not any("OUTER JOIN" in q["sql"].upper() for q in reject_queries)

    unlinked_member.refresh_from_db()
    linked_user.refresh_from_db()
    assert unlinked_member.city == "Denver"
    assert linked_user.last_name == "Reed-Hayes"
