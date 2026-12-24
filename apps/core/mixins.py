"""Shared view mixins for HTMX partial rendering, pagination, and toast responses."""

import json

from django.http import HttpResponse


class SafePaginateMixin:
    """Fall back to a valid page instead of raising 404 on invalid page numbers."""

    def paginate_queryset(self, queryset, page_size: int) -> tuple:
        """Use Paginator.get_page so non-numeric or out-of-range pages never 404."""
        paginator = self.get_paginator(
            queryset,
            page_size,
            orphans=self.get_paginate_orphans(),
            allow_empty_first_page=self.get_allow_empty(),
        )
        page = paginator.get_page(self.request.GET.get(self.page_kwarg))
        return (paginator, page, page.object_list, page.has_other_pages())


class HtmxResponseMixin:
    """Switch templates on HTMX requests and attach toast triggers."""

    partial_template_name: str | None = None

    def is_htmx(self) -> bool:
        """Return True when the incoming request was initiated by HTMX."""
        return self.request.headers.get("HX-Request") == "true"

    def get_template_names(self) -> list[str]:
        """Return the partial template for HTMX requests when configured."""
        if self.partial_template_name and self.is_htmx():
            return [self.partial_template_name]
        return super().get_template_names()

    def add_toast(
        self,
        response: HttpResponse,
        message: str,
        level: str = "info",
    ) -> HttpResponse:
        """Attach or merge a showToast payload into the HX-Trigger header."""
        existing = response.headers.get("HX-Trigger", "")
        payload: dict[str, object] = {}
        if existing:
            try:
                parsed = json.loads(existing)
                if isinstance(parsed, dict):
                    payload = parsed
            except json.JSONDecodeError:
                payload = {existing: True}
        payload["showToast"] = {"message": message, "level": level}
        response.headers["HX-Trigger"] = json.dumps(payload)
        return response
