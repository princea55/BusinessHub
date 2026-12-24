"""Read-only query selectors and safe serializers for staff location views."""

from django.db.models import Count, Q, QuerySet
from django.urls import reverse

from .models import Location

MAX_MAP_MARKERS = 500


def get_filtered_locations_queryset(
    *,
    search: str = "",
    location_type: str = "",
    status: str = "",
) -> QuerySet[Location]:
    """Return Location records filtered by search query, type, and status."""
    queryset = Location.objects.all()

    cleaned_search = (search or "").strip()
    if cleaned_search:
        queryset = queryset.filter(
            Q(name__icontains=cleaned_search)
            | Q(code__icontains=cleaned_search)
            | Q(city__icontains=cleaned_search)
            | Q(region__icontains=cleaned_search)
            | Q(country__icontains=cleaned_search)
        )

    cleaned_type = (location_type or "").strip().lower()
    if cleaned_type in Location.LocationType.values:
        queryset = queryset.filter(location_type=cleaned_type)

    cleaned_status = (status or "").strip().lower()
    if cleaned_status in Location.Status.values:
        queryset = queryset.filter(status=cleaned_status)

    return queryset.order_by("location_type", "name", "code")


def serialize_location_marker(location: Location) -> dict[str, object]:
    """Serialize a Location for Leaflet markers while stripping private member fields."""
    is_office = location.is_office
    return {
        "id": location.pk,
        "code": location.code,
        "name": location.name,
        "location_type": location.location_type,
        "location_type_display": location.get_location_type_display(),
        "status": location.status,
        "status_display": location.get_status_display(),
        "latitude": float(location.latitude),
        "longitude": float(location.longitude),
        "city": location.city,
        "region": location.region,
        "country": location.country,
        "area_summary": location.area_summary,
        "address_display": location.display_address,
        "contact_phone": location.contact_phone if is_office else "",
        "contact_email": location.contact_email if is_office else "",
        "operating_hours": location.operating_hours if is_office else "",
        "notes": location.notes,
        "detail_url": reverse("locations:detail", kwargs={"pk": location.pk}),
    }


def get_locations_summary_counts(queryset: QuerySet[Location]) -> dict[str, int]:
    """Return aggregate total, type, and status counts for the given queryset."""
    return queryset.aggregate(
        total=Count("id"),
        office=Count("id", filter=Q(location_type=Location.LocationType.OFFICE)),
        member_location=Count(
            "id",
            filter=Q(location_type=Location.LocationType.MEMBER_LOCATION),
        ),
        active=Count("id", filter=Q(status=Location.Status.ACTIVE)),
        inactive=Count("id", filter=Q(status=Location.Status.INACTIVE)),
    )


def get_locations_map_payload(
    *,
    search: str = "",
    location_type: str = "",
    status: str = "",
) -> dict[str, object]:
    """Return bounded marker JSON payload and summary counts for the staff map."""
    queryset = get_filtered_locations_queryset(
        search=search,
        location_type=location_type,
        status=status,
    )
    counts = get_locations_summary_counts(queryset)
    locations_list = list(queryset[:MAX_MAP_MARKERS])
    total_count = counts["total"]
    return {
        "count": total_count,
        "displayed_count": len(locations_list),
        "truncated": total_count > len(locations_list),
        "counts": counts,
        "locations": [serialize_location_marker(loc) for loc in locations_list],
    }
