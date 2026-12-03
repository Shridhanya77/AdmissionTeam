from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("colleges", "0009_collegesourcerecord_field_and_more"),
    ]

    operations = [
        migrations.AddField(
            model_name="collegeprogram",
            name="fee_source_text",
            field=models.TextField(
                blank=True,
                help_text="Fee text as stated by the source when its period or category is unspecified.",
            ),
        ),
        migrations.AddField(
            model_name="collegeprogram",
            name="fee_source_url",
            field=models.URLField(blank=True, max_length=500),
        ),
        migrations.AddField(
            model_name="collegeprogram",
            name="source_url",
            field=models.URLField(blank=True, max_length=500),
        ),
        migrations.AddField(
            model_name="collegeprogram",
            name="eligibility_source_url",
            field=models.URLField(blank=True, max_length=500),
        ),
        migrations.AddField(
            model_name="collegeprogram",
            name="entrance_exams_source_url",
            field=models.URLField(blank=True, max_length=500),
        ),
    ]
