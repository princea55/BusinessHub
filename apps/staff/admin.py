"""Django admin registrations for Department and StaffMember."""

from django.contrib import admin

from .models import Department, StaffMember


@admin.register(Department)
class DepartmentAdmin(admin.ModelAdmin):
    """Admin view for organizational departments."""

    list_display = ("name", "code", "is_active", "updated_at")
    list_filter = ("is_active",)
    search_fields = ("name", "code")
    ordering = ("name",)


@admin.register(StaffMember)
class StaffMemberAdmin(admin.ModelAdmin):
    """Admin view for internal staff directory records."""

    list_display = (
        "employee_id",
        "full_name",
        "email",
        "department",
        "role",
        "status",
    )
    list_filter = ("status", "role", "department")
    list_select_related = ("department", "user")
    search_fields = ("employee_id", "first_name", "last_name", "email")
    ordering = ("last_name", "first_name")
