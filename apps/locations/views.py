"""Staff-only views and JSON endpoints for interactive locations and Leaflet map."""

from django.http import HttpRequest, JsonResponse
from django.urls import reverse
from django.views import View
from django.views.generic import DetailView, TemplateView

from apps.accounts.mixins import StaffRequiredMixin
from apps.core.mixins import HtmxResponseMixin

from .models import Location
from .selectors import (
    MAX_MAP_MARKERS,
    get_filtered_locations_queryset,
    get_locations_map_payload,
    get_locations_summary_counts,
)


class LocationsMapView(StaffRequiredMixin, HtmxResponseMixin, TemplateView):
    """Staff-only interactive OpenStreetMap explorer and accessible locations directory."""

    template_name = "locations/map.html"
    partial_template_name = "locations/partials/location_results_table.html"

    def get_context_data(self, **kwargs) -> dict:
        """Provide filtered locations, summary counts, and initial detail panel target."""
        context = super().get_context_data(**kwargs)
        search_query = self.request.GET.get("q", "").strip()
        raw_type = self.request.GET.get("type", "").strip().lower()
        raw_status = self.request.GET.get("status", "").strip().lower()
        raw_selected = self.request.GET.get("selected", "").strip()

        selected_type = raw_type if raw_type in Location.LocationType.values else ""
        selected_status = raw_status if raw_status in Location.Status.values else ""

        queryset = get_filtered_locations_queryset(
            search=search_query,
            location_type=selected_type,
            status=selected_status,
        )
        counts = get_locations_summary_counts(queryset)
        locations = list(queryset[:MAX_MAP_MARKERS])

        selected_location: Location | None = None
        if raw_selected.isdigit():
            selected_pk = int(raw_selected)
            selected_location = next((loc for loc in locations if loc.pk == selected_pk), None)
        if selected_location is None and locations:
            selected_location = locations[0]

        context.update(
            {
                "locations": locations,
                "selected_location": selected_location,
                "counts": counts,
                "is_truncated": counts["total"] > len(locations),
                "max_map_markers": MAX_MAP_MARKERS,
                "search_query": search_query,
                "selected_type": selected_type,
                "selected_status": selected_status,
                "type_choices": Location.LocationType.choices,
                "status_choices": Location.Status.choices,
                "markers_json_url": reverse("locations:markers_json"),
            }
        )
        return context


class LocationsMarkersJsonView(StaffRequiredMixin, View):
    """GET-only JSON endpoint returning filtered, privacy-safe map markers."""

    http_method_names = ["get", "head", "options"]

    def get(self, request: HttpRequest, *args, **kwargs) -> JsonResponse:
        """Return filtered locations and counts as JSON for Leaflet.js."""
        payload = get_locations_map_payload(
            search=request.GET.get("q", ""),
            location_type=request.GET.get("type", ""),
            status=request.GET.get("status", ""),
        )
        return JsonResponse(payload)


class LocationDetailView(StaffRequiredMixin, HtmxResponseMixin, DetailView):
    """Staff-only location detail view supporting HTMX detail panel and full-page fallback."""

    model = Location
    template_name = "locations/location_detail.html"
    partial_template_name = "locations/partials/location_detail_panel.html"
    context_object_name = "location"
