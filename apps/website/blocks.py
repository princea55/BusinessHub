"""Reusable Wagtail StreamField blocks for public BusinessHub pages."""

from wagtail import blocks
from wagtail.images.blocks import ImageChooserBlock

from .validators import validate_safe_link_url


class SectionHeadingBlock(blocks.StructBlock):
    """Reusable section header with optional eyebrow and subheading."""

    eyebrow = blocks.CharBlock(required=False, max_length=80)
    heading = blocks.CharBlock(required=True, max_length=160)
    subheading = blocks.TextBlock(required=False, max_length=400)
    alignment = blocks.ChoiceBlock(
        choices=[("left", "Left"), ("center", "Center")],
        default="left",
        required=True,
    )

    class Meta:
        icon = "title"
        label = "Section Heading"
        template = "website/blocks/section_heading.html"


class RichTextSectionBlock(blocks.StructBlock):
    """Editable rich-text content block with an optional section heading."""

    heading = blocks.CharBlock(required=False, max_length=160)
    body = blocks.RichTextBlock(
        required=True,
        features=["h2", "h3", "bold", "italic", "link", "ol", "ul"],
    )

    class Meta:
        icon = "doc-full"
        label = "Rich Text Section"
        template = "website/blocks/rich_text.html"


class FeatureItemBlock(blocks.StructBlock):
    """Single feature card item with accessible icon and optional link."""

    icon = blocks.ChoiceBlock(
        choices=[
            ("shield", "Shield"),
            ("users", "Users"),
            ("chart", "Analytics Chart"),
            ("map", "Location Map"),
            ("bolt", "Fast Workflow"),
            ("check", "Verified"),
        ],
        default="shield",
        required=True,
    )
    title = blocks.CharBlock(required=True, max_length=120)
    description = blocks.TextBlock(required=True, max_length=400)
    link_label = blocks.CharBlock(required=False, max_length=60)
    link_page = blocks.PageChooserBlock(required=False)
    link_url = blocks.CharBlock(
        required=False,
        max_length=255,
        validators=[validate_safe_link_url],
    )

    class Meta:
        icon = "pick"
        label = "Feature Item"


class FeatureGridBlock(blocks.StructBlock):
    """Responsive grid of feature cards."""

    heading = blocks.CharBlock(required=False, max_length=160)
    subheading = blocks.TextBlock(required=False, max_length=400)
    items = blocks.ListBlock(FeatureItemBlock(), min_num=1)

    class Meta:
        icon = "grip"
        label = "Feature Grid"
        template = "website/blocks/feature_grid.html"


class ServiceItemBlock(blocks.StructBlock):
    """Single service card with optional image, badge, and link."""

    title = blocks.CharBlock(required=True, max_length=120)
    category = blocks.CharBlock(required=False, max_length=80)
    badge = blocks.CharBlock(required=False, max_length=40)
    summary = blocks.TextBlock(required=True, max_length=500)
    image = ImageChooserBlock(required=False)
    image_alt = blocks.CharBlock(required=False, max_length=200)
    cta_label = blocks.CharBlock(required=False, max_length=60)
    cta_page = blocks.PageChooserBlock(required=False)
    cta_url = blocks.CharBlock(
        required=False,
        max_length=255,
        validators=[validate_safe_link_url],
    )

    class Meta:
        icon = "briefcase"
        label = "Service Item"


class ServicesGridBlock(blocks.StructBlock):
    """Grid of service offerings."""

    heading = blocks.CharBlock(required=False, max_length=160)
    subheading = blocks.TextBlock(required=False, max_length=400)
    services = blocks.ListBlock(ServiceItemBlock(), min_num=1)

    class Meta:
        icon = "list-ul"
        label = "Services Grid"
        template = "website/blocks/services_grid.html"


class StatItemBlock(blocks.StructBlock):
    """Metric highlight tile."""

    value = blocks.CharBlock(required=True, max_length=40)
    label = blocks.CharBlock(required=True, max_length=100)
    caption = blocks.CharBlock(required=False, max_length=160)

    class Meta:
        icon = "sliders"
        label = "Stat Item"


class StatsRowBlock(blocks.StructBlock):
    """Row of key metrics or milestones."""

    heading = blocks.CharBlock(required=False, max_length=160)
    stats = blocks.ListBlock(StatItemBlock(), min_num=1)

    class Meta:
        icon = "table"
        label = "Stats Row"
        template = "website/blocks/stats_row.html"


class ImageBannerBlock(blocks.StructBlock):
    """Full-width editorial banner pairing a Wagtail image with copy and CTA."""

    heading = blocks.CharBlock(required=True, max_length=160)
    body = blocks.TextBlock(required=False, max_length=500)
    image = ImageChooserBlock(required=True)
    image_alt = blocks.CharBlock(required=False, max_length=200)
    cta_label = blocks.CharBlock(required=False, max_length=60)
    cta_page = blocks.PageChooserBlock(required=False)
    cta_url = blocks.CharBlock(
        required=False,
        max_length=255,
        validators=[validate_safe_link_url],
    )

    class Meta:
        icon = "image"
        label = "Image Banner"
        template = "website/blocks/image_banner.html"


class CTABannerBlock(blocks.StructBlock):
    """Call-to-action banner with primary and secondary actions."""

    heading = blocks.CharBlock(required=True, max_length=160)
    body = blocks.TextBlock(required=False, max_length=400)
    primary_label = blocks.CharBlock(required=False, max_length=60)
    primary_page = blocks.PageChooserBlock(required=False)
    primary_url = blocks.CharBlock(
        required=False,
        max_length=255,
        validators=[validate_safe_link_url],
    )
    secondary_label = blocks.CharBlock(required=False, max_length=60)
    secondary_page = blocks.PageChooserBlock(required=False)
    secondary_url = blocks.CharBlock(
        required=False,
        max_length=255,
        validators=[validate_safe_link_url],
    )

    class Meta:
        icon = "redirect"
        label = "CTA Banner"
        template = "website/blocks/cta_banner.html"


class TestimonialBlock(blocks.StructBlock):
    """Customer or member quote block."""

    quote = blocks.TextBlock(required=True, max_length=600)
    author_name = blocks.CharBlock(required=True, max_length=120)
    author_role = blocks.CharBlock(required=False, max_length=120)
    organization = blocks.CharBlock(required=False, max_length=120)

    class Meta:
        icon = "openquote"
        label = "Testimonial"
        template = "website/blocks/testimonial.html"


class FAQItemBlock(blocks.StructBlock):
    """Single question-and-answer entry."""

    question = blocks.CharBlock(required=True, max_length=255)
    answer = blocks.RichTextBlock(
        required=True,
        features=["bold", "italic", "link", "ol", "ul"],
    )

    class Meta:
        icon = "help"
        label = "FAQ Item"


class FAQSectionBlock(blocks.StructBlock):
    """Expandable list of frequently asked questions."""

    heading = blocks.CharBlock(required=False, max_length=160)
    subheading = blocks.TextBlock(required=False, max_length=400)
    items = blocks.ListBlock(FAQItemBlock(), min_num=1)

    class Meta:
        icon = "help"
        label = "FAQ Section"
        template = "website/blocks/faq_section.html"


class PublicPageStreamBlock(blocks.StreamBlock):
    """Shared StreamField block set for public BusinessHub pages."""

    section_heading = SectionHeadingBlock()
    rich_text = RichTextSectionBlock()
    feature_grid = FeatureGridBlock()
    services_grid = ServicesGridBlock()
    stats_row = StatsRowBlock()
    image_banner = ImageBannerBlock()
    cta_banner = CTABannerBlock()
    testimonial = TestimonialBlock()
    faq_section = FAQSectionBlock()
