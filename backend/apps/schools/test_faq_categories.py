from django.test import TestCase

from .models import SchoolFAQ


class PublicFAQCategoryTests(TestCase):
    def test_published_faqs_are_filterable_by_category(self):
        admissions = SchoolFAQ.objects.create(
            question="How do admissions work?",
            answer="Contact the school for its published process.",
            category="ADMISSIONS",
            status=True,
        )
        SchoolFAQ.objects.create(
            question="What fees are published?",
            answer="Review the school's fee details.",
            category="FEES",
            status=True,
        )
        SchoolFAQ.objects.create(
            question="Draft question",
            answer="Not public.",
            category="ADMISSIONS",
            status=False,
        )

        response = self.client.get("/api/schools/faqs/?category=admissions")

        self.assertEqual(response.status_code, 200)
        self.assertIn(str(admissions.faq_id), [row["faq_id"] for row in response.data])
        self.assertTrue(all(row["category"] == "ADMISSIONS" for row in response.data))

    def test_published_faqs_can_be_scoped_to_college_directory_surfaces(self):
        matching = SchoolFAQ.objects.create(
            question="How do engineering college admissions work?",
            answer="Check the published admission details.",
            page_scope="ALL",
            institution_type="COLLEGE",
            college_category="ENGINEERING",
            status=True,
        )
        SchoolFAQ.objects.create(
            question="How are engineering college applications reviewed?",
            answer="Review the profile.",
            page_scope="PROFILE",
            institution_type="COLLEGE",
            college_category="ENGINEERING",
            status=True,
        )
        SchoolFAQ.objects.create(
            question="How do management college admissions work?",
            answer="Review the profile.",
            page_scope="LISTING",
            institution_type="COLLEGE",
            college_category="MANAGEMENT",
            status=True,
        )

        response = self.client.get(
            "/api/schools/faqs/?page_scope=LISTING&institution_type=COLLEGE"
            "&college_category=ENGINEERING"
        )

        faq_ids = {row["faq_id"] for row in response.data}
        self.assertEqual(response.status_code, 200)
        self.assertIn(str(matching.faq_id), faq_ids)
        self.assertEqual(len(faq_ids), 1)
