"""Tests for BusinessHub staff-only locations, Leaflet map JSON, privacy, and RBAC."""

from decimal import Decimal

import pytest
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.urls import reverse

from apps.accounts.models import UserProfile
from apps.locations import selectors
from apps.locations.models import Location
from apps.members.models import Member

User = get_user_model()


def _create_user(username: str, email: str, role: str) -> User:
    user = User.objects.create_user(
        username=username,
        email=email,
        password="StrongLocPass123!",
        is_staff=role in {UserProfile.Role.STAFF, UserProfile.Role.ADMIN},
        is_superuser=role == UserProfile.Role.ADMIN,
    )
    user.profile.role = role
    user.profile.save(update_fields=["role", "updated_at"])
    return user


def _create_office(**overrides) -> Location:
    defaults = {
        "code": "OFF-AUS-01",
        "name": "Austin Headquarters",
        "location_type": Location.LocationType.OFFICE,
        "status": Location.Status.ACTIVE,
        "latitude": Decimal("30.267153"),
        "longitude": Decimal("-97.743057"),
        "street_address": "500 Congress Ave",
        "city": "Austin",
        "region": "TX",
        "postal_code": "78701",
        "country": "United States",
        "contact_phone": "+1-512-555-0100",
        "contact_email": "austin@businesshub.local",
        "operating_hours": "Mon-Fri 08:30-17:30",
        "notes": "Main regional operations office.",
    }
    defaults.update(overrides)
    return Location.objects.create(**defaults)


def _create_member_area(**overrides) -> Location:
    defaults = {
        "code": "MEM-AUS-N1",
        "name": "Austin North Service Area",
        "location_type": Location.LocationType.MEMBER_LOCATION,
        "status": Location.Status.ACTIVE,
        "latitude": Decimal("30.391000"),
        "longitude": Decimal("-97.721000"),
        "city": "Austin",
        "region": "TX",
        "country": "United States",
        "notes": "Anonymized cluster representing northern service area.",
    }
    defaults.update(overrides)
    return Location.objects.create(**defaults)


@pytest.mark.django_db
def test_locations_endpoints_enforce_staff_rbac(client):
    """Anonymous users redirect to login, members receive 403, and staff/admin receive 200."""
    office = _create_office()
    member_user = _create_user("loc_member", "loc_member@example.com", UserProfile.Role.MEMBER)
    staff_user = _create_user("loc_staff", "loc_staff@example.com", UserProfile.Role.STAFF)
    admin_user = _create_user("loc_admin", "loc_admin@example.com", UserProfile.Role.ADMIN)

    protected_urls = [
        reverse("locations:index"),
        reverse("locations:markers_json"),
        reverse("locations:detail", kwargs={"pk": office.pk}),
    ]

    for url in protected_urls:
        anon_res = client.get(url)
        assert anon_res.status_code == 302
        assert reverse("accounts:login") in anon_res.url

    client.force_login(member_user)
    for url in protected_urls:
        assert client.get(url).status_code == 403

    for privileged_user in (staff_user, admin_user):
        client.force_login(privileged_user)
        for url in protected_urls:
            assert client.get(url).status_code == 200

    assert client.post(reverse("locations:markers_json")).status_code == 405


@pytest.mark.django_db
def test_location_model_validates_coordinates_and_member_anonymity():
    """Coordinates validate bounds and member locations reject private street/contact fields."""
    bad_lat = Location(
        code="BAD-LAT",
        name="Invalid Latitude",
        location_type=Location.LocationType.OFFICE,
        latitude=Decimal("95.000000"),
        longitude=Decimal("-97.000000"),
        city="Austin",
    )
    with pytest.raises(ValidationError) as lat_exc:
        bad_lat.full_clean()
    assert "latitude" in lat_exc.value.message_dict

    bad_lng = Location(
        code="BAD-LNG",
        name="Invalid Longitude",
        location_type=Location.LocationType.OFFICE,
        latitude=Decimal("30.000000"),
        longitude=Decimal("-185.000000"),
        city="Austin",
    )
    with pytest.raises(ValidationError) as lng_exc:
        bad_lng.full_clean()
    assert "longitude" in lng_exc.value.message_dict

    leaky_member_loc = Location(
        code="MEM-LEAK",
        name="Leaky Member Location",
        location_type=Location.LocationType.MEMBER_LOCATION,
        latitude=Decimal("30.250000"),
        longitude=Decimal("-97.750000"),
        street_address="742 Evergreen Terrace",
        contact_phone="555-0199",
        contact_email="private@example.com",
        city="Austin",
        region="TX",
    )
    with pytest.raises(ValidationError) as priv_exc:
        leaky_member_loc.full_clean()
    assert "street_address" in priv_exc.value.message_dict
    assert "contact_phone" in priv_exc.value.message_dict
    assert "contact_email" in priv_exc.value.message_dict


@pytest.mark.django_db
def test_member_private_addresses_never_exposed_in_map_or_json(client):
    """Map HTML and JSON omit private Member addresses and strip member_location PII fields."""
    staff_user = _create_user("priv_staff", "priv_staff@example.com", UserProfile.Role.STAFF)
    Member.objects.create(
        member_id="MEM-9001",
        first_name="Secret",
        last_name="Member",
        email="secret.member@example.com",
        address_line_1="999 Private Home Lane",
        city="Austin",
        state_province="TX",
        postal_code="78704",
    )
    office = _create_office()
    bypass_member_loc = Location.objects.create(
        code="MEM-BYPASS",
        name="South Austin Service Area",
        location_type=Location.LocationType.MEMBER_LOCATION,
        latitude=Decimal("30.210000"),
        longitude=Decimal("-97.780000"),
        street_address="123 Hidden Street",
        postal_code="78745",
        contact_phone="555-9999",
        contact_email="hidden@example.com",
        city="Austin",
        region="TX",
        country="United States",
    )

    client.force_login(staff_user)
    map_res = client.get(reverse("locations:index"))
    assert map_res.status_code == 200
    map_html = map_res.content.decode()
    assert "999 Private Home Lane" not in map_html
    assert "123 Hidden Street" not in map_html
    assert "500 Congress Ave" in map_html

    json_res = client.get(reverse("locations:markers_json"))
    assert json_res.status_code == 200
    payload = json_res.json()
    by_id = {item["id"]: item for item in payload["locations"]}

    assert (
        by_id[office.pk]["address_display"] == "500 Congress Ave, Austin, TX 78701, United States"
    )
    assert by_id[office.pk]["contact_email"] == "austin@businesshub.local"

    member_item = by_id[bypass_member_loc.pk]
    assert member_item["address_display"] == "Austin, TX, United States"
    assert member_item["contact_phone"] == ""
    assert member_item["contact_email"] == ""
    assert member_item["operating_hours"] == ""
    assert "123 Hidden Street" not in str(member_item)
    assert "78745" not in str(member_item)


@pytest.mark.django_db
def test_locations_search_type_status_filtering_and_empty_states(client):
    """JSON and HTML views filter cleanly on search, type, status, and handle invalid inputs."""
    staff_user = _create_user("filter_staff", "filter_staff@example.com", UserProfile.Role.STAFF)
    office_aus = _create_office(code="OFF-AUS", name="Austin HQ", city="Austin", region="TX")
    office_den = _create_office(
        code="OFF-DEN",
        name="Denver Hub",
        status=Location.Status.INACTIVE,
        city="Denver",
        region="CO",
        latitude=Decimal("39.739236"),
        longitude=Decimal("-104.990251"),
    )
    area_sea = _create_member_area(
        code="MEM-SEA",
        name="Seattle Member Hub",
        city="Seattle",
        region="WA",
        latitude=Decimal("47.606210"),
        longitude=Decimal("-122.332071"),
    )

    client.force_login(staff_user)

    res_all = client.get(reverse("locations:markers_json"))
    assert res_all.status_code == 200
    all_data = res_all.json()
    assert all_data["count"] == 3
    assert all_data["counts"] == {
        "total": 3,
        "office": 2,
        "member_location": 1,
        "active": 2,
        "inactive": 1,
    }

    res_office = client.get(reverse("locations:markers_json"), {"type": "OFFICE"})
    assert [item["id"] for item in res_office.json()["locations"]] == [office_aus.pk, office_den.pk]

    res_active_office = client.get(
        reverse("locations:markers_json"),
        {"type": "office", "status": "ACTIVE"},
    )
    assert [item["id"] for item in res_active_office.json()["locations"]] == [office_aus.pk]

    res_search = client.get(reverse("locations:markers_json"), {"q": "  seattle  "})
    assert [item["id"] for item in res_search.json()["locations"]] == [area_sea.pk]

    res_invalid = client.get(
        reverse("locations:markers_json"),
        {"type": "unknown", "status": "bogus", "q": "   "},
    )
    assert res_invalid.status_code == 200
    assert res_invalid.json()["count"] == 3

    res_empty_json = client.get(reverse("locations:markers_json"), {"q": "Atlantis"})
    assert res_empty_json.json()["count"] == 0
    assert res_empty_json.json()["locations"] == []

    res_empty_html = client.get(
        reverse("locations:index"),
        {"q": "Atlantis", "selected": "not-an-int"},
    )
    assert res_empty_html.status_code == 200
    assert "No locations found" in res_empty_html.content.decode()


@pytest.mark.django_db
def test_locations_map_payload_enforces_marker_cap(monkeypatch):
    """Map payload respects MAX_MAP_MARKERS bound and reports truncated flag."""
    _create_office(code="OFF-1", name="Office 1")
    _create_office(code="OFF-2", name="Office 2")
    _create_member_area(code="MEM-3", name="Member Area 3")

    monkeypatch.setattr(selectors, "MAX_MAP_MARKERS", 2)
    payload = selectors.get_locations_map_payload()
    assert payload["count"] == 3
    assert payload["displayed_count"] == 2
    assert payload["truncated"] is True
    assert len(payload["locations"]) == 2


@pytest.mark.django_db
def test_locations_template_accessibility_xss_escaping_and_detail_htmx(client):
    """Map and detail views render Leaflet assets, landmarks, nav link, and escaped text."""
    staff_user = _create_user("a11y_staff", "a11y_staff@example.com", UserProfile.Role.STAFF)
    xss_office = _create_office(
        code="OFF-XSS",
        name="<script>alert(1)</script> Office",
        notes="<b>Safe notes</b>",
    )

    client.force_login(staff_user)
    map_res = client.get(reverse("locations:index"), {"selected": str(xss_office.pk)})
    assert map_res.status_code == 200
    assert map_res.headers.get("Referrer-Policy") == "strict-origin-when-cross-origin"
    html = map_res.content.decode()

    assert "vendor/leaflet/leaflet.css" in html
    assert "vendor/leaflet/leaflet.js" in html
    assert "js/locations_map.js" in html
    assert 'aria-current="page"' in html
    assert "Skip interactive map and jump to accessible locations table" in html
    assert '<caption class="sr-only">' in html
    assert "<script>alert(1)</script>" not in html
    assert "&lt;script&gt;alert(1)&lt;/script&gt; Office" in html

    detail_full = client.get(reverse("locations:detail", kwargs={"pk": xss_office.pk}))
    assert detail_full.status_code == 200
    assert "Back to Locations Map" in detail_full.content.decode()

    detail_partial = client.get(
        reverse("locations:detail", kwargs={"pk": xss_office.pk}),
        HTTP_HX_REQUEST="true",
    )
    assert detail_partial.status_code == 200
    partial_html = detail_partial.content.decode()
    assert "Back to Locations Map" not in partial_html
    assert "data-location-detail-panel" in partial_html
