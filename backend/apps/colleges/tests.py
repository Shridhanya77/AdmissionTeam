import json
import tempfile
from datetime import date
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from threading import Barrier
from unittest.mock import patch

from django.core.management.base import CommandError
from django.contrib.admin.models import LogEntry, CHANGE
from django.contrib import admin
from django.test import RequestFactory
from django.test import SimpleTestCase, TestCase, override_settings
from django.utils import timezone
from django.urls import reverse
from rest_framework.test import APIClient

from apps.schools.images import ImagePixelLimitError, ImageProcessingError
from apps.reviews.models import Review
from apps.colleges.management.commands.import_collegedekho_colleges import (
    Command,
    _next_college_code,
)
from apps.colleges.models import (
    College,
    CollegeCategory,
    CollegeCategoryAssignment,
    CollegeFacility,
    CollegeProgram,
    CollegeProgramSpecialization,
    CollegeEngagement,
    CollegePhoto,
    CollegeSourceRecord,
    InstitutionAccreditation,
)
from apps.geography.models import City, Country, State
from apps.schools.management.commands.import_collegesearch import (
    Command as CollegeSearchImportCommand,
)
from apps.schools.models import Facility, School
from apps.users.models import ParentProfile, ParentShortlist, User


class CollegeImportCodeTests(SimpleTestCase):
    def test_next_code_uses_sequential_college_code_format(self):
        self.assertEqual(
            _next_college_code(["CDK-legacy", "CLG0001", "CLG0012", "CLGbad"]),
            "CLG0013",
        )

    def test_next_code_starts_at_one_for_empty_catalogue(self):
        self.assertEqual(_next_college_code([]), "CLG0001")


class CollegeJsonlImportTests(SimpleTestCase):
    def test_jsonl_profiles_are_validated_and_indexed_for_import(self):
        first_profile = {"source_url": "https://example.com/first"}
        profile = {
            "source_url": "https://www.collegedekho.com/colleges/example/?utm_source=test",
            "courses": [{"name": "B.Tech"}],
        }
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "profiles.jsonl"
            first_line = json.dumps(first_profile) + "\n"
            path.write_bytes(
                (first_line + json.dumps(profile) + "\n").encode("utf-8")
            )
            imported_rows = []

            urls = Command()._validate_jsonl_profiles(
                path,
                expected_urls={
                    "https://example.com/first",
                    "https://www.collegedekho.com/colleges/example",
                },
                imported_rows=imported_rows,
            )

        self.assertEqual(
            urls,
            {
                "https://example.com/first",
                "https://www.collegedekho.com/colleges/example",
            },
        )
        self.assertEqual(imported_rows[1][0], "https://www.collegedekho.com/colleges/example")
        self.assertEqual(imported_rows[1][1]["_jsonl_offset"], len(first_line.encode("utf-8")))

    def test_jsonl_source_record_reference_loads_full_profile_payload(self):
        profile = {"source_url": "https://example.com/college", "courses": [{"name": "MBA"}]}
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "profiles.jsonl"
            first_line = json.dumps(
                {"source_url": "https://example.com/first", "name": "Café"}
            ) + "\n"
            path.write_bytes(
                (first_line + json.dumps(profile) + "\n").encode("utf-8")
            )

            _payload_hash, values = Command()._source_record_values(
                "profiles_jsonl",
                {
                    "_jsonl_path": str(path),
                    "_jsonl_offset": len(first_line.encode("utf-8")),
                },
            )

        self.assertEqual(values["payload"], profile)

    def test_jsonl_profiles_must_match_csv_urls(self):
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "profiles.jsonl"
            path.write_text(
                json.dumps({"source_url": "https://example.com/college"}) + "\n",
                encoding="utf-8",
            )
            with self.assertRaises(CommandError):
                Command()._validate_jsonl_profiles(
                    path,
                    expected_urls={"https://example.com/other-college"},
                )


class CollegeProfileIdentityTests(TestCase):
    def setUp(self):
        country = Country.objects.create(
            country_code="IN",
            country_name="India",
            slug="india-profile-identity",
        )
        state = State.objects.create(
            country=country,
            state_code="DL",
            state_name="Delhi",
            slug="delhi-profile-identity",
        )
        city = City.objects.create(
            state=state,
            city_code="DL-PROFILE",
            city_name="New Delhi",
            slug="new-delhi-profile-identity",
        )
        self.college = College.objects.create(
            college_code="CLG0098",
            college_name="Same Name College",
            slug="same-name-college-existing",
            country=country,
            state=state,
            city=city,
            source_url="https://www.collegedekho.com/colleges/existing-profile",
        )
        self.command = Command()

    def test_different_profile_url_is_not_merged_by_matching_name_and_location(self):
        college, created = self.command._find_college(
            {
                "metadata": {
                    "name": self.college.college_name,
                    "source_url": "https://www.collegedekho.com/colleges/another-profile",
                }
            }
        )

        self.assertIsNone(college)
        self.assertTrue(created)

    def test_profile_source_records_move_to_the_new_profile_owner(self):
        target = College.objects.create(
            college_code="CLG0099",
            college_name="Separate Same Name College",
            slug="same-name-college-separate",
            country=self.college.country,
            state=self.college.state,
            city=self.college.city,
            source_url="https://www.collegedekho.com/colleges/another-profile",
        )
        matching = CollegeSourceRecord.objects.create(
            college=self.college,
            dataset="profiles_jsonl",
            source_name="CollegeDekho",
            source_url=target.source_url,
            payload={"source_url": target.source_url},
            payload_hash="a" * 64,
        )
        unrelated = CollegeSourceRecord.objects.create(
            college=self.college,
            dataset="profiles_jsonl",
            source_name="CollegeDekho",
            source_url=self.college.source_url,
            payload={"source_url": self.college.source_url},
            payload_hash="b" * 64,
        )

        self.command._move_profile_source_records(target.source_url, target)

        matching.refresh_from_db()
        unrelated.refresh_from_db()
        self.assertEqual(matching.college, target)
        self.assertEqual(unrelated.college, self.college)


class CollegeRelatedDataRefreshTests(TestCase):
    def test_completed_profile_import_backfills_program_fee_and_source_urls(self):
        country = Country.objects.create(
            country_code="IN",
            country_name="India",
            slug="india-refresh",
        )
        state = State.objects.create(
            country=country,
            state_code="DL",
            state_name="Delhi",
            slug="delhi-refresh",
        )
        city = City.objects.create(
            state=state,
            city_code="DL-REFRESH",
            city_name="New Delhi",
            slug="new-delhi-refresh",
        )
        source_url = "https://www.collegedekho.com/colleges/refresh-example"
        college = College.objects.create(
            college_code="CLG0099",
            college_name="Refresh Example College",
            slug="refresh-example-college",
            country=country,
            state=state,
            city=city,
            source_url=source_url,
        )
        category, _ = CollegeCategory.objects.get_or_create(
            category=College.CATEGORY_ENGINEERING,
        )
        CollegeCategoryAssignment.objects.create(college=college, category=category)
        program = CollegeProgram.objects.create(
            institution=college,
            degree_type=CollegeProgram.DEGREE_BTECH,
            program_name="B.Tech in Computer Science",
            specialization="Computer Science",
        )
        profile_row = {
            "source": "CollegeDekho",
            "source_url": source_url,
            "name": college.college_name,
        }
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "profiles.jsonl"
            path.write_text(json.dumps(profile_row) + "\n", encoding="utf-8")
            profile_ref = {"_jsonl_path": str(path), "_jsonl_offset": 0}
            profile_hash, values = Command()._source_record_values(
                "profiles_jsonl",
                profile_ref,
            )
            CollegeSourceRecord.objects.create(
                college=college,
                dataset="profiles_jsonl",
                payload_hash=profile_hash,
                **values,
            )
            course = {
                "name": program.program_name,
                "degree_type": program.degree_type,
                "specialization": program.specialization,
                "degree_level": "UG",
                "duration_years": 4,
                "eligibility": "10+2 with PCM",
                "exams": ["JEE Main"],
                "fee_source_text": "INR 3,18,000",
                "source_url": f"{source_url}/courses",
                "eligibility_url": f"{source_url}/eligibility",
                "exams_url": f"{source_url}/exams",
            }
            command = Command()
            command.publish_after_verify = False
            command._import_profiles(
                {
                    source_url: {
                        "metadata": {
                            "name": college.college_name,
                            "source_url": source_url,
                            "affiliation": "Example University",
                        },
                        "categories": ["Engineering"],
                        "courses": [course],
                        "accreditations": [],
                        "facilities": [],
                        "collected_on": date(2026, 11, 28),
                    }
                },
                {source_url: (country, state, city)},
                {"profiles_jsonl": [(source_url, profile_ref)]},
                None,
                None,
            )

        program.refresh_from_db()
        self.assertEqual(program.fee_source_text, "INR 3,18,000")
        self.assertEqual(program.fee_source_url, f"{source_url}/courses")
        self.assertEqual(program.eligibility_source_url, f"{source_url}/eligibility")
        self.assertTrue(
            CollegeSourceRecord.objects.filter(
                college=college,
                dataset="affiliations",
                value="Example University",
            ).exists()
        )


class CollegeMediaConcurrencyTests(SimpleTestCase):
    def test_publication_is_withheld_when_a_local_image_was_not_imported(self):
        command = Command()
        payload = {
            "logo_asset": {"path": Path("logo.png")},
            "cover_asset": None,
            "gallery_assets": [],
        }
        media = {"logo_url": "", "cover_url": "", "gallery": []}

        with self.assertRaises(CommandError):
            command._verify_media_import_complete(
                "https://www.collegedekho.com/colleges/example",
                payload,
                media,
            )

    def test_available_images_are_uploaded_concurrently(self):
        command = Command()
        barrier = Barrier(2)
        payload = {
            "logo_asset": {"path": Path("logo.png")},
            "cover_asset": {"path": Path("cover.png")},
            "gallery_assets": [],
        }

        def publish(_college, _asset, role, _cache):
            barrier.wait(timeout=5)
            return f"https://media.example.com/{role}.webp"

        with ThreadPoolExecutor(max_workers=2) as executor:
            with patch.object(command, "_publish_asset", side_effect=publish):
                media = command._prepare_media(None, payload, {}, executor)

        self.assertEqual(media["logo_url"], "https://media.example.com/logo.webp")
        self.assertEqual(media["cover_url"], "https://media.example.com/cover.webp")

    def test_pixel_limited_images_are_skipped_and_counted(self):
        command = Command()
        command.skipped_images = 0
        assets = [
            {"path": Path("oversized.jpg"), "url": "https://example.com/oversized.jpg"},
            {"path": Path("corrupt.jpg"), "url": "https://example.com/corrupt.jpg"},
        ]
        payload = {
            "logo_asset": None,
            "cover_asset": None,
            "gallery_assets": assets,
        }

        with ThreadPoolExecutor(max_workers=1) as executor:
            with patch.object(
                command,
                "_publish_asset",
                side_effect=[
                    ImagePixelLimitError("too many pixels"),
                    ImageProcessingError("broken data stream"),
                ],
            ):
                media = command._prepare_media(None, payload, {}, executor)

        self.assertEqual(media["gallery"], [])
        self.assertEqual(command.skipped_images, 2)


class CollegeSourceRecordBulkImportTests(TestCase):
    def test_source_rows_insert_in_batches_and_remain_idempotent(self):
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
        college = College.objects.create(
            college_code="CLG0001",
            college_name="Example College",
            slug="example-college",
            country=country,
            state=state,
            city=city,
        )
        row = {
            "source": "CollegeDekho",
            "college_source_url": "https://www.collegedekho.com/colleges/example",
            "section_name": "Faculty",
            "section_type": "TABLE",
            "record_type": "data",
            "heading": "Faculty details",
            "page_title": "Example College Faculty",
            "field": "faculty_count",
            "value": "24",
        }
        command = Command()

        self.assertEqual(
            command._save_source_records(
                college,
                [("faculty", row), ("faculty", row)],
            ),
            2,
        )
        self.assertEqual(
            CollegeSourceRecord.objects.filter(college=college, dataset="faculty").count(),
            1,
        )
        source_record = CollegeSourceRecord.objects.get(
            college=college,
            dataset="faculty",
        )
        self.assertEqual(source_record.section_name, "Faculty")
        self.assertEqual(source_record.section_type, "TABLE")
        self.assertEqual(source_record.record_type, "data")
        self.assertEqual(source_record.heading, "Faculty details")
        self.assertEqual(source_record.page_title, "Example College Faculty")
        self.assertEqual(source_record.field, "faculty_count")
        self.assertEqual(source_record.value, "24")
        self.assertEqual(source_record.payload, row)


class CollegeSearchMasterImportTests(TestCase):
    def setUp(self):
        country = Country.objects.create(
            country_code="IN",
            country_name="India",
            slug="india",
        )
        state = State.objects.create(
            country=country,
            state_code="KA",
            state_name="Karnataka",
            slug="karnataka",
        )
        self.city = City.objects.create(
            state=state,
            city_code="BLR",
            city_name="Bengaluru",
            slug="bengaluru",
        )
        self.country = country
        self.state = state
        self.command = CollegeSearchImportCommand()
        self.payload = {
            "name": "Example Institute of Technology",
            "address": "Technology Park Road",
            "phone": "+91 80 0000 0000",
            "email": "admissions@example.edu",
            "website": "https://example.edu",
            "description": "Example college profile.",
            "school_types": [("PRIVATE", "Private")],
            "facilities": [("LIBRARY", "ACADEMIC", "Library")],
        }

    def test_import_saves_idempotently_to_college_master(self):
        first, created, updated = self.command._save_college_profile(
            self.payload,
            source_url="https://example.edu/college",
            category=College.CATEGORY_ENGINEERING,
            country=self.country,
            state=self.state,
            city=self.city,
            dry_run=False,
        )
        second, created_again, updated_again = self.command._save_college_profile(
            self.payload,
            source_url="https://example.edu/college",
            category=College.CATEGORY_ENGINEERING,
            country=self.country,
            state=self.state,
            city=self.city,
            dry_run=False,
        )

        self.assertTrue(created)
        self.assertTrue(updated)
        self.assertFalse(created_again)
        self.assertFalse(updated_again)
        self.assertEqual(first.pk, second.pk)
        self.assertEqual(College.objects.count(), 1)
        self.assertEqual(School.objects.count(), 0)
        self.assertEqual(CollegeCategoryAssignment.objects.filter(college=first).count(), 1)
        self.assertEqual(CollegeFacility.objects.filter(college=first).count(), 1)
        self.assertEqual(
            CollegeSourceRecord.objects.filter(
                college=first,
                dataset="collegesearch_profile",
            ).count(),
            1,
        )


class CollegeCatalogueApiTests(TestCase):
    def setUp(self):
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
        college = College.objects.create(
            college_code="CLG0001",
            college_name="Verified Example College",
            slug="verified-example-college",
            country=country,
            state=state,
            city=city,
            verification_status="VERIFIED",
        )
        category, _ = CollegeCategory.objects.get_or_create(
            category=College.CATEGORY_ENGINEERING
        )
        CollegeCategoryAssignment.objects.create(college=college, category=category)
        CollegePhoto.objects.create(
            college=college,
            image_url="https://media.example.com/colleges/campus.webp",
            category="CAMPUS",
        )
        self.client = APIClient()

    def test_program_pagination_advances_without_repeated_records(self):
        college = College.objects.get(slug="verified-example-college")
        CollegeProgram.objects.bulk_create(
            [
                CollegeProgram(
                    institution=college,
                    degree_type=CollegeProgram.DEGREE_BTECH,
                    program_name=f"Pagination test program {index}",
                )
                for index in range(1025)
            ]
        )
        CollegeProgram.objects.filter(institution=college).update(
            created_at=timezone.now()
        )

        next_path = "/api/colleges/programs/?page_size=100"
        program_ids = set()
        visited_urls = set()
        while next_path:
            self.assertNotIn(next_path, visited_urls)
            visited_urls.add(next_path)
            response = self.client.get(next_path, follow=True)
            self.assertEqual(response.status_code, 200)
            page_ids = {row["program_id"] for row in response.data["results"]}
            self.assertFalse(program_ids.intersection(page_ids))
            program_ids.update(page_ids)
            next_path = f"/api{response.data['next']}" if response.data["next"] else None

        self.assertEqual(len(program_ids), 1025)

    def test_import_preserves_fee_text_and_links_known_facilities_idempotently(self):
        college = College.objects.get(slug="verified-example-college")
        facility = Facility.objects.create(
            facility_code="LIB-TEST",
            category="ACADEMIC",
            facility_name="Library",
            slug="library-test",
        )
        command = Command()
        course_payload = {
            "courses": [
                {
                    "name": "B.Tech in Computer Science",
                    "degree_type": "BTECH",
                    "specialization": "Computer Science",
                    "degree_level": "UG",
                    "duration_years": 4,
                    "eligibility": "10+2 with PCM",
                    "exams": ["JEE Main"],
                    "fee_source_text": "INR 3,18,000",
                    "source_url": "https://www.collegedekho.com/colleges/example/courses",
                }
            ]
        }
        facilities_payload = {
            "facilities": ["Library", "Robotics Lab"],
            "metadata": {"source_url": "https://www.collegedekho.com/colleges/example"},
            "collected_on": date(2026, 11, 28),
        }
        course_payload["courses"][0]["eligibility_url"] = (
            "https://www.collegedekho.com/colleges/example/eligibility"
        )
        course_payload["courses"][0]["exams_url"] = (
            "https://www.collegedekho.com/colleges/example/exams"
        )

        self.assertEqual(command._save_programs(college, course_payload), 1)
        self.assertEqual(command._save_facilities(college, facilities_payload), 1)
        self.assertEqual(command._save_programs(college, course_payload), 0)
        self.assertEqual(command._save_facilities(college, facilities_payload), 0)

        program = CollegeProgram.objects.get(institution=college)
        self.assertEqual(program.fee_source_text, "INR 3,18,000")
        self.assertEqual(
            program.fee_source_url,
            "https://www.collegedekho.com/colleges/example/courses",
        )
        self.assertEqual(program.source_url, course_payload["courses"][0]["source_url"])
        self.assertEqual(
            program.eligibility_source_url,
            course_payload["courses"][0]["eligibility_url"],
        )
        self.assertEqual(CollegeFacility.objects.filter(college=college).count(), 1)
        self.assertEqual(
            CollegeSourceRecord.objects.filter(
                college=college,
                dataset="facilities",
            ).count(),
            1,
        )

    def test_detail_api_exposes_source_sections_facilities_and_source_fee(self):
        college = College.objects.get(slug="verified-example-college")
        facility = Facility.objects.create(
            facility_code="LAB-TEST",
            category="ACADEMIC",
            facility_name="Computer Lab",
            slug="computer-lab-test",
        )
        CollegeFacility.objects.create(college=college, facility=facility)
        program = CollegeProgram.objects.create(
            institution=college,
            degree_type=CollegeProgram.DEGREE_MBA,
            program_name="MBA",
            fee_source_text="INR 2,00,000",
            fee_source_url="https://www.collegedekho.com/colleges/example/courses",
        )
        CollegeSourceRecord.objects.create(
            college=college,
            dataset="facilities",
            source_name="CollegeDekho",
            source_url=college.source_url or "https://www.collegedekho.com/colleges/example",
            payload_hash="f" * 64,
            payload={"facilities": ["Robotics Lab"]},
        )
        CollegeSourceRecord.objects.create(
            college=college,
            dataset="placements",
            source_name="CollegeDekho",
            source_url="https://www.collegedekho.com/colleges/example/placement",
            section_name="Placements",
            record_type="metric",
            field="highest_package_lpa",
            value="12.00",
            payload_hash="a" * 64,
            payload={"field": "highest_package_lpa", "value": "12.00"},
        )
        CollegeSourceRecord.objects.create(
            college=college,
            dataset="profiles_jsonl",
            source_name="CollegeDekho",
            source_url="https://www.collegedekho.com/colleges/example",
            payload_hash="b" * 64,
            payload={
                "scraped_at": "2026-11-28T00:00:00Z",
                "image_files": ["C:\\scraper\\local-image.jpg"],
                "placements": [{"academic_year_label": "2025", "highest_package_lpa": "12.00"}],
                "detail_pages": [{"section_name": "Campus", "text": "Campus information"}],
                "extra": {
                    "cutoffs": [{"title": "B.Tech", "rows": [["JEE Main", "100"]]}],
                    "enrichment_errors": ["do not expose this internal error"],
                },
            },
        )
        InstitutionAccreditation.objects.create(
            college=college,
            body=InstitutionAccreditation.BODY_NAAC,
            kind=InstitutionAccreditation.KIND_ACCREDITATION,
            grade_or_status="A+",
        )
        Command()._save_detail(
            college,
            {
                "metadata": {
                    "source_url": "https://www.collegedekho.com/colleges/example",
                    "affiliation": "Example University",
                },
                "collected_on": date(2026, 11, 28),
            },
        )

        response = self.client.get(
            "/api/colleges/institutions/by-slug/verified-example-college/"
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["facilities"][0]["facility_name"], "Computer Lab")
        self.assertEqual(response.data["source_facilities"], ["Robotics Lab"])
        self.assertEqual(response.data["programs"][0]["fee_source_text"], "INR 2,00,000")
        self.assertEqual(response.data["programs"][0]["source_url"], program.source_url)
        self.assertEqual(response.data["accreditations"][0]["source_url"], None)
        self.assertEqual(
            {row["dataset"] for row in response.data["source_details"]},
            {"affiliations", "placements"},
        )
        profile_details = response.data["profile_details"]["details"]
        self.assertIn("placements", profile_details)
        self.assertIn("detail_pages", profile_details)
        self.assertIn("cutoffs", profile_details.get("extra", {}))
        self.assertNotIn("image_files", profile_details)
        self.assertNotIn("enrichment_errors", profile_details.get("extra", {}))

    def test_college_categories_have_separate_catalogue_endpoint(self):
        response = self.client.get(
            "/api/colleges/institutions/",
            {"category_assignments__category__category": "ENGINEERING"},
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["count"], 1)
        self.assertEqual(response.data["results"][0]["college_code"], "CLG0001")

    def test_college_directory_exposes_published_review_totals_for_ranking(self):
        college = College.objects.get(slug="verified-example-college")
        Review.objects.create(
            college=college,
            rating=5,
            status=Review.STATUS_APPROVED,
        )
        Review.objects.create(
            college=college,
            rating=3,
            status=Review.STATUS_APPROVED,
        )
        Review.objects.create(
            college=college,
            rating=1,
            status=Review.STATUS_PENDING,
        )

        response = self.client.get(
            "/api/colleges/institutions/",
            {
                "category_assignments__category__category": "ENGINEERING",
                "ordering": "-review_count",
            },
        )
        college_data = response.data["results"][0]

        self.assertEqual(response.status_code, 200)
        self.assertEqual(college_data["review_count"], 2)
        self.assertEqual(college_data["average_rating"], 4.0)

    def test_college_search_engagement_is_deduplicated_and_ranked(self):
        college = College.objects.get(slug="verified-example-college")
        payload = {
            "college_id": str(college.college_id),
            "event_type": CollegeEngagement.EVENT_SEARCH_RESULT_CLICK,
        }

        first = self.client.post("/api/colleges/engagement/", payload, format="json")
        second = self.client.post("/api/colleges/engagement/", payload, format="json")
        listing = self.client.get(
            "/api/colleges/institutions/",
            {
                "category_assignments__category__category": "ENGINEERING",
                "ordering": "-popular_score",
            },
        )

        self.assertEqual(first.status_code, 200)
        self.assertTrue(first.data["recorded"])
        self.assertFalse(second.data["recorded"])
        self.assertEqual(CollegeEngagement.objects.filter(college=college).count(), 1)
        self.assertEqual(listing.data["results"][0]["search_result_click_count"], 1)
        self.assertEqual(listing.data["results"][0]["popular_score"], 2.0)

    def test_college_directory_top_choice_uses_current_shortlists(self):
        college = College.objects.get(slug="verified-example-college")
        other = College.objects.create(
            college_code="CLG0002",
            college_name="Second Example College",
            slug="second-example-college",
            country=college.country,
            state=college.state,
            city=college.city,
            status=True,
            verification_status="VERIFIED",
        )
        CollegeCategoryAssignment.objects.create(
            college=other,
            category=college.category_assignments.first().category,
        )
        parent = User.objects.create_user(username="shortlist-parent")
        profile = ParentProfile.objects.create(user=parent)
        ParentShortlist.objects.create(parent_profile=profile, college=college)

        response = self.client.get(
            "/api/colleges/institutions/",
            {
                "category_assignments__category__category": "ENGINEERING",
                "ordering": "-shortlist_count",
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            [row["college_id"] for row in response.data["results"]],
            [str(college.college_id), str(other.college_id)],
        )
        self.assertEqual(response.data["results"][0]["shortlist_count"], 1)

    def test_directory_facets_use_published_database_specializations_and_distinct_colleges(self):
        college = College.objects.get(slug="verified-example-college")
        first = CollegeProgram.objects.create(
            institution=college,
            degree_type=CollegeProgram.DEGREE_BTECH,
            program_name="B.Tech Artificial Intelligence",
            specialization="Artificial Intelligence",
        )
        second = CollegeProgram.objects.create(
            institution=college,
            degree_type=CollegeProgram.DEGREE_BTECH,
            program_name="B.Tech AI and Machine Learning",
            specialization="Artificial Intelligence",
        )
        CollegeProgramSpecialization.objects.create(
            program=first,
            name="AI & Machine Learning",
        )
        CollegeProgramSpecialization.objects.create(
            program=second,
            name="AI & Machine Learning",
        )

        response = self.client.get(
            "/api/colleges/institutions/directory-facets/",
            {"category": "ENGINEERING"},
        )

        self.assertEqual(response.status_code, 200)
        facets = {row["name"]: row["college_count"] for row in response.data["results"]}
        self.assertEqual(facets["Artificial Intelligence"], 1)
        self.assertEqual(facets["AI & Machine Learning"], 1)
        btech = next(course for course in response.data["courses"] if course["degree_type"] == "BTECH")
        self.assertEqual(btech["college_count"], 1)
        self.assertEqual(
            {row["name"]: row["college_count"] for row in btech["specializations"]},
            {"Artificial Intelligence": 1, "AI & Machine Learning": 1},
        )

    def test_directory_facets_reject_unknown_categories(self):
        response = self.client.get(
            "/api/colleges/institutions/directory-facets/",
            {"category": "SCHOOLS"},
        )

        self.assertEqual(response.status_code, 400)

    def test_college_directory_orders_unrated_colleges_after_rated_colleges(self):
        rated = College.objects.get(slug="verified-example-college")
        unrated = College.objects.create(
            college_code="CLG0002",
            college_name="Unrated Example College",
            slug="unrated-example-college",
            country=rated.country,
            state=rated.state,
            city=rated.city,
            status=True,
            verification_status="VERIFIED",
        )
        CollegeCategoryAssignment.objects.create(
            college=unrated,
            category=rated.category_assignments.first().category,
        )
        Review.objects.create(
            college=rated,
            rating=4,
            status=Review.STATUS_APPROVED,
        )

        response = self.client.get(
            "/api/colleges/institutions/",
            {
                "category_assignments__category__category": "ENGINEERING",
                "ordering": "-average_rating",
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            [row["college_id"] for row in response.data["results"]],
            [str(rated.college_id), str(unrated.college_id)],
        )

    def test_college_directory_filters_programme_and_fee_data_server_side(self):
        college = College.objects.get(slug="verified-example-college")
        CollegeProgram.objects.create(
            institution=college,
            degree_type=CollegeProgram.DEGREE_BTECH,
            program_name="B.Tech in Computer Science",
            specialization="Computer Science",
            annual_tuition_fee="150000.00",
            accepted_exams="JEE Main",
        )

        response = self.client.get(
            "/api/colleges/institutions/",
            {
                "category_assignments__category__category": "ENGINEERING",
                "course": "BTECH",
                "specialization": "Computer Science",
                "entrance_exam": "JEE Main",
                "min_fee": "100000",
                "max_fee": "200000",
                "page": "1",
                "page_size": "1",
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["count"], 1)
        self.assertEqual(len(response.data["results"]), 1)

    def test_college_profile_slug_route_returns_college_photos(self):
        response = self.client.get(
            "/api/colleges/institutions/by-slug/verified-example-college/"
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["college_name"], "Verified Example College")
        self.assertEqual(
            response.data["photos"][0]["image_url"],
            "https://media.example.com/colleges/campus.webp",
        )

    def test_import_readback_publishes_college_to_public_catalogue(self):
        college = College.objects.get(slug="verified-example-college")
        college.status = False
        college.verification_status = "UNVERIFIED"
        college.source_url = "https://www.collegedekho.com/colleges/verified-example"
        college.save(
            update_fields=["status", "verification_status", "source_url", "updated_at"]
        )
        metadata = {
            "name": college.college_name,
            "source_url": college.source_url,
        }
        photo_url = college.photos.get().image_url

        before = self.client.get("/api/colleges/institutions/")
        self.assertEqual(before.data["count"], 0)

        Command()._verify_and_publish(
            college.pk,
            metadata,
            expected_logo_url=college.logo_url,
            expected_cover_image_url=college.cover_image_url,
            expected_gallery_urls={photo_url},
        )

        after = self.client.get("/api/colleges/institutions/")
        self.assertEqual(after.data["count"], 1)
        published = College.objects.get(pk=college.pk)
        self.assertTrue(published.status)
        self.assertEqual(published.verification_status, "VERIFIED")

    def test_failed_import_readback_leaves_college_unpublished(self):
        college = College.objects.get(slug="verified-example-college")
        college.status = False
        college.verification_status = "UNVERIFIED"
        college.source_url = "https://www.collegedekho.com/colleges/actual"
        college.save(
            update_fields=["status", "verification_status", "source_url", "updated_at"]
        )

        with self.assertRaises(CommandError):
            Command()._verify_and_publish(
                college.pk,
                {
                    "name": college.college_name,
                    "source_url": "https://www.collegedekho.com/colleges/expected",
                },
            )

        college.refresh_from_db()
        self.assertFalse(college.status)
        self.assertEqual(college.verification_status, "UNVERIFIED")


@override_settings(
    CACHES={
        "default": {
            "BACKEND": "django.core.cache.backends.locmem.LocMemCache",
        },
    },
    STORAGES={
        "default": {"BACKEND": "django.core.files.storage.InMemoryStorage"},
        "staticfiles": {
            "BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"
        },
    }
)
class CollegeBulkPublishAdminTests(TestCase):
    def setUp(self):
        country = Country.objects.create(
            country_code="IN",
            country_name="India",
            slug="india-bulk-review",
        )
        state = State.objects.create(
            country=country,
            state_code="KA",
            state_name="Karnataka",
            slug="karnataka-bulk-review",
        )
        city = City.objects.create(
            state=state,
            city_code="BLR",
            city_name="Bengaluru",
            slug="bengaluru-college-bulk-review",
        )
        self.unverified_college = College.objects.create(
            college_code="CLG-BULK-001",
            college_name="Unverified College",
            slug="unverified-college-bulk-review",
            country=country,
            state=state,
            city=city,
            status=False,
            verification_status="UNVERIFIED",
        )
        self.second_unverified_college = College.objects.create(
            college_code="CLG-BULK-002",
            college_name="Second Unverified College",
            slug="second-unverified-college-bulk-review",
            country=country,
            state=state,
            city=city,
            status=False,
            verification_status="UNVERIFIED",
        )
        self.pending_college = College.objects.create(
            college_code="CLG-BULK-003",
            college_name="Pending College",
            slug="pending-college-bulk-review",
            country=country,
            state=state,
            city=city,
            status=False,
            verification_status="PENDING",
        )
        self.admin_user = User.objects.create_user(
            username="college-bulk-superadmin",
            password="test-password",
            role=User.ROLE_SUPER_ADMIN,
            is_staff=True,
        )
        self.client.force_login(self.admin_user)
        self.url = reverse("admin:colleges_college_bulk_publish_unverified")

    def test_bulk_review_page_selects_all_unverified_colleges(self):
        response = self.client.get(self.url)

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "all 2 Colleges")
        self.assertContains(response, "confirm_independent_review")

    def test_college_admin_visibility_includes_superadmin_role(self):
        model_admin = admin.site._registry[College]
        request = RequestFactory().get("/")
        request.user = self.admin_user

        self.assertTrue(model_admin.has_module_permission(request))
        self.assertTrue(model_admin.has_view_permission(request))

    def test_bulk_publish_requires_confirmation(self):
        response = self.client.post(self.url)

        self.assertEqual(response.status_code, 302)
        self.unverified_college.refresh_from_db()
        self.assertFalse(self.unverified_college.status)
        self.assertEqual(
            self.unverified_college.verification_status,
            "UNVERIFIED",
        )

    def test_confirmed_bulk_publish_updates_only_unverified_and_logs_each(self):
        response = self.client.post(
            self.url,
            {"confirm_independent_review": "yes"},
        )

        self.assertEqual(response.status_code, 302)
        self.unverified_college.refresh_from_db()
        self.second_unverified_college.refresh_from_db()
        self.pending_college.refresh_from_db()
        for college in (
            self.unverified_college,
            self.second_unverified_college,
        ):
            self.assertTrue(college.status)
            self.assertEqual(college.verification_status, "VERIFIED")
            self.assertTrue(
                LogEntry.objects.filter(
                    user=self.admin_user,
                    object_id=str(college.pk),
                    action_flag=2,
                ).exists()
            )
        self.assertFalse(self.pending_college.status)
        self.assertEqual(self.pending_college.verification_status, "PENDING")

        response = self.client.get("/api/colleges/institutions/")
        self.assertEqual(response.data["count"], 2)

    def test_non_superadmin_cannot_bulk_publish_colleges(self):
        staff_user = User.objects.create_user(
            username="college-bulk-staff",
            password="test-password",
            role=User.ROLE_STAFF_ADMIN,
            is_staff=True,
        )
        self.client.force_login(staff_user)

        response = self.client.get(self.url)

        self.assertEqual(response.status_code, 403)

    def test_verification_queue_is_available_to_staff_admin(self):
        staff_user = User.objects.create_user(
            username="college-verifier-staff",
            password="test-password",
            role=User.ROLE_STAFF_ADMIN,
            is_staff=True,
        )
        self.client.force_login(staff_user)

        response = self.client.get(
            reverse("admin:colleges_college_verification_queue")
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Colleges awaiting verification")

    def test_verification_action_requires_note_and_updates_status(self):
        queue_url = reverse("admin:colleges_college_verification_queue")

        missing_note = self.client.post(
            queue_url,
            {
                "college_id": str(self.pending_college.pk),
                "status": "VERIFIED",
                "note": "",
            },
        )
        self.assertEqual(missing_note.status_code, 200)
        self.pending_college.refresh_from_db()
        self.assertEqual(self.pending_college.verification_status, "PENDING")
        self.assertFalse(self.pending_college.status)

        approved = self.client.post(
            queue_url,
            {
                "college_id": str(self.pending_college.pk),
                "status": "VERIFIED",
                "note": "Institution details independently reviewed.",
            },
        )
        self.assertEqual(approved.status_code, 302)
        self.pending_college.refresh_from_db()
        self.assertEqual(self.pending_college.verification_status, "VERIFIED")
        self.assertTrue(self.pending_college.status)
        self.assertTrue(
            LogEntry.objects.filter(
                user=self.admin_user,
                object_id=str(self.pending_college.pk),
                action_flag=CHANGE,
            ).exists()
        )
