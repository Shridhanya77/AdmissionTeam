from datetime import date

from apps.schools.models import InstitutionFactSource


def publish_school(school):
    """Give a test school the verified source a public page requires."""

    school.status = True
    school.verification_status = "VERIFIED"
    school.save()
    InstitutionFactSource.objects.update_or_create(
        school=school,
        import_key="test-public-evidence",
        defaults={
            "fact_scope": InstitutionFactSource.SCOPE_INSTITUTION,
            "fact_key": "identity",
            "source_name": "Test source",
            "source_url": "https://example.com/test-source",
            "collected_on": date(2026, 11, 24),
            "verification_status": InstitutionFactSource.STATUS_VERIFIED,
            "verification_notes": "Recorded for a public-directory test.",
        },
    )
    return school
