from unittest.mock import patch

from django.test import SimpleTestCase

from .institution_counts import build_institution_counts


class InstitutionCountTests(SimpleTestCase):
    @patch("apps.colleges.models.CollegeDetail.objects")
    @patch("apps.colleges.models.College.objects")
    @patch("apps.schools.models.School.objects")
    def test_counts_union_records_and_allow_overlapping_categories(
        self,
        school_objects,
        college_objects,
        detail_objects,
    ):
        school_objects.values_list.return_value = [
            ("school-only", "VERIFIED", True),
            ("shared", "UNVERIFIED", True),
        ]
        college_objects.values_list.return_value = [
            ("shared", "PENDING", False),
            ("college-only", "VERIFIED", True),
        ]
        detail_objects.count.return_value = 5
        identity = {
            "school_ids": {"school-only", "shared"},
            "college_ids": {"shared", "college-only"},
            "category_ids": {
                "BOARDING_SCHOOLS": {"school-only", "shared"},
                "ENGINEERING_COLLEGES": {"shared", "college-only"},
                "MANAGEMENT_COLLEGES": {"shared"},
            },
        }

        counts = build_institution_counts(identity)

        self.assertEqual(counts["total"], 3)
        self.assertEqual(counts["cross_model_duplicates"], 1)
        self.assertEqual(counts["boarding_schools"], 2)
        self.assertEqual(counts["engineering_colleges"], 2)
        self.assertEqual(counts["management_colleges"], 1)
        self.assertEqual(counts["multi_category"], 1)
        self.assertEqual(counts["unclassified"], 0)
        self.assertEqual(counts["verified"], 2)
        self.assertEqual(counts["pending"], 1)
        self.assertEqual(counts["active"], 2)
