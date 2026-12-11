from django.db import migrations, models


# Datasets that still power the public college profile after the slim-down.
KEEP_DATASETS = {
    "placements",
    "cutoffs",
    "scholarships",
    "faculty",
    "facilities",
    "accreditations",
    "affiliations",
}


def _trim_detail_pages(pages):
    """Keep only the table-bearing pages the profile renders, dropping prose."""
    if not isinstance(pages, list):
        return []
    trimmed = []
    for page in pages:
        if not isinstance(page, dict):
            continue
        tables = page.get("tables")
        if not tables:
            continue
        trimmed.append(
            {
                "page_title": page.get("page_title") or "",
                "section_name": page.get("section_name") or "",
                "section_type": page.get("section_type") or "",
                "source_url": page.get("source_url") or "",
                "tables": tables,
            }
        )
    return trimmed


def slim_college_source_records(apps, schema_editor):
    CollegeSourceRecord = apps.get_model("colleges", "CollegeSourceRecord")
    CollegeDetail = apps.get_model("colleges", "CollegeDetail")

    # 1. Move the trimmed profile detail tables onto CollegeDetail.
    #    Collected in memory and bulk-written so we avoid thousands of
    #    cross-region round trips (one per college) that make this migration
    #    fragile on a remote database.
    existing_ids = set(CollegeDetail.objects.values_list("pk", flat=True))
    to_update = []
    to_create = []
    seen_colleges = set()
    profiles = (
        CollegeSourceRecord.objects.filter(dataset="profiles_jsonl")
        .values_list("college_id", "payload")
        .iterator(chunk_size=500)
    )
    for college_id, payload in profiles:
        if college_id in seen_colleges:
            continue
        seen_colleges.add(college_id)
        pages = _trim_detail_pages((payload or {}).get("detail_pages"))
        if not pages:
            continue
        detail = CollegeDetail(college_id=college_id, profile_detail_pages=pages)
        if college_id in existing_ids:
            to_update.append(detail)
        else:
            to_create.append(detail)
    if to_update:
        CollegeDetail.objects.bulk_update(
            to_update, ["profile_detail_pages"], batch_size=200
        )
    if to_create:
        CollegeDetail.objects.bulk_create(to_create, batch_size=200)

    # 2. Keep source facility names readable without the raw payload blob.
    facility_records = []
    for source_id, value, payload in CollegeSourceRecord.objects.filter(
        dataset="facilities"
    ).values_list("source_id", "value", "payload"):
        names = [str(name).strip() for name in (payload or {}).get("facilities") or []]
        joined = "; ".join(name for name in names if name)
        if joined and joined != value:
            facility_records.append(
                CollegeSourceRecord(source_id=source_id, value=joined)
            )
    if facility_records:
        CollegeSourceRecord.objects.bulk_update(
            facility_records, ["value"], batch_size=500
        )

    # 3. Drop every dataset the profile no longer serves, but keep any row a
    #    surviving fact_source foreign key still points at. Three models hold a
    #    PROTECTed FK to CollegeSourceRecord (accreditations, program exams and
    #    program specializations), so all three must be protected or the delete
    #    violates the constraint.
    protected_ids = set()
    for model_name in (
        "InstitutionAccreditation",
        "CollegeProgramExam",
        "CollegeProgramSpecialization",
    ):
        model = apps.get_model("colleges", model_name)
        protected_ids.update(
            model.objects.exclude(fact_source__isnull=True).values_list(
                "fact_source_id", flat=True
            )
        )
    CollegeSourceRecord.objects.exclude(dataset__in=KEEP_DATASETS).exclude(
        pk__in=protected_ids
    ).delete()


class Migration(migrations.Migration):

    # Run outside a single transaction: this migration streams a large amount
    # of JSON payload from a remote database, and holding one long transaction
    # open exposes it to server-side idle/statement timeouts. Every step below
    # is idempotent, so a partial run can be safely repeated.
    atomic = False

    dependencies = [
        ("colleges", "0012_collegedetail_faculty_rating_and_more"),
    ]

    operations = [
        migrations.RunPython(
            slim_college_source_records,
            migrations.RunPython.noop,
        ),
    ]
