"""Django admin registrations for Member and MemberActivity."""

from django.contrib import admin

from .models import Member, MemberActivity


@admin.register(Member)
class MemberAdmin(admin.ModelAdmin):
    """Admin view for member records."""

    list_display = (
        "member_id",
        "full_name",
        "email",
        "membership_tier",
        "status",
        "joined_date",
    )
    list_filter = ("status", "membership_tier", "preferred_contact_method")
    list_select_related = ("user",)
    search_fields = ("member_id", "first_name", "last_name", "email", "city")
    ordering = ("last_name", "first_name")


@admin.register(MemberActivity)
class MemberActivityAdmin(admin.ModelAdmin):
    """Admin view for member account history entries."""

    list_display = ("member", "event_type", "summary", "actor", "occurred_at")
    list_filter = ("event_type",)
    list_select_related = ("member", "actor")
    search_fields = ("member__member_id", "member__email", "summary")
    ordering = ("-occurred_at",)
