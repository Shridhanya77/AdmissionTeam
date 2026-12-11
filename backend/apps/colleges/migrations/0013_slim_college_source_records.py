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
    profile_pages = {}
    profiles = CollegeSourceRecord.objects.filter(dataset="profiles_jsonl").only(
        "college_id", "payload"
    )
    for record in profiles.iterator(chunk_size=200):
        pages = _trim_detail_pages((record.payload or {}).get("detail_pages"))
        if pages:
            profile_pages[record.college_id] = pages
    for college_id, pages in profile_pages.items():
        CollegeDetail.objects.update_or_create(
            college_id=college_id,
            defaults={"profile_detail_pages": pages},
        )

    # 2. Keep source facility names readable without the raw payload blob.
    facility_records = []
    for record in CollegeSourceRecord.objects.filter(dataset="facilities").only(
        "pk", "value", "payload"
    ):
        names = [str(name).strip() for name in (record.payload or {}).get("facilities") or []]
        joined = "; ".join(name for name in names if name)
        if joined and joined != record.value:
            record.value = joined
            facility_records.append(record)
    if facility_records:
        CollegeSourceRecord.objects.bulk_update(
            facility_records, ["value"], batch_size=500
        )

    # 3. Drop every dataset the profile no longer serves, but keep any row an
    #    accreditation still points at (InstitutionAccreditation.fact_source is
    #    PROTECTed, so it must survive).
    InstitutionAccreditation = apps.get_model("colleges", "InstitutionAccreditation")
    protected_ids = set(
        InstitutionAccreditation.objects.exclude(fact_source__isnull=True)
        .values_list("fact_source_id", flat=True)
    )
    CollegeSourceRecord.objects.exclude(dataset__in=KEEP_DATASETS).exclude(
        pk__in=protected_ids
    ).delete()


class Migration(migrations.Migration):

    dependencies = [
        ("colleges", "0012_collegedetail_faculty_rating_and_more"),
    ]

    operations = [
        migrations.RunPython(
            slim_college_source_records,
            migrations.RunPython.noop,
        ),
    ]
