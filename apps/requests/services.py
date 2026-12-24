"""Transactional write services for submitting, approving, and rejecting requests."""

import logging

from django.contrib.auth import get_user_model
from django.contrib.auth.models import AbstractBaseUser
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.utils import timezone

from apps.members.models import Member, MemberActivity
from apps.members.services import record_member_activity

from .forms import ChangeRequestCreateForm
from .models import ApprovalAction, ChangeRequest
from .specs import REQUEST_TYPE_FIELDS, deserialize_value, serialize_member_field

logger = logging.getLogger(__name__)
User = get_user_model()


def submit_change_request(
    *,
    member: Member,
    actor: AbstractBaseUser,
    request_type: str,
    form: ChangeRequestCreateForm,
) -> ChangeRequest:
    """Persist a new Pending ChangeRequest and record member activity atomically."""
    if request_type not in ChangeRequest.RequestType.values:
        raise ValidationError("Invalid change request type.")

    try:
        with transaction.atomic():
            if ChangeRequest.objects.filter(
                member=member,
                request_type=request_type,
                status=ChangeRequest.Status.PENDING,
            ).exists():
                raise ValidationError(
                    "You already have a pending request of this type. "
                    "Please wait for staff review before submitting another."
                )

            change_request = ChangeRequest.objects.create(
                member=member,
                submitted_by=actor if getattr(actor, "is_authenticated", False) else None,
                request_type=request_type,
                status=ChangeRequest.Status.PENDING,
                proposed_changes=dict(form.proposed_changes),
                previous_snapshot=dict(form.previous_snapshot),
                reason=form.cleaned_data["reason"],
            )
            record_member_activity(
                member=member,
                event_type=MemberActivity.EventType.GENERAL,
                summary=(
                    f"Submitted {change_request.get_request_type_display().lower()} "
                    f"request ({change_request.reference_code})"
                ),
                actor=actor,
            )
    except IntegrityError as exc:
        raise ValidationError(
            "You already have a pending request of this type. "
            "Please wait for staff review before submitting another."
        ) from exc

    logger.info(
        "Change request submitted request_id=%s member_id=%s type=%s",
        change_request.pk,
        member.member_id,
        change_request.request_type,
    )
    return change_request


def approve_change_request(
    *,
    change_request_id: int,
    approver: AbstractBaseUser,
    comment: str = "",
) -> ChangeRequest:
    """Approve a pending request, atomically update Member and linked User, and log audit trail."""
    cleaned_comment = (comment or "").strip()

    with transaction.atomic():
        change_request = ChangeRequest.objects.select_for_update().get(pk=change_request_id)
        if change_request.status != ChangeRequest.Status.PENDING:
            raise ValidationError("This change request has already been reviewed.")

        member = Member.objects.select_for_update().get(pk=change_request.member_id)
        allowed_fields = REQUEST_TYPE_FIELDS.get(change_request.request_type, ())
        proposed = change_request.proposed_changes or {}

        if "email" in allowed_fields and "email" in proposed:
            proposed_email = str(proposed["email"]).strip().lower()
            if not proposed_email:
                raise ValidationError("Proposed email address cannot be empty.")
            member_conflict = (
                Member.objects.filter(email__iexact=proposed_email).exclude(pk=member.pk).exists()
            )
            if member_conflict:
                raise ValidationError(
                    "Cannot approve: another member already uses this email address."
                )
            if (
                member.user_id is not None
                and User.objects.filter(email__iexact=proposed_email)
                .exclude(pk=member.user_id)
                .exists()
            ):
                raise ValidationError(
                    "Cannot approve: another login account already uses this email address."
                )

        if not change_request.previous_snapshot:
            change_request.previous_snapshot = {
                field_name: serialize_member_field(member, field_name)
                for field_name in allowed_fields
            }

        updated_member_fields: list[str] = []
        for field_name in allowed_fields:
            if field_name not in proposed:
                continue
            new_value = deserialize_value(field_name, str(proposed[field_name]))
            if getattr(member, field_name) != new_value:
                setattr(member, field_name, new_value)
                updated_member_fields.append(field_name)

        if updated_member_fields:
            member.save(update_fields=[*updated_member_fields, "updated_at"])

        if member.user_id is not None:
            user = User.objects.select_for_update().get(pk=member.user_id)
            updated_user_fields: list[str] = []
            for sync_field in ("first_name", "last_name", "email"):
                if sync_field in updated_member_fields:
                    member_val = getattr(member, sync_field)
                    if getattr(user, sync_field) != member_val:
                        setattr(user, sync_field, member_val)
                        updated_user_fields.append(sync_field)
            if updated_user_fields:
                user.save(update_fields=updated_user_fields)

        reviewed_at = timezone.now()
        change_request.status = ChangeRequest.Status.APPROVED
        change_request.reviewed_by = approver
        change_request.reviewed_at = reviewed_at
        change_request.save(
            update_fields=[
                "status",
                "previous_snapshot",
                "reviewed_by",
                "reviewed_at",
                "updated_at",
            ]
        )

        ApprovalAction.objects.create(
            change_request=change_request,
            approver=approver,
            decision=ApprovalAction.Decision.APPROVED,
            comment=cleaned_comment,
            acted_at=reviewed_at,
        )
        record_member_activity(
            member=member,
            event_type=MemberActivity.EventType.PROFILE_UPDATED,
            summary=(
                f"Approved {change_request.get_request_type_display().lower()} "
                f"request ({change_request.reference_code})"
            ),
            details=cleaned_comment,
            actor=approver,
            occurred_at=reviewed_at,
        )

    logger.info(
        "Change request approved request_id=%s member_id=%s type=%s",
        change_request.pk,
        member.member_id,
        change_request.request_type,
    )
    return change_request


def reject_change_request(
    *,
    change_request_id: int,
    approver: AbstractBaseUser,
    reason: str,
) -> ChangeRequest:
    """Reject a pending change request with a required reason and record audit history."""
    cleaned_reason = (reason or "").strip()
    if not cleaned_reason:
        raise ValidationError("Please provide a reason when rejecting a change request.")

    with transaction.atomic():
        change_request = ChangeRequest.objects.select_for_update().get(pk=change_request_id)
        if change_request.status != ChangeRequest.Status.PENDING:
            raise ValidationError("This change request has already been reviewed.")

        member = Member.objects.get(pk=change_request.member_id)
        reviewed_at = timezone.now()
        change_request.status = ChangeRequest.Status.REJECTED
        change_request.reviewed_by = approver
        change_request.reviewed_at = reviewed_at
        change_request.save(update_fields=["status", "reviewed_by", "reviewed_at", "updated_at"])

        ApprovalAction.objects.create(
            change_request=change_request,
            approver=approver,
            decision=ApprovalAction.Decision.REJECTED,
            comment=cleaned_reason,
            acted_at=reviewed_at,
        )
        record_member_activity(
            member=member,
            event_type=MemberActivity.EventType.GENERAL,
            summary=(
                f"Rejected {change_request.get_request_type_display().lower()} "
                f"request ({change_request.reference_code})"
            ),
            details=cleaned_reason,
            actor=approver,
            occurred_at=reviewed_at,
        )

    logger.info(
        "Change request rejected request_id=%s member_id=%s type=%s",
        change_request.pk,
        member.member_id,
        change_request.request_type,
    )
    return change_request
