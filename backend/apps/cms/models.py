from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.utils import timezone
from django.utils.text import slugify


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
    primary_color = models.CharField(max_length=20, default="#173F35")
    secondary_color = models.CharField(max_length=20, default="#A67C26")
    accent_color = models.CharField(max_length=20, default="#C6A15B")
    background_color = models.CharField(max_length=20, default="#FFFFFF")
    typography = models.JSONField(default=dict, blank=True)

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

    class Meta:
        ordering = ["sort_order", "label"]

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
    page = models.OneToOneField(
        WebsitePage,
        on_delete=models.CASCADE,
        related_name="seo",
        null=True,
        blank=True,
    )
    key = models.CharField(max_length=240, unique=True)
    title = models.CharField(max_length=240, blank=True)
    description = models.CharField(max_length=500, blank=True)
    keywords = models.JSONField(default=list, blank=True)
    canonical_url = models.URLField(max_length=500, blank=True)
    og_title = models.CharField(max_length=240, blank=True)
    og_description = models.CharField(max_length=500, blank=True)
    og_image = models.ImageField(upload_to="cms/seo/", blank=True)
    twitter_card = models.CharField(max_length=40, default="summary_large_image")
    robots = models.CharField(max_length=100, default="index,follow")
    structured_data = models.JSONField(default=dict, blank=True)
    sitemap_include = models.BooleanField(default=True)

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
    sender_name = models.CharField(max_length=180, blank=True)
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
