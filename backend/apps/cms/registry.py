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
    "school-claim-heading": {
        "label": "School claim section heading",
        "group": "details",
        "default": "Are you the owner or an authorized representative of this school?",
        "max_chars": 120,
    },
    "school-claim-description": {
        "label": "School claim section description",
        "group": "details",
        "default": "Claim your school's profile on AdmissionTeam to manage your institution's information, photographs, admission details and parent enquiries.",
        "max_chars": 220,
    },
    "school-claim-button": {
        "label": "School claim button text",
        "group": "details",
        "default": "Claim Your School",
        "max_chars": 40,
    },
    "school-claim-pending": {
        "label": "School claim pending message",
        "group": "details",
        "default": "Your school's claim application is currently under review. Please contact AdmissionTeam for assistance.",
        "max_chars": 160,
    },
    "school-claim-claimed": {
        "label": "School already claimed message",
        "group": "details",
        "default": "This school has already been claimed by an authorized representative.",
        "max_chars": 120,
    },
    "college-claim-heading": {
        "label": "College claim section heading",
        "group": "details",
        "default": "Are you the owner or an authorized representative of this college?",
        "max_chars": 120,
    },
    "college-claim-description": {
        "label": "College claim section description",
        "group": "details",
        "default": "Claim your college's profile on AdmissionTeam to manage your institution's information, photographs, admission details and student enquiries.",
        "max_chars": 220,
    },
    "college-claim-button": {
        "label": "College claim button text",
        "group": "details",
        "default": "Claim Your College",
        "max_chars": 40,
    },
    "college-claim-pending": {
        "label": "College claim pending message",
        "group": "details",
        "default": "Your college's claim application is currently under review. Please contact AdmissionTeam for assistance.",
        "max_chars": 160,
    },
    "college-claim-claimed": {
        "label": "College already claimed message",
        "group": "details",
        "default": "This college has already been claimed by an authorized representative.",
        "max_chars": 120,
    },
    "homepage-hero-eyebrow": {
        "label": "Homepage hero eyebrow",
        "group": "homepage",
        "default": "Find your next step",
        "max_chars": 40,
    },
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
    "homepage-category-heading": {
        "label": "Homepage category section heading",
        "group": "homepage",
        "default": "Explore schools and colleges",
        "max_chars": 80,
    },
    "homepage-trust-heading": {
        "label": "Homepage trust section heading",
        "group": "homepage",
        "default": "A clearer way to choose",
        "max_chars": 80,
    },
    "homepage-places-kicker": {
        "label": "Homepage cities section eyebrow",
        "group": "homepage",
        "default": "Find your place",
        "max_chars": 40,
    },
    "homepage-places-heading": {
        "label": "Homepage cities section heading",
        "group": "homepage",
        "default": "Explore top cities and states",
        "max_chars": 80,
    },
    "homepage-places-link": {
        "label": "Homepage cities link",
        "group": "homepage",
        "default": "All cities",
        "max_chars": 30,
    },
    "homepage-compare-kicker": {
        "label": "Homepage compare eyebrow",
        "group": "homepage",
        "default": "Compare and shortlist",
        "max_chars": 40,
    },
    "homepage-compare-heading": {
        "label": "Homepage compare heading",
        "group": "homepage",
        "default": "Keep the institutions you are seriously considering.",
        "max_chars": 100,
    },
    "homepage-compare-description": {
        "label": "Homepage compare description",
        "group": "homepage",
        "default": "Add published profiles to a shortlist, then compare the details those records actually contain.",
        "max_chars": 180,
    },
    "homepage-compare-primary-cta": {
        "label": "Homepage compare button",
        "group": "homepage",
        "default": "Compare institutions",
        "max_chars": 40,
    },
    "homepage-compare-secondary-cta": {
        "label": "Homepage shortlist button",
        "group": "homepage",
        "default": "View shortlist",
        "max_chars": 40,
    },
    "homepage-reviews-kicker": {
        "label": "Homepage reviews eyebrow",
        "group": "homepage",
        "default": "Reviews",
        "max_chars": 30,
    },
    "homepage-reviews-heading": {
        "label": "Homepage reviews heading",
        "group": "homepage",
        "default": "What families have published.",
        "max_chars": 80,
    },
    "homepage-faq-kicker": {
        "label": "Homepage FAQ eyebrow",
        "group": "homepage",
        "default": "FAQ",
        "max_chars": 20,
    },
    "homepage-faq-heading": {
        "label": "Homepage FAQ heading",
        "group": "homepage",
        "default": "Questions parents search for",
        "max_chars": 80,
    },
    "homepage-seo-heading": {
        "label": "Homepage guide heading",
        "group": "homepage",
        "default": "How to use AdmissionTeam",
        "max_chars": 80,
    },
    "homepage-seo-intro": {
        "label": "Homepage guide introduction",
        "group": "homepage",
        "default": "AdmissionTeam helps families compare published boarding schools, engineering colleges, and management colleges.",
        "max_chars": 280,
    },
    "homepage-seo-body": {
        "label": "Homepage guide details",
        "group": "homepage",
        "default": "Start with a category, then narrow by state, city, board, or course. Each listing shows institutions that have a published profile, so the results stay tied to the records in the directory. Open a profile for classes or programmes, fees, and contact details, and confirm the latest admission rules with the institution. Guides such as best boarding schools in India and best engineering colleges in Karnataka use the same published records with a more specific filter.",
        "max_chars": 1200,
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
    "about-eyebrow": {
        "label": "About page eyebrow",
        "group": "about",
        "default": "About AdmissionTeam",
        "max_chars": 40,
    },
    "about-heading": {
        "label": "About page heading",
        "group": "about",
        "default": "A clearer way to choose an institution.",
        "max_chars": 70,
    },
    "about-description": {
        "label": "About page description",
        "group": "about",
        "default": "AdmissionTeam brings boarding schools, engineering colleges, and management colleges into one directory, so families can explore published profiles before they enquire.",
        "max_chars": 220,
    },
    "about-cta": {
        "label": "About page button",
        "group": "about",
        "default": "Explore institutions",
        "max_chars": 25,
    },
    "contact-eyebrow": {
        "label": "Contact page eyebrow",
        "group": "contact",
        "default": "GET IN TOUCH",
        "max_chars": 30,
    },
    "contact-heading": {
        "label": "Contact page heading",
        "group": "contact",
        "default": "Contact AdmissionTeam",
        "max_chars": 50,
    },
    "contact-description": {
        "label": "Contact page description",
        "group": "contact",
        "default": "Have questions about colleges or want to list your institution? Select your profile type below and submit your details.",
        "max_chars": 180,
    },
    "counselling-page-heading": {
        "label": "Counselling page heading",
        "group": "counselling",
        "default": "Admission & counselling forms",
        "max_chars": 60,
    },
    "counselling-page-description": {
        "label": "Counselling page description",
        "group": "counselling",
        "default": "Choose admission guidance, course or college selection support, or send an enquiry to a school or college.",
        "max_chars": 180,
    },
    "counselling-school-heading": {
        "label": "Homepage school counselling heading",
        "group": "counselling",
        "default": "Find a clear next step for school.",
        "max_chars": 60,
    },
    "counselling-college-heading": {
        "label": "Homepage college counselling heading",
        "group": "counselling",
        "default": "Find a clear next step for college.",
        "max_chars": 60,
    },
    "footer-explore-heading": {
        "label": "Footer explore heading",
        "group": "footer",
        "default": "Explore",
        "max_chars": 35,
    },
    "footer-courses-heading": {
        "label": "Footer courses heading",
        "group": "footer",
        "default": "Colleges by course",
        "max_chars": 35,
    },
    "footer-institutions-heading": {
        "label": "Footer institutions heading",
        "group": "footer",
        "default": "For institutions",
        "max_chars": 35,
    },
    "footer-help-heading": {
        "label": "Footer help heading",
        "group": "footer",
        "default": "Help & resources",
        "max_chars": 35,
    },
    "footer-callback": {
        "label": "Footer callback button",
        "group": "footer",
        "default": "Request a Callback",
        "max_chars": 25,
    },
}

NAV_ITEMS = [
    {"key": "nav-explore", "label": "Explore", "url": "/schools/", "parent": None, "order": 10},
    {"key": "nav-explore-schools", "label": "Search All Schools", "url": "/schools/", "parent": "nav-explore", "order": 11},
    {"key": "nav-explore-engineering", "label": "Search Engineering Colleges", "url": "/colleges/engineering/", "parent": "nav-explore", "order": 12},
    {"key": "nav-explore-management", "label": "Search Management Colleges", "url": "/colleges/management/", "parent": "nav-explore", "order": 13},
    {"key": "nav-explore-colleges", "label": "Explore All Colleges", "url": "/colleges/", "parent": "nav-explore", "order": 14},
    {"key": "nav-explore-directories", "label": "College directories", "url": "/colleges/", "parent": "nav-explore", "order": 15},
    {"key": "nav-directory-engineering", "label": "Engineering colleges", "url": "/colleges/engineering/", "parent": "nav-explore", "order": 16},
    {"key": "nav-directory-management", "label": "Management colleges", "url": "/colleges/management/", "parent": "nav-explore", "order": 17},
    {"key": "nav-browse-colleges", "label": "Browse all colleges", "url": "/colleges/", "parent": "nav-explore", "order": 18},
    {"key": "nav-all-cities", "label": "View All Cities", "url": "/cities/", "parent": "nav-explore", "order": 19},
    {"key": "nav-institutions", "label": "For Institutions", "url": "/signup/school/", "parent": None, "order": 20},
    {"key": "nav-list-school", "label": "List Your Boarding School", "url": "/signup/school/", "parent": "nav-institutions", "order": 21},
    {"key": "nav-school-registration", "label": "School Registration", "url": "/signup/school/", "parent": "nav-institutions", "order": 22},
    {"key": "nav-list-engineering", "label": "List Your Engineering College", "url": "/signup/school/?type=ENGINEERING_COLLEGE", "parent": "nav-institutions", "order": 23},
    {"key": "nav-list-management", "label": "List Your Management College", "url": "/signup/school/?type=MANAGEMENT_COLLEGE", "parent": "nav-institutions", "order": 24},
    {"key": "nav-college-registration", "label": "College Registration", "url": "/signup/school/", "parent": "nav-institutions", "order": 25},
    {"key": "nav-advertise", "label": "Advertise With Us", "url": "/contact/", "parent": "nav-institutions", "order": 26},
    {"key": "nav-featured", "label": "Featured Institution Promotion", "url": "/contact/", "parent": "nav-institutions", "order": 27},
    {"key": "nav-contact-team", "label": "Contact AdmissionTeam", "url": "/contact/", "parent": "nav-institutions", "order": 28},
    {"key": "nav-get-listed", "label": "Get listed", "url": "/signup/school/", "parent": "nav-institutions", "order": 29},
    {"key": "nav-counselling", "label": "Counselling", "url": "/counselling/", "parent": None, "order": 30},
    {"key": "nav-counsel-engineering", "label": "Engineering Admission Counselling", "url": "/counselling/?topic=engineering", "parent": "nav-counselling", "order": 31},
    {"key": "nav-counsel-management", "label": "Management Admission Counselling", "url": "/counselling/?topic=management", "parent": "nav-counselling", "order": 32},
    {"key": "nav-counsel-course", "label": "Course Selection Guidance", "url": "/counselling/?topic=course-selection", "parent": "nav-counselling", "order": 33},
    {"key": "nav-counsel-college", "label": "College Selection Assistance", "url": "/counselling/?topic=college-selection", "parent": "nav-counselling", "order": 34},
    {"key": "nav-counsel-enquiry", "label": "Admission Enquiry", "url": "/counselling/?topic=enquiry", "parent": "nav-counselling", "order": 35},
    {"key": "nav-counsel-request", "label": "Request Counselling", "url": "/counselling/", "parent": "nav-counselling", "order": 36},
    {"key": "nav-login", "label": "Login", "url": "/login/", "parent": None, "order": 40},
    {"key": "nav-signup", "label": "Sign Up", "url": "/signup/", "parent": None, "order": 41},
]

PAGE_GROUPS = {
    "homepage": ["homepage"],
    "listings": ["category"],
    "locations": ["locations", "details"],
    "about": ["about"],
    "contact": ["contact"],
    "counselling": ["counselling"],
    "footer": ["footer"],
}

SECTION_STYLES = {
    "homepage-hero": {"label": "Homepage hero", "page": "homepage"},
    "homepage-banners": {"label": "Homepage banners", "page": "homepage"},
    "homepage-categories": {"label": "Homepage categories", "page": "homepage"},
    "homepage-trust": {"label": "Homepage trust", "page": "homepage"},
    "homepage-places": {"label": "Homepage places", "page": "homepage"},
    "homepage-discovery": {"label": "Homepage discovery", "page": "homepage"},
    "homepage-compare": {"label": "Homepage compare", "page": "homepage"},
    "homepage-counselling": {"label": "Homepage counselling", "page": "homepage"},
    "homepage-reviews": {"label": "Homepage reviews", "page": "homepage"},
    "homepage-faqs": {"label": "Homepage FAQs", "page": "homepage"},
    "homepage-guide": {"label": "Homepage guide", "page": "homepage"},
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
    from .models import ContentField, NavigationItem, NavigationMenu, SectionAppearance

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
            defaults={"label": spec["label"], "page": spec["page"], "is_enabled": True},
        )
    menu, _created = NavigationMenu.objects.get_or_create(
        name="Primary",
        location="header",
        defaults={"enabled": True, "sort_order": 0},
    )
    saved = {}
    for spec in NAV_ITEMS:
        if spec["parent"]:
            continue
        item, _created = NavigationItem.objects.get_or_create(
            item_key=spec["key"],
            defaults={
                "menu": menu,
                "label": spec["label"],
                "url": spec["url"],
                "sort_order": spec["order"],
                "enabled": True,
            },
        )
        saved[spec["key"]] = item
    for spec in NAV_ITEMS:
        if not spec["parent"]:
            continue
        NavigationItem.objects.get_or_create(
            item_key=spec["key"],
            defaults={
                "menu": menu,
                "parent": saved[spec["parent"]],
                "label": spec["label"],
                "url": spec["url"],
                "sort_order": spec["order"],
                "enabled": True,
            },
        )
    from .seo_landings import sync_seo_landings

    sync_seo_landings()
