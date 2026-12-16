from django import forms
from django.contrib import admin
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import models
from unfold.admin import ModelAdmin

from .models import (
    Announcement,
    AuditLog,
    BrandingSettings,
    CategoryConfiguration,
    ContentField,
    ContentVersion,
    EmailTemplate,
    EmailTemplateVersion,
    HomepageBanner,
    SocialLink,
    UrlRedirect,
    UrlTemplate,
    FormConfiguration,
    FormFieldConfiguration,
    FooterSettings,
    LegalDocument,
    MediaAsset,
    NavigationItem,
    NavigationMenu,
    PageSection,
    SEOSettings,
    SectionAppearance,
    SiteSettings,
    WebsitePage,
)
from .registry import BRAND_DEFAULTS, NAV_LABEL_MAX, SECTION_STYLE_FIELDS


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

    def render_change_form(self, request, context, add=False, change=False, form_url="", obj=None):
        context["show_save_and_add_another"] = False
        context["show_save_and_continue"] = True
        return super().render_change_form(request, context, add, change, form_url, obj)


@admin.register(SiteSettings)
class SiteSettingsAdmin(SuperAdminOnlyAdmin):
    fieldsets = (
        ("Website", {"fields": (
            "website_name", "website_tagline", "website_description", "website_url",
            "primary_domain", "canonical_website_url", "frontend_base_url", "backend_api_base_url",
            "support_email", "default_contact_email", "support_phone", "default_whatsapp_number", "contact_address",
        )}),
        ("Regional", {"fields": ("default_language", "default_country", "default_currency", "time_zone", "default_pagination")}),
        ("Copyright", {"fields": ("copyright_text", "copyright_year_mode", "copyright_year")}),
        ("Availability", {"fields": (
            "maintenance_mode", "maintenance_message", "registration_available", "enquiry_available",
            "cookie_consent_enabled", "cookie_consent_text", "contact_strip_enabled",
        )}),
        ("Integrations", {"fields": ("analytics_ids", "feature_toggles", "announcement_bar")}),
    )


class BrandingSettingsForm(forms.ModelForm):
    class Meta:
        model = BrandingSettings
        exclude = ("singleton_id", "overrides")

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        overrides = self.instance.overrides or {}
        for key, default in BRAND_DEFAULTS.items():
            if key not in self.fields:
                continue
            current = overrides.get(key) or default
            self.fields[key].initial = current
            shown = default or "empty"
            self.fields[key].help_text = f"Original default: {shown}. Enter that value again to restore it. Limits and defaults cannot be edited."

    def save(self, commit=True):
        instance = super().save(commit=False)
        overrides = dict(instance.overrides or {})
        for key, default in BRAND_DEFAULTS.items():
            incoming = self.cleaned_data.get(key, default)
            if incoming in (None, "") or incoming == default:
                overrides.pop(key, None)
            else:
                overrides[key] = incoming
            setattr(instance, key, default)
        instance.overrides = overrides
        if commit:
            instance.save()
        return instance


@admin.register(BrandingSettings)
class BrandingSettingsAdmin(SuperAdminOnlyAdmin):
    form = BrandingSettingsForm
    fieldsets = (
        ("Brand", {"fields": ("brand_name", "brand_tagline", "brand_description")}),
        ("Logos", {"fields": ("logo", "logo_alt", "header_logo", "footer_logo", "mobile_logo", "dark_logo", "light_logo", "favicon", "apple_touch_icon")}),
        ("Homepage hero media", {"fields": ("hero_image", "hero_video")}),
        ("Images", {"fields": ("sharing_image", "og_image", "placeholder_image")}),
        ("Colours", {"fields": ("primary_color", "secondary_color", "accent_color", "background_color", "text_color", "button_radius", "font_family")}),
        ("Advanced branding", {"fields": ("typography", "login_branding", "registration_branding", "dashboard_branding", "email_branding")}),
    )


class LimitCountingAdmin:
    class Media:
        js = ("cms/content_limit.js",)

    def formfield_for_dbfield(self, db_field, request, **kwargs):
        formfield = super().formfield_for_dbfield(db_field, request, **kwargs)
        if formfield is None:
            return formfield
        limit = NAV_LABEL_MAX if db_field.name == "label" and db_field.model is NavigationItem else None
        if limit is None and isinstance(db_field, models.CharField) and db_field.max_length and db_field.max_length <= 320:
            limit = db_field.max_length
        if limit:
            formfield.widget.attrs["maxlength"] = limit
            formfield.widget.attrs["data-char-limit"] = limit
        return formfield


class NavigationItemInline(LimitCountingAdmin, admin.TabularInline):
    model = NavigationItem
    extra = 1
    fields = ("item_key", "parent", "label", "url", "external", "enabled", "sort_order")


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


class SEOSettingsAdminForm(forms.ModelForm):
    class Meta:
        model = SEOSettings
        fields = "__all__"
        exclude = ("institution_category",)

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        listing_type = self.fields["listing_type"]
        listing_type.label = "Directory category"
        allowed_types = {
            "": "Select a directory category",
            "BOARDING_SCHOOL": "Boarding schools",
            "ENGINEERING_COLLEGE": "Engineering colleges",
            "MANAGEMENT_COLLEGE": "Management colleges",
        }
        current_value = self.instance.listing_type
        if current_value and current_value not in allowed_types:
            allowed_types[current_value] = dict(SEOSettings.LISTING_TYPE_CHOICES).get(
                current_value,
                current_value,
            )
        listing_type.choices = list(allowed_types.items())


@admin.register(SEOSettings)
class SEOSettingsAdmin(SuperAdminOnlyAdmin):
    form = SEOSettingsAdminForm
    list_display = ("key", "institution_category", "listing_type", "title", "is_active", "robots", "sitemap_include")
    list_filter = ("is_active", "institution_category", "listing_type", "country", "state", "city", "robots", "sitemap_include")
    readonly_fields = ("default_heading", "default_intro", "default_read_more")
    actions = ("restore_default_copy",)
    search_fields = (
        "key",
        "title",
        "description",
        "institution_name",
        "country__country_name",
        "state__state_name",
        "city__city_name",
        "location__location_name",
    )
    autocomplete_fields = ("country", "state", "city", "location", "board", "academic_year")
    fieldsets = (
        ("Page", {"fields": ("key", "page", "is_active")}),
        (
            "Landing copy",
            {
                "fields": (
                    "heading",
                    "intro",
                    "read_more",
                    "faqs",
                    "default_heading",
                    "default_intro",
                    "default_read_more",
                ),
                "description": (
                    "Heading, introduction, and Read More are shown on the public page. "
                    "The default fields are the original system copy. Use the action "
                    "“Restore default landing copy” to put that copy back."
                ),
            },
        ),
        (
            "Directory category and filters",
            {
                "fields": (
                    "listing_type",
                    "country",
                    "state",
                    "city",
                    "location",
                    "institution_name",
                    "board",
                    "gender",
                    "affiliation",
                    "course",
                    "specialization",
                    "academic_year",
                    "min_fee",
                    "max_fee",
                    "listing_ordering",
                ),
                "description": (
                    "Choose Boarding schools, Engineering colleges, or Management colleges. "
                    "Geography filters must follow country, state, city, then location. School "
                    "directories use board, gender, academic year, and fee filters; college "
                    "directories use affiliation, course, specialization, academic year, fees, "
                    "and name search. A metadata-only page can leave the category and subcategory "
                    "empty. A subcategory is required for a configured directory URL to render."
                ),
            },
        ),
        (
            "Search metadata",
            {
                "fields": (
                    "title",
                    "description",
                    "keywords",
                    "canonical_url",
                    "robots",
                    "sitemap_include",
                )
            },
        ),
        (
            "Social sharing",
            {"fields": ("og_title", "og_description", "og_image", "twitter_card")},
        ),
        ("Structured data", {"fields": ("structured_data",)}),
    )
    def formfield_for_dbfield(self, db_field, request, **kwargs):
        field = super().formfield_for_dbfield(db_field, request, **kwargs)
        if db_field.name == "key" and field:
            field.label = "Public page path"
            field.help_text = (
                "Enter only the public path, beginning with / (not the domain, query string, "
                "or fragment). Use lowercase hyphen-separated path segments with no spaces, "
                "for example /best-boarding-schools-for-girls-2026-27/. This path is matched "
                "exactly by the frontend. A new path renders a directory only when a listing "
                "type is selected below; otherwise this record supplies metadata only. "
                "Existing filtered route examples include "
                "/schools/filter/gender/boys/board/cbse/ or "
                "/colleges/engineering/filter/affiliation/example-university/."
            )
        return field

    @admin.action(description="Restore default landing copy")
    def restore_default_copy(self, request, queryset):
        restored = 0
        for setting in queryset:
            setting.restore_default_copy()
            restored += 1
        self.message_user(request, f"Restored default copy on {restored} landing page(s).")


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
    fieldsets = (
        ("Template", {"fields": ("name", "key", "subject", "content", "html_body", "text_body")}),
        (
            "Sender and replies",
            {
                "fields": ("sender_name", "sender_email", "reply_to"),
                "description": (
                    "For Gmail SMTP, use the authenticated Gmail address or a verified "
                    "Gmail send-as alias. Replies go to Reply-to when provided."
                ),
            },
        ),
        ("Template controls", {"fields": ("allowed_variables", "enabled")}),
    )


@admin.register(Announcement)
class AnnouncementAdmin(SuperAdminOnlyAdmin):
    list_display = ("title", "enabled", "starts_at", "ends_at", "sort_order")
    list_filter = ("enabled",)


class FormFieldConfigurationInline(admin.TabularInline):
    model = FormFieldConfiguration
    extra = 0
    fields = ("key", "label", "placeholder", "options")


@admin.register(FormConfiguration)
class FormConfigurationAdmin(SuperAdminOnlyAdmin):
    list_display = ("name", "key", "updated_at")
    search_fields = ("name", "key", "heading", "description")
    inlines = (FormFieldConfigurationInline,)
    fieldsets = (
        ("Form content", {"fields": ("name", "key", "heading", "description")}),
        ("Submission messages", {"fields": ("submit_label", "success_message")}),
    )


@admin.register(ContentVersion)
class ContentVersionAdmin(SuperAdminOnlyAdmin):
    list_display = ("target_type", "target_id", "label", "created_by", "created_at")
    readonly_fields = ("target_type", "target_id", "label", "snapshot", "created_by", "created_at")


@admin.register(HomepageBanner)
class HomepageBannerAdmin(LimitCountingAdmin, SuperAdminOnlyAdmin):
    list_display = ("number", "internal_name", "status", "is_active", "display_order", "starts_at", "ends_at")
    list_filter = ("status", "is_active", "audience")
    search_fields = ("internal_name", "heading", "subheading")
    ordering = ("display_order", "number")


class ContentFieldForm(forms.ModelForm):
    class Meta:
        model = ContentField
        fields = ("label", "group", "default_value", "override_value", "max_chars", "status")

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        limit = self.instance.max_chars or 80
        for name in ("label", "group", "default_value", "max_chars"):
            self.fields[name].disabled = True
        widget = self.fields["override_value"].widget
        widget.attrs["maxlength"] = limit
        widget.attrs["data-char-limit"] = limit
        self.fields["override_value"].help_text = (
            f"Leave this empty and save to restore the original text. "
            f"Character limit reached messages apply at {limit} characters. This limit cannot be changed."
        )
        self.fields["default_value"].help_text = "Original AdmissionTeam text. Administrators cannot edit or replace this value."
        self.fields["max_chars"].help_text = "Fixed by application code."


@admin.register(ContentField)
class ContentFieldAdmin(LimitCountingAdmin, SuperAdminOnlyAdmin):
    form = ContentFieldForm
    list_display = ("label", "group", "character_usage", "has_override", "status")
    list_filter = ("group", "status")
    search_fields = ("label", "key", "value", "default_value")
    actions = ("restore_selected_defaults",)
    fields = ("label", "group", "default_value", "override_value", "max_chars", "status")

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False

    @admin.display(description="Characters")
    def character_usage(self, obj):
        return f"{obj.characters_used} / {obj.max_chars}"

    @admin.action(description="Clear override / restore original text")
    def restore_selected_defaults(self, request, queryset):
        for field in queryset:
            field.override_value = None
            field.save()
        self.message_user(request, "Selected text was restored to the original AdmissionTeam content.")


@admin.register(SectionAppearance)
class SectionAppearanceAdmin(SuperAdminOnlyAdmin):
    list_display = ("label", "page", "key", "is_enabled")
    readonly_fields = ("key", "label", "page")
    actions = ("restore_selected_styles",)

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False

    @admin.action(description="Clear colours / restore original section style")
    def restore_selected_styles(self, request, queryset):
        for section in queryset:
            for name in SECTION_STYLE_FIELDS:
                setattr(section, name, "")
            section.save()
        self.message_user(request, "Selected sections were restored to the original AdmissionTeam styles.")


@admin.register(CategoryConfiguration)
class CategoryConfigurationAdmin(SuperAdminOnlyAdmin):
    list_display = ("display_name", "category", "contact_number", "is_active", "display_order")
    list_filter = ("is_active",)
    search_fields = ("display_name", "heading", "contact_number")
    fieldsets = (
        (
            "Category",
            {"fields": ("category", "display_name", "is_active", "display_order")},
        ),
        (
            "Page content",
            {
                "fields": (
                    "title",
                    "description",
                    "heading",
                    "subtitle",
                    "banner",
                    "logo",
                )
            },
        ),
        (
            "Search metadata",
            {"fields": ("seo_title", "meta_description", "canonical_url")},
        ),
        (
            "Contact and actions",
            {
                "fields": (
                    "contact_number",
                    "whatsapp_number",
                    "enquiry_email",
                    "cta_text",
                    "cta_url",
                )
            },
        ),
    )


@admin.register(SocialLink)
class SocialLinkAdmin(SuperAdminOnlyAdmin):
    list_display = ("platform", "url", "display_order", "is_active", "open_in_new_tab")
    list_filter = ("is_active",)


class UrlTemplateAdminForm(forms.ModelForm):
    class Meta:
        model = UrlTemplate
        fields = "__all__"

    def clean_pattern(self):
        from .routing import validate_template

        try:
            return validate_template(
                self.cleaned_data.get("key", ""),
                self.cleaned_data.get("pattern", ""),
            )
        except DjangoValidationError as error:
            raise forms.ValidationError(error.messages) from error


@admin.register(UrlTemplate)
class UrlTemplateAdmin(SuperAdminOnlyAdmin):
    form = UrlTemplateAdminForm
    list_display = ("label", "key", "pattern", "is_active")
    list_filter = ("is_active",)
    search_fields = ("label", "key", "pattern")

    def formfield_for_dbfield(self, db_field, request, **kwargs):
        field = super().formfield_for_dbfield(db_field, request, **kwargs)
        if db_field.name == "pattern" and field:
            field.help_text = (
                "Choose a pattern already supported by the website. This changes "
                "the URL pattern rule, not the frontend's available listing filters. "
                "Use Page SEO & metadata to set titles and descriptions for a specific path."
            )
        return field


@admin.register(UrlRedirect)
class UrlRedirectAdmin(SuperAdminOnlyAdmin):
    list_display = ("source_path", "target_path", "is_permanent", "is_active")
    search_fields = ("source_path", "target_path", "note")


@admin.register(EmailTemplateVersion)
class EmailTemplateVersionAdmin(SuperAdminOnlyAdmin):
    list_display = ("template", "subject", "created_at")
    readonly_fields = ("template", "subject", "html_body", "text_body", "created_by", "created_at")


@admin.register(AuditLog)
class AuditLogAdmin(SuperAdminOnlyAdmin):
    list_display = ("action", "target_type", "target_id", "actor", "created_at")
    list_filter = ("action", "target_type")
    readonly_fields = ("actor", "action", "target_type", "target_id", "changes", "ip_address", "created_at")
