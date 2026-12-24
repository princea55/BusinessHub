"""Read-only selectors for Wagtail public navigation and site branding."""

from urllib.parse import urlsplit

from django.db import DatabaseError
from django.http import HttpRequest
from wagtail.models import Site

from .models import NavigationMenu, WebsiteSettings

DEFAULT_BRAND_NAME = "BusinessHub"
DEFAULT_FOOTER_TAGLINE = "Enterprise Business Management & Member Portal"


def _is_url_active(current_path: str, target_url: str) -> bool:
    """Return True when the current request path matches the navigation target."""
    if not current_path or not target_url:
        return False
    target_path = urlsplit(target_url).path
    if not target_path:
        return False
    if target_path == "/":
        return current_path == "/"
    normalized_target = target_path.rstrip("/")
    normalized_current = current_path.rstrip("/")
    return normalized_current == normalized_target or current_path.startswith(
        f"{normalized_target}/"
    )


def _serialize_menu_items(
    menu: NavigationMenu | None,
    *,
    request: HttpRequest | None,
    current_path: str,
) -> list[dict[str, object]]:
    """Convert a NavigationMenu snippet into render-ready link dictionaries."""
    if menu is None:
        return []
    items: list[dict[str, object]] = []
    for item in menu.items.select_related("link_page").all():
        url = item.resolve_url(request=request)
        label = item.resolve_label()
        if not url or not label:
            continue
        items.append(
            {
                "label": label,
                "url": url,
                "open_in_new_tab": item.open_in_new_tab,
                "is_active": _is_url_active(current_path, url),
            }
        )
    return items


def _serialize_menu_pages(
    site: Site,
    *,
    request: HttpRequest | None,
    current_path: str,
) -> list[dict[str, object]]:
    """Build top-level navigation links from pages with show_in_menus enabled."""
    if not site.root_page_id:
        return []
    root_page = site.root_page
    pages = []
    if root_page.live and root_page.show_in_menus:
        pages.append(root_page)
    pages.extend(root_page.get_children().live().in_menu())

    items: list[dict[str, object]] = []
    for page in pages:
        url = page.get_url(request=request) or ""
        if not url:
            continue
        items.append(
            {
                "label": page.title,
                "url": url,
                "open_in_new_tab": False,
                "is_active": _is_url_active(current_path, url),
            }
        )
    return items


def get_public_site_context(request: HttpRequest | None = None) -> dict[str, object]:
    """Return branding and header/footer navigation with a safe no-DB fallback."""
    current_path = getattr(request, "path", "") if request is not None else ""
    home_item = {
        "label": "Home",
        "url": "/",
        "open_in_new_tab": False,
        "is_active": _is_url_active(current_path, "/"),
    }
    fallback = {
        "brand_name": DEFAULT_BRAND_NAME,
        "footer_tagline": DEFAULT_FOOTER_TAGLINE,
        "header_items": [home_item],
        "footer_items": [],
    }

    try:
        site = Site.find_for_request(request) if request is not None else None
        if site is None:
            site = Site.objects.filter(is_default_site=True).select_related("root_page").first()
        if site is None:
            return fallback

        site_settings = (
            WebsiteSettings.objects.select_related("header_menu", "footer_menu")
            .filter(site=site)
            .first()
        )
        brand_name = (
            (site_settings.brand_name or "").strip() if site_settings else ""
        ) or DEFAULT_BRAND_NAME
        footer_tagline = (
            (site_settings.footer_tagline or "").strip() if site_settings else ""
        ) or DEFAULT_FOOTER_TAGLINE

        header_items = _serialize_menu_items(
            site_settings.header_menu if site_settings else None,
            request=request,
            current_path=current_path,
        )
        if not header_items:
            header_items = _serialize_menu_pages(
                site,
                request=request,
                current_path=current_path,
            )
        if not header_items:
            header_items = [home_item]

        footer_items = _serialize_menu_items(
            site_settings.footer_menu if site_settings else None,
            request=request,
            current_path=current_path,
        )

        return {
            "brand_name": brand_name,
            "footer_tagline": footer_tagline,
            "header_items": header_items,
            "footer_items": footer_items,
        }
    except (DatabaseError, RuntimeError, Site.DoesNotExist):
        return fallback
