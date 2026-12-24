"""Django admin configuration for user accounts and role profiles."""

from django.contrib import admin
from django.contrib.auth import get_user_model
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin

from .models import UserProfile

User = get_user_model()


class UserProfileInline(admin.StackedInline):
    """Inline editor for assigning BusinessHub roles on User records."""

    model = UserProfile
    can_delete = False
    verbose_name_plural = "Profile"
    fk_name = "user"


class UserAdmin(BaseUserAdmin):
    """Extended UserAdmin displaying role and profile details."""

    inlines = (UserProfileInline,)
    list_display = (*BaseUserAdmin.list_display, "get_role")
    list_select_related = ("profile",)

    def get_inline_instances(self, request, obj=None):
        """Show profile inline only when editing an existing user to avoid signal conflicts."""
        if obj is None:
            return []
        return super().get_inline_instances(request, obj)

    @admin.display(description="Role", ordering="profile__role")
    def get_role(self, obj) -> str:
        """Return the display label for the user's assigned role."""
        profile = getattr(obj, "profile", None)
        return profile.get_role_display() if profile else "-"


admin.site.unregister(User)
admin.site.register(User, UserAdmin)
