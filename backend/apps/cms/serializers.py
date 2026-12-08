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
    SiteSettings,
    SocialLink,
    UrlRedirect,
    UrlTemplate,
    WebsitePage,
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
    class Meta:
        model = BrandingSettings
        exclude = ("singleton_id",)


class NavigationItemSerializer(serializers.ModelSerializer):
    class Meta:
        model = NavigationItem
        fields = "__all__"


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
    class Meta:
        model = SEOSettings
        fields = "__all__"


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


class ContentFieldSerializer(ModelCleanMixin, serializers.ModelSerializer):
    characters_used = serializers.IntegerField(read_only=True)
    characters_remaining = serializers.IntegerField(read_only=True)

    class Meta:
        model = ContentField
        fields = "__all__"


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
