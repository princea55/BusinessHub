"""Read-only query selectors and comparison builders for change requests."""

import re

from django.contrib.auth.models import AbstractBaseUser, AnonymousUser
from django.db.models import Q, QuerySet, Value
from django.db.models.functions import Concat

from apps.members.models import Member

from .models import ChangeRequest
from .specs import (
    FIELD_LABELS,
    REQUEST_TYPE_FIELDS,
    format_display_value,
    serialize_member_field,
)

_REF_CODE_PATTERN = re.compile(r"^(?:REQ-)?0*(\d+)$", re.IGNORECASE)

_REQUEST_SORT_FIELD_MAP: dict[str, tuple[str, ...]] = {
    "created_at": ("created_at", "id"),
    "member": ("member__last_name", "member__first_name", "created_at"),
    "request_type": ("request_type", "created_at"),
    "status": ("status", "created_at"),
    "reviewed_at": ("reviewed_at", "created_at"),
}


def resolve_request_sort(sort: str, direction: str) -> tuple[str, str]:
    """Normalize staff request queue sort column and direction against allowlists."""
    cleaned_sort = (sort or "").strip().lower()
    if cleaned_sort not in _REQUEST_SORT_FIELD_MAP:
        cleaned_sort = "created_at"
    cleaned_dir = "asc" if (direction or "").strip().lower() == "asc" else "desc"
    return cleaned_sort, cleaned_dir


def get_member_change_requests(
    member: Member,
    *,
    status: str = "",
    request_type: str = "",
    limit: int | None = None,
) -> QuerySet[ChangeRequest]:
    """Return change requests strictly scoped to the given member."""
    queryset = (
        ChangeRequest.objects.select_related("member", "reviewed_by")
        .prefetch_related("approval_actions__approver")
        .filter(member=member)
    )
    cleaned_status = (status or "").strip().lower()
    if cleaned_status in ChangeRequest.Status.values:
        queryset = queryset.filter(status=cleaned_status)

    cleaned_type = (request_type or "").strip().lower()
    if cleaned_type in ChangeRequest.RequestType.values:
        queryset = queryset.filter(request_type=cleaned_type)

    queryset = queryset.order_by("-created_at", "-id")
    if limit is not None:
        return queryset[:limit]
    return queryset


def get_member_change_request_queryset_for_user(
    user: AbstractBaseUser | AnonymousUser | None,
) -> QuerySet[ChangeRequest]:
    """Return ChangeRequest queryset strictly scoped to records owned by user."""
    if not user or not getattr(user, "is_authenticated", False):
        return ChangeRequest.objects.none()
    return (
        ChangeRequest.objects.select_related("member", "submitted_by", "reviewed_by")
        .prefetch_related("approval_actions__approver")
        .filter(member__user=user)
        .order_by("-created_at", "-id")
    )


def get_existing_pending_request(member: Member, request_type: str) -> ChangeRequest | None:
    """Return the member's active pending request for a given type, if any."""
    return ChangeRequest.objects.filter(
        member=member,
        request_type=request_type,
        status=ChangeRequest.Status.PENDING,
    ).first()


def get_filtered_staff_requests_queryset(
    *,
    search: str = "",
    status: str = "",
    request_type: str = "",
    sort: str = "created_at",
    direction: str = "desc",
) -> QuerySet[ChangeRequest]:
    """Return filtered and sorted change requests for the staff approval queue."""
    queryset = (
        ChangeRequest.objects.select_related("member", "submitted_by", "reviewed_by")
        .prefetch_related("approval_actions__approver")
        .annotate(search_member_name=Concat("member__first_name", Value(" "), "member__last_name"))
    )

    cleaned_search = (search or "").strip()
    if cleaned_search:
        search_filter = (
            Q(member__first_name__icontains=cleaned_search)
            | Q(member__last_name__icontains=cleaned_search)
            | Q(search_member_name__icontains=cleaned_search)
            | Q(member__member_id__icontains=cleaned_search)
            | Q(member__email__icontains=cleaned_search)
            | Q(reason__icontains=cleaned_search)
        )
        ref_match = _REF_CODE_PATTERN.match(cleaned_search)
        if ref_match:
            search_filter |= Q(pk=int(ref_match.group(1)))
        queryset = queryset.filter(search_filter)

    cleaned_status = (status or "").strip().lower()
    if cleaned_status in ChangeRequest.Status.values:
        queryset = queryset.filter(status=cleaned_status)

    cleaned_type = (request_type or "").strip().lower()
    if cleaned_type in ChangeRequest.RequestType.values:
        queryset = queryset.filter(request_type=cleaned_type)

    sort_key, sort_dir = resolve_request_sort(sort, direction)
    order_fields = [
        f"-{field}" if sort_dir == "desc" else field for field in _REQUEST_SORT_FIELD_MAP[sort_key]
    ]
    if "id" not in _REQUEST_SORT_FIELD_MAP[sort_key]:
        order_fields.append("-id" if sort_dir == "desc" else "id")
    return queryset.order_by(*order_fields)


def get_pending_request_count() -> int:
    """Return the count of change requests awaiting staff approval."""
    return ChangeRequest.objects.filter(status=ChangeRequest.Status.PENDING).count()


def build_comparison_rows(change_request: ChangeRequest) -> list[dict[str, object]]:
    """Build field-by-field current vs proposed comparison rows for a change request."""
    rows: list[dict[str, object]] = []
    field_names = REQUEST_TYPE_FIELDS.get(change_request.request_type, ())
    is_pending = change_request.status == ChangeRequest.Status.PENDING

    for field_name in field_names:
        if is_pending:
            baseline_raw = serialize_member_field(change_request.member, field_name)
        else:
            baseline_raw = change_request.previous_snapshot.get(
                field_name,
                serialize_member_field(change_request.member, field_name),
            )

        proposed_raw = change_request.proposed_changes.get(field_name, baseline_raw)
        is_changed = baseline_raw != proposed_raw
        rows.append(
            {
                "field": field_name,
                "label": FIELD_LABELS.get(field_name, field_name.replace("_", " ").title()),
                "current_display": format_display_value(field_name, baseline_raw),
                "proposed_display": format_display_value(field_name, proposed_raw),
                "is_changed": is_changed,
                "was_cleared": is_changed and bool(baseline_raw) and not bool(proposed_raw),
            }
        )
    return rows
