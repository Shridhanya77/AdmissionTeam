import re

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import RegexValidator
from django.db import models
from django.utils import timezone
from django.utils.text import slugify

HEX_COLOR = RegexValidator(r"^#[0-9A-Fa-f]{6}$", "Enter a hex colour such as #173F35.")
PHONE = RegexValidator(r"^\+?[0-9][0-9\s-]{6,18}$", "Enter a valid phone number.")


class SingletonModel(models.Model):
    singleton_id = models.PositiveSmallIntegerField(default=1, editable=False, unique=True)

    class Meta:
        abstract = True

    def save(self, *args, **kwargs):
        self.singleton_id = 1
        super().save(*args, **kwargs)

    @classmethod
    def load(cls):
        obj, _ = cls.objects.get_or_create(singleton_id=1)
        return obj


class SiteSettings(SingletonModel):
    website_name = models.CharField(max_length=180, default="AdmissionTeam")
    website_url = models.URLField(max_length=500, blank=True)
    support_email = models.EmailField(blank=True)
    support_phone = models.CharField(max_length=40, blank=True)
    contact_address = models.TextField(blank=True)
    default_country = models.CharField(max_length=80, default="India")
    default_currency = models.CharField(max_length=12, default="INR")
    time_zone = models.CharField(max_length=80, default="Asia/Kolkata")
    maintenance_mode = models.BooleanField(default=False)
    registration_available = models.BooleanField(default=True)
    enquiry_available = models.BooleanField(default=True)
    cookie_consent_enabled = models.BooleanField(default=True)
    analytics_ids = models.JSONField(default=dict, blank=True)
    feature_toggles = models.JSONField(default=dict, blank=True)
    announcement_bar = models.JSONField(default=dict, blank=True)
    default_pagination = models.PositiveSmallIntegerField(default=20)
    website_tagline = models.CharField(max_length=180, blank=True)
    website_description = models.TextField(blank=True)
    primary_domain = models.CharField(max_length=255, blank=True)
    canonical_website_url = models.URLField(max_length=500, blank=True)
    frontend_base_url = models.URLField(max_length=500, blank=True)
    backend_api_base_url = models.URLField(max_length=500, blank=True)
    default_language = models.CharField(max_length=12, default="en")
    copyright_text = models.CharField(max_length=300, blank=True)
    copyright_year_mode = models.CharField(
        max_length=12,
        choices=[("automatic", "Automatic"), ("manual", "Manual")],
        default="automatic",
    )
    copyright_year = models.PositiveSmallIntegerField(null=True, blank=True)
    maintenance_message = models.TextField(blank=True)
    default_contact_email = models.EmailField(blank=True)
    default_whatsapp_number = models.CharField(max_length=40, blank=True, validators=[PHONE])
    contact_strip_enabled = models.BooleanField(default=True)
    cookie_consent_text = models.CharField(max_length=500, blank=True)
    search_verification = models.JSONField(default=dict, blank=True)

    def clean(self):
        if self.default_pagination < 6 or self.default_pagination > 48:
            raise ValidationError({"default_pagination": "Use a page size between 6 and 48."})
        if self.copyright_year_mode == "manual" and not self.copyright_year:
            raise ValidationError({"copyright_year": "Enter a year when copyright year is manual."})
        if self.maintenance_mode and not self.maintenance_message.strip():
            raise ValidationError({"maintenance_message": "A maintenance message is required while maintenance mode is on."})

    def __str__(self):
        return self.website_name


class BrandingSettings(SingletonModel):
    brand_name = models.CharField(max_length=180, default="AdmissionTeam")
    brand_tagline = models.CharField(max_length=300, blank=True)
    brand_description = models.TextField(blank=True)
    logo = models.ImageField(upload_to="cms/branding/", blank=True)
    header_logo = models.ImageField(upload_to="cms/branding/", blank=True)
    footer_logo = models.ImageField(upload_to="cms/branding/", blank=True)
    mobile_logo = models.ImageField(upload_to="cms/branding/", blank=True)
    dark_logo = models.ImageField(upload_to="cms/branding/", blank=True)
    light_logo = models.ImageField(upload_to="cms/branding/", blank=True)
    favicon = models.ImageField(upload_to="cms/branding/", blank=True)
    sharing_image = models.ImageField(upload_to="cms/branding/", blank=True)
    placeholder_image = models.ImageField(upload_to="cms/branding/", blank=True)
    login_branding = models.JSONField(default=dict, blank=True)
    registration_branding = models.JSONField(default=dict, blank=True)
    dashboard_branding = models.JSONField(default=dict, blank=True)
    email_branding = models.JSONField(default=dict, blank=True)
    primary_color = models.CharField(max_length=20, default="#173F35", validators=[HEX_COLOR])
    secondary_color = models.CharField(max_length=20, default="#A67C26", validators=[HEX_COLOR])
    accent_color = models.CharField(max_length=20, default="#C6A15B", validators=[HEX_COLOR])
    background_color = models.CharField(max_length=20, default="#FFFFFF", validators=[HEX_COLOR])
    text_color = models.CharField(max_length=20, default="#173F35", validators=[HEX_COLOR])
    button_radius = models.CharField(max_length=12, default="12px")
    font_family = models.CharField(
        max_length=40,
        choices=[
            ("manrope", "Manrope"),
            ("playfair", "Playfair Display"),
            ("dm-sans", "DM Sans"),
        ],
        default="manrope",
    )
    typography = models.JSONField(default=dict, blank=True)
    apple_touch_icon = models.ImageField(upload_to="cms/branding/", blank=True)
    og_image = models.ImageField(upload_to="cms/branding/", blank=True)
    logo_alt = models.CharField(max_length=180, blank=True, default="AdmissionTeam")
    hero_image = models.ImageField(upload_to="cms/branding/", blank=True)
    hero_video = models.FileField(upload_to="cms/branding/", blank=True)
    overrides = models.JSONField(default=dict, blank=True)

    def __str__(self):
        return self.brand_name


class NavigationMenu(models.Model):
    LOCATION_HEADER = "header"
    LOCATION_FOOTER = "footer"
    LOCATION_MOBILE = "mobile"
    LOCATION_CHOICES = [
        (LOCATION_HEADER, "Header"),
        (LOCATION_FOOTER, "Footer"),
        (LOCATION_MOBILE, "Mobile"),
    ]
    name = models.CharField(max_length=120)
    location = models.CharField(max_length=20, choices=LOCATION_CHOICES)
    enabled = models.BooleanField(default=True)
    sort_order = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["sort_order", "name"]
        unique_together = ("name", "location")

    def __str__(self):
        return f"{self.name} ({self.location})"


class NavigationItem(models.Model):
    menu = models.ForeignKey(NavigationMenu, on_delete=models.CASCADE, related_name="items")
    parent = models.ForeignKey("self", on_delete=models.CASCADE, null=True, blank=True, related_name="children")
    label = models.CharField(max_length=160)
    url = models.CharField(max_length=1000)
    external = models.BooleanField(default=False)
    enabled = models.BooleanField(default=True)
    sort_order = models.PositiveIntegerField(default=0)
    item_key = models.SlugField(max_length=80, unique=True, null=True, blank=True)

    class Meta:
        ordering = ["sort_order", "label"]

    def clean(self):
        from .registry import NAV_LABEL_MAX, limit_message

        if len(self.label) > NAV_LABEL_MAX:
            raise ValidationError({"label": limit_message(NAV_LABEL_MAX)})

    def __str__(self):
        return self.label


class FooterSettings(SingletonModel):
    logo = models.ImageField(upload_to="cms/branding/", blank=True)
    company_description = models.TextField(blank=True)
    headings = models.JSONField(default=dict, blank=True)
    columns = models.JSONField(default=list, blank=True)
    social_links = models.JSONField(default=list, blank=True)
    contact_info = models.JSONField(default=dict, blank=True)
    legal_links = models.JSONField(default=list, blank=True)
    copyright_text = models.CharField(
        max_length=500,
        default="© 2026 AdmissionTeam. All Rights Reserved.",
    )
    additional_disclaimer = models.TextField(blank=True)

    def __str__(self):
        return "Footer settings"


class LegalDocument(models.Model):
    STATUS_DRAFT = "draft"
    STATUS_PUBLISHED = "published"
    STATUS_ARCHIVED = "archived"
    STATUS_CHOICES = [
        (STATUS_DRAFT, "Draft"),
        (STATUS_PUBLISHED, "Published"),
        (STATUS_ARCHIVED, "Archived"),
    ]
    title = models.CharField(max_length=240)
    slug = models.SlugField(max_length=240, unique=True)
    document_type = models.CharField(max_length=80)
    content = models.TextField(blank=True)
    status = models.CharField(max_length=12, choices=STATUS_CHOICES, default=STATUS_DRAFT)
    effective_date = models.DateField(null=True, blank=True)
    version = models.PositiveIntegerField(default=1)
    updated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="+",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["title"]

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slugify(self.title)
        self.content = _sanitize_html(self.content)
        super().save(*args, **kwargs)

    def __str__(self):
        return self.title


class WebsitePage(models.Model):
    STATUS_DRAFT = "draft"
    STATUS_PUBLISHED = "published"
    STATUS_ARCHIVED = "archived"
    title = models.CharField(max_length=240)
    slug = models.SlugField(max_length=240, unique=True)
    status = models.CharField(
        max_length=12,
        choices=[
            (STATUS_DRAFT, "Draft"),
            (STATUS_PUBLISHED, "Published"),
            (STATUS_ARCHIVED, "Archived"),
        ],
        default=STATUS_DRAFT,
    )
    scheduled_at = models.DateTimeField(null=True, blank=True)
    published_at = models.DateTimeField(null=True, blank=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="+",
    )
    updated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="+",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["title"]

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slugify(self.title)
        if self.status == self.STATUS_PUBLISHED and self.published_at is None:
            self.published_at = timezone.now()
        super().save(*args, **kwargs)

    def __str__(self):
        return self.title


class PageSection(models.Model):
    page = models.ForeignKey(WebsitePage, on_delete=models.CASCADE, related_name="sections")
    section_type = models.CharField(max_length=80)
    title = models.CharField(max_length=240, blank=True)
    content = models.JSONField(default=dict)
    enabled = models.BooleanField(default=True)
    sort_order = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["sort_order", "pk"]


class SEOSettings(models.Model):
    INSTITUTION_CATEGORY_CHOICES = [
        ("", "Not a listing"),
        ("SCHOOL", "Schools"),
        ("COLLEGE", "Colleges"),
    ]
    LISTING_TYPE_CHOICES = [
        ("", "Content page"),
        ("BOARDING_SCHOOL", "Boarding schools"),
        ("ENGINEERING_COLLEGE", "Engineering colleges"),
        ("MANAGEMENT_COLLEGE", "Management colleges"),
    ]
    LISTING_ORDERING_CHOICES = [
        ("", "Default"),
        ("-review_count", "Most reviewed"),
        ("-average_rating", "Highest rated"),
        ("-is_featured", "Featured first"),
        ("annual_fee", "Lowest annual fee"),
        ("-annual_fee", "Highest annual fee"),
    ]
    page = models.OneToOneField(
        WebsitePage,
        on_delete=models.CASCADE,
        related_name="seo",
        null=True,
        blank=True,
    )
    key = models.CharField(max_length=240, unique=True)
    institution_category = models.CharField(
        max_length=10,
        choices=INSTITUTION_CATEGORY_CHOICES,
        blank=True,
        help_text="Choose Schools or Colleges before selecting a directory subcategory.",
    )
    listing_type = models.CharField(
        max_length=32,
        choices=LISTING_TYPE_CHOICES,
        blank=True,
        help_text="Select a directory type to make this URL a configurable listing page.",
    )
    country = models.ForeignKey(
        "geography.Country",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="seo_settings",
    )
    state = models.ForeignKey(
        "geography.State",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="seo_settings",
    )
    city = models.ForeignKey(
        "geography.City",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="seo_settings",
    )
    location = models.ForeignKey(
        "geography.Location",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="seo_settings",
    )
    board = models.ForeignKey(
        "schools.Board",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="seo_settings",
    )
    gender = models.CharField(
        max_length=10,
        choices=[("", "Any"), ("COED", "Co-ed"), ("BOYS", "Boys"), ("GIRLS", "Girls")],
        blank=True,
    )
    affiliation = models.CharField(max_length=180, blank=True)
    course = models.CharField(max_length=180, blank=True)
    specialization = models.CharField(max_length=180, blank=True)
    institution_name = models.CharField(
        max_length=180,
        blank=True,
        help_text="Filter the directory by a school or college name.",
    )
    min_fee = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True)
    max_fee = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True)
    academic_year = models.ForeignKey(
        "fees.AcademicYear",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="seo_settings",
    )
    listing_ordering = models.CharField(
        max_length=24,
        choices=LISTING_ORDERING_CHOICES,
        blank=True,
    )
    title = models.CharField(max_length=240, blank=True)
    description = models.CharField(max_length=1000, blank=True)
    keywords = models.JSONField(default=list, blank=True)
    canonical_url = models.URLField(max_length=500, blank=True)
    og_title = models.CharField(max_length=240, blank=True)
    og_description = models.CharField(max_length=500, blank=True)
    og_image = models.ImageField(upload_to="cms/seo/", blank=True)
    twitter_card = models.CharField(max_length=40, default="summary_large_image")
    robots = models.CharField(max_length=100, default="index,follow")
    structured_data = models.JSONField(default=dict, blank=True)
    sitemap_include = models.BooleanField(default=True)
    is_active = models.BooleanField(default=True)
    heading = models.CharField(max_length=180, blank=True)
    intro = models.TextField(blank=True)
    read_more = models.TextField(blank=True)
    default_heading = models.CharField(max_length=180, blank=True)
    default_intro = models.TextField(blank=True)
    default_read_more = models.TextField(blank=True)
    faqs = models.JSONField(default=list, blank=True)

    def clean(self):
        super().clean()
        errors = {}
        school_types = {"BOARDING_SCHOOL"}
        college_types = {"ENGINEERING_COLLEGE", "MANAGEMENT_COLLEGE"}
        if self.listing_type:
            expected_category = (
                "SCHOOL" if self.listing_type in school_types
                else "COLLEGE" if self.listing_type in college_types
                else ""
            )
            self.institution_category = expected_category
            if expected_category == "SCHOOL":
                if self.affiliation:
                    errors["affiliation"] = "Use the board filter for school directories."
                if self.course:
                    errors["course"] = "Course filters are only available for college directories."
                if self.specialization:
                    errors["specialization"] = "Specialization filters are only available for college directories."
            elif expected_category == "COLLEGE" and self.board_id:
                errors["board"] = "Board filters are only available for school directories."
        else:
            self.institution_category = ""

        if self.state_id and (
            not self.country_id or self.state.country_id != self.country_id
        ):
            errors["state"] = "The selected state must belong to the selected country."
        if self.city_id and (
            not self.state_id or self.city.state_id != self.state_id
        ):
            errors["city"] = "The selected city must belong to the selected state."
        if self.location_id and (
            not self.city_id or self.location.city_id != self.city_id
        ):
            errors["location"] = "The selected location must belong to the selected city."
        if self.min_fee is not None and self.max_fee is not None and self.min_fee > self.max_fee:
            errors["max_fee"] = "Maximum fee must be greater than or equal to minimum fee."
        if self.min_fee is not None and self.min_fee < 0:
            errors["min_fee"] = "Minimum fee cannot be negative."
        if self.max_fee is not None and self.max_fee < 0:
            errors["max_fee"] = "Maximum fee cannot be negative."
        if errors:
            raise ValidationError(errors)

    def save(self, *args, **kwargs):
        self.institution_category = (
            "SCHOOL"
            if self.listing_type == "BOARDING_SCHOOL"
            else "COLLEGE"
            if self.listing_type in {"ENGINEERING_COLLEGE", "MANAGEMENT_COLLEGE"}
            else ""
        )
        if not self.default_heading and self.heading:
            self.default_heading = self.heading
        if not self.default_intro and self.intro:
            self.default_intro = self.intro
        if not self.default_read_more and self.read_more:
            self.default_read_more = self.read_more
        super().save(*args, **kwargs)

    def restore_default_copy(self):
        if self.default_heading:
            self.heading = self.default_heading
            self.title = self.default_heading
        if self.default_intro:
            self.intro = self.default_intro
            self.description = self.default_intro[:500]
        if self.default_read_more:
            self.read_more = self.default_read_more
        self.save()

    def __str__(self):
        return self.key


class MediaAsset(models.Model):
    TYPE_IMAGE = "image"
    TYPE_VIDEO = "video"
    TYPE_DOCUMENT = "document"
    file = models.FileField(upload_to="cms/media/")
    title = models.CharField(max_length=240)
    alt_text = models.CharField(max_length=300, blank=True)
    description = models.TextField(blank=True)
    folder = models.CharField(max_length=180, blank=True)
    media_type = models.CharField(
        max_length=20,
        choices=[
            (TYPE_IMAGE, "Image"),
            (TYPE_VIDEO, "Video"),
            (TYPE_DOCUMENT, "Document"),
        ],
        default=TYPE_IMAGE,
    )
    usage = models.JSONField(default=list, blank=True)
    uploaded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="+",
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def clean(self):
        if not self.title.strip():
            raise ValidationError({"title": "A media title is required."})


class EmailTemplate(models.Model):
    key = models.SlugField(max_length=180, unique=True)
    name = models.CharField(max_length=180)
    subject = models.CharField(max_length=300)
    content = models.TextField()
    html_body = models.TextField(blank=True)
    text_body = models.TextField(blank=True)
    sender_name = models.CharField(max_length=180, blank=True)
    sender_email = models.EmailField(blank=True)
    reply_to = models.EmailField(blank=True)
    allowed_variables = models.JSONField(default=list, blank=True)
    enabled = models.BooleanField(default=True)
    updated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="+",
    )
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return self.name


class Announcement(models.Model):
    title = models.CharField(max_length=240)
    message = models.TextField()
    link = models.CharField(max_length=1000, blank=True)
    enabled = models.BooleanField(default=True)
    dismissible = models.BooleanField(default=True)
    starts_at = models.DateTimeField(null=True, blank=True)
    ends_at = models.DateTimeField(null=True, blank=True)
    sort_order = models.PositiveIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["sort_order", "-created_at"]


class FormConfiguration(models.Model):
    key = models.SlugField(max_length=100, unique=True)
    name = models.CharField(max_length=180)
    heading = models.CharField(max_length=240, blank=True)
    description = models.TextField(blank=True)
    submit_label = models.CharField(max_length=120, blank=True)
    success_message = models.TextField(blank=True)
    error_message = models.TextField(blank=True)
    enabled = models.BooleanField(default=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return self.name


class FormFieldConfiguration(models.Model):
    form = models.ForeignKey(FormConfiguration, on_delete=models.CASCADE, related_name="fields")
    key = models.SlugField(max_length=100)
    label = models.CharField(max_length=180, blank=True)
    placeholder = models.CharField(max_length=240, blank=True)
    help_text = models.CharField(max_length=500, blank=True)
    options = models.JSONField(default=list, blank=True)
    visible = models.BooleanField(default=True)
    sort_order = models.PositiveSmallIntegerField(default=0)

    class Meta:
        ordering = ["sort_order", "pk"]
        unique_together = ("form", "key")

    def __str__(self):
        return f"{self.form.name}: {self.key}"


class ContentVersion(models.Model):
    target_type = models.CharField(max_length=80)
    target_id = models.CharField(max_length=100)
    label = models.CharField(max_length=240, blank=True)
    snapshot = models.JSONField(default=dict)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="+",
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]


class AuditLog(models.Model):
    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="+",
    )
    action = models.CharField(max_length=80)
    target_type = models.CharField(max_length=80)
    target_id = models.CharField(max_length=100, blank=True)
    changes = models.JSONField(default=dict, blank=True)
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]


def _image_within_limit(image, max_mb=4):
    if image and getattr(image, "size", 0) > max_mb * 1024 * 1024:
        raise ValidationError(f"Images must be {max_mb} MB or smaller.")


class HomepageBanner(models.Model):
    AUDIENCE_ALL = "all"
    STATUS_DRAFT = "draft"
    STATUS_PUBLISHED = "published"
    STATUS_SCHEDULED = "scheduled"
    STATUS_ARCHIVED = "archived"
    number = models.PositiveSmallIntegerField()
    internal_name = models.CharField(max_length=160)
    heading = models.CharField(max_length=80, blank=True)
    subheading = models.CharField(max_length=140, blank=True)
    description = models.CharField(max_length=280, blank=True)
    desktop_image = models.ImageField(upload_to="cms/banners/", blank=True)
    mobile_image = models.ImageField(upload_to="cms/banners/", blank=True)
    background_image = models.ImageField(upload_to="cms/banners/", blank=True)
    cta_text = models.CharField(max_length=40, blank=True)
    cta_url = models.CharField(max_length=500, blank=True)
    secondary_cta_text = models.CharField(max_length=40, blank=True)
    secondary_cta_url = models.CharField(max_length=500, blank=True)
    alt_text = models.CharField(max_length=180, blank=True)
    display_order = models.PositiveIntegerField(default=0)
    is_active = models.BooleanField(default=True)
    starts_at = models.DateTimeField(null=True, blank=True)
    ends_at = models.DateTimeField(null=True, blank=True)
    audience = models.CharField(
        max_length=20,
        choices=[(AUDIENCE_ALL, "Everyone"), ("parents", "Parents"), ("institutions", "Institutions")],
        default=AUDIENCE_ALL,
    )
    status = models.CharField(
        max_length=12,
        choices=[
            (STATUS_DRAFT, "Draft"),
            (STATUS_PUBLISHED, "Published"),
            (STATUS_SCHEDULED, "Scheduled"),
            (STATUS_ARCHIVED, "Archived"),
        ],
        default=STATUS_DRAFT,
    )

    class Meta:
        ordering = ["display_order", "number"]
        constraints = [models.UniqueConstraint(fields=["number"], name="uq_cms_banner_number")]

    def clean(self):
        for image in (self.desktop_image, self.mobile_image, self.background_image):
            _image_within_limit(image)
        if self.starts_at and self.ends_at and self.ends_at <= self.starts_at:
            raise ValidationError({"ends_at": "The end date must be after the start date."})
        if self.cta_text and not self.cta_url:
            raise ValidationError({"cta_url": "A button needs a destination."})

    def __str__(self):
        return f"Banner {self.number}: {self.internal_name}"


class ContentField(models.Model):
    key = models.SlugField(max_length=120, unique=True)
    label = models.CharField(max_length=180)
    group = models.CharField(max_length=80, default="homepage")
    value = models.TextField(blank=True)
    default_value = models.TextField(blank=True)
    override_value = models.TextField(null=True, blank=True)
    max_chars = models.PositiveSmallIntegerField(default=80)
    min_limit = models.PositiveSmallIntegerField(default=20)
    max_limit = models.PositiveSmallIntegerField(default=120)
    status = models.CharField(
        max_length=12,
        choices=[("draft", "Draft"), ("published", "Published"), ("archived", "Archived")],
        default="published",
    )

    class Meta:
        ordering = ["group", "label"]

    def apply_registry(self):
        from .registry import content_spec

        spec = content_spec(self.key)
        if not spec:
            return
        self.label = spec["label"]
        self.group = spec["group"]
        self.default_value = spec["default"]
        self.max_chars = spec["max_chars"]
        self.min_limit = spec["max_chars"]
        self.max_limit = spec["max_chars"]

    def clean(self):
        from .registry import limit_for, limit_message

        self.apply_registry()
        if self.override_value is not None and not str(self.override_value).strip():
            self.override_value = None
        limit = limit_for(self.key, self.max_chars)
        self.max_chars = limit
        if self.override_value is not None and len(self.override_value) > limit:
            message = limit_message(limit)
            raise ValidationError({"value": message, "override_value": message})

    @property
    def has_override(self):
        return self.override_value is not None

    @property
    def effective_value(self):
        if self.override_value is not None:
            return self.override_value
        return self.default_value or ""

    @property
    def characters_used(self):
        return len(self.effective_value)

    @property
    def characters_remaining(self):
        return max(self.max_chars - self.characters_used, 0)

    def save(self, *args, **kwargs):
        from .registry import limit_message

        self.apply_registry()
        if self.override_value is not None and not str(self.override_value).strip():
            self.override_value = None
        if self.override_value is not None and len(self.override_value) > self.max_chars:
            raise ValidationError({"override_value": limit_message(self.max_chars)})
        self.value = self.effective_value
        super().save(*args, **kwargs)

    def __str__(self):
        return self.label


class SectionAppearance(models.Model):
    key = models.SlugField(max_length=80, unique=True)
    label = models.CharField(max_length=160)
    page = models.CharField(max_length=80, default="homepage")
    background_color = models.CharField(max_length=7, blank=True)
    heading_color = models.CharField(max_length=7, blank=True)
    text_color = models.CharField(max_length=7, blank=True)
    button_background = models.CharField(max_length=7, blank=True)
    button_text = models.CharField(max_length=7, blank=True)
    button_hover_background = models.CharField(max_length=7, blank=True)
    button_hover_text = models.CharField(max_length=7, blank=True)
    overlay_color = models.CharField(max_length=7, blank=True)
    is_enabled = models.BooleanField(default=True)

    class Meta:
        ordering = ["page", "label"]
        verbose_name_plural = "section appearance"

    def clean(self):
        errors = {}
        for name in (
            "background_color",
            "heading_color",
            "text_color",
            "button_background",
            "button_text",
            "button_hover_background",
            "button_hover_text",
            "overlay_color",
        ):
            value = getattr(self, name) or ""
            if value and not re.fullmatch(r"#[0-9A-Fa-f]{6}", value):
                errors[name] = "Enter a hex colour such as #173F35, or leave blank to use the original style."
        if errors:
            raise ValidationError(errors)

    def save(self, *args, **kwargs):
        self.full_clean()
        super().save(*args, **kwargs)

    def __str__(self):
        return self.label


class CategoryConfiguration(models.Model):
    CATEGORY_CHOICES = [
        ("BOARDING_SCHOOL", "Boarding Schools"),
        ("ENGINEERING_COLLEGE", "Engineering Colleges"),
        ("MANAGEMENT_COLLEGE", "Management Colleges"),
    ]
    category = models.CharField(max_length=32, choices=CATEGORY_CHOICES, unique=True)
    display_name = models.CharField(max_length=120)
    title = models.CharField(max_length=160)
    description = models.TextField(blank=True)
    heading = models.CharField(max_length=90)
    subtitle = models.CharField(max_length=180, blank=True)
    banner = models.ImageField(upload_to="cms/categories/", blank=True)
    logo = models.ImageField(upload_to="cms/categories/", blank=True)
    seo_title = models.CharField(max_length=180, blank=True)
    meta_description = models.CharField(max_length=320, blank=True)
    canonical_url = models.CharField(max_length=500, blank=True)
    contact_number = models.CharField(max_length=40, validators=[PHONE])
    whatsapp_number = models.CharField(max_length=40, blank=True)
    enquiry_email = models.EmailField(blank=True)
    cta_text = models.CharField(max_length=40, blank=True)
    cta_url = models.CharField(max_length=500, blank=True)
    is_active = models.BooleanField(default=True)
    display_order = models.PositiveSmallIntegerField(default=0)

    class Meta:
        ordering = ["display_order", "display_name"]

    def clean(self):
        _image_within_limit(self.banner)
        _image_within_limit(self.logo)
        if len(self.heading) > 90:
            raise ValidationError({"heading": "Headings are limited to 90 characters."})
        if len(self.meta_description) > 160:
            raise ValidationError({"meta_description": "Meta descriptions are limited to 160 characters."})

    def __str__(self):
        return self.display_name


class SocialLink(models.Model):
    platform = models.CharField(max_length=40)
    url = models.URLField(max_length=500)
    icon = models.CharField(max_length=40, default="link")
    display_order = models.PositiveSmallIntegerField(default=0)
    is_active = models.BooleanField(default=True)
    open_in_new_tab = models.BooleanField(default=True)

    class Meta:
        ordering = ["display_order", "platform"]

    def __str__(self):
        return self.platform


class UrlTemplate(models.Model):
    key = models.SlugField(max_length=80, unique=True)
    label = models.CharField(max_length=160)
    pattern = models.CharField(max_length=240)
    trailing_slash = models.BooleanField(default=True)
    is_active = models.BooleanField(default=True)
    notes = models.TextField(blank=True)

    class Meta:
        ordering = ["label"]

    def __str__(self):
        return self.label


class UrlRedirect(models.Model):
    source_path = models.CharField(max_length=500, unique=True)
    target_path = models.CharField(max_length=500)
    is_permanent = models.BooleanField(default=True)
    is_active = models.BooleanField(default=True)
    note = models.CharField(max_length=240, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["source_path"]

    def clean(self):
        source = _normalise_path(self.source_path)
        target = _normalise_path(self.target_path)
        self.source_path = source
        self.target_path = target
        if source == target:
            raise ValidationError({"target_path": "A redirect cannot point at itself."})
        seen = {source}
        cursor = target
        for _ in range(20):
            nxt = UrlRedirect.objects.filter(source_path=cursor, is_active=True).exclude(pk=self.pk).first()
            if nxt is None:
                return
            if nxt.target_path in seen:
                raise ValidationError({"target_path": "This redirect would create a loop."})
            seen.add(nxt.target_path)
            cursor = nxt.target_path

    def __str__(self):
        return f"{self.source_path} → {self.target_path}"


class EmailTemplateVersion(models.Model):
    template = models.ForeignKey(EmailTemplate, on_delete=models.CASCADE, related_name="versions")
    subject = models.CharField(max_length=300)
    html_body = models.TextField(blank=True)
    text_body = models.TextField(blank=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="+",
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]


def _sanitize_html(value):
    text = value or ""
    text = re.sub(r"<\s*script\b[^>]*>.*?<\s*/\s*script\s*>", "", text, flags=re.I | re.S)
    text = re.sub(r"<\s*(iframe|object|embed|form)\b[^>]*>.*?<\s*/\s*\1\s*>", "", text, flags=re.I | re.S)
    text = re.sub(r"""\s+on\w+\s*=\s*(['"]).*?\1""", "", text, flags=re.I | re.S)
    text = re.sub(r"""(?i)(href|src)\s*=\s*(['"])\s*javascript:.*?""", r'\1=\2#', text)
    return text


def _normalise_path(value):
    text = (value or "").strip()
    if not text.startswith("/"):
        text = f"/{text}"
    text = re.sub(r"/{2,}", "/", text)
    if text != "/" and not text.endswith("/"):
        text = f"{text}/"
    return text
