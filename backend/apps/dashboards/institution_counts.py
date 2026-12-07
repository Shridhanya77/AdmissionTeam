from django.db.models import Q


INSTITUTION_CATEGORIES = {
    "BOARDING_SCHOOLS": "BOARDING_SCHOOL",
    "ENGINEERING_COLLEGES": "ENGINEERING_COLLEGE",
    "MANAGEMENT_COLLEGES": "MANAGEMENT_COLLEGE",
}

COLLEGE_CATEGORY_CODES = {
    "ENGINEERING_COLLEGES": "ENGINEERING",
    "MANAGEMENT_COLLEGES": "MANAGEMENT",
}


def institution_id_sets():
    from apps.colleges.models import College, CollegeCategoryAssignment
    from apps.schools.models import School

    school_ids = set(School.objects.values_list("pk", flat=True))
    college_ids = set(College.objects.values_list("pk", flat=True))
    category_ids = {}

    for label, school_category in INSTITUTION_CATEGORIES.items():
        ids = set(
            School.objects.filter(
                Q(institution_category=school_category)
                | Q(category_links__category=school_category)
            )
            .values_list("pk", flat=True)
            .distinct()
        )
        college_category = COLLEGE_CATEGORY_CODES.get(label)
        if college_category:
            ids.update(
                CollegeCategoryAssignment.objects.filter(
                    category__category=college_category
                ).values_list("college_id", flat=True)
            )
        category_ids[label] = ids

    return {
        "school_ids": school_ids,
        "college_ids": college_ids,
        "category_ids": category_ids,
    }


def build_institution_counts(identity=None):
    from apps.colleges.models import College, CollegeDetail
    from apps.schools.models import School

    identity = identity or institution_id_sets()
    all_ids = identity["school_ids"] | identity["college_ids"]
    category_ids = identity["category_ids"]
    classified_ids = set().union(*category_ids.values())
    memberships = {}
    for category, ids in category_ids.items():
        for institution_id in ids:
            memberships[institution_id] = memberships.get(institution_id, 0) + 1

    status_by_id = {
        institution_id: (verification_status, is_active)
        for institution_id, verification_status, is_active in School.objects.values_list(
            "pk", "verification_status", "status"
        )
    }
    status_by_id.update(
        {
            institution_id: (verification_status, is_active)
            for institution_id, verification_status, is_active in College.objects.values_list(
                "pk", "verification_status", "status"
            )
        }
    )
    return {
        "total": len(all_ids),
        "school_records": len(identity["school_ids"]),
        "college_records": len(identity["college_ids"]),
        "cross_model_duplicates": len(identity["school_ids"] & identity["college_ids"]),
        "boarding_schools": len(category_ids["BOARDING_SCHOOLS"]),
        "engineering_colleges": len(category_ids["ENGINEERING_COLLEGES"]),
        "management_colleges": len(category_ids["MANAGEMENT_COLLEGES"]),
        "multi_category": sum(count > 1 for count in memberships.values()),
        "unclassified": len(all_ids - classified_ids),
        "college_details": CollegeDetail.objects.count(),
        "active": sum(is_active for _status, is_active in status_by_id.values()),
        "verified": sum(status == "VERIFIED" for status, _active in status_by_id.values()),
        "pending": sum(status == "PENDING" for status, _active in status_by_id.values()),
        "unverified": sum(status == "UNVERIFIED" for status, _active in status_by_id.values()),
    }
