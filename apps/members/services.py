"""Transactional write services for member records, registration, and activity logs."""

import logging
import re

from django.contrib.auth.models import AbstractBaseUser
from django.db import transaction
from django.utils import timezone

from apps.accounts.models import UserProfile

from .forms import MemberForm, MemberRegistrationForm
from .models import Member, MemberActivity

logger = logging.getLogger(__name__)
_MEMBER_ID_PATTERN = re.compile(r"^MEM-(\d+)$", re.IGNORECASE)


def generate_unique_member_id() -> str:
    """Return the next unused sequential MEM-NNNN identifier."""
    highest = 1000
    for existing_id in Member.objects.filter(member_id__istartswith="MEM-").values_list(
        "member_id",
        flat=True,
    ):
        match = _MEMBER_ID_PATTERN.match(existing_id.strip())
        if match:
            highest = max(highest, int(match.group(1)))

    candidate_number = highest + 1
    while Member.objects.filter(member_id__iexact=f"MEM-{candidate_number}").exists():
        candidate_number += 1
    return f"MEM-{candidate_number}"


def record_member_activity(
    *,
    member: Member,
    event_type: str,
    summary: str,
    actor: AbstractBaseUser | None = None,
    details: str = "",
    occurred_at=None,
) -> MemberActivity:
    """Persist an immutable account history entry for a member."""
    return MemberActivity.objects.create(
        member=member,
        event_type=event_type,
        summary=summary,
        details=details,
        actor=actor if actor and getattr(actor, "is_authenticated", False) else None,
        occurred_at=occurred_at or timezone.now(),
    )


def register_member(*, form: MemberRegistrationForm) -> tuple[AbstractBaseUser, Member]:
    """Create an active member User, Pending Member record, and initial activity atomically."""
    with transaction.atomic():
        user = form.save()
        UserProfile.objects.update_or_create(
            user=user,
            defaults={"role": UserProfile.Role.MEMBER},
        )
        member = Member.objects.create(
            user=user,
            member_id=generate_unique_member_id(),
            first_name=form.cleaned_data["first_name"],
            last_name=form.cleaned_data["last_name"],
            email=form.cleaned_data["email"],
            phone=form.cleaned_data.get("phone", ""),
            membership_tier=Member.Tier.STANDARD,
            status=Member.Status.PENDING,
            joined_date=timezone.localdate(),
        )
        record_member_activity(
            member=member,
            event_type=MemberActivity.EventType.ACCOUNT_CREATED,
            summary="Member account self-registered (pending review)",
            actor=user,
        )
    logger.info(
        "Member self-registered member_id=%s status=%s",
        member.member_id,
        member.status,
    )
    return user, member


def save_member(*, form: MemberForm, actor: AbstractBaseUser | None = None) -> Member:
    """Persist a staff-managed MemberForm and record appropriate activity entries."""
    is_new = form.instance.pk is None
    previous = (
        Member.objects.filter(pk=form.instance.pk)
        .values("status", "membership_tier", "user_id")
        .first()
        if not is_new
        else None
    )

    with transaction.atomic():
        member = form.save()
        if is_new:
            record_member_activity(
                member=member,
                event_type=MemberActivity.EventType.ACCOUNT_CREATED,
                summary="Member record created by staff",
                actor=actor,
            )
        elif previous:
            if previous["status"] != member.status:
                old_label = Member.Status(previous["status"]).label
                record_member_activity(
                    member=member,
                    event_type=MemberActivity.EventType.STATUS_CHANGED,
                    summary=f"Status changed from {old_label} to {member.get_status_display()}",
                    actor=actor,
                )
            if previous["membership_tier"] != member.membership_tier:
                old_tier = Member.Tier(previous["membership_tier"]).label
                record_member_activity(
                    member=member,
                    event_type=MemberActivity.EventType.MEMBERSHIP_UPDATED,
                    summary=(
                        f"Membership tier changed from {old_tier} "
                        f"to {member.get_membership_tier_display()}"
                    ),
                    actor=actor,
                )
            if previous["user_id"] != member.user_id and member.user_id is not None:
                record_member_activity(
                    member=member,
                    event_type=MemberActivity.EventType.ACCOUNT_LINKED,
                    summary="Portal login account linked to member record",
                    actor=actor,
                )
            other_changes = [
                field
                for field in form.changed_data
                if field not in {"status", "membership_tier", "user", "internal_notes"}
            ]
            if other_changes:
                record_member_activity(
                    member=member,
                    event_type=MemberActivity.EventType.PROFILE_UPDATED,
                    summary="Member profile details updated by staff",
                    actor=actor,
                )

    logger.info(
        "Member record saved member_id=%s status=%s created=%s",
        member.member_id,
        member.status,
        is_new,
    )
    return member


def toggle_member_status(*, member: Member, actor: AbstractBaseUser | None = None) -> Member:
    """Toggle a member between active and inactive without disabling their portal login."""
    previous_status = member.status
    next_status = (
        Member.Status.INACTIVE if previous_status == Member.Status.ACTIVE else Member.Status.ACTIVE
    )
    with transaction.atomic():
        member.status = next_status
        member.save(update_fields=["status", "updated_at"])
        old_label = Member.Status(previous_status).label
        record_member_activity(
            member=member,
            event_type=MemberActivity.EventType.STATUS_CHANGED,
            summary=f"Status changed from {old_label} to {member.get_status_display()}",
            actor=actor,
        )
    logger.info(
        "Member status toggled member_id=%s status=%s",
        member.member_id,
        member.status,
    )
    return member
