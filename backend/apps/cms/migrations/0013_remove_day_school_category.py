from django.db import migrations, models


def remove_day_school_category(apps, schema_editor):
    CategoryConfiguration = apps.get_model("cms", "CategoryConfiguration")
    CategoryConfiguration.objects.filter(category="DAY_SCHOOL").delete()
    SEOSettings = apps.get_model("cms", "SEOSettings")
    SEOSettings.objects.filter(listing_type__in=["DAY_SCHOOL", "DAY_BOARDING_SCHOOL"]).update(
        listing_type="",
        is_active=False,
        sitemap_include=False,
    )


class Migration(migrations.Migration):
    dependencies = [
        ("cms", "0012_seo_landing_copy"),
    ]

    operations = [
        migrations.RunPython(remove_day_school_category, migrations.RunPython.noop),
        migrations.AlterField(
            model_name="categoryconfiguration",
            name="category",
            field=models.CharField(
                choices=[
                    ("BOARDING_SCHOOL", "Boarding Schools"),
                    ("ENGINEERING_COLLEGE", "Engineering Colleges"),
                    ("MANAGEMENT_COLLEGE", "Management Colleges"),
                ],
                max_length=32,
                unique=True,
            ),
        ),
        migrations.AlterField(
            model_name="seosettings",
            name="listing_type",
            field=models.CharField(
                blank=True,
                choices=[
                    ("", "Content page"),
                    ("BOARDING_SCHOOL", "Boarding schools"),
                    ("ENGINEERING_COLLEGE", "Engineering colleges"),
                    ("MANAGEMENT_COLLEGE", "Management colleges"),
                ],
                help_text="Select a directory type to make this URL a configurable listing page.",
                max_length=32,
            ),
        ),
    ]
