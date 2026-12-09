from django.db import migrations


CONTENT_FIELDS = [
    ("city-college-kicker", "City colleges kicker", "locations", "Explore by city", 40, 8, 80),
    ("city-college-heading", "City colleges heading", "locations", "Colleges in this city", 80, 8, 120),
    (
        "city-college-description",
        "City colleges description",
        "locations",
        "Choose an engineering or management directory to browse the local listings.",
        140,
        20,
        180,
    ),
    ("state-schools-kicker", "State school guide kicker", "locations", "State school guide", 40, 8, 80),
    (
        "state-schools-heading",
        "State schools heading",
        "locations",
        "Popular boarding schools in {state}",
        100,
        12,
        150,
    ),
    (
        "state-schools-description",
        "State schools description",
        "locations",
        "Explore popular schools by education board, then browse the full state directory.",
        140,
        20,
        180,
    ),
    ("detail-about-heading", "Institution detail about heading", "details", "About {name}", 60, 8, 100),
    ("detail-related-heading", "Institution detail related heading", "details", "Similar institutions", 60, 8, 100),
    ("detail-facts-heading", "Institution detail facts heading", "details", "Quick facts", 40, 8, 80),
]


def seed_content_fields(apps, schema_editor):
    ContentField = apps.get_model("cms", "ContentField")
    for key, label, group, value, max_chars, min_limit, max_limit in CONTENT_FIELDS:
        ContentField.objects.get_or_create(
            key=key,
            defaults={
                "label": label,
                "group": group,
                "value": value,
                "max_chars": max_chars,
                "min_limit": min_limit,
                "max_limit": max_limit,
                "status": "published",
            },
        )


class Migration(migrations.Migration):
    dependencies = [
        ("cms", "0003_website_control_center"),
    ]

    operations = [
        migrations.RunPython(seed_content_fields, migrations.RunPython.noop),
    ]
