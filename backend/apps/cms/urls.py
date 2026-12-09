from django.urls import include, path
from rest_framework.routers import DefaultRouter

from .views import (
    AnnouncementViewSet,
    AuditLogViewSet,
    BrandingSettingsViewSet,
    ContentVersionViewSet,
    EmailTemplateViewSet,
    FormConfigurationViewSet,
    FormFieldConfigurationViewSet,
    FooterSettingsViewSet,
    LegalDocumentViewSet,
    MediaAssetViewSet,
    NavigationItemViewSet,
    NavigationMenuViewSet,
    PageSectionViewSet,
    PublicConfigViewSet,
    PublicLegalDocumentViewSet,
    CategoryConfigurationViewSet,
    ContentFieldViewSet,
    SectionAppearanceViewSet,
    EmailTemplateVersionViewSet,
    HomepageBannerViewSet,
    PublicPageViewSet,
    PublicRedirectViewSet,
    PublicSEOViewSet,
    SEOSettingsViewSet,
    SocialLinkViewSet,
    UrlRedirectViewSet,
    UrlTemplateViewSet,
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
router.register("public-seo", PublicSEOViewSet, basename="cms-public-seo")
router.register("sections", PageSectionViewSet, basename="cms-section")
router.register("seo", SEOSettingsViewSet, basename="cms-seo")
router.register("legal", LegalDocumentViewSet, basename="cms-legal")
router.register("media", MediaAssetViewSet, basename="cms-media")
router.register("email-templates", EmailTemplateViewSet, basename="cms-email-template")
router.register("forms", FormConfigurationViewSet, basename="cms-form")
router.register("form-fields", FormFieldConfigurationViewSet, basename="cms-form-field")
router.register("announcements", AnnouncementViewSet, basename="cms-announcement")
router.register("versions", ContentVersionViewSet, basename="cms-version")
router.register("audit", AuditLogViewSet, basename="cms-audit")
router.register("banners", HomepageBannerViewSet, basename="cms-banner")
router.register("content-fields", ContentFieldViewSet, basename="cms-content-field")
router.register("section-styles", SectionAppearanceViewSet, basename="cms-section-style")
router.register("categories", CategoryConfigurationViewSet, basename="cms-category")
router.register("social-links", SocialLinkViewSet, basename="cms-social")
router.register("url-templates", UrlTemplateViewSet, basename="cms-url-template")
router.register("redirects", UrlRedirectViewSet, basename="cms-redirect")
router.register("public-redirects", PublicRedirectViewSet, basename="cms-public-redirect")
router.register("email-template-versions", EmailTemplateVersionViewSet, basename="cms-email-version")

urlpatterns = [path("", include(router.urls))]
