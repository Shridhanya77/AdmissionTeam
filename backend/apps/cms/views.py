from django.core.cache import cache
from django.db import transaction
from django.db.models import Q
from django.utils import timezone
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.permissions import AllowAny
from rest_framework.response import Response

from .emailing import render_email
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
    SectionAppearance,
    SocialLink,
    UrlRedirect,
    UrlTemplate,
    WebsitePage,
    _normalise_path,
)
from .signals import PUBLIC_CONFIG_CACHE_KEY
from .permissions import IsSuperAdmin
from .registry import BRAND_DEFAULTS, BRAND_IMAGES, PAGE_GROUPS
from .restore import (
    restore_content_field,
    restore_groups,
    restore_page,
    restore_website,
    write_restore_audit,
    _clear_branding,
)
from .serializers import (
    AnnouncementSerializer,
    AuditLogSerializer,
    BrandingSettingsSerializer,
    ContentVersionSerializer,
    EmailTemplateSerializer,
    FormConfigurationSerializer,
    FormFieldConfigurationSerializer,
    FooterSettingsSerializer,
    LegalDocumentSerializer,
    MediaAssetSerializer,
    NavigationItemSerializer,
    NavigationMenuSerializer,
    PageSectionSerializer,
    CategoryConfigurationSerializer,
    ContentFieldSerializer,
    SectionAppearanceSerializer,
    EmailTemplateVersionSerializer,
    HomepageBannerSerializer,
    PublicSiteSettingsSerializer,
    SEOSettingsSerializer,
    SiteSettingsSerializer,
    SocialLinkSerializer,
    UrlDryRunSerializer,
    UrlRedirectSerializer,
    UrlTemplateSerializer,
    WebsitePageSerializer,
)


def audit(request, action_name, obj, changes=None):
    ip_address = request.META.get("REMOTE_ADDR")
    AuditLog.objects.create(
        actor=request.user if request.user.is_authenticated else None,
        action=action_name,
        target_type=obj.__class__.__name__,
        target_id=str(getattr(obj, "pk", "")),
        changes=changes or {},
        ip_address=ip_address,
    )


class PublicConfigViewSet(viewsets.ViewSet):
    permission_classes = [AllowAny]

    def list(self, request):
        cached = cache.get(PUBLIC_CONFIG_CACHE_KEY)
        if cached is not None:
            return Response(cached)
        branding = BrandingSettings.load()
        footer = FooterSettings.load()
        settings_obj = SiteSettings.load()
        menus = NavigationMenu.objects.filter(enabled=True).prefetch_related("items")
        now = timezone.now()
        announcements = Announcement.objects.filter(
            enabled=True,
        ).filter(
            Q(starts_at__isnull=True) | Q(starts_at__lte=now)
        ).filter(
            Q(ends_at__isnull=True) | Q(ends_at__gte=now)
        )
        forms = FormConfiguration.objects.filter(
            enabled=True,
        ).prefetch_related("fields")
        banners = HomepageBanner.objects.filter(
            is_active=True,
            status__in=(HomepageBanner.STATUS_PUBLISHED, HomepageBanner.STATUS_SCHEDULED),
        ).filter(
            Q(starts_at__isnull=True) | Q(starts_at__lte=now)
        ).filter(
            Q(ends_at__isnull=True) | Q(ends_at__gte=now)
        )
        payload = {
            "settings": PublicSiteSettingsSerializer(settings_obj, context={"request": request}).data,
            "branding": BrandingSettingsSerializer(branding, context={"request": request}).data,
            "footer": FooterSettingsSerializer(footer, context={"request": request}).data,
            "menus": NavigationMenuSerializer(menus, many=True, context={"request": request}).data,
            "announcements": AnnouncementSerializer(announcements, many=True, context={"request": request}).data,
            "forms": FormConfigurationSerializer(forms, many=True, context={"request": request}).data,
            "banners": HomepageBannerSerializer(banners, many=True, context={"request": request}).data,
            "content": ContentFieldSerializer(
                ContentField.objects.filter(status="published"),
                many=True,
            ).data,
            "categories": CategoryConfigurationSerializer(
                CategoryConfiguration.objects.filter(is_active=True),
                many=True,
                context={"request": request},
            ).data,
            "seo": SEOSettingsSerializer(
                SEOSettings.objects.select_related("board", "academic_year").filter(
                    sitemap_include=True,
                    is_active=True,
                ),
                many=True,
                context={"request": request},
            ).data,
            "social_links": SocialLinkSerializer(
                SocialLink.objects.filter(is_active=True),
                many=True,
            ).data,
            "section_styles": SectionAppearanceSerializer(
                SectionAppearance.objects.all(),
                many=True,
            ).data,
        }
        cache.set(PUBLIC_CONFIG_CACHE_KEY, payload, 60)
        return Response(payload)


class SingletonViewSetMixin:
    def retrieve(self, request, pk=None):
        obj = self.model.load()
        return Response(self.serializer_class(obj, context={"request": request}).data)

    def update(self, request, pk=None):
        obj = self.model.load()
        snapshot = self.serializer_class(obj, context={"request": request}).data
        serializer = self.serializer_class(
            obj,
            data=request.data,
            partial=(request.method == "PATCH"),
            context={"request": request},
        )
        serializer.is_valid(raise_exception=True)
        with transaction.atomic():
            serializer.save()
            audit(request, "update", obj)
            ContentVersion.objects.create(
                target_type=self.model.__name__,
                target_id=str(obj.pk),
                label="Published configuration",
                snapshot=snapshot,
                created_by=request.user,
            )
        return Response(self.serializer_class(obj, context={"request": request}).data)

    partial_update = update


class SiteSettingsViewSet(SingletonViewSetMixin, viewsets.ViewSet):
    model = SiteSettings
    serializer_class = SiteSettingsSerializer
    permission_classes = [IsSuperAdmin]


class BrandingSettingsViewSet(SingletonViewSetMixin, viewsets.ViewSet):
    model = BrandingSettings
    serializer_class = BrandingSettingsSerializer
    permission_classes = [IsSuperAdmin]

    @action(detail=True, methods=["post"])
    def restore(self, request, pk=None):
        if request.data.get("all") is True:
            if request.data.get("confirm") != "RESTORE BRANDING":
                return Response(
                    {"detail": "Confirm this restoration by sending confirm='RESTORE BRANDING'."},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            branding = _clear_branding(images=(*BRAND_IMAGES, "hero_video"))
            cleared = {"keys": list(BRAND_DEFAULTS), "images": [*BRAND_IMAGES, "hero_video"]}
        else:
            keys = request.data.get("keys") or []
            images = request.data.get("images") or []
            unknown = [key for key in keys if key not in BRAND_DEFAULTS]
            bad_images = [name for name in images if name not in (*BRAND_IMAGES, "hero_video")]
            if unknown or bad_images or (not keys and not images):
                return Response(
                    {"detail": "Choose branding fields to restore."},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            branding = _clear_branding(keys=keys, images=images)
            cleared = {"keys": keys, "images": images}
        write_restore_audit(request, "BrandingSettings", branding.pk, cleared)
        return Response(self.serializer_class(branding, context={"request": request}).data)


class FooterSettingsViewSet(SingletonViewSetMixin, viewsets.ViewSet):
    model = FooterSettings
    serializer_class = FooterSettingsSerializer
    permission_classes = [IsSuperAdmin]


class SuperAdminModelViewSet(viewsets.ModelViewSet):
    permission_classes = [IsSuperAdmin]

    def perform_create(self, serializer):
        obj = serializer.save()
        audit(self.request, "create", obj)

    def perform_update(self, serializer):
        obj = serializer.instance
        snapshot = self.get_serializer(obj).data
        obj = serializer.save()
        audit(self.request, "update", obj)
        ContentVersion.objects.create(
            target_type=obj.__class__.__name__,
            target_id=str(obj.pk),
            label="Previous version",
            snapshot=snapshot,
            created_by=self.request.user,
        )

    def perform_destroy(self, instance):
        audit(self.request, "delete", instance)
        instance.delete()


class NavigationMenuViewSet(SuperAdminModelViewSet):
    queryset = NavigationMenu.objects.all().prefetch_related("items")
    serializer_class = NavigationMenuSerializer


class NavigationItemViewSet(SuperAdminModelViewSet):
    queryset = NavigationItem.objects.all().select_related("menu", "parent")
    serializer_class = NavigationItemSerializer


class FooterViewSet(SuperAdminModelViewSet):
    queryset = FooterSettings.objects.all()
    serializer_class = FooterSettingsSerializer


class LegalDocumentViewSet(SuperAdminModelViewSet):
    queryset = LegalDocument.objects.all()
    serializer_class = LegalDocumentSerializer

    def perform_update(self, serializer):
        obj = serializer.instance
        obj.version += 1
        super().perform_update(serializer)
        obj.refresh_from_db()
        obj.updated_by = self.request.user
        obj.save(update_fields=["updated_by", "updated_at"])


class WebsitePageViewSet(SuperAdminModelViewSet):
    queryset = WebsitePage.objects.all().prefetch_related("sections", "seo")
    serializer_class = WebsitePageSerializer
    lookup_field = "slug"

    @action(detail=True, methods=["post"])
    def publish(self, request, slug=None):
        page = self.get_object()
        page.status = WebsitePage.STATUS_PUBLISHED
        page.published_at = timezone.now()
        page.scheduled_at = None
        page.updated_by = request.user
        page.save(update_fields=["status", "published_at", "scheduled_at", "updated_by", "updated_at"])
        audit(request, "publish", page)
        return Response(self.get_serializer(page).data)

    @action(detail=True, methods=["post"])
    def unpublish(self, request, slug=None):
        page = self.get_object()
        page.status = WebsitePage.STATUS_ARCHIVED
        page.updated_by = request.user
        page.save(update_fields=["status", "updated_by", "updated_at"])
        audit(request, "unpublish", page)
        return Response(self.get_serializer(page).data)


class PublicPageViewSet(viewsets.ReadOnlyModelViewSet):
    permission_classes = [AllowAny]
    serializer_class = WebsitePageSerializer
    lookup_field = "slug"

    def get_queryset(self):
        now = timezone.now()
        return WebsitePage.objects.filter(status=WebsitePage.STATUS_PUBLISHED).filter(
            Q(published_at__isnull=True) | Q(published_at__lte=now)
        ).prefetch_related("sections", "seo")


class PublicLegalDocumentViewSet(viewsets.ReadOnlyModelViewSet):
    permission_classes = [AllowAny]
    serializer_class = LegalDocumentSerializer
    lookup_field = "slug"

    def get_queryset(self):
        return LegalDocument.objects.filter(status=LegalDocument.STATUS_PUBLISHED)


class PublicSEOViewSet(viewsets.ViewSet):
    permission_classes = [AllowAny]

    def list(self, request):
        path = request.query_params.get("path", "").strip()
        if not path.startswith("/"):
            return Response({"detail": "A page path is required."}, status=status.HTTP_400_BAD_REQUEST)
        path = path.rstrip("/") or "/"
        setting = SEOSettings.objects.filter(
            key__in=(path, f"{path}/"),
            is_active=True,
        ).first()
        if setting is None:
            return Response({})
        return Response(SEOSettingsSerializer(setting, context={"request": request}).data)


class PageSectionViewSet(SuperAdminModelViewSet):
    queryset = PageSection.objects.all().select_related("page")
    serializer_class = PageSectionSerializer


class SEOSettingsViewSet(SuperAdminModelViewSet):
    queryset = SEOSettings.objects.all().select_related("page")
    serializer_class = SEOSettingsSerializer
    pagination_class = None


class MediaAssetViewSet(SuperAdminModelViewSet):
    queryset = MediaAsset.objects.all()
    serializer_class = MediaAssetSerializer

    def perform_create(self, serializer):
        obj = serializer.save(uploaded_by=self.request.user)
        audit(self.request, "upload", obj)


class EmailTemplateViewSet(SuperAdminModelViewSet):
    queryset = EmailTemplate.objects.all().prefetch_related("versions")
    serializer_class = EmailTemplateSerializer

    def perform_update(self, serializer):
        obj = serializer.instance
        EmailTemplateVersion.objects.create(
            template=obj,
            subject=obj.subject,
            html_body=obj.html_body or obj.content,
            text_body=obj.text_body or obj.content,
            created_by=self.request.user,
        )
        super().perform_update(serializer)

    @action(detail=True, methods=["post"])
    def send_test(self, request, pk=None):
        template = self.get_object()
        recipient = getattr(request.user, "email", "")
        if not recipient:
            return Response({"detail": "Your account has no email address."}, status=status.HTTP_400_BAD_REQUEST)
        rendered = render_email(template, {
            "user_name": request.user.get_full_name() or request.user.get_username(),
            "user_email": recipient,
            "otp_code": "000000",
            "site_name": SiteSettings.load().website_name,
            "site_url": SiteSettings.load().canonical_website_url or SiteSettings.load().website_url,
            "support_email": SiteSettings.load().support_email,
            "support_phone": SiteSettings.load().support_phone,
            "institution_name": "Sample Institution",
            "institution_category": "Boarding Schools",
            "payment_amount": "0",
            "transaction_id": "TEST",
            "verification_link": SiteSettings.load().website_url,
        })
        from apps.notifications.email_provider import (
            DjangoSmtpEmailProvider,
            get_otp_email_provider,
        )

        provider = get_otp_email_provider()
        email_kwargs = {
            "recipient": recipient,
            "subject": f"[Test] {rendered['subject']}",
            "text": rendered["text"],
            "html": rendered["html"],
            "idempotency_key": f"cms-test-{template.pk}-{request.user.pk}",
        }
        if isinstance(provider, DjangoSmtpEmailProvider):
            email_kwargs.update(
                sender_email=rendered["sender_email"],
                sender_name=rendered["sender_name"],
                reply_to=rendered["reply_to"],
            )
        provider.send(**email_kwargs)
        return Response({"detail": f"Test email sent to {recipient}."})


class HomepageBannerViewSet(SuperAdminModelViewSet):
    queryset = HomepageBanner.objects.all()
    serializer_class = HomepageBannerSerializer
    pagination_class = None


class ContentFieldViewSet(SuperAdminModelViewSet):
    queryset = ContentField.objects.all()
    serializer_class = ContentFieldSerializer
    pagination_class = None
    http_method_names = ["get", "patch", "put", "head", "options", "post"]

    def create(self, request, *args, **kwargs):
        return Response(
            {"detail": "Content fields are defined by the application and cannot be added from the admin API."},
            status=status.HTTP_405_METHOD_NOT_ALLOWED,
        )

    @action(detail=True, methods=["post"])
    def restore(self, request, pk=None):
        field = restore_content_field(self.get_object())
        write_restore_audit(request, "ContentField", field.pk, {"key": field.key})
        return Response(self.get_serializer(field).data)

    @action(detail=False, methods=["post"], url_path="restore-defaults")
    def restore_defaults(self, request):
        scope = request.data.get("scope")
        confirm = request.data.get("confirm")
        if scope == "group":
            group = request.data.get("group")
            if group not in {name for names in PAGE_GROUPS.values() for name in names}:
                return Response({"detail": "Unknown content section."}, status=status.HTTP_400_BAD_REQUEST)
            if confirm != "RESTORE SECTION":
                return Response(
                    {"detail": "Confirm this restoration by sending confirm='RESTORE SECTION'."},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            result = restore_groups([group])
        elif scope == "page":
            page = request.data.get("page")
            if page not in PAGE_GROUPS:
                return Response({"detail": "Unknown page."}, status=status.HTTP_400_BAD_REQUEST)
            if confirm != "RESTORE PAGE":
                return Response(
                    {"detail": "Confirm this restoration by sending confirm='RESTORE PAGE'."},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            result = restore_page(page)
        elif scope == "website":
            if confirm != "RESTORE WEBSITE":
                return Response(
                    {"detail": "Confirm this restoration by sending confirm='RESTORE WEBSITE'."},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            result = restore_website()
        else:
            return Response({"detail": "Choose a field, section, page, or website scope."}, status=status.HTTP_400_BAD_REQUEST)
        write_restore_audit(request, "ContentField", scope, {**result, "scope": scope})
        return Response(result)


class SectionAppearanceViewSet(SuperAdminModelViewSet):
    queryset = SectionAppearance.objects.all()
    serializer_class = SectionAppearanceSerializer
    pagination_class = None
    http_method_names = ["get", "patch", "put", "head", "options", "post"]

    def create(self, request, *args, **kwargs):
        return Response(
            {"detail": "Sections are defined by the application and cannot be added from the admin API."},
            status=status.HTTP_405_METHOD_NOT_ALLOWED,
        )

    @action(detail=True, methods=["post"])
    def restore(self, request, pk=None):
        section = self.get_object()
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
            setattr(section, name, "")
        section.save()
        write_restore_audit(request, "SectionAppearance", section.pk, {"key": section.key})
        return Response(self.get_serializer(section).data)


class CategoryConfigurationViewSet(SuperAdminModelViewSet):
    queryset = CategoryConfiguration.objects.all()
    serializer_class = CategoryConfigurationSerializer
    pagination_class = None


class SocialLinkViewSet(SuperAdminModelViewSet):
    queryset = SocialLink.objects.all()
    serializer_class = SocialLinkSerializer


class UrlTemplateViewSet(SuperAdminModelViewSet):
    queryset = UrlTemplate.objects.all()
    serializer_class = UrlTemplateSerializer

    @action(detail=True, methods=["post"])
    def dry_run(self, request, pk=None):
        template = self.get_object()
        serializer = UrlDryRunSerializer(data=request.data, context={"template": template})
        serializer.is_valid(raise_exception=True)
        return Response(serializer.validated_data["result"])

    @action(detail=True, methods=["post"])
    def apply(self, request, pk=None):
        if request.data.get("confirm") is not True:
            return Response(
                {"detail": "Set confirm to true after reviewing the dry run. Institution slugs are not rewritten."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        template = self.get_object()
        serializer = UrlDryRunSerializer(data=request.data, context={"template": template})
        serializer.is_valid(raise_exception=True)
        result = serializer.validated_data["result"]
        from .routing import validate_template

        template.pattern = validate_template(template.key, request.data.get("pattern"))
        template.save(update_fields=["pattern"])
        audit(request, "apply_url_template", template, {"pattern": template.pattern, "slugs_modified": False})
        return Response({**result, "pattern": template.pattern, "slugs_modified": False})


class UrlRedirectViewSet(SuperAdminModelViewSet):
    queryset = UrlRedirect.objects.all()
    serializer_class = UrlRedirectSerializer


class PublicRedirectViewSet(viewsets.ViewSet):
    permission_classes = [AllowAny]

    def list(self, request):
        path = _normalise_path(request.query_params.get("path", ""))
        redirect = UrlRedirect.objects.filter(source_path=path, is_active=True).first()
        if redirect is None:
            return Response({"detail": "No redirect."}, status=status.HTTP_404_NOT_FOUND)
        if redirect.target_path == path:
            return Response({"detail": "Redirect loop blocked."}, status=status.HTTP_409_CONFLICT)
        return Response({
            "target": redirect.target_path,
            "permanent": redirect.is_permanent,
        })


class EmailTemplateVersionViewSet(viewsets.ReadOnlyModelViewSet):
    permission_classes = [IsSuperAdmin]
    queryset = EmailTemplateVersion.objects.all().select_related("template", "created_by")
    serializer_class = EmailTemplateVersionSerializer


class AnnouncementViewSet(SuperAdminModelViewSet):
    queryset = Announcement.objects.all()
    serializer_class = AnnouncementSerializer


class FormConfigurationViewSet(SuperAdminModelViewSet):
    queryset = FormConfiguration.objects.all().prefetch_related("fields")
    serializer_class = FormConfigurationSerializer


class FormFieldConfigurationViewSet(SuperAdminModelViewSet):
    queryset = FormFieldConfiguration.objects.all().select_related("form")
    serializer_class = FormFieldConfigurationSerializer


class ContentVersionViewSet(viewsets.ReadOnlyModelViewSet):
    permission_classes = [IsSuperAdmin]
    queryset = ContentVersion.objects.all().select_related("created_by")
    serializer_class = ContentVersionSerializer


class AuditLogViewSet(viewsets.ReadOnlyModelViewSet):
    permission_classes = [IsSuperAdmin]
    queryset = AuditLog.objects.all().select_related("actor")
    serializer_class = AuditLogSerializer
