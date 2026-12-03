from django.db import migrations


def normalize_college_codes(apps, schema_editor):
    College = apps.get_model("colleges", "College")
    alias = schema_editor.connection.alias
    colleges = list(
        College.objects.using(alias)
        .order_by("created_at", "college_id")
        .values_list("college_id", flat=True)
    )

    for college_id in colleges:
        College.objects.using(alias).filter(pk=college_id).update(
            college_code=f"MIG-{college_id.hex}"
        )

    for number, college_id in enumerate(colleges, start=1):
        College.objects.using(alias).filter(pk=college_id).update(
            college_code=f"CLG{number:04d}"
        )


class Migration(migrations.Migration):

    dependencies = [
        ("colleges", "0007_detach_colleges_from_school_rows"),
    ]

    operations = [
        migrations.RunPython(normalize_college_codes, migrations.RunPython.noop),
    ]
