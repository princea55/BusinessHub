"""Signal receivers ensuring every User receives a corresponding UserProfile."""

from django.contrib.auth import get_user_model
from django.db.models.signals import post_save
from django.dispatch import receiver

from .models import UserProfile

User = get_user_model()


@receiver(post_save, sender=User)
def create_user_profile(sender, instance, created: bool, **kwargs) -> None:
    """Create a default UserProfile aligned with Django's staff/superuser flags."""
    if not created:
        return
    if instance.is_superuser:
        default_role = UserProfile.Role.ADMIN
    elif instance.is_staff:
        default_role = UserProfile.Role.STAFF
    else:
        default_role = UserProfile.Role.MEMBER
    UserProfile.objects.get_or_create(user=instance, defaults={"role": default_role})
