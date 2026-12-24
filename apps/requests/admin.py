"""Django admin registrations for ChangeRequest and ApprovalAction."""

from django.contrib import admin

from .models import ApprovalAction, ChangeRequest


class ApprovalActionInline(admin.TabularInline):
    """Read-only inline timeline of staff approval actions."""

    model = ApprovalAction
    extra = 0
    readonly_fields = ("approver", "decision", "comment", "acted_at")
    can_delete = False


@admin.register(ChangeRequest)
class ChangeRequestAdmin(admin.ModelAdmin):
    """Admin configuration for member change requests."""

    list_display = (
        "reference_code",
        "member",
        "request_type",
        "status",
        "reviewed_by",
        "created_at",
    )
    list_filter = ("status", "request_type")
    list_select_related = ("member", "submitted_by", "reviewed_by")
    search_fields = ("member__member_id", "member__first_name", "member__last_name", "reason")
    ordering = ("-created_at", "-id")
    inlines = [ApprovalActionInline]


@admin.register(ApprovalAction)
class ApprovalActionAdmin(admin.ModelAdmin):
    """Admin configuration for staff approval audit actions."""

    list_display = ("change_request", "decision", "approver", "acted_at")
    list_filter = ("decision",)
    list_select_related = ("change_request", "change_request__member", "approver")
    search_fields = ("change_request__member__member_id", "comment")
    ordering = ("-acted_at", "-id")
