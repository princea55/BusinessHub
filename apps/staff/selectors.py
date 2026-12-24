"""Read-only query selectors for staff directory and department listings."""

from django.db.models import Count, Q, QuerySet, Value
from django.db.models.functions import Concat

from .models import Department, StaffMember

_SORT_FIELD_MAP: dict[str, tuple[str, ...]] = {
    "name": ("last_name", "first_name", "employee_id"),
    "employee_id": ("employee_id",),
    "department": ("department__name", "last_name", "first_name"),
    "role": ("role", "last_name", "first_name"),
    "status": ("status", "last_name", "first_name"),
    "hire_date": ("hire_date", "last_name", "first_name"),
}


def resolve_sort(sort: str, direction: str) -> tuple[str, str]:
    """Normalize sort column and direction against allowlisted options."""
    cleaned_sort = (sort or "").strip().lower()
    if cleaned_sort not in _SORT_FIELD_MAP:
        cleaned_sort = "name"
    cleaned_dir = "desc" if (direction or "").strip().lower() == "desc" else "asc"
    return cleaned_sort, cleaned_dir


def get_filtered_staff_queryset(
    *,
    search: str = "",
    department_id: str = "",
    status: str = "",
    role: str = "",
    sort: str = "name",
    direction: str = "asc",
) -> QuerySet[StaffMember]:
    """Return staff members filtered by search/criteria and sorted safely."""
    queryset = StaffMember.objects.select_related("department", "user").annotate(
        search_full_name=Concat("first_name", Value(" "), "last_name")
    )

    cleaned_search = (search or "").strip()
    if cleaned_search:
        queryset = queryset.filter(
            Q(first_name__icontains=cleaned_search)
            | Q(last_name__icontains=cleaned_search)
            | Q(search_full_name__icontains=cleaned_search)
            | Q(email__icontains=cleaned_search)
            | Q(employee_id__icontains=cleaned_search)
        )

    cleaned_department = (department_id or "").strip()
    if cleaned_department.isdigit():
        queryset = queryset.filter(department_id=int(cleaned_department))

    cleaned_status = (status or "").strip().lower()
    if cleaned_status in StaffMember.Status.values:
        queryset = queryset.filter(status=cleaned_status)

    cleaned_role = (role or "").strip().lower()
    if cleaned_role in StaffMember.Role.values:
        queryset = queryset.filter(role=cleaned_role)

    sort_key, sort_dir = resolve_sort(sort, direction)
    order_fields = [
        f"-{field}" if sort_dir == "desc" else field for field in _SORT_FIELD_MAP[sort_key]
    ]
    return queryset.order_by(*order_fields)


def get_department_list_queryset(
    *,
    search: str = "",
    status: str = "",
) -> QuerySet[Department]:
    """Return departments annotated with total and active staff counts."""
    queryset = Department.objects.annotate(
        total_staff_count=Count("staff_members", distinct=True),
        active_staff_count=Count(
            "staff_members",
            filter=Q(staff_members__status=StaffMember.Status.ACTIVE),
            distinct=True,
        ),
    )

    cleaned_search = (search or "").strip()
    if cleaned_search:
        queryset = queryset.filter(
            Q(name__icontains=cleaned_search) | Q(code__icontains=cleaned_search)
        )

    cleaned_status = (status or "").strip().lower()
    if cleaned_status == "active":
        queryset = queryset.filter(is_active=True)
    elif cleaned_status == "inactive":
        queryset = queryset.filter(is_active=False)

    return queryset.order_by("name")
