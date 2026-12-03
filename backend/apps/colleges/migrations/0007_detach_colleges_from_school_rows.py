import hashlib
import json

from django.db import migrations
from django.db.models import F


def _jsonable(value):
    if value is None or isinstance(value, (str, int, float, bool)):
        return value
    if hasattr(value, "isoformat"):
        return value.isoformat()
    return str(value)


def _preserve_school_row(apps, alias, college_id, model, row):
    CollegeSourceRecord = apps.get_model("colleges", "CollegeSourceRecord")
    payload = {
        field.attname: _jsonable(getattr(row, field.attname))
        for field in model._meta.concrete_fields
    }
    serialized = json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    digest = hashlib.sha256(serialized.encode("utf-8")).hexdigest()
    CollegeSourceRecord.objects.using(alias).get_or_create(
        college_id=college_id,
        dataset=f"legacy_{model._meta.model_name}"[:40],
        payload_hash=digest,
        defaults={
            "fact_scope": "LEGACY",
            "fact_key": model._meta.label_lower,
            "source_name": "AdmissionTeam legacy migration",
            "source_url": "",
            "payload": payload,
            "verification_notes": (
                "Preserved from the former School-backed college record during "
                "migration to the Colleges catalogue."
            ),
        },
    )


def detach_college_rows(apps, schema_editor):
    alias = schema_editor.connection.alias
    School = apps.get_model("schools", "School")
    SchoolInstitutionCategory = apps.get_model("schools", "SchoolInstitutionCategory")
    SchoolPhoto = apps.get_model("schools", "SchoolPhoto")
    SchoolFacility = apps.get_model("schools", "SchoolFacility")
    College = apps.get_model("colleges", "College")
    CollegePhoto = apps.get_model("colleges", "CollegePhoto")
    CollegeFacility = apps.get_model("colleges", "CollegeFacility")

    college_ids = set(College.objects.using(alias).values_list("college_id", flat=True))
    if not college_ids:
        return

    photos = SchoolPhoto.objects.using(alias).filter(school_id__in=college_ids)
    for photo in photos.iterator():
        CollegePhoto.objects.using(alias).get_or_create(
            college_id=photo.school_id,
            image_url=photo.photo_url,
            defaults={
                "source_url": photo.source_url,
                "category": photo.category,
                "caption": photo.caption,
                "alt_text": photo.alt_text,
                "rights_note": photo.rights_note,
                "collected_on": photo.collected_on,
                "status": photo.status,
                "sort_order": photo.sort_order,
            },
        )

    facilities = SchoolFacility.objects.using(alias).filter(school_id__in=college_ids)
    for link in facilities.iterator():
        CollegeFacility.objects.using(alias).get_or_create(
            college_id=link.school_id,
            facility_id=link.facility_id,
            defaults={
                "available": link.available,
                "quantity_or_capacity": link.quantity_or_capacity,
                "description": link.description,
            },
        )

    SchoolPhoto.objects.using(alias).filter(school_id__in=college_ids).delete()
    SchoolFacility.objects.using(alias).filter(school_id__in=college_ids).delete()

    boarding_ids = set(
        School.objects.using(alias)
        .filter(school_id__in=college_ids, institution_category="BOARDING_SCHOOL")
        .values_list("school_id", flat=True)
    )
    boarding_ids.update(
        SchoolInstitutionCategory.objects.using(alias)
        .filter(school_id__in=college_ids, category="BOARDING_SCHOOL")
        .values_list("school_id", flat=True)
    )
    college_only_ids = college_ids - boarding_ids

    external_models = (
        ("admissions", "AdmissionEnquiry"),
        ("dashboards", "RecentSchoolView"),
        ("fees", "FeeStructure"),
        ("notifications", "AdminPanelNotification"),
        ("reviews", "Review"),
        ("subscriptions", "SchoolSubscription"),
        ("subscriptions", "SubscriptionPayment"),
        ("users", "ParentShortlist"),
        ("users", "SavedSearchMatch"),
        ("users", "SchoolAdminProfile"),
        ("users", "ShortlistAdmissionNotice"),
    )
    for app_label, model_name in external_models:
        model = apps.get_model(app_label, model_name)
        model.objects.using(alias).filter(school_id__in=college_ids).update(
            college_id=F("school_id"),
            school_id=None,
        )

    InstitutionFactSource = apps.get_model("schools", "InstitutionFactSource")
    InstitutionFactSource.objects.using(alias).filter(
        school_id__in=college_only_ids
    ).delete()

    for school_id in boarding_ids:
        school = School.objects.using(alias).get(school_id=school_id)
        if school.institution_category != "BOARDING_SCHOOL":
            school.institution_category = "BOARDING_SCHOOL"
            school.save(update_fields=["institution_category"])
        SchoolInstitutionCategory.objects.using(alias).filter(
            school_id=school_id
        ).exclude(category="BOARDING_SCHOOL").delete()

    SchoolInstitutionCategory.objects.using(alias).filter(
        school_id__in=college_only_ids
    ).delete()

    if college_only_ids:
        remaining = []
        for model in apps.get_models():
            if model._meta.app_label == "colleges" or model == School:
                continue
            for field in model._meta.fields:
                if getattr(field, "remote_field", None) is None:
                    continue
                if field.remote_field.model != School:
                    continue
                if not model.objects.using(alias).filter(
                    **{f"{field.attname}__in": college_only_ids}
                ).exists():
                    continue
                remaining.append(f"{model._meta.label}.{field.name}")
        if remaining:
            raise RuntimeError(
                "Cannot remove School rows for colleges because unmigrated records "
                "still reference them: " + ", ".join(sorted(set(remaining)))
            )
        for school in School.objects.using(alias).filter(
            school_id__in=college_only_ids
        ).iterator():
            _preserve_school_row(apps, alias, school.school_id, School, school)
        School.objects.using(alias).filter(school_id__in=college_only_ids).delete()


class Migration(migrations.Migration):

    dependencies = [
        ("colleges", "0006_college_source_metadata_and_facilities"),
        ("admissions", "0011_admissionenquiry_ck_enquiry_one_institution"),
        ("dashboards", "0002_remove_recentschoolview_uq_parent_recent_school_view_and_more"),
        ("fees", "0006_remove_feestructure_uq_fee_structure_school_academic_year_and_more"),
        ("notifications", "0010_adminpanelnotification_college"),
        ("reviews", "0006_remove_review_uq_review_school_user_and_more"),
        ("subscriptions", "0003_schoolsubscription_ck_subscription_one_institution_and_more"),
        ("users", "0009_schooladminprofile_ck_school_admin_one_institution"),
        ("schools", "0034_school_institution_categories"),
    ]

    operations = [
        migrations.RunPython(detach_college_rows, migrations.RunPython.noop),
    ]
