from django.urls import include, path
from rest_framework.routers import DefaultRouter

from .views import (
    AnnouncementViewSet,
    AuditLogViewSet,
    BrandingSettingsViewSet,
    ContentVersionViewSet,
    EmailTemplateViewSet,
    FooterSettingsViewSet,
    LegalDocumentViewSet,
    MediaAssetViewSet,
    NavigationItemViewSet,
    NavigationMenuViewSet,
    PageSectionViewSet,
    PublicConfigViewSet,
    PublicLegalDocumentViewSet,
    PublicPageViewSet,
    SEOSettingsViewSet,
    SiteSettingsViewSet,
    WebsitePageViewSet,
)

app_name = "cms"

router = DefaultRouter()
router.register("config", PublicConfigViewSet, basename="cms-config")
router.register("settings", SiteSettingsViewSet, basename="cms-settings")
router.register("branding", BrandingSettingsViewSet, basename="cms-branding")
router.register("footer", FooterSettingsViewSet, basename="cms-footer")
router.register("menus", NavigationMenuViewSet, basename="cms-menu")
router.register("menu-items", NavigationItemViewSet, basename="cms-menu-item")
router.register("pages", WebsitePageViewSet, basename="cms-admin-page")
router.register("public-pages", PublicPageViewSet, basename="cms-public-page")
router.register("public-legal", PublicLegalDocumentViewSet, basename="cms-public-legal")
router.register("sections", PageSectionViewSet, basename="cms-section")
router.register("seo", SEOSettingsViewSet, basename="cms-seo")
router.register("legal", LegalDocumentViewSet, basename="cms-legal")
router.register("media", MediaAssetViewSet, basename="cms-media")
router.register("email-templates", EmailTemplateViewSet, basename="cms-email-template")
router.register("announcements", AnnouncementViewSet, basename="cms-announcement")
router.register("versions", ContentVersionViewSet, basename="cms-version")
router.register("audit", AuditLogViewSet, basename="cms-audit")

urlpatterns = [path("", include(router.urls))]
