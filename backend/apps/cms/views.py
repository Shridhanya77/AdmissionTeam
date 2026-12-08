from django.db import transaction
from django.db.models import Q
from django.utils import timezone
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response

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
from .permissions import IsSuperAdmin
from .serializers import (
    AnnouncementSerializer,
    AuditLogSerializer,
    BrandingSettingsSerializer,
    ContentVersionSerializer,
    EmailTemplateSerializer,
    FooterSettingsSerializer,
    LegalDocumentSerializer,
    MediaAssetSerializer,
    NavigationItemSerializer,
    NavigationMenuSerializer,
    PageSectionSerializer,
    SEOSettingsSerializer,
    SiteSettingsSerializer,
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
        return Response({
            "settings": SiteSettingsSerializer(settings_obj, context={"request": request}).data,
            "branding": BrandingSettingsSerializer(branding, context={"request": request}).data,
            "footer": FooterSettingsSerializer(footer, context={"request": request}).data,
            "menus": NavigationMenuSerializer(menus, many=True, context={"request": request}).data,
            "announcements": AnnouncementSerializer(announcements, many=True, context={"request": request}).data,
        })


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


class PageSectionViewSet(SuperAdminModelViewSet):
    queryset = PageSection.objects.all().select_related("page")
    serializer_class = PageSectionSerializer


class SEOSettingsViewSet(SuperAdminModelViewSet):
    queryset = SEOSettings.objects.all().select_related("page")
    serializer_class = SEOSettingsSerializer


class MediaAssetViewSet(SuperAdminModelViewSet):
    queryset = MediaAsset.objects.all()
    serializer_class = MediaAssetSerializer

    def perform_create(self, serializer):
        obj = serializer.save(uploaded_by=self.request.user)
        audit(self.request, "upload", obj)


class EmailTemplateViewSet(SuperAdminModelViewSet):
    queryset = EmailTemplate.objects.all()
    serializer_class = EmailTemplateSerializer


class AnnouncementViewSet(SuperAdminModelViewSet):
    queryset = Announcement.objects.all()
    serializer_class = AnnouncementSerializer


class ContentVersionViewSet(viewsets.ReadOnlyModelViewSet):
    permission_classes = [IsSuperAdmin]
    queryset = ContentVersion.objects.all().select_related("created_by")
    serializer_class = ContentVersionSerializer


class AuditLogViewSet(viewsets.ReadOnlyModelViewSet):
    permission_classes = [IsSuperAdmin]
    queryset = AuditLog.objects.all().select_related("actor")
    serializer_class = AuditLogSerializer
