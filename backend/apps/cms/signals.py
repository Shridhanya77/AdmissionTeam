from django.core.cache import cache
from django.db.models.signals import post_delete, post_save

from .models import (
    Announcement,
    BrandingSettings,
    CategoryConfiguration,
    ContentField,
    FooterSettings,
    HomepageBanner,
    NavigationMenu,
    SEOSettings,
    SectionAppearance,
    SiteSettings,
    SocialLink,
    UrlRedirect,
)

PUBLIC_CONFIG_CACHE_KEY = "cms:public-config:v4"


def invalidate_public_config(**kwargs):
    cache.delete(PUBLIC_CONFIG_CACHE_KEY)


def seed_listing_pages(**kwargs):
    from .seo_landings import sync_seo_landings

    sync_seo_landings()


from apps.geography.models import State
from apps.schools.models import Board

post_save.connect(seed_listing_pages, sender=State)
post_save.connect(seed_listing_pages, sender=Board)

for model in (
    SectionAppearance,
    SiteSettings,
    BrandingSettings,
    FooterSettings,
    NavigationMenu,
    Announcement,
    HomepageBanner,
    ContentField,
    CategoryConfiguration,
    SEOSettings,
    SocialLink,
    UrlRedirect,
):
    post_save.connect(invalidate_public_config, sender=model)
    post_delete.connect(invalidate_public_config, sender=model)
