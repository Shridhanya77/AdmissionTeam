from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("cms", "0013_remove_day_school_category"),
    ]

    operations = [
        migrations.AlterField(
            model_name="seosettings",
            name="description",
            field=models.CharField(blank=True, max_length=1000),
        ),
    ]
