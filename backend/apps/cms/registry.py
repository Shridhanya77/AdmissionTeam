"""Fixed AdmissionTeam defaults and character limits.

These values are application code. Administrators can edit content and design
overrides, but they cannot change the limits or replace the stored originals.
"""

NAV_LABEL_MAX = 40

BRAND_DEFAULTS = {
    "brand_name": "AdmissionTeam",
    "brand_tagline": "",
    "brand_description": "",
    "logo_alt": "AdmissionTeam",
    "primary_color": "#173F35",
    "secondary_color": "#A67C26",
    "accent_color": "#C6A15B",
    "background_color": "#FFFFFF",
    "text_color": "#173F35",
    "button_radius": "12px",
    "font_family": "manrope",
}

BRAND_COLORS = (
    "primary_color",
    "secondary_color",
    "accent_color",
    "background_color",
    "text_color",
)

BRAND_FONTS = ("manrope", "playfair", "dm-sans")

BRAND_IMAGES = (
    "logo",
    "header_logo",
    "footer_logo",
    "mobile_logo",
    "dark_logo",
    "light_logo",
    "favicon",
    "sharing_image",
    "placeholder_image",
    "apple_touch_icon",
    "og_image",
    "hero_image",
)

CONTENT_REGISTRY = {
    "homepage-heading": {
        "label": "Homepage hero heading",
        "group": "homepage",
        "default": "Find the Right School or College for a Brighter Future",
        "max_chars": 70,
    },
    "homepage-lead": {
        "label": "Homepage hero description",
        "group": "homepage",
        "default": "Explore top Boarding Schools, Management Colleges and Engineering Colleges across India.",
        "max_chars": 140,
    },
    "homepage-search-placeholder": {
        "label": "Homepage search placeholder",
        "group": "homepage",
        "default": "Search by State, City or Institution Name...",
        "max_chars": 80,
    },
    "homepage-search-button": {
        "label": "Homepage search button",
        "group": "homepage",
        "default": "Search",
        "max_chars": 25,
    },
    "homepage-faq-description": {
        "label": "Homepage FAQ description",
        "group": "homepage",
        "default": "Answers about boarding schools, engineering colleges, management colleges, and getting started.",
        "max_chars": 180,
    },
    "home-card-boarding-title": {
        "label": "Boarding schools card title",
        "group": "homepage",
        "default": "Boarding Schools",
        "max_chars": 40,
    },
    "home-card-boarding-line": {
        "label": "Boarding schools card description",
        "group": "homepage",
        "default": "Nurturing excellence, building character",
        "max_chars": 80,
    },
    "home-card-boarding-cta": {
        "label": "Boarding schools card button",
        "group": "homepage",
        "default": "Explore schools",
        "max_chars": 25,
    },
    "home-card-management-title": {
        "label": "Management colleges card title",
        "group": "homepage",
        "default": "Management Colleges",
        "max_chars": 40,
    },
    "home-card-management-line": {
        "label": "Management colleges card description",
        "group": "homepage",
        "default": "Shape your career with the best",
        "max_chars": 80,
    },
    "home-card-management-cta": {
        "label": "Management colleges card button",
        "group": "homepage",
        "default": "Explore colleges",
        "max_chars": 25,
    },
    "home-card-engineering-title": {
        "label": "Engineering colleges card title",
        "group": "homepage",
        "default": "Engineering Colleges",
        "max_chars": 40,
    },
    "home-card-engineering-line": {
        "label": "Engineering colleges card description",
        "group": "homepage",
        "default": "Innovate, learn, and excel",
        "max_chars": 80,
    },
    "home-card-engineering-cta": {
        "label": "Engineering colleges card button",
        "group": "homepage",
        "default": "Explore colleges",
        "max_chars": 25,
    },
    "explore-by-city": {
        "label": "Explore by City",
        "group": "homepage",
        "default": "Explore by City",
        "max_chars": 40,
    },
    "boarding-schools-heading": {
        "label": "Boarding schools heading",
        "group": "category",
        "default": "Explore Boarding Schools",
        "max_chars": 55,
    },
    "day-schools-heading": {
        "label": "Day schools heading",
        "group": "category",
        "default": "Find the Right School for Your Child",
        "max_chars": 55,
    },
    "engineering-heading": {
        "label": "Engineering colleges heading",
        "group": "category",
        "default": "Discover Engineering Colleges",
        "max_chars": 55,
    },
    "management-heading": {
        "label": "Management colleges heading",
        "group": "category",
        "default": "Find the Right Management College",
        "max_chars": 55,
    },
    "city-college-kicker": {
        "label": "City colleges kicker",
        "group": "locations",
        "default": "Explore by city",
        "max_chars": 40,
    },
    "city-college-heading": {
        "label": "City colleges heading",
        "group": "locations",
        "default": "Colleges in this city",
        "max_chars": 80,
    },
    "city-college-description": {
        "label": "City colleges description",
        "group": "locations",
        "default": "Choose an engineering or management directory to browse the local listings.",
        "max_chars": 140,
    },
    "state-schools-kicker": {
        "label": "State school guide kicker",
        "group": "locations",
        "default": "State school guide",
        "max_chars": 40,
    },
    "state-schools-heading": {
        "label": "State schools heading",
        "group": "locations",
        "default": "Popular boarding schools in {state}",
        "max_chars": 100,
    },
    "state-schools-description": {
        "label": "State schools description",
        "group": "locations",
        "default": "Explore popular schools by education board, then browse the full state directory.",
        "max_chars": 140,
    },
    "detail-about-heading": {
        "label": "Institution detail about heading",
        "group": "details",
        "default": "About {name}",
        "max_chars": 60,
    },
    "detail-related-heading": {
        "label": "Institution detail related heading",
        "group": "details",
        "default": "Similar institutions",
        "max_chars": 60,
    },
    "detail-facts-heading": {
        "label": "Institution detail facts heading",
        "group": "details",
        "default": "Quick facts",
        "max_chars": 40,
    },
}

PAGE_GROUPS = {
    "homepage": ["homepage"],
    "listings": ["category"],
    "locations": ["locations", "details"],
}

SECTION_STYLES = {
    "homepage-hero": {
        "label": "Homepage hero",
        "page": "homepage",
    },
}

SECTION_STYLE_FIELDS = (
    "background_color",
    "heading_color",
    "text_color",
    "button_background",
    "button_text",
    "button_hover_background",
    "button_hover_text",
    "overlay_color",
)

LOCKED_CONTENT_FIELDS = ("max_chars", "min_limit", "max_limit", "default_value")


def content_spec(key):
    return CONTENT_REGISTRY.get(key)


def limit_for(key, stored=None):
    spec = CONTENT_REGISTRY.get(key)
    if spec:
        return spec["max_chars"]
    return stored or 80


def limit_message(limit):
    return f"Character limit reached. Maximum allowed: {limit} characters."


def sync_managed_defaults():
    """Create missing managed fields and refresh code-owned defaults.

    Override text is left untouched, including when a default string changes
    in a later release.
    """
    from .models import ContentField, SectionAppearance

    for key, spec in CONTENT_REGISTRY.items():
        ContentField.objects.get_or_create(
            key=key,
            defaults={
                "label": spec["label"],
                "group": spec["group"],
                "default_value": spec["default"],
                "value": spec["default"],
                "max_chars": spec["max_chars"],
                "min_limit": spec["max_chars"],
                "max_limit": spec["max_chars"],
                "status": "published",
            },
        )
        field = ContentField.objects.get(key=key)
        field.save()
    for key, spec in SECTION_STYLES.items():
        SectionAppearance.objects.get_or_create(
            key=key,
            defaults={"label": spec["label"], "page": spec["page"]},
        )
