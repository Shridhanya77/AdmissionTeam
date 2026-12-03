import csv
import tempfile
from io import StringIO
from pathlib import Path
from unittest.mock import patch

from django.core.management.base import CommandError
from django.test import SimpleTestCase, TestCase

from apps.colleges.models import CollegeProgram
from apps.geography.models import City, Country, State
from apps.schools.images import ImagePixelLimitError
from apps.schools.management.commands.import_collegedekho import (
    COLLEGE_FILES,
    COURSE_FILES,
    Command,
    canonical_profile_url,
    clean_text,
    degree_level_for,
    degree_type_for,
    parse_duration_years,
    parse_json_list,
)
from apps.schools.models import School, SchoolInstitutionCategory
from apps.schools.serializers import SchoolListSerializer
from apps.schools.views import SchoolFilter


class CollegeDekhoImportParsingTests(SimpleTestCase):
    def test_degree_types_cover_commerce_and_program_families(self):
        self.assertEqual(degree_type_for("B.Com (Honours)"), CollegeProgram.DEGREE_BCOM)
        self.assertEqual(degree_type_for("M.Com (Financial Analytics)"), CollegeProgram.DEGREE_MCOM)
        self.assertEqual(
            degree_type_for("M.Tech (By Research)/M.S. (By Research)"),
            CollegeProgram.DEGREE_MTECH,
        )
        self.assertEqual(degree_type_for("Ph.D. (Hotel Management)"), CollegeProgram.DEGREE_PHD)

    def test_unknown_degree_is_rejected(self):
        with self.assertRaises(CommandError):
            degree_type_for("Certificate in Something")

    def test_unknown_degree_can_be_retained_as_other_for_bulk_import(self):
        self.assertEqual(
            degree_type_for("Certificate in Something", allow_other=True),
            CollegeProgram.DEGREE_OTHER,
        )

    def test_values_are_cleaned_and_parsed_without_lossy_defaults(self):
        self.assertEqual(clean_text("Block � chain"), "Block chain")
        self.assertIsNone(parse_duration_years("3 Years 6 Months"))
        self.assertEqual(parse_duration_years("4 Years"), 4)
        self.assertEqual(degree_level_for("Doctoral"), CollegeProgram.LEVEL_DOCTORAL)
        self.assertEqual(parse_json_list('["JEE Main", "KCET"]', "exams"), ["JEE Main", "KCET"])

    def test_invalid_json_is_reported(self):
        with self.assertRaises(CommandError):
            parse_json_list("{bad json}", "exams")

    def test_plain_semicolon_lists_are_supported(self):
        self.assertEqual(
            parse_json_list("CAT; MAT; XAT", "exams"),
            ["CAT", "MAT", "XAT"],
        )

    def test_profile_urls_drop_tracking_parameters_and_trailing_slashes(self):
        self.assertEqual(
            canonical_profile_url(
                "https://www.collegedekho.com/colleges/example/?utm_source=test"
            ),
            "https://www.collegedekho.com/colleges/example",
        )


class CollegeDekhoImportCommandTests(TestCase):
    def test_oversized_gallery_image_is_skipped_and_reported(self):
        command = Command()
        command.stderr = StringIO()
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "oversized.jpg"
            path.write_bytes(b"test image bytes")
            asset = {
                "path": path,
                "url": "https://www.collegedekho.com/oversized.jpg",
            }
            payload = {
                "cover_asset": None,
                "logo_asset": None,
                "gallery_assets": [asset],
            }
            with patch(
                "apps.schools.management.commands.import_collegedekho.optimize_school_image",
                side_effect=ImagePixelLimitError("The image exceeds the 40-megapixel limit."),
            ):
                media = command._prepare_media(payload)

        self.assertEqual(media["gallery"], [])
        self.assertIn("Skipped oversized gallery image", command.stderr.getvalue())

    def test_shared_school_is_listed_in_every_linked_category(self):
        country = Country.objects.create(
            country_code="IN",
            country_name="India",
            slug="india",
        )
        state = State.objects.create(
            country=country,
            state_code="DL",
            state_name="Delhi",
            slug="delhi",
        )
        city = City.objects.create(
            state=state,
            city_code="DL-NEW",
            city_name="New Delhi",
            slug="new-delhi",
        )
        school = School.objects.create(
            school_code="CDK-TEST-1",
            school_name="Example Shared College",
            institution_category=School.CATEGORY_MANAGEMENT_COLLEGE,
            country=country,
            state=state,
            city=city,
            address="",
        )
        SchoolInstitutionCategory.objects.create(
            school=school,
            category=School.CATEGORY_ENGINEERING_COLLEGE,
        )

        engineering = SchoolFilter(
            {"institution_category": School.CATEGORY_ENGINEERING_COLLEGE},
            queryset=School.objects.all(),
        ).qs
        management = SchoolFilter(
            {"institution_category": School.CATEGORY_MANAGEMENT_COLLEGE},
            queryset=School.objects.all(),
        ).qs
        serialized = SchoolListSerializer(school)

        self.assertIn(school, engineering)
        self.assertIn(school, management)
        self.assertEqual(
            serialized.get_institution_categories(school),
            [
                School.CATEGORY_MANAGEMENT_COLLEGE,
                School.CATEGORY_ENGINEERING_COLLEGE,
            ],
        )
        self.assertEqual(
            serialized.get_institution_category_display(school),
            "Management College, Engineering College",
        )

    def test_loader_merges_shared_profiles_and_keeps_each_categories_courses(self):
        college_fields = [
            "source", "source_url", "name", "country", "state", "city",
            "locality", "address", "pincode", "website", "phone", "email",
            "description", "institution_category", "institution_type",
            "ownership", "established_year", "affiliation", "accreditation",
            "courses", "placements", "detail_pages", "facilities",
            "image_urls", "logo_url", "cover_image_url", "image_files",
            "extra", "scraped_at",
        ]
        course_fields = [
            "source", "college_name", "institution_category",
            "college_source_url", "state", "city", "course_name",
            "course_category", "level", "specialization", "duration",
            "fees", "eligibility", "entrance_exams",
            "eligibility_source_url", "entrance_exams_source_url",
            "course_source_url",
        ]
        profile_url = "https://www.collegedekho.com/colleges/example"
        with tempfile.TemporaryDirectory() as temporary:
            data_dir = Path(temporary)
            for category in ("Engineering", "Management"):
                college_row = {
                    "source": "collegedekho",
                    "source_url": profile_url,
                    "name": "Example College",
                    "country": "India",
                    "state": "Delhi",
                    "city": "New Delhi",
                    "institution_category": category,
                    "ownership": "Private",
                    "scraped_at": "2026-01-01T00:00:00+00:00",
                }
                with (data_dir / COLLEGE_FILES[category]).open(
                    "w",
                    encoding="utf-8",
                    newline="",
                ) as handle:
                    writer = csv.DictWriter(handle, fieldnames=college_fields)
                    writer.writeheader()
                    writer.writerow(college_row)

                course_name = (
                    "B.Tech in Computer Science"
                    if category == "Engineering"
                    else "MBA"
                )
                course_row = {
                    "source": "collegedekho",
                    "college_name": "Example College",
                    "institution_category": category,
                    "college_source_url": profile_url,
                    "state": "Delhi",
                    "city": "New Delhi",
                    "course_name": course_name,
                    "level": "Undergraduate" if category == "Engineering" else "Postgraduate",
                    "duration": "4 Years" if category == "Engineering" else "2 Years",
                    "entrance_exams": "JEE Main; KCET" if category == "Engineering" else "CAT; MAT",
                }
                with (data_dir / COURSE_FILES[category]).open(
                    "w",
                    encoding="utf-8",
                    newline="",
                ) as handle:
                    writer = csv.DictWriter(handle, fieldnames=course_fields)
                    writer.writeheader()
                    writer.writerow(course_row)

            payloads = Command()._load_bulk_payload(data_dir, data_dir)

        payload = payloads[profile_url]
        self.assertEqual(payload["categories"], ["Engineering", "Management"])
        self.assertEqual(payload["course_counts"], {"Engineering": 1, "Management": 1})
        self.assertEqual(len(payload["courses"]), 2)
        self.assertEqual(payload["courses"][0]["exams"], ["JEE Main", "KCET"])
        self.assertEqual(payload["courses"][1]["exams"], ["CAT", "MAT"])

    def test_institution_category_choices_are_limited_to_the_three_supported_types(self):
        self.assertEqual(
            {value for value, _label in School.INSTITUTION_CATEGORY_CHOICES},
            {
                School.CATEGORY_BOARDING_SCHOOL,
                School.CATEGORY_MANAGEMENT_COLLEGE,
                School.CATEGORY_ENGINEERING_COLLEGE,
            },
        )
