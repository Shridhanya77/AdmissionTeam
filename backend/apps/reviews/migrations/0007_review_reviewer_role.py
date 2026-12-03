from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("reviews", "0006_remove_review_uq_review_school_user_and_more"),
    ]

    operations = [
        migrations.AddField(
            model_name="review",
            name="reviewer_role",
            field=models.CharField(
                choices=[
                    ("PARENT", "Parent"),
                    ("STUDENT", "Student"),
                    ("ALUMNI", "Alumnus / alumna"),
                ],
                default="PARENT",
                max_length=10,
            ),
        ),
    ]
