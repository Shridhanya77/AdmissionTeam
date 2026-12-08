from django.contrib import admin
from unfold.admin import ModelAdmin

from .models import (
    Announcement,
    AuditLog,
    BrandingSettings,
    ContentVersion,
    EmailTemplate,
    FooterSettings,
    LegalDocument,
    MediaAsset,
    NavigationItem,
    NavigationMenu,
    PageSection,
    SEOSettings,
    SiteSettings,
    WebsitePage,
)


class SuperAdminOnlyAdmin(ModelAdmin):
    def has_module_permission(self, request):
        return bool(request.user.is_superuser or getattr(request.user, "role", None) == "SUPER_ADMIN")

    def has_view_permission(self, request, obj=None):
        return self.has_module_permission(request)

    def has_change_permission(self, request, obj=None):
        return self.has_module_permission(request)

    def has_add_permission(self, request, obj=None):
        return self.has_module_permission(request)

    def has_delete_permission(self, request, obj=None):
        return self.has_module_permission(request)


@admin.register(SiteSettings)
class SiteSettingsAdmin(SuperAdminOnlyAdmin):
    fieldsets = (
        ("Website", {"fields": ("website_name", "website_url", "support_email", "support_phone", "contact_address")}),
        ("Regional", {"fields": ("default_country", "default_currency", "time_zone", "default_pagination")}),
        ("Availability", {"fields": ("maintenance_mode", "registration_available", "enquiry_available", "cookie_consent_enabled")}),
        ("Integrations", {"fields": ("analytics_ids", "feature_toggles", "announcement_bar")}),
    )


@admin.register(BrandingSettings)
class BrandingSettingsAdmin(SuperAdminOnlyAdmin):
    fieldsets = (
        ("Brand", {"fields": ("brand_name", "brand_tagline", "brand_description")}),
        ("Logos", {"fields": ("logo", "header_logo", "footer_logo", "mobile_logo", "dark_logo", "light_logo", "favicon")}),
        ("Images", {"fields": ("sharing_image", "placeholder_image")}),
        ("Colours", {"fields": ("primary_color", "secondary_color", "accent_color", "background_color")}),
        ("Advanced branding", {"fields": ("typography", "login_branding", "registration_branding", "dashboard_branding", "email_branding")}),
    )


class NavigationItemInline(admin.TabularInline):
    model = NavigationItem
    extra = 1
    fields = ("parent", "label", "url", "external", "enabled", "sort_order")


@admin.register(NavigationMenu)
class NavigationMenuAdmin(SuperAdminOnlyAdmin):
    list_display = ("name", "location", "enabled", "sort_order")
    list_filter = ("location", "enabled")
    inlines = (NavigationItemInline,)


@admin.register(FooterSettings)
class FooterSettingsAdmin(SuperAdminOnlyAdmin):
    fieldsets = (
        ("Footer", {"fields": ("logo", "company_description", "headings", "copyright_text", "additional_disclaimer")}),
        ("Structured content", {"fields": ("columns", "social_links", "contact_info", "legal_links")}),
    )


@admin.register(LegalDocument)
class LegalDocumentAdmin(SuperAdminOnlyAdmin):
    list_display = ("title", "document_type", "status", "effective_date", "version")
    list_filter = ("status", "document_type")
    search_fields = ("title", "slug", "content")
    prepopulated_fields = {"slug": ("title",)}


class PageSectionInline(admin.TabularInline):
    model = PageSection
    extra = 1


@admin.register(WebsitePage)
class WebsitePageAdmin(SuperAdminOnlyAdmin):
    list_display = ("title", "slug", "status", "scheduled_at", "updated_at")
    list_filter = ("status",)
    search_fields = ("title", "slug")
    prepopulated_fields = {"slug": ("title",)}
    inlines = (PageSectionInline,)
    readonly_fields = ("published_at", "created_at", "updated_at")


@admin.register(SEOSettings)
class SEOSettingsAdmin(SuperAdminOnlyAdmin):
    list_display = ("key", "title", "robots", "sitemap_include")


@admin.register(MediaAsset)
class MediaAssetAdmin(SuperAdminOnlyAdmin):
    list_display = ("title", "folder", "media_type", "created_at")
    list_filter = ("folder", "media_type")
    search_fields = ("title", "alt_text", "description")


@admin.register(EmailTemplate)
class EmailTemplateAdmin(SuperAdminOnlyAdmin):
    list_display = ("name", "key", "subject", "enabled", "updated_at")
    list_filter = ("enabled",)
    search_fields = ("name", "key", "subject")


@admin.register(Announcement)
class AnnouncementAdmin(SuperAdminOnlyAdmin):
    list_display = ("title", "enabled", "starts_at", "ends_at", "sort_order")
    list_filter = ("enabled",)


@admin.register(ContentVersion)
class ContentVersionAdmin(SuperAdminOnlyAdmin):
    list_display = ("target_type", "target_id", "label", "created_by", "created_at")
    readonly_fields = ("target_type", "target_id", "label", "snapshot", "created_by", "created_at")


@admin.register(AuditLog)
class AuditLogAdmin(SuperAdminOnlyAdmin):
    list_display = ("action", "target_type", "target_id", "actor", "created_at")
    list_filter = ("action", "target_type")
    readonly_fields = ("actor", "action", "target_type", "target_id", "changes", "ip_address", "created_at")
