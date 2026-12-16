import re

from django.core.exceptions import ValidationError as DjangoValidationError
from rest_framework import serializers

from .emailing import allowed_variables, validate_template_text
from .models import (
    Announcement,
    AuditLog,
    BrandingSettings,
    CategoryConfiguration,
    ContentField,
    ContentVersion,
    EmailTemplate,
    EmailTemplateVersion,
    FormConfiguration,
    FormFieldConfiguration,
    FooterSettings,
    HomepageBanner,
    LegalDocument,
    MediaAsset,
    NavigationItem,
    NavigationMenu,
    PageSection,
    SEOSettings,
    SectionAppearance,
    SiteSettings,
    SocialLink,
    UrlRedirect,
    UrlTemplate,
    WebsitePage,
)
from .registry import (
    BRAND_COLORS,
    BRAND_DEFAULTS,
    BRAND_FONTS,
    LOCKED_CONTENT_FIELDS,
    NAV_LABEL_MAX,
    SECTION_STYLES,
    content_spec,
    limit_for,
    limit_message,
)
from .routing import dry_run, validate_template


class ImageUrlMixin:
    def get_file_url(self, obj):
        if not obj.file:
            return ""
        request = self.context.get("request")
        return request.build_absolute_uri(obj.file.url) if request else obj.file.url


class ModelCleanMixin:
    def validate(self, attrs):
        attrs = super().validate(attrs)
        instance = self.instance or self.Meta.model()
        for key, value in attrs.items():
            setattr(instance, key, value)
        try:
            instance.full_clean()
        except DjangoValidationError as exc:
            raise serializers.ValidationError(exc.message_dict if hasattr(exc, "message_dict") else exc.messages)
        for key in list(attrs):
            attrs[key] = getattr(instance, key)
        return attrs


class SiteSettingsSerializer(ModelCleanMixin, serializers.ModelSerializer):
    class Meta:
        model = SiteSettings
        exclude = ("singleton_id",)


class PublicSiteSettingsSerializer(serializers.ModelSerializer):
    class Meta:
        model = SiteSettings
        exclude = ("singleton_id", "backend_api_base_url")


class BrandingSettingsSerializer(serializers.ModelSerializer):
    theme_defaults = serializers.SerializerMethodField()
    overridden_fields = serializers.SerializerMethodField()

    class Meta:
        model = BrandingSettings
        exclude = ("singleton_id",)
        read_only_fields = ("overrides", "theme_defaults", "overridden_fields")

    def get_theme_defaults(self, obj):
        return BRAND_DEFAULTS

    def get_overridden_fields(self, obj):
        return sorted((obj.overrides or {}).keys())

    def to_representation(self, instance):
        data = super().to_representation(instance)
        overrides = instance.overrides or {}
        for key, default in BRAND_DEFAULTS.items():
            override = overrides.get(key)
            data[key] = default if override in (None, "") else override
        data.pop("overrides", None)
        return data

    def validate(self, attrs):
        initial = self.initial_data if isinstance(self.initial_data, dict) else {}
        if "overrides" in initial:
            raise serializers.ValidationError({
                "overrides": "Original defaults are fixed by the application and cannot be edited directly.",
            })
        for key in BRAND_COLORS:
            value = attrs.get(key)
            if value and not re.fullmatch(r"#[0-9A-Fa-f]{6}", str(value)):
                raise serializers.ValidationError({key: "Enter a hex colour such as #173F35."})
        if "font_family" in attrs and attrs["font_family"] not in BRAND_FONTS:
            raise serializers.ValidationError({"font_family": "Choose one of the available website fonts."})
        if "button_radius" in attrs and len(str(attrs["button_radius"])) > 12:
            raise serializers.ValidationError({"button_radius": limit_message(12)})
        return attrs

    def update(self, instance, validated_data):
        overrides = dict(instance.overrides or {})
        for key in BRAND_DEFAULTS:
            if key not in validated_data:
                continue
            incoming = validated_data.pop(key)
            default = BRAND_DEFAULTS[key]
            if incoming in (None, "") or incoming == default:
                overrides.pop(key, None)
            else:
                overrides[key] = incoming
        for key, default in BRAND_DEFAULTS.items():
            setattr(instance, key, default)
        instance.overrides = overrides
        return super().update(instance, validated_data)


class NavigationItemSerializer(serializers.ModelSerializer):
    class Meta:
        model = NavigationItem
        fields = "__all__"

    def validate_label(self, value):
        if len(value) > NAV_LABEL_MAX:
            raise serializers.ValidationError(limit_message(NAV_LABEL_MAX))
        return value


class NavigationMenuSerializer(serializers.ModelSerializer):
    items = NavigationItemSerializer(many=True, read_only=True)

    class Meta:
        model = NavigationMenu
        fields = "__all__"


class FooterSettingsSerializer(serializers.ModelSerializer):
    class Meta:
        model = FooterSettings
        exclude = ("singleton_id",)


class LegalDocumentSerializer(serializers.ModelSerializer):
    class Meta:
        model = LegalDocument
        fields = "__all__"
        read_only_fields = ("version", "updated_by", "created_at", "updated_at")


class PageSectionSerializer(serializers.ModelSerializer):
    class Meta:
        model = PageSection
        fields = "__all__"


class SEOSettingsSerializer(serializers.ModelSerializer):
    academic_year_code = serializers.CharField(
        source="academic_year.year_code",
        read_only=True,
        default="",
    )
    location_name = serializers.CharField(
        source="location.location_name",
        read_only=True,
        default="",
    )

    class Meta:
        model = SEOSettings
        fields = "__all__"
        read_only_fields = ("default_heading", "default_intro", "default_read_more")


class WebsitePageSerializer(serializers.ModelSerializer):
    sections = PageSectionSerializer(many=True, read_only=True)
    seo = SEOSettingsSerializer(read_only=True)

    class Meta:
        model = WebsitePage
        fields = "__all__"
        read_only_fields = ("created_by", "updated_by", "created_at", "updated_at", "published_at")


class MediaAssetSerializer(serializers.ModelSerializer):
    file_url = serializers.SerializerMethodField()

    class Meta:
        model = MediaAsset
        fields = "__all__"
        read_only_fields = ("uploaded_by", "created_at")

    def get_file_url(self, obj):
        if not obj.file:
            return ""
        request = self.context.get("request")
        return request.build_absolute_uri(obj.file.url) if request else obj.file.url


class EmailTemplateSerializer(serializers.ModelSerializer):
    class Meta:
        model = EmailTemplate
        fields = "__all__"
        read_only_fields = ("updated_by", "updated_at")

    def validate(self, attrs):
        attrs = super().validate(attrs)
        key = attrs.get("key", getattr(self.instance, "key", ""))
        subject = attrs.get("subject", getattr(self.instance, "subject", ""))
        content = attrs.get("content", getattr(self.instance, "content", ""))
        html_body = attrs.get("html_body", getattr(self.instance, "html_body", ""))
        text_body = attrs.get("text_body", getattr(self.instance, "text_body", ""))
        stored = attrs.get("allowed_variables", getattr(self.instance, "allowed_variables", None))
        try:
            validate_template_text(key, subject, content, html_body, text_body, stored_variables=stored or None)
        except DjangoValidationError as exc:
            raise serializers.ValidationError(exc.messages)
        if not attrs.get("allowed_variables") and not getattr(self.instance, "allowed_variables", None):
            attrs["allowed_variables"] = allowed_variables(key)
        return attrs


class ContentFieldSerializer(serializers.ModelSerializer):
    characters_used = serializers.IntegerField(read_only=True)
    characters_remaining = serializers.IntegerField(read_only=True)
    has_override = serializers.BooleanField(read_only=True)
    clear_override = serializers.BooleanField(write_only=True, required=False)

    class Meta:
        model = ContentField
        fields = (
            "id",
            "key",
            "label",
            "group",
            "value",
            "default_value",
            "override_value",
            "max_chars",
            "status",
            "has_override",
            "characters_used",
            "characters_remaining",
            "clear_override",
        )
        read_only_fields = (
            "key",
            "label",
            "group",
            "default_value",
            "max_chars",
            "has_override",
            "characters_used",
            "characters_remaining",
        )

    def validate(self, attrs):
        initial = self.initial_data if isinstance(self.initial_data, dict) else {}
        locked = [name for name in LOCKED_CONTENT_FIELDS if name in initial]
        if locked:
            raise serializers.ValidationError({
                name: "Character limits and original defaults are fixed by the application and cannot be changed."
                for name in locked
            })
        if not self.instance:
            key = initial.get("key")
            if not content_spec(key):
                raise serializers.ValidationError({
                    "key": "Content fields are defined by the application and cannot be created with a custom limit.",
                })
        if attrs.get("clear_override"):
            attrs["override_value"] = None
        elif "value" in attrs and "override_value" not in initial:
            attrs["override_value"] = attrs["value"]
        attrs.pop("value", None)
        attrs.pop("clear_override", None)
        if "override_value" not in attrs:
            return attrs
        override = attrs["override_value"]
        if override is None or str(override).strip() == "":
            attrs["override_value"] = None
            return attrs
        key = self.instance.key if self.instance else initial.get("key")
        limit = limit_for(key, getattr(self.instance, "max_chars", None))
        if len(override) > limit:
            raise serializers.ValidationError({
                "value": limit_message(limit),
                "override_value": limit_message(limit),
            })
        return attrs

    def update(self, instance, validated_data):
        if "override_value" in validated_data:
            instance.override_value = validated_data["override_value"]
        if "status" in validated_data:
            instance.status = validated_data["status"]
        instance.save()
        return instance


class SectionAppearanceSerializer(ModelCleanMixin, serializers.ModelSerializer):
    class Meta:
        model = SectionAppearance
        fields = "__all__"
        read_only_fields = ("key", "label", "page")

    def validate(self, attrs):
        initial = self.initial_data if isinstance(self.initial_data, dict) else {}
        if self.instance and "key" in initial and initial["key"] != self.instance.key:
            raise serializers.ValidationError({
                "key": "Section identity is fixed by the application and cannot be changed.",
            })
        return super().validate(attrs)


class HomepageBannerSerializer(ModelCleanMixin, serializers.ModelSerializer):
    class Meta:
        model = HomepageBanner
        fields = "__all__"


class CategoryConfigurationSerializer(ModelCleanMixin, serializers.ModelSerializer):
    class Meta:
        model = CategoryConfiguration
        fields = "__all__"


class SocialLinkSerializer(serializers.ModelSerializer):
    class Meta:
        model = SocialLink
        fields = "__all__"


class UrlTemplateSerializer(serializers.ModelSerializer):
    preview = serializers.SerializerMethodField()

    class Meta:
        model = UrlTemplate
        fields = "__all__"

    def get_preview(self, obj):
        from .routing import render_pattern
        return render_pattern(obj.pattern)

    def validate(self, attrs):
        key = attrs.get("key", getattr(self.instance, "key", ""))
        pattern = attrs.get("pattern", getattr(self.instance, "pattern", ""))
        try:
            attrs["pattern"] = validate_template(key, pattern)
        except DjangoValidationError as exc:
            raise serializers.ValidationError(exc.message_dict)
        return attrs


class UrlDryRunSerializer(serializers.Serializer):
    pattern = serializers.CharField()

    def validate(self, attrs):
        template = self.context["template"]
        try:
            attrs["result"] = dry_run(template, attrs["pattern"])
        except DjangoValidationError as exc:
            raise serializers.ValidationError(exc.message_dict)
        return attrs


class UrlRedirectSerializer(ModelCleanMixin, serializers.ModelSerializer):
    class Meta:
        model = UrlRedirect
        fields = "__all__"


class EmailTemplateVersionSerializer(serializers.ModelSerializer):
    class Meta:
        model = EmailTemplateVersion
        fields = "__all__"


class AnnouncementSerializer(serializers.ModelSerializer):
    class Meta:
        model = Announcement
        fields = "__all__"


class FormFieldConfigurationSerializer(serializers.ModelSerializer):
    class Meta:
        model = FormFieldConfiguration
        fields = "__all__"


class FormConfigurationSerializer(serializers.ModelSerializer):
    fields = FormFieldConfigurationSerializer(many=True, read_only=True)

    class Meta:
        model = FormConfiguration
        fields = "__all__"


class ContentVersionSerializer(serializers.ModelSerializer):
    class Meta:
        model = ContentVersion
        fields = "__all__"


class AuditLogSerializer(serializers.ModelSerializer):
    class Meta:
        model = AuditLog
        fields = "__all__"
