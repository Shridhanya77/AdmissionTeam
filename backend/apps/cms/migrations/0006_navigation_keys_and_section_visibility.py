from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("cms", "0005_content_defaults_and_limits"),
    ]

    operations = [
        migrations.AddField(
            model_name="navigationitem",
            name="item_key",
            field=models.SlugField(blank=True, max_length=80, null=True, unique=True),
        ),
        migrations.AddField(
            model_name="sectionappearance",
            name="is_enabled",
            field=models.BooleanField(default=True),
        ),
    ]
