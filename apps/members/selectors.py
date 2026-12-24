"""Read-only query selectors for member directory and member portal access."""

from django.contrib.auth.models import AbstractBaseUser, AnonymousUser
from django.db.models import Q, QuerySet, Value
from django.db.models.functions import Concat

from .models import Member, MemberActivity

_MEMBER_SORT_FIELD_MAP: dict[str, tuple[str, ...]] = {
    "member_id": ("member_id",),
    "name": ("last_name", "first_name", "member_id"),
    "tier": ("membership_tier", "last_name", "first_name"),
    "status": ("status", "last_name", "first_name"),
    "joined_date": ("joined_date", "last_name", "first_name"),
}


def resolve_member_sort(sort: str, direction: str) -> tuple[str, str]:
    """Normalize member sort column and direction against allowlisted options."""
    cleaned_sort = (sort or "").strip().lower()
    if cleaned_sort not in _MEMBER_SORT_FIELD_MAP:
        cleaned_sort = "name"
    cleaned_dir = "desc" if (direction or "").strip().lower() == "desc" else "asc"
    return cleaned_sort, cleaned_dir


def get_filtered_members_queryset(
    *,
    search: str = "",
    status: str = "",
    membership_tier: str = "",
    sort: str = "name",
    direction: str = "asc",
) -> QuerySet[Member]:
    """Return members filtered by search/criteria and sorted safely."""
    queryset = Member.objects.select_related("user").annotate(
        search_full_name=Concat("first_name", Value(" "), "last_name")
    )

    cleaned_search = (search or "").strip()
    if cleaned_search:
        queryset = queryset.filter(
            Q(first_name__icontains=cleaned_search)
            | Q(last_name__icontains=cleaned_search)
            | Q(search_full_name__icontains=cleaned_search)
            | Q(email__icontains=cleaned_search)
            | Q(member_id__icontains=cleaned_search)
            | Q(city__icontains=cleaned_search)
        )

    cleaned_status = (status or "").strip().lower()
    if cleaned_status in Member.Status.values:
        queryset = queryset.filter(status=cleaned_status)

    cleaned_tier = (membership_tier or "").strip().lower()
    if cleaned_tier in Member.Tier.values:
        queryset = queryset.filter(membership_tier=cleaned_tier)

    sort_key, sort_dir = resolve_member_sort(sort, direction)
    order_fields = [
        f"-{field}" if sort_dir == "desc" else field for field in _MEMBER_SORT_FIELD_MAP[sort_key]
    ]
    return queryset.order_by(*order_fields)


def get_member_for_user(user: AbstractBaseUser | AnonymousUser | None) -> Member | None:
    """Return the Member record owned by the given active user, or None."""
    if not user or not getattr(user, "is_authenticated", False):
        return None
    return Member.objects.select_related("user").filter(user=user).first()


def get_member_activities(
    member: Member,
    *,
    limit: int | None = None,
) -> QuerySet[MemberActivity]:
    """Return chronological activity entries scoped strictly to the given member."""
    queryset = (
        MemberActivity.objects.select_related("actor")
        .filter(member=member)
        .order_by("-occurred_at", "-id")
    )
    if limit is not None:
        return queryset[:limit]
    return queryset


def get_member_activity_queryset_for_user(
    user: AbstractBaseUser | AnonymousUser | None,
) -> QuerySet[MemberActivity]:
    """Return MemberActivity queryset strictly restricted to records owned by user."""
    if not user or not getattr(user, "is_authenticated", False):
        return MemberActivity.objects.none()
    return (
        MemberActivity.objects.select_related("member", "actor")
        .filter(member__user=user)
        .order_by("-occurred_at", "-id")
    )
