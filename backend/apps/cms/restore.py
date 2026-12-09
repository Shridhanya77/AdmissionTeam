"""Clear administrator overrides without deleting business data or media files."""

from .models import AuditLog, BrandingSettings, ContentField, SectionAppearance
from .registry import BRAND_DEFAULTS, BRAND_IMAGES, PAGE_GROUPS, SECTION_STYLE_FIELDS, SECTION_STYLES


def _clear_content(queryset):
    restored = 0
    for field in queryset:
        if field.override_value is None:
            continue
        field.override_value = None
        field.save()
        restored += 1
    return restored


def _clear_sections(queryset):
    restored = 0
    for section in queryset:
        changed = False
        for name in SECTION_STYLE_FIELDS:
            if getattr(section, name):
                setattr(section, name, "")
                changed = True
        if not section.is_enabled:
            section.is_enabled = True
            changed = True
        if changed:
            section.save()
            restored += 1
    return restored


def _clear_branding(keys=None, images=None):
    branding = BrandingSettings.load()
    overrides = dict(branding.overrides or {})
    selected = list(BRAND_DEFAULTS) if keys is None else list(keys)
    for key in selected:
        overrides.pop(key, None)
    branding.overrides = overrides
    for name in images or []:
        if name in BRAND_IMAGES or name == "hero_video":
            setattr(branding, name, None)
    branding.save()
    return branding


def restore_content_field(field):
    field.override_value = None
    field.save()
    return field


def restore_groups(groups):
    content = _clear_content(ContentField.objects.filter(group__in=groups))
    pages = {spec["page"] for spec in SECTION_STYLES.values() if spec["page"] in groups}
    sections = _clear_sections(SectionAppearance.objects.filter(page__in=pages))
    return {"content_fields": content, "sections": sections}


def restore_page(page):
    groups = PAGE_GROUPS.get(page)
    if groups is None:
        raise KeyError(page)
    return restore_groups(groups)


def restore_website():
    """Remove website-wide presentation overrides.

    Institution records, accounts, enquiries, reviews, and stored media files
    are not deleted. Cleared image fields simply stop being used, so the
    original project assets show again.
    """
    content = _clear_content(ContentField.objects.all())
    sections = _clear_sections(SectionAppearance.objects.all())
    _clear_branding(images=(*BRAND_IMAGES, "hero_video"))
    return {"content_fields": content, "sections": sections, "branding": True}


def write_restore_audit(request, target_type, target_id, changes):
    AuditLog.objects.create(
        actor=request.user if getattr(request.user, "is_authenticated", False) else None,
        action="restore_default",
        target_type=target_type,
        target_id=str(target_id),
        changes=changes or {},
        ip_address=request.META.get("REMOTE_ADDR"),
    )
