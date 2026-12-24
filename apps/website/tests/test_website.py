"""Tests for Wagtail CMS configuration, public pages, navigation, SEO, and contact form."""

import pytest
from django.core.exceptions import ValidationError
from django.template.loader import render_to_string
from django.test import RequestFactory
from django.urls import resolve, reverse
from wagtail.contrib.forms.models import FormSubmission
from wagtail.images import get_image_model
from wagtail.images.tests.utils import get_test_image_file
from wagtail.models import Page, Site

from apps.website.models import (
    AboutPage,
    ContactFormField,
    ContactPage,
    FAQPage,
    HomePage,
    NavigationMenu,
    NavigationMenuItem,
    ServicesPage,
    WebsiteSettings,
)
from apps.website.selectors import get_public_site_context

Image = get_image_model()


def _create_test_image(title: str = "Hero Banner") -> Image:
    return Image.objects.create(title=title, file=get_test_image_file(filename="banner.png"))


def _build_site_tree(image: Image | None = None) -> dict[str, Page]:
    root = Page.get_first_root_node()
    default_site = Site.objects.filter(is_default_site=True).first()

    home = HomePage(
        title="Home",
        slug="businesshub-home",
        seo_title="BusinessHub | Operations Platform",
        search_description="Manage staff, members, and requests with BusinessHub.",
        hero_eyebrow="Enterprise Platform",
        hero_title="Unified Operations & Member Portal",
        hero_subtitle="Everything your team and members need in one accessible workspace.",
        hero_image=image,
        hero_image_alt="Team workspace overview",
        hero_primary_cta_label="Register as a Member",
        hero_primary_cta_url="/portal/register/",
        hero_secondary_cta_label="Sign in",
        hero_secondary_cta_url="/accounts/login/",
        show_in_menus=True,
        body=[
            (
                "section_heading",
                {
                    "eyebrow": "Capabilities",
                    "heading": "Built for modern teams",
                    "subheading": "Streamlined workflows across portals.",
                    "alignment": "center",
                },
            ),
            (
                "feature_grid",
                {
                    "heading": "Core Modules",
                    "subheading": "Integrated from day one.",
                    "items": [
                        {
                            "icon": "users",
                            "title": "Member Portal",
                            "description": "Self-service member records and change requests.",
                            "link_label": "Sign in",
                            "link_url": "/accounts/login/",
                        }
                    ],
                },
            ),
            (
                "stats_row",
                {
                    "heading": "Platform Metrics",
                    "stats": [
                        {"value": "99.9%", "label": "Uptime", "caption": "Verified health"},
                    ],
                },
            ),
            (
                "testimonial",
                {
                    "quote": "BusinessHub cut request turnaround in half.",
                    "author_name": "Jordan Lee",
                    "author_role": "Operations Lead",
                    "organization": "Northwind",
                },
            ),
            (
                "cta_banner",
                {
                    "heading": "Ready to get started?",
                    "body": "Join BusinessHub today.",
                    "primary_label": "Create account",
                    "primary_url": "/portal/register/",
                },
            ),
        ],
    )
    root.add_child(instance=home)

    if default_site is not None:
        old_root = default_site.root_page
        default_site.root_page = home
        default_site.save()
        if old_root.pk != home.pk and old_root.depth > 1:
            old_root.delete()
    else:
        Site.objects.create(
            hostname="testserver",
            port=80,
            site_name="BusinessHub",
            root_page=home,
            is_default_site=True,
        )

    about = AboutPage(
        title="About Us",
        slug="about",
        seo_title="About Us · BusinessHub",
        search_description="Learn about the BusinessHub team and mission.",
        intro_heading="About BusinessHub",
        intro_summary="Delivering reliable business management workflows.",
        banner_image=image,
        banner_image_alt="About BusinessHub banner",
        show_in_menus=True,
        body=[
            (
                "rich_text",
                {
                    "heading": "Our Mission",
                    "body": "<p>We connect internal teams and members securely.</p>",
                },
            )
        ],
    )
    home.add_child(instance=about)

    services = ServicesPage(
        title="Services",
        slug="services",
        intro_heading="Our Services",
        intro_summary="Tools tailored for staff and members.",
        show_in_menus=True,
        body=[
            (
                "services_grid",
                {
                    "heading": "Service Catalog",
                    "subheading": "Modular workflows",
                    "services": [
                        {
                            "title": "Member Onboarding",
                            "category": "Portal",
                            "badge": "Included",
                            "summary": "Fast member registration and verification.",
                            "image": image,
                            "image_alt": "Onboarding service",
                            "cta_label": "Get started",
                            "cta_url": "/portal/register/",
                        }
                    ],
                },
            )
        ],
    )
    home.add_child(instance=services)

    faq = FAQPage(
        title="FAQ",
        slug="faq",
        intro_heading="Frequently Asked Questions",
        intro_summary="Answers to common questions.",
        show_in_menus=True,
        body=[
            (
                "faq_section",
                {
                    "heading": "General Questions",
                    "items": [
                        {
                            "question": "How do members request profile updates?",
                            "answer": (
                                "<p>Sign in to the Member Portal and submit a change request.</p>"
                            ),
                        }
                    ],
                },
            )
        ],
    )
    home.add_child(instance=faq)

    contact = ContactPage(
        title="Contact Us",
        slug="contact",
        intro_heading="Contact Our Team",
        intro_summary="Reach out with questions or partnership requests.",
        show_in_menus=True,
        submit_button_label="Send Inquiry",
        thank_you_title="Thanks for reaching out",
        thank_you_text="<p>We will reply within one business day.</p>",
        from_address="noreply@businesshub.local",
        to_address="support@businesshub.local",
        subject="New BusinessHub Contact Inquiry",
        body=[
            (
                "rich_text",
                {
                    "heading": "Office Hours",
                    "body": "<p>Monday to Friday, 9:00 AM - 5:00 PM.</p>",
                },
            )
        ],
    )
    home.add_child(instance=contact)

    ContactFormField.objects.create(
        page=contact,
        label="Full Name",
        field_type="singleline",
        required=True,
        sort_order=1,
    )
    ContactFormField.objects.create(
        page=contact,
        label="Email Address",
        field_type="email",
        required=True,
        sort_order=2,
    )
    ContactFormField.objects.create(
        page=contact,
        label="Topic",
        field_type="radio",
        choices="General,Support,Membership",
        required=True,
        sort_order=3,
    )
    ContactFormField.objects.create(
        page=contact,
        label="Message",
        field_type="multiline",
        required=True,
        sort_order=4,
    )

    return {
        "home": home,
        "about": about,
        "services": services,
        "faq": faq,
        "contact": contact,
    }


def test_url_routing_keeps_django_admin_and_mounts_wagtail_last():
    """Django Admin stays at /admin/, Wagtail Admin at /cms/, and wagtail_urls last."""
    assert resolve("/admin/").view_name == "admin:index"
    assert resolve("/cms/").view_name == "wagtailadmin_home"
    assert resolve("/health/").view_name == "core:healthcheck"
    assert resolve("/").view_name == "wagtail_serve"


def test_public_navigation_context_falls_back_safely_without_db():
    """layouts/public.html and get_public_site_context work without DB or Site middleware."""
    request = RequestFactory().get("/")
    site_ctx = get_public_site_context(request)

    assert site_ctx["brand_name"] == "BusinessHub"
    assert "Enterprise Business Management" in site_ctx["footer_tagline"]
    assert site_ctx["header_items"][0]["label"] == "Home"
    assert site_ctx["header_items"][0]["url"] == "/"
    assert site_ctx["footer_items"] == []

    html = render_to_string("layouts/public.html", request=request)
    assert "BusinessHub" in html
    assert reverse("core:healthcheck") not in html


@pytest.mark.django_db
def test_default_placeholder_page_renders_fallback_template(client):
    """Default wagtailcore.Page renders templates/wagtailcore/page.html without error."""
    response = client.get("/")
    html = response.content.decode()

    assert response.status_code == 200
    assert "Welcome to your new Wagtail site!" in html
    assert 'href="/cms/"' in html


@pytest.mark.django_db
def test_wagtail_public_pages_render_content_images_and_seo(client, settings, tmp_path):
    """Home, About, Services, FAQ, and Contact pages render content, images, and SEO tags."""
    settings.MEDIA_ROOT = tmp_path
    image = _create_test_image()
    pages = _build_site_tree(image=image)

    home_res = client.get("/")
    home_html = home_res.content.decode()
    assert home_res.status_code == 200
    assert "<title>BusinessHub | Operations Platform</title>" in home_html
    assert (
        '<meta name="description" content="Manage staff, members, and requests with BusinessHub.">'
        in home_html
    )
    assert "Unified Operations &amp; Member Portal" in home_html
    assert 'alt="Team workspace overview"' in home_html
    assert "Built for modern teams" in home_html
    assert "99.9%" in home_html
    assert "Jordan Lee" in home_html

    about_res = client.get("/about/")
    about_html = about_res.content.decode()
    assert about_res.status_code == 200
    assert "<title>About Us · BusinessHub</title>" in about_html
    assert (
        '<meta name="description" content="Learn about the BusinessHub team and mission.">'
        in about_html
    )
    assert 'alt="About BusinessHub banner"' in about_html
    assert "We connect internal teams and members securely." in about_html

    services_res = client.get("/services/")
    services_html = services_res.content.decode()
    assert services_res.status_code == 200
    assert f"<title>{pages['services'].title} · BusinessHub</title>" in services_html
    assert '<meta name="description"' not in services_html
    assert "Member Onboarding" in services_html
    assert 'alt="Onboarding service"' in services_html

    faq_res = client.get("/faq/")
    faq_html = faq_res.content.decode()
    assert faq_res.status_code == 200
    assert "Frequently Asked Questions" in faq_html
    assert "<details" in faq_html
    assert "How do members request profile updates?" in faq_html


@pytest.mark.django_db
def test_navigation_uses_show_in_menus_and_managed_snippet_settings(client, settings, tmp_path):
    """Public header/footer support show_in_menus fallback and NavigationMenu snippets."""
    settings.MEDIA_ROOT = tmp_path
    pages = _build_site_tree()

    response = client.get("/about/")
    html = response.content.decode()
    assert response.status_code == 200
    assert 'href="/about/"' in html
    assert 'aria-current="page"' in html
    assert 'href="/services/"' in html
    assert 'href="/faq/"' in html
    assert 'href="/contact/"' in html

    draft_about = pages["about"]
    draft_about.live = False
    draft_about.save()

    header_menu = NavigationMenu.objects.create(title="Main Header", slug="main-header")
    NavigationMenuItem.objects.create(
        menu=header_menu,
        label="Services",
        link_page=pages["services"],
        sort_order=1,
    )
    NavigationMenuItem.objects.create(
        menu=header_menu,
        label="Hidden Draft",
        link_page=draft_about,
        sort_order=2,
    )
    NavigationMenuItem.objects.create(
        menu=header_menu,
        label="Member Portal",
        link_url="/accounts/login/",
        sort_order=3,
    )

    footer_menu = NavigationMenu.objects.create(title="Footer Links", slug="footer-links")
    NavigationMenuItem.objects.create(
        menu=footer_menu,
        label="FAQ",
        link_page=pages["faq"],
        sort_order=1,
    )

    site = Site.objects.get(is_default_site=True)
    WebsiteSettings.objects.create(
        site=site,
        brand_name="BusinessHub Corp",
        footer_tagline="Trusted Member Operations",
        header_menu=header_menu,
        footer_menu=footer_menu,
    )

    managed_res = client.get("/services/")
    managed_html = managed_res.content.decode()
    assert managed_res.status_code == 200
    assert "BusinessHub Corp" in managed_html
    assert "Trusted Member Operations" in managed_html
    assert "Member Portal" in managed_html
    assert "Hidden Draft" not in managed_html
    assert reverse("core:healthcheck") not in managed_html


@pytest.mark.django_db
def test_navigation_menu_item_validation_rejects_empty_and_unsafe_urls():
    """NavigationMenuItem enforces a valid target and rejects unsafe URL schemes."""
    menu = NavigationMenu.objects.create(title="Test Menu", slug="test-menu")

    missing_target = NavigationMenuItem(menu=menu, label="Nowhere")
    with pytest.raises(ValidationError):
        missing_target.full_clean()

    unsafe_url = NavigationMenuItem(menu=menu, label="Bad", link_url="javascript:alert(1)")
    with pytest.raises(ValidationError):
        unsafe_url.full_clean()

    relative_ok = NavigationMenuItem(menu=menu, label="Register", link_url="/portal/register/")
    relative_ok.full_clean()


@pytest.mark.django_db
def test_contact_page_form_validation_submission_and_email(client, mailoutbox, settings, tmp_path):
    """ContactPage validates inputs, stores FormSubmission, sends email, and renders thank-you."""
    settings.MEDIA_ROOT = tmp_path
    _build_site_tree()

    get_res = client.get("/contact/")
    get_html = get_res.content.decode()
    assert get_res.status_code == 200
    assert "Contact Our Team" in get_html
    assert "Full Name" in get_html
    assert "<fieldset" in get_html
    assert "Office Hours" in get_html

    invalid_res = client.post(
        "/contact/",
        {
            "full_name": "",
            "email_address": "not-an-email",
            "topic": "",
            "message": "",
        },
    )
    invalid_html = invalid_res.content.decode()
    assert invalid_res.status_code == 200
    assert 'role="alert"' in invalid_html
    assert 'aria-invalid="true"' in invalid_html
    assert FormSubmission.objects.count() == 0
    assert len(mailoutbox) == 0

    valid_res = client.post(
        "/contact/",
        {
            "full_name": "Alex Morgan",
            "email_address": "alex@example.com",
            "topic": "Membership",
            "message": "Interested in corporate onboarding.",
        },
    )
    valid_html = valid_res.content.decode()
    assert valid_res.status_code == 200
    assert "Thanks for reaching out" in valid_html
    assert "We will reply within one business day." in valid_html
    assert FormSubmission.objects.count() == 1
    submission = FormSubmission.objects.first()
    assert submission.get_data()["full_name"] == "Alex Morgan"
    assert len(mailoutbox) == 1
    assert mailoutbox[0].to == ["support@businesshub.local"]
    assert "Alex Morgan" in mailoutbox[0].body


@pytest.mark.django_db
def test_contact_page_without_fields_and_blank_to_address_renders_cleanly(client):
    """ContactPage handles zero configured form_fields without errors."""
    root = Page.get_first_root_node()
    home = HomePage(title="Home", slug="home-empty", hero_title="Welcome")
    root.add_child(instance=home)
    site = Site.objects.get(is_default_site=True)
    site.root_page = home
    site.save()

    contact = ContactPage(title="Contact", slug="contact")
    home.add_child(instance=contact)

    res = client.get("/contact/")
    assert res.status_code == 200
    assert "Contact form fields have not been configured" in res.content.decode()
