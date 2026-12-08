from rest_framework import serializers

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


class ImageUrlMixin:
    def get_file_url(self, obj):
        if not obj.file:
            return ""
        request = self.context.get("request")
        return request.build_absolute_uri(obj.file.url) if request else obj.file.url


class SiteSettingsSerializer(serializers.ModelSerializer):
    class Meta:
        model = SiteSettings
        exclude = ("singleton_id",)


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


class AnnouncementSerializer(serializers.ModelSerializer):
    class Meta:
        model = Announcement
        fields = "__all__"


class ContentVersionSerializer(serializers.ModelSerializer):
    class Meta:
        model = ContentVersion
        fields = "__all__"


class AuditLogSerializer(serializers.ModelSerializer):
    class Meta:
        model = AuditLog
        fields = "__all__"
