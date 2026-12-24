"""URL routes for staff-only interactive locations map and marker endpoints."""

from django.urls import path

from . import views

app_name = "locations"

urlpatterns = [
    path("", views.LocationsMapView.as_view(), name="index"),
    path("markers/", views.LocationsMarkersJsonView.as_view(), name="markers_json"),
    path("<int:pk>/", views.LocationDetailView.as_view(), name="detail"),
]
