from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("admissions", "0011_admissionenquiry_ck_enquiry_one_institution"),
    ]

    operations = [
        migrations.AddField(
            model_name="counsellingrequest",
            name="request_type",
            field=models.CharField(
                choices=[
                    ("ADMISSION_COUNSELLING", "Admission counselling"),
                    ("COURSE_SELECTION", "Course selection counselling"),
                    ("COLLEGE_SELECTION", "College selection counselling"),
                ],
                db_index=True,
                default="ADMISSION_COUNSELLING",
                max_length=24,
            ),
        ),
    ]
