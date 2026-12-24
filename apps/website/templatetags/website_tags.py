"""Template tags for Wagtail public navigation, branding, and CTA resolution."""

from django import template

from apps.website.selectors import get_public_site_context

register = template.Library()


@register.simple_tag(takes_context=True)
def public_site_context(context: dict) -> dict[str, object]:
    """Return Wagtail public branding and navigation with safe fallbacks."""
    return get_public_site_context(context.get("request"))


@register.simple_tag(takes_context=True)
def resolve_cta_url(context: dict, page=None, url: str = "") -> str:
    """Resolve a live Wagtail Page URL or fall back to a configured link URL."""
    request = context.get("request")
    if page is not None and getattr(page, "live", False):
        return page.get_url(request=request) or ""
    return (url or "").strip()
