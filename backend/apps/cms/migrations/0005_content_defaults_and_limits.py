from django.db import migrations, models


CONTENT_DEFAULTS = {
    "homepage-heading": ("Find the Right School or College for a Brighter Future", 70),
    "homepage-lead": (
        "Explore top Boarding Schools, Management Colleges and Engineering Colleges across India.",
        140,
    ),
    "explore-by-city": ("Explore by City", 40),
    "boarding-schools-heading": ("Explore Boarding Schools", 55),
    "day-schools-heading": ("Find the Right School for Your Child", 55),
    "engineering-heading": ("Discover Engineering Colleges", 55),
    "management-heading": ("Find the Right Management College", 55),
    "city-college-kicker": ("Explore by city", 40),
    "city-college-heading": ("Colleges in this city", 80),
    "city-college-description": (
        "Choose an engineering or management directory to browse the local listings.",
        140,
    ),
    "state-schools-kicker": ("State school guide", 40),
    "state-schools-heading": ("Popular boarding schools in {state}", 100),
    "state-schools-description": (
        "Explore popular schools by education board, then browse the full state directory.",
        140,
    ),
    "detail-about-heading": ("About {name}", 60),
    "detail-related-heading": ("Similar institutions", 60),
    "detail-facts-heading": ("Quick facts", 40),
}

BRAND_DEFAULTS = {
    "brand_name": "AdmissionTeam",
    "brand_tagline": "",
    "brand_description": "",
    "logo_alt": "AdmissionTeam",
    "primary_color": "#173F35",
    "secondary_color": "#A67C26",
    "accent_color": "#C6A15B",
    "background_color": "#FFFFFF",
    "text_color": "#173F35",
    "button_radius": "12px",
    "font_family": "manrope",
}


def split_content_overrides(apps, schema_editor):
    ContentField = apps.get_model("cms", "ContentField")
    for field in ContentField.objects.all():
        default, limit = CONTENT_DEFAULTS.get(field.key, (field.value, field.max_chars))
        field.default_value = default
        field.max_chars = limit
        field.min_limit = limit
        field.max_limit = limit
        if field.value and field.value != default:
            field.override_value = field.value
        else:
            field.override_value = None
            field.value = default
        field.save()


def split_brand_overrides(apps, schema_editor):
    BrandingSettings = apps.get_model("cms", "BrandingSettings")
    branding = BrandingSettings.objects.filter(singleton_id=1).first()
    if branding is None:
        return
    overrides = {}
    for key, default in BRAND_DEFAULTS.items():
        current = getattr(branding, key) or ""
        if current and current != default:
            overrides[key] = current
        setattr(branding, key, default)
    branding.overrides = overrides
    branding.save()


class Migration(migrations.Migration):

    dependencies = [
        ("cms", "0004_location_and_detail_copy"),
    ]

    operations = [
        migrations.AddField(
            model_name="contentfield",
            name="default_value",
            field=models.TextField(blank=True),
        ),
        migrations.AddField(
            model_name="contentfield",
            name="override_value",
            field=models.TextField(blank=True, null=True),
        ),
        migrations.AddField(
            model_name="brandingsettings",
            name="hero_image",
            field=models.ImageField(blank=True, upload_to="cms/branding/"),
        ),
        migrations.AddField(
            model_name="brandingsettings",
            name="hero_video",
            field=models.FileField(blank=True, upload_to="cms/branding/"),
        ),
        migrations.AddField(
            model_name="brandingsettings",
            name="overrides",
            field=models.JSONField(blank=True, default=dict),
        ),
        migrations.CreateModel(
            name="SectionAppearance",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("key", models.SlugField(max_length=80, unique=True)),
                ("label", models.CharField(max_length=160)),
                ("page", models.CharField(default="homepage", max_length=80)),
                ("background_color", models.CharField(blank=True, max_length=7)),
                ("heading_color", models.CharField(blank=True, max_length=7)),
                ("text_color", models.CharField(blank=True, max_length=7)),
                ("button_background", models.CharField(blank=True, max_length=7)),
                ("button_text", models.CharField(blank=True, max_length=7)),
                ("button_hover_background", models.CharField(blank=True, max_length=7)),
                ("button_hover_text", models.CharField(blank=True, max_length=7)),
                ("overlay_color", models.CharField(blank=True, max_length=7)),
            ],
            options={
                "verbose_name_plural": "section appearance",
                "ordering": ["page", "label"],
            },
        ),
        migrations.RunPython(split_content_overrides, migrations.RunPython.noop),
        migrations.RunPython(split_brand_overrides, migrations.RunPython.noop),
    ]
