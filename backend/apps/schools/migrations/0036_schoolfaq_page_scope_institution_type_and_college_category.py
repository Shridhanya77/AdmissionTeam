from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("schools", "0035_school_ownership_type"),
    ]

    operations = [
        migrations.AlterModelOptions(
            name="schoolfaq",
            options={
                "ordering": ["sort_order", "question"],
                "verbose_name": "Directory FAQ",
                "verbose_name_plural": "Directory FAQs",
            },
        ),
        migrations.AlterField(
            model_name="schoolfaq",
            name="category",
            field=models.CharField(
                choices=[
                    ("GENERAL", "General Information"),
                    ("FINDING", "Finding and Comparing Institutions"),
                    ("ADMISSIONS", "Admissions"),
                    ("COLLEGE_ADMISSIONS", "College Admissions"),
                    ("FEES", "Fees and Payments"),
                    ("BOARDING", "Boarding and Hostel Facilities"),
                    ("COURSES", "College Courses and Programs"),
                    ("PARENT_ACCOUNTS", "Parent Dashboard and Accounts"),
                    ("SCHOOL_PROFILES", "School Admin and School Profiles"),
                    ("COLLEGE_PROFILES", "College Admin and Profiles"),
                    ("PRIVACY", "Privacy, Security and Documents"),
                ],
                db_index=True,
                default="GENERAL",
                max_length=20,
            ),
        ),
        migrations.AddField(
            model_name="schoolfaq",
            name="page_scope",
            field=models.CharField(
                choices=[
                    ("ALL", "All directory pages"),
                    ("HOME", "Home page"),
                    ("LISTING", "Directory listings"),
                    ("PROFILE", "Institution profiles"),
                ],
                db_index=True,
                default="ALL",
                max_length=10,
            ),
        ),
        migrations.AddField(
            model_name="schoolfaq",
            name="institution_type",
            field=models.CharField(
                choices=[
                    ("ALL", "All institutions"),
                    ("SCHOOL", "Schools"),
                    ("COLLEGE", "Colleges"),
                ],
                db_index=True,
                default="SCHOOL",
                max_length=8,
            ),
        ),
        migrations.AddField(
            model_name="schoolfaq",
            name="college_category",
            field=models.CharField(
                blank=True,
                choices=[
                    ("ENGINEERING", "Engineering colleges"),
                    ("MANAGEMENT", "Management colleges"),
                ],
                default="",
                max_length=12,
            ),
        ),
    ]
