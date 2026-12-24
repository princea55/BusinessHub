"""Smoke and unit tests for the core foundation, layouts, and components."""

import json
from types import SimpleNamespace
from unittest.mock import patch

import pytest
from django import forms
from django.core.paginator import Paginator
from django.db import DatabaseError
from django.http import HttpResponse
from django.template.loader import render_to_string
from django.test import RequestFactory
from django.urls import reverse
from django.views.generic import ListView, TemplateView

from apps.core.mixins import HtmxResponseMixin, SafePaginateMixin
from apps.core.models import TimeStampedModel
from apps.core.templatetags.core_tags import button_classes, is_nav_active, status_meta
from apps.core.utils import encode_query_params


class _SampleForm(forms.Form):
    email = forms.EmailField(
        label="Email address",
        help_text="Enter your business email.",
    )
    agree = forms.BooleanField(label="Accept terms")


class _SampleHtmxView(HtmxResponseMixin, TemplateView):
    template_name = "layouts/public.html"
    partial_template_name = "components/empty_state.html"


@pytest.mark.django_db
def test_healthcheck_returns_ok(client):
    """Healthcheck returns 200 JSON when the database probe succeeds."""
    response = client.get(reverse("core:healthcheck"))

    assert response.status_code == 200
    assert response.json() == {"status": "ok", "database": "ok"}


def test_healthcheck_rejects_post(client):
    """Healthcheck only accepts GET requests."""
    response = client.post(reverse("core:healthcheck"))

    assert response.status_code == 405


def test_healthcheck_returns_503_when_database_fails(client):
    """Healthcheck returns 503 JSON without leaking internal error details."""
    with patch("apps.core.views.connection.cursor", side_effect=DatabaseError("db down")):
        response = client.get(reverse("core:healthcheck"))

    assert response.status_code == 503
    assert response.json() == {"status": "error", "database": "unavailable"}


def test_timestamped_model_is_abstract():
    """TimeStampedModel stays abstract so core adds no premature migrations."""
    assert TimeStampedModel._meta.abstract is True
    field_names = {field.name for field in TimeStampedModel._meta.fields}
    assert {"created_at", "updated_at"}.issubset(field_names)


def test_htmx_response_mixin_switches_templates():
    """HtmxResponseMixin serves partial template only for HX-Request headers."""
    factory = RequestFactory()

    standard_view = _SampleHtmxView()
    standard_view.request = factory.get("/")
    assert standard_view.get_template_names() == ["layouts/public.html"]

    htmx_view = _SampleHtmxView()
    htmx_view.request = factory.get("/", HTTP_HX_REQUEST="true")
    assert htmx_view.get_template_names() == ["components/empty_state.html"]


def test_htmx_add_toast_merges_existing_triggers():
    """add_toast preserves existing HX-Trigger entries when adding showToast."""
    view = _SampleHtmxView()

    response_json = HttpResponse()
    response_json.headers["HX-Trigger"] = json.dumps({"refreshList": True})
    view.add_toast(response_json, "Saved", level="success")
    assert json.loads(response_json.headers["HX-Trigger"]) == {
        "refreshList": True,
        "showToast": {"message": "Saved", "level": "success"},
    }

    response_plain = HttpResponse()
    response_plain.headers["HX-Trigger"] = "refreshList"
    view.add_toast(response_plain, "Updated")
    assert json.loads(response_plain.headers["HX-Trigger"]) == {
        "refreshList": True,
        "showToast": {"message": "Updated", "level": "info"},
    }


def test_is_nav_active_checks_resolver_match():
    """is_nav_active matches comma-separated URL names against resolver_match."""
    request = SimpleNamespace(resolver_match=SimpleNamespace(view_name="core:healthcheck"))
    assert is_nav_active({"request": request}, "staff:list, core:healthcheck") is True
    assert is_nav_active({"request": request}, "staff:list") is False
    assert is_nav_active({}, "core:healthcheck") is False


def test_status_meta_returns_icon_label_and_fallback():
    """status_meta always provides text label and icon name alongside styling."""
    active = status_meta("active")
    assert active["label"] == "Active"
    assert active["icon"] == "check-circle"

    fallback = status_meta("under_review")
    assert fallback["label"] == "Under Review"
    assert fallback["icon"] == "dot"


@pytest.mark.parametrize(
    ("template_name", "expected_marker"),
    [
        ("layouts/staff.html", "BusinessHub Staff"),
        ("layouts/member.html", "BusinessHub Member"),
        ("layouts/public.html", "Enterprise Business Management"),
    ],
)
def test_base_layouts_render_without_errors(template_name, expected_marker):
    """All three base layouts render accessible shells and shared assets."""
    request = RequestFactory().get("/")
    html = render_to_string(template_name, request=request)

    assert expected_marker in html
    assert 'href="#main-content"' in html
    assert 'id="main-content"' in html
    assert "htmx.min.js" in html
    assert "alpine.min.js" in html
    assert "output.css" in html
    assert "/health/" not in html
    assert "System Status" not in html
    assert "Service Status" not in html


def test_components_render_with_accessibility_attributes():
    """Reusable UI partials render accessible semantics and inline validation."""
    invalid_form = _SampleForm(data={"email": "not-an-email"})
    assert invalid_form.is_valid() is False

    email_field_html = render_to_string(
        "components/form_field.html",
        {"field": invalid_form["email"]},
    )
    assert 'aria-invalid="true"' in email_field_html
    assert 'role="alert"' in email_field_html
    assert f'for="{invalid_form["email"].id_for_label}"' in email_field_html

    checkbox_html = render_to_string(
        "components/form_field.html",
        {"field": invalid_form["agree"]},
    )
    assert 'type="checkbox"' in checkbox_html

    badge_html = render_to_string("components/status_badge.html", {"status": "pending"})
    assert "<svg" in badge_html
    assert "Pending" in badge_html

    card_html = render_to_string(
        "components/card.html",
        {
            "title": "Overview",
            "subtitle": "Current metrics",
            "body": "Active workspace",
            "action_url": "/health/",
            "action_label": "Inspect",
        },
    )
    assert "Overview" in card_html
    assert "Inspect" in card_html

    button_html = render_to_string(
        "components/button.html",
        {"label": "Delete", "variant": "danger"},
    )
    assert "Delete" in button_html
    assert "bg-rose-600" in button_html

    for variant, expected_class in (
        ("primary", "bg-indigo-600"),
        ("secondary", "border-slate-300"),
        ("danger", "bg-rose-600"),
        ("ghost", "bg-transparent"),
        ("unknown", "bg-indigo-600"),
    ):
        assert expected_class in button_classes(variant)
        rendered = render_to_string(
            "components/button.html",
            {"label": variant.title(), "variant": variant},
        )
        assert expected_class in rendered

    link_button_html = render_to_string(
        "components/button.html",
        {"label": "View", "href": "/health/", "variant": "secondary"},
    )
    assert '<a href="/health/"' in link_button_html

    empty_html = render_to_string(
        "components/empty_state.html",
        {"title": "Nothing here", "description": "Try adjusting filters."},
    )
    assert "Nothing here" in empty_html

    loading_html = render_to_string(
        "components/loading_indicator.html",
        {"id": "table-spinner", "label": "Refreshing..."},
    )
    assert 'role="status"' in loading_html
    assert "Refreshing..." in loading_html

    modal_html = render_to_string("components/confirm_modal.html")
    assert 'role="dialog"' in modal_html
    assert 'aria-modal="true"' in modal_html
    assert 'x-ref="dialogPanel"' in modal_html
    assert 'x-ref="cancelButton"' in modal_html
    assert 'x-ref="confirmButton"' in modal_html
    assert "trapFocus($event)" in modal_html

    toast_html = render_to_string("components/toast_container.html")
    assert 'aria-live="polite"' in toast_html


def test_encode_query_params_filters_empty_values():
    """encode_query_params omits empty parameters and preserves populated keys."""
    assert encode_query_params({"q": "alex", "status": "", "page": "2"}) == "q=alex&page=2"
    assert encode_query_params({"q": "", "status": ""}) == ""


def test_safe_paginate_mixin_falls_back_on_invalid_page():
    """SafePaginateMixin resolves non-numeric and out-of-range page numbers safely."""

    class _SampleListView(SafePaginateMixin, ListView):
        paginator_class = Paginator

    factory = RequestFactory()
    items = [f"item-{idx}" for idx in range(1, 12)]

    for query, expected_page in [("?page=abc", 1), ("?page=999", 3), ("?page=2", 2)]:
        view = _SampleListView()
        view.request = factory.get(f"/{query}")
        _paginator, page, object_list, has_other = view.paginate_queryset(items, 5)
        assert page.number == expected_page
        assert len(object_list) > 0
        assert has_other is True
