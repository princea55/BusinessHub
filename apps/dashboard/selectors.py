"""Read-only database aggregation selectors for Staff Dashboard KPIs and charts."""

from datetime import date, datetime, time

from django.conf import settings
from django.db.models import Count, Q, QuerySet
from django.db.models.functions import TruncMonth
from django.utils import timezone

from apps.members.models import Member, MemberActivity
from apps.requests.models import ApprovalAction, ChangeRequest
from apps.staff.models import StaffMember
from apps.staff.selectors import get_department_list_queryset

DEFAULT_CHART_MONTHS = 6


def _shift_month_start(month_start: date, offset: int) -> date:
    """Return the first day of the month shifted by offset months."""
    total_months = (month_start.year * 12 + (month_start.month - 1)) + offset
    year, zero_based_month = divmod(total_months, 12)
    return date(year, zero_based_month + 1, 1)


def _build_month_window(
    months: int = DEFAULT_CHART_MONTHS,
    *,
    reference_date: date | None = None,
) -> list[date]:
    """Return an ordered list of month-start dates ending with the current month."""
    today = reference_date or timezone.localdate()
    current_month_start = today.replace(day=1)
    start_offset = -(max(months, 1) - 1)
    return [_shift_month_start(current_month_start, offset) for offset in range(start_offset, 1)]


def _month_start_datetime(month_start: date) -> datetime:
    """Return a timezone-aware datetime at the start of the given date when USE_TZ is active."""
    naive = datetime.combine(month_start, time.min)
    if settings.USE_TZ:
        return timezone.make_aware(naive, timezone.get_current_timezone())
    return naive


def _normalize_month_bucket(value: date | datetime | None) -> date | None:
    """Normalize SQLite or PostgreSQL TruncMonth output into a first-of-month date."""
    if value is None:
        return None
    if isinstance(value, datetime):
        if settings.USE_TZ and timezone.is_aware(value):
            value = timezone.localtime(value)
        return date(value.year, value.month, 1)
    return date(value.year, value.month, 1)


def get_dashboard_kpis(*, reference_now: datetime | None = None) -> dict[str, object]:
    """Return real database-aggregated KPI metrics for the current calendar month."""
    today = timezone.localdate(reference_now) if reference_now else timezone.localdate()
    month_start = today.replace(day=1)
    next_month_start = _shift_month_start(month_start, 1)
    month_start_dt = _month_start_datetime(month_start)
    next_month_start_dt = _month_start_datetime(next_month_start)

    staff_stats = StaffMember.objects.aggregate(
        total=Count("id"),
        active=Count("id", filter=Q(status=StaffMember.Status.ACTIVE)),
        inactive=Count("id", filter=Q(status=StaffMember.Status.INACTIVE)),
    )
    member_stats = Member.objects.aggregate(
        total=Count("id"),
        active=Count("id", filter=Q(status=Member.Status.ACTIVE)),
        inactive=Count("id", filter=Q(status=Member.Status.INACTIVE)),
        pending=Count("id", filter=Q(status=Member.Status.PENDING)),
        suspended=Count("id", filter=Q(status=Member.Status.SUSPENDED)),
        new_registrations=Count(
            "id",
            filter=Q(joined_date__gte=month_start, joined_date__lt=next_month_start),
        ),
    )
    request_stats = ChangeRequest.objects.aggregate(
        total=Count("id"),
        pending=Count("id", filter=Q(status=ChangeRequest.Status.PENDING)),
        approved=Count("id", filter=Q(status=ChangeRequest.Status.APPROVED)),
        rejected=Count("id", filter=Q(status=ChangeRequest.Status.REJECTED)),
    )
    monthly_activity_count = MemberActivity.objects.filter(
        occurred_at__gte=month_start_dt,
        occurred_at__lt=next_month_start_dt,
    ).count()

    return {
        "month_label": today.strftime("%b %Y"),
        "staff": staff_stats,
        "members": member_stats,
        "requests": request_stats,
        "monthly_activity_count": monthly_activity_count,
    }


def get_recent_dashboard_activities(*, limit: int = 10) -> QuerySet[MemberActivity]:
    """Return the most recent member and request activity records for staff review."""
    return MemberActivity.objects.select_related("member", "actor").order_by("-occurred_at", "-id")[
        :limit
    ]


def get_staff_by_department_chart_data() -> dict[str, object]:
    """Return active and inactive staff headcounts grouped by department."""
    departments = [
        dept
        for dept in get_department_list_queryset()
        if dept.is_active or dept.total_staff_count > 0
    ]

    labels: list[str] = []
    active_counts: list[int] = []
    inactive_counts: list[int] = []
    rows: list[dict[str, object]] = []

    for dept in departments:
        display_name = dept.name if dept.is_active else f"{dept.name} (Inactive)"
        active_count = int(dept.active_staff_count or 0)
        total_count = int(dept.total_staff_count or 0)
        inactive_count = max(total_count - active_count, 0)

        labels.append(display_name)
        active_counts.append(active_count)
        inactive_counts.append(inactive_count)
        rows.append(
            {
                "label": display_name,
                "active": active_count,
                "inactive": inactive_count,
                "total": total_count,
            }
        )

    return {
        "title": "Staff Distribution by Department",
        "chart_type": "bar",
        "stacked": True,
        "labels": labels,
        "datasets": [
            {"label": "Active Staff", "data": active_counts, "color_key": "emerald"},
            {"label": "Inactive Staff", "data": inactive_counts, "color_key": "slate"},
        ],
        "rows": rows,
        "has_data": any(row["total"] > 0 for row in rows),
    }


def get_monthly_member_registrations_chart_data(
    *,
    months: int = DEFAULT_CHART_MONTHS,
    reference_date: date | None = None,
) -> dict[str, object]:
    """Return monthly member registration counts across the last N months."""
    window_months = _build_month_window(months, reference_date=reference_date)
    start_date = window_months[0]
    end_date = _shift_month_start(window_months[-1], 1)

    aggregated = (
        Member.objects.filter(joined_date__gte=start_date, joined_date__lt=end_date)
        .annotate(month=TruncMonth("joined_date"))
        .values("month")
        .annotate(count=Count("id"))
        .order_by("month")
    )

    counts_by_month: dict[date, int] = {}
    for entry in aggregated:
        bucket = _normalize_month_bucket(entry["month"])
        if bucket is not None:
            counts_by_month[bucket] = counts_by_month.get(bucket, 0) + int(entry["count"] or 0)

    labels: list[str] = []
    counts: list[int] = []
    rows: list[dict[str, object]] = []
    for month_start in window_months:
        label = month_start.strftime("%b %Y")
        count = counts_by_month.get(month_start, 0)
        labels.append(label)
        counts.append(count)
        rows.append({"label": label, "count": count})

    return {
        "title": f"Monthly Member Registrations (Last {len(window_months)} Months)",
        "chart_type": "line",
        "stacked": False,
        "labels": labels,
        "datasets": [
            {"label": "New Registrations", "data": counts, "color_key": "indigo"},
        ],
        "rows": rows,
        "has_data": any(count > 0 for count in counts),
    }


def get_requests_by_status_chart_data() -> dict[str, object]:
    """Return change request counts grouped across all request statuses."""
    counts_by_status = {
        row["status"]: int(row["count"] or 0)
        for row in ChangeRequest.objects.values("status").annotate(count=Count("id"))
    }

    status_specs = (
        (ChangeRequest.Status.PENDING, "Pending", "amber"),
        (ChangeRequest.Status.APPROVED, "Approved", "emerald"),
        (ChangeRequest.Status.REJECTED, "Rejected", "rose"),
    )

    labels: list[str] = []
    counts: list[int] = []
    color_keys: list[str] = []
    rows: list[dict[str, object]] = []

    for status_value, label, color_key in status_specs:
        count = counts_by_status.get(status_value, 0)
        labels.append(label)
        counts.append(count)
        color_keys.append(color_key)
        rows.append({"label": label, "status": status_value, "count": count})

    return {
        "title": "Change Requests by Status",
        "chart_type": "doughnut",
        "stacked": False,
        "labels": labels,
        "datasets": [
            {"label": "Change Requests", "data": counts, "color_keys": color_keys},
        ],
        "rows": rows,
        "has_data": any(count > 0 for count in counts),
    }


def get_approval_activity_over_time_chart_data(
    *,
    months: int = DEFAULT_CHART_MONTHS,
    reference_date: date | None = None,
) -> dict[str, object]:
    """Return monthly approved vs rejected decision counts over the last N months."""
    window_months = _build_month_window(months, reference_date=reference_date)
    start_dt = _month_start_datetime(window_months[0])
    end_dt = _month_start_datetime(_shift_month_start(window_months[-1], 1))
    tz = timezone.get_current_timezone() if settings.USE_TZ else None

    aggregated = (
        ApprovalAction.objects.filter(acted_at__gte=start_dt, acted_at__lt=end_dt)
        .annotate(month=TruncMonth("acted_at", tzinfo=tz))
        .values("month", "decision")
        .annotate(count=Count("id"))
        .order_by("month")
    )

    counts_by_bucket: dict[tuple[date, str], int] = {}
    for entry in aggregated:
        bucket = _normalize_month_bucket(entry["month"])
        if bucket is not None:
            key = (bucket, entry["decision"])
            counts_by_bucket[key] = counts_by_bucket.get(key, 0) + int(entry["count"] or 0)

    labels: list[str] = []
    approved_counts: list[int] = []
    rejected_counts: list[int] = []
    rows: list[dict[str, object]] = []

    for month_start in window_months:
        label = month_start.strftime("%b %Y")
        approved = counts_by_bucket.get((month_start, ApprovalAction.Decision.APPROVED), 0)
        rejected = counts_by_bucket.get((month_start, ApprovalAction.Decision.REJECTED), 0)
        labels.append(label)
        approved_counts.append(approved)
        rejected_counts.append(rejected)
        rows.append(
            {
                "label": label,
                "approved": approved,
                "rejected": rejected,
                "total": approved + rejected,
            }
        )

    return {
        "title": f"Approval Activity Over Time (Last {len(window_months)} Months)",
        "chart_type": "bar",
        "stacked": False,
        "labels": labels,
        "datasets": [
            {"label": "Approved", "data": approved_counts, "color_key": "emerald"},
            {"label": "Rejected", "data": rejected_counts, "color_key": "rose"},
        ],
        "rows": rows,
        "has_data": any(row["total"] > 0 for row in rows),
    }
