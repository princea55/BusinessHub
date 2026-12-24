"""Transactional write services for staff members and departments."""

from django.contrib.auth.models import AbstractBaseUser
from django.core.exceptions import ValidationError
from django.db import transaction

from .models import Department, StaffMember


def _sync_linked_user_active(staff_member: StaffMember) -> None:
    """Keep a linked Django user's active flag aligned with StaffMember status."""
    if not staff_member.user_id:
        return
    user = staff_member.user
    desired_active = staff_member.status == StaffMember.Status.ACTIVE
    if user.is_active != desired_active:
        user.is_active = desired_active
        user.save(update_fields=["is_active"])


def save_staff_member(*, form) -> StaffMember:
    """Persist a validated StaffMemberForm and sync linked User active state."""
    with transaction.atomic():
        staff_member = form.save()
        _sync_linked_user_active(staff_member)
    return staff_member


def toggle_staff_status(*, staff_member: StaffMember, actor: AbstractBaseUser) -> StaffMember:
    """Toggle a staff member between active and inactive, blocking self-deactivation."""
    if (
        staff_member.user_id
        and actor.pk
        and staff_member.user_id == actor.pk
        and staff_member.status == StaffMember.Status.ACTIVE
    ):
        raise ValidationError("You cannot deactivate your own active staff account.")

    next_status = (
        StaffMember.Status.INACTIVE
        if staff_member.status == StaffMember.Status.ACTIVE
        else StaffMember.Status.ACTIVE
    )
    with transaction.atomic():
        staff_member.status = next_status
        staff_member.save(update_fields=["status", "updated_at"])
        _sync_linked_user_active(staff_member)
    return staff_member


def toggle_department_status(*, department: Department) -> Department:
    """Toggle a department between active and inactive inside a transaction."""
    with transaction.atomic():
        department.is_active = not department.is_active
        department.save(update_fields=["is_active", "updated_at"])
    return department
