from django.db import migrations
from django.utils import timezone


def publish_imported_boarding_fees(apps, schema_editor):
    """Make the imported boarding-school fee structures visible to parents.

    The boarding importer created these structures as drafts (``published=False``),
    so the public school page and fee endpoints filtered them out and showed no
    fee values. Publish the ones it created so their fee items appear.
    """
    FeeStructure = apps.get_model("fees", "FeeStructure")
    FeeStructure.objects.filter(
        structure_code__startswith="BE-",
        status=True,
        published=False,
    ).update(published=True, published_at=timezone.now())


class Migration(migrations.Migration):

    dependencies = [
        ("fees", "0006_remove_feestructure_uq_fee_structure_school_academic_year_and_more"),
    ]

    operations = [
        migrations.RunPython(
            publish_imported_boarding_fees,
            migrations.RunPython.noop,
        ),
    ]
