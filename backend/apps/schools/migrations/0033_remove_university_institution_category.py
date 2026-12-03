from django.db import migrations, models


def unclassify_universities(apps, schema_editor):
    School = apps.get_model("schools", "School")
    School.objects.using(schema_editor.connection.alias).filter(
        institution_category="UNIVERSITY"
    ).update(institution_category=None, status=False)


class Migration(migrations.Migration):

    dependencies = [
        ("schools", "0032_galleryimage"),
    ]

    operations = [
        migrations.RunPython(
            unclassify_universities,
        ),
        migrations.AlterField(
            model_name="school",
            name="institution_category",
            field=models.CharField(
                blank=True,
                choices=[
                    ("BOARDING_SCHOOL", "Boarding School"),
                    ("MANAGEMENT_COLLEGE", "Management College"),
                    ("ENGINEERING_COLLEGE", "Engineering College"),
                ],
                db_index=True,
                help_text=(
                    "Platform category. Leave empty when it is not known. "
                    "Do not assume a boarding school."
                ),
                max_length=30,
                null=True,
            ),
        ),
    ]
