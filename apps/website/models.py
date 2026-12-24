"""Wagtail page models, navigation snippets, and site settings for BusinessHub."""

from django.core.exceptions import ValidationError
from django.db import models
from modelcluster.fields import ParentalKey
from modelcluster.models import ClusterableModel
from wagtail.admin.panels import FieldPanel, FieldRowPanel, InlinePanel, MultiFieldPanel
from wagtail.contrib.forms.models import AbstractEmailForm, AbstractFormField
from wagtail.contrib.settings.models import BaseSiteSetting, register_setting
from wagtail.fields import RichTextField, StreamField
from wagtail.models import Orderable, Page
from wagtail.snippets.models import register_snippet

from .blocks import PublicPageStreamBlock
from .validators import validate_safe_link_url


@register_snippet
class NavigationMenu(ClusterableModel):
    """Reusable Wagtail-managed navigation menu snippet."""

    title = models.CharField(max_length=80)
    slug = models.SlugField(max_length=80, unique=True)

    panels = [
        FieldPanel("title"),
        FieldPanel("slug"),
        InlinePanel("items", label="Menu items"),
    ]

    class Meta:
        ordering = ["title"]
        verbose_name = "Navigation menu"
        verbose_name_plural = "Navigation menus"

    def __str__(self) -> str:
        return self.title


class NavigationMenuItem(Orderable):
    """Ordered link inside a NavigationMenu snippet."""

    menu = ParentalKey(
        NavigationMenu,
        on_delete=models.CASCADE,
        related_name="items",
    )
    label = models.CharField(
        max_length=80,
        blank=True,
        help_text="Defaults to the linked page title when left blank.",
    )
    link_page = models.ForeignKey(
        "wagtailcore.Page",
        null=True,
        blank=True,
        on_delete=models.CASCADE,
        related_name="+",
    )
    link_url = models.CharField(
        max_length=255,
        blank=True,
        validators=[validate_safe_link_url],
        help_text="Optional relative path (e.g. /accounts/login/) or http/https URL.",
    )
    open_in_new_tab = models.BooleanField(default=False)

    panels = [
        FieldPanel("label"),
        FieldPanel("link_page"),
        FieldPanel("link_url"),
        FieldPanel("open_in_new_tab"),
    ]

    def clean(self) -> None:
        """Ensure every navigation item points to a page or safe URL with a label."""
        super().clean()
        cleaned_url = (self.link_url or "").strip()
        if not self.link_page and not cleaned_url:
            raise ValidationError("Select a linked page or provide a link URL.")
        if not (self.label or "").strip() and not self.link_page:
            raise ValidationError({"label": "Provide a label when linking to a custom URL."})

    def resolve_label(self) -> str:
        """Return the configured label or fall back to the linked page title."""
        cleaned = (self.label or "").strip()
        if cleaned:
            return cleaned
        if self.link_page:
            return self.link_page.title
        return ""

    def resolve_url(self, request=None) -> str:
        """Return the live target URL for the linked page or custom URL."""
        if self.link_page:
            if not self.link_page.live:
                return ""
            return self.link_page.get_url(request=request) or ""
        return (self.link_url or "").strip()


@register_setting
class WebsiteSettings(BaseSiteSetting):
    """Per-site public branding and navigation settings managed in Wagtail."""

    brand_name = models.CharField(max_length=80, default="BusinessHub")
    footer_tagline = models.CharField(
        max_length=200,
        default="Enterprise Business Management & Member Portal",
    )
    header_menu = models.ForeignKey(
        NavigationMenu,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="+",
    )
    footer_menu = models.ForeignKey(
        NavigationMenu,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="+",
    )

    panels = [
        MultiFieldPanel(
            [
                FieldPanel("brand_name"),
                FieldPanel("footer_tagline"),
            ],
            heading="Branding",
        ),
        MultiFieldPanel(
            [
                FieldPanel("header_menu"),
                FieldPanel("footer_menu"),
            ],
            heading="Navigation menus",
        ),
    ]

    class Meta:
        verbose_name = "Website settings"


class IntroBannerMixin(models.Model):
    """Abstract fields shared by secondary public pages with an intro banner."""

    intro_heading = models.CharField(max_length=160, blank=True)
    intro_summary = models.TextField(blank=True)
    banner_image = models.ForeignKey(
        "wagtailimages.Image",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="+",
    )
    banner_image_alt = models.CharField(max_length=200, blank=True)

    banner_panels = [
        MultiFieldPanel(
            [
                FieldPanel("intro_heading"),
                FieldPanel("intro_summary"),
                FieldPanel("banner_image"),
                FieldPanel("banner_image_alt"),
            ],
            heading="Header & Banner",
        ),
    ]

    class Meta:
        abstract = True


class HomePage(Page):
    """Primary public landing page for BusinessHub."""

    max_count = 1
    parent_page_types = ["wagtailcore.Page"]
    subpage_types = [
        "website.AboutPage",
        "website.ServicesPage",
        "website.ContactPage",
        "website.FAQPage",
    ]

    hero_eyebrow = models.CharField(max_length=80, blank=True)
    hero_title = models.CharField(max_length=160)
    hero_subtitle = models.TextField(blank=True)
    hero_image = models.ForeignKey(
        "wagtailimages.Image",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="+",
    )
    hero_image_alt = models.CharField(max_length=200, blank=True)
    hero_primary_cta_label = models.CharField(max_length=60, blank=True)
    hero_primary_cta_page = models.ForeignKey(
        "wagtailcore.Page",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="+",
    )
    hero_primary_cta_url = models.CharField(
        max_length=255,
        blank=True,
        validators=[validate_safe_link_url],
    )
    hero_secondary_cta_label = models.CharField(max_length=60, blank=True)
    hero_secondary_cta_page = models.ForeignKey(
        "wagtailcore.Page",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="+",
    )
    hero_secondary_cta_url = models.CharField(
        max_length=255,
        blank=True,
        validators=[validate_safe_link_url],
    )
    body = StreamField(PublicPageStreamBlock(), blank=True, use_json_field=True)

    content_panels = Page.content_panels + [
        MultiFieldPanel(
            [
                FieldPanel("hero_eyebrow"),
                FieldPanel("hero_title"),
                FieldPanel("hero_subtitle"),
                FieldPanel("hero_image"),
                FieldPanel("hero_image_alt"),
                FieldRowPanel(
                    [
                        FieldPanel("hero_primary_cta_label"),
                        FieldPanel("hero_primary_cta_page"),
                        FieldPanel("hero_primary_cta_url"),
                    ]
                ),
                FieldRowPanel(
                    [
                        FieldPanel("hero_secondary_cta_label"),
                        FieldPanel("hero_secondary_cta_page"),
                        FieldPanel("hero_secondary_cta_url"),
                    ]
                ),
            ],
            heading="Hero Section",
        ),
        FieldPanel("body"),
    ]

    class Meta:
        verbose_name = "Home page"


class AboutPage(Page, IntroBannerMixin):
    """Public About Us page managed via Wagtail."""

    parent_page_types = ["website.HomePage"]
    subpage_types = []

    body = StreamField(PublicPageStreamBlock(), blank=True, use_json_field=True)

    content_panels = Page.content_panels + IntroBannerMixin.banner_panels + [FieldPanel("body")]

    class Meta:
        verbose_name = "About page"

    def __str__(self) -> str:
        return self.title


class ServicesPage(Page, IntroBannerMixin):
    """Public Services page managed via Wagtail."""

    parent_page_types = ["website.HomePage"]
    subpage_types = []

    body = StreamField(PublicPageStreamBlock(), blank=True, use_json_field=True)

    content_panels = Page.content_panels + IntroBannerMixin.banner_panels + [FieldPanel("body")]

    class Meta:
        verbose_name = "Services page"

    def __str__(self) -> str:
        return self.title


class FAQPage(Page, IntroBannerMixin):
    """Public Frequently Asked Questions page managed via Wagtail."""

    parent_page_types = ["website.HomePage"]
    subpage_types = []

    body = StreamField(PublicPageStreamBlock(), blank=True, use_json_field=True)

    content_panels = Page.content_panels + IntroBannerMixin.banner_panels + [FieldPanel("body")]

    class Meta:
        verbose_name = "FAQ page"

    def __str__(self) -> str:
        return self.title


class ContactFormField(AbstractFormField):
    """Configurable form field belonging to ContactPage."""

    page = ParentalKey(
        "ContactPage",
        on_delete=models.CASCADE,
        related_name="form_fields",
    )


class ContactPage(AbstractEmailForm, IntroBannerMixin):
    """Public Contact Us page with Wagtail FormBuilder submissions."""

    parent_page_types = ["website.HomePage"]
    subpage_types = []

    body = StreamField(PublicPageStreamBlock(), blank=True, use_json_field=True)
    submit_button_label = models.CharField(max_length=60, default="Send message")
    thank_you_title = models.CharField(
        max_length=160,
        default="Thank you for contacting us",
    )
    thank_you_text = RichTextField(blank=True)

    content_panels = (
        Page.content_panels
        + IntroBannerMixin.banner_panels
        + [
            FieldPanel("body"),
            FieldPanel("submit_button_label"),
            InlinePanel("form_fields", label="Form fields"),
            MultiFieldPanel(
                [
                    FieldPanel("thank_you_title"),
                    FieldPanel("thank_you_text"),
                ],
                heading="Confirmation page",
            ),
            MultiFieldPanel(
                [
                    FieldRowPanel(
                        [
                            FieldPanel("from_address"),
                            FieldPanel("to_address"),
                        ]
                    ),
                    FieldPanel("subject"),
                ],
                heading="Email notifications",
            ),
        ]
    )

    class Meta:
        verbose_name = "Contact page"

    def __str__(self) -> str:
        return self.title
