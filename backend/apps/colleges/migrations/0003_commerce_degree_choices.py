from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("colleges", "0002_data_foundation"),
    ]

    operations = [
        migrations.AlterField(
            model_name="collegeprogram",
            name="degree_type",
            field=models.CharField(
                choices=[
                    ("BTECH", "B.Tech (Bachelor of Technology)"),
                    ("BE", "B.E. (Bachelor of Engineering)"),
                    ("MTECH", "M.Tech (Master of Technology)"),
                    ("ME", "M.E. (Master of Engineering)"),
                    ("MBA", "MBA (Master of Business Administration)"),
                    ("PGDM", "PGDM (Post Graduate Diploma in Management)"),
                    ("BBA", "BBA (Bachelor of Business Administration)"),
                    ("BCOM", "B.Com (Bachelor of Commerce)"),
                    ("MCOM", "M.Com (Master of Commerce)"),
                    ("MCA", "MCA (Master of Computer Applications)"),
                    ("BCA", "BCA (Bachelor of Computer Applications)"),
                    ("DIPLOMA", "Polytechnic / Diploma"),
                    ("PHD", "Ph.D. / Doctoral"),
                ],
                db_index=True,
                max_length=20,
            ),
        ),
    ]
