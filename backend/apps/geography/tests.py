from django.test import TestCase

from apps.colleges.models import College, CollegeCategory
from apps.schools.models import School
from apps.schools.test_support import publish_school
from .models import City, Country, State
from .serializers import CityListSerializer


class CityListSerializerTests(TestCase):
    def test_city_directory_returns_up_to_100_rows_per_page(self):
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
        City.objects.bulk_create([
            City(
                state=state,
                city_code=f"CT{index:02}",
                city_name=f"City {index:02}",
                slug=f"city-{index:02}",
            )
            for index in range(21)
        ])

        response = self.client.get("/api/geography/cities/")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.data["results"]), 21)
        self.assertIsNone(response.data["next"])

    def test_city_payload_includes_school_count_and_seo_slugs(self):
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
        city = City.objects.create(
            state=state,
            city_code="BLR",
            city_name="Bengaluru",
            slug="bengaluru",
        )
        publish_school(School.objects.create(
            school_code="LIVE",
            school_name="Live School",
            slug="live-school",
            country=country,
            state=state,
            city=city,
            address="Bengaluru",
            status=True,
        ))
        School.objects.create(
            school_code="INACTIVE",
            school_name="Inactive School",
            slug="inactive-school",
            country=country,
            state=state,
            city=city,
            address="Bengaluru",
            status=False,
        )

        payload = CityListSerializer(city).data

        self.assertEqual(payload["schools_count"], 1)
        self.assertEqual(payload["featured_schools_count"], 0)
        self.assertEqual(payload["country_slug"], "india")
        self.assertEqual(payload["state_slug"], "karnataka")

    def test_city_directory_separates_boarding_school_and_college_counts(self):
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
        city = City.objects.create(
            state=state,
            city_code="BLR",
            city_name="Bengaluru",
            slug="bengaluru",
        )
        publish_school(School.objects.create(
            school_code="BOARDING",
            school_name="Boarding School",
            slug="boarding-school",
            country=country,
            state=state,
            city=city,
            address="Bengaluru",
            institution_category=School.CATEGORY_BOARDING_SCHOOL,
            status=True,
        ))
        college = College.objects.create(
            college_code="DUAL",
            college_name="Dual Category College",
            slug="dual-category-college",
            country=country,
            state=state,
            city=city,
            status=True,
            verification_status="VERIFIED",
        )
        engineering, _ = CollegeCategory.objects.get_or_create(
            category=College.CATEGORY_ENGINEERING
        )
        management, _ = CollegeCategory.objects.get_or_create(
            category=College.CATEGORY_MANAGEMENT
        )
        college.categories.set([engineering, management])

        response = self.client.get("/api/geography/cities/")
        payload = response.data["results"][0]

        self.assertEqual(response.status_code, 200)
        self.assertEqual(payload["boarding_schools_count"], 1)
        self.assertEqual(payload["colleges_count"], 1)
        self.assertEqual(payload["engineering_colleges_count"], 1)
        self.assertEqual(payload["management_colleges_count"], 1)

    def test_state_directory_returns_category_specific_published_counts(self):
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
        city = City.objects.create(
            state=state,
            city_code="BLR",
            city_name="Bengaluru",
            slug="bengaluru",
        )
        publish_school(School.objects.create(
            school_code="BOARDING",
            school_name="Boarding School",
            slug="boarding-school",
            country=country,
            state=state,
            city=city,
            address="Bengaluru",
            institution_category=School.CATEGORY_BOARDING_SCHOOL,
            status=True,
        ))
        college = College.objects.create(
            college_code="DUAL",
            college_name="Dual Category College",
            slug="dual-category-college",
            country=country,
            state=state,
            city=city,
            status=True,
            verification_status="VERIFIED",
        )
        engineering, _ = CollegeCategory.objects.get_or_create(
            category=College.CATEGORY_ENGINEERING,
        )
        management, _ = CollegeCategory.objects.get_or_create(
            category=College.CATEGORY_MANAGEMENT,
        )
        college.categories.set([engineering, management])

        response = self.client.get("/api/geography/states/")
        payload = response.data["results"][0]

        self.assertEqual(response.status_code, 200)
        self.assertEqual(payload["schools_count"], 1)
        self.assertEqual(payload["boarding_schools_count"], 1)
        self.assertEqual(payload["colleges_count"], 1)
        self.assertEqual(payload["engineering_colleges_count"], 1)
        self.assertEqual(payload["management_colleges_count"], 1)
