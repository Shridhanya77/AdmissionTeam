from datetime import date

from django.core.cache import cache
from rest_framework.test import APIRequestFactory, APITestCase

from apps.colleges.models import College
from apps.admissions.models import AdmissionEnquiry, Child
from apps.fees.models import AcademicYear
from apps.geography.models import City, Country, State
from apps.schools.models import Board, Grade, School, SchoolType
from apps.users.models import ParentProfile, User

from .serializers import AdmissionEnquirySerializer
from .models import CounsellingRequest


class CounsellingRequestApiTests(APITestCase):
    def setUp(self):
        cache.clear()

    @classmethod
    def setUpTestData(cls):
        cls.country = Country.objects.create(
            country_code="IN",
            country_name="India",
            slug="india",
        )
        cls.state = State.objects.create(
            country=cls.country,
            state_code="KA",
            state_name="Karnataka",
            slug="karnataka",
        )
        cls.second_state = State.objects.create(
            country=cls.country,
            state_code="MH",
            state_name="Maharashtra",
            slug="maharashtra",
        )
        cls.city = City.objects.create(
            state=cls.state,
            city_code="BLR",
            city_name="Bengaluru",
            slug="bengaluru",
        )
        cls.second_city = City.objects.create(
            state=cls.second_state,
            city_code="MUM",
            city_name="Mumbai",
            slug="mumbai",
        )
        cls.grade = Grade.objects.create(
            grade_code="G6",
            grade_name="Grade 6",
            sort_order=6,
        )
        cls.board = Board.objects.create(
            board_code="CBSE",
            board_name="CBSE",
            slug="cbse",
        )
        cls.school_type = SchoolType.objects.get(
            type_code="DAY",
        )
        cls.college = College.objects.create(
            college_code="COUNSELLING-COLLEGE",
            college_name="Counselling Test College",
            slug="counselling-test-college",
            country=cls.country,
            state=cls.state,
            city=cls.city,
            status=True,
            verification_status="VERIFIED",
        )
        cls.school = School.objects.create(
            school_code="COUNSELLING-SCHOOL",
            school_name="Counselling Test School",
            slug="counselling-test-school",
            country=cls.country,
            state=cls.state,
            city=cls.city,
            address="Bengaluru",
        )
        AcademicYear.objects.create(
            year_code="2026-27-counselling",
            year_name="2026-27",
            start_date=date(2026, 4, 1),
            end_date=date(2027, 3, 31),
            is_current=True,
            status=True,
        )

    def test_guest_can_submit_college_enquiry(self):
        response = self.client.post(
            "/api/admissions/enquiries/",
            {
                "college": str(self.college.pk),
                "parent_full_name": "Aarav Rao",
                "parent_email": "aarav@example.com",
                "parent_phone": "+91 98765 43210",
                "message": "Interested in engineering courses.",
                "source": "WEBSITE",
            },
            format="json",
        )

        self.assertEqual(response.status_code, 201, response.data)
        enquiry = AdmissionEnquiry.objects.get(enquiry_code=response.data["enquiry_code"])
        self.assertEqual(enquiry.college, self.college)
        self.assertIsNone(enquiry.school)
        self.assertEqual(enquiry.guest_phone, "919876543210")
        self.assertEqual(enquiry.message, "Interested in engineering courses.")

    def get_payload(self):
        return {
            "parent_name": "Ananya Kamath",
            "email": "ananya@example.com",
            "phone": "+91 98765 43210",
            "preferred_country": str(self.country.pk),
            "preferred_state": str(self.state.pk),
            "preferred_cities": [str(self.city.pk)],
            "grades": [str(self.grade.pk)],
            "boards": [str(self.board.pk)],
            "school_types": [str(self.school_type.pk)],
            "message": "Looking for a suitable school.",
        }

    def test_public_submission_is_saved_with_multiple_relations(self):
        response = self.client.post(
            "/api/admissions/counselling-requests/",
            self.get_payload(),
            format="json",
        )

        self.assertEqual(response.status_code, 201, response.data)
        request = CounsellingRequest.objects.get(reference=response.data["reference"])
        self.assertEqual(request.parent_name, "Ananya Kamath")
        self.assertEqual(request.phone, "919876543210")
        self.assertEqual(list(request.preferred_states.all()), [self.state])
        self.assertEqual(list(request.preferred_cities.all()), [self.city])
        self.assertEqual(list(request.grades.all()), [self.grade])
        self.assertEqual(list(request.boards.all()), [self.board])
        self.assertEqual(list(request.school_types.all()), [self.school_type])
        self.assertEqual(request.request_type, "ADMISSION_COUNSELLING")

    def test_public_submission_saves_selected_counselling_type(self):
        payload = self.get_payload()
        payload["request_type"] = "COURSE_SELECTION"

        response = self.client.post(
            "/api/admissions/counselling-requests/",
            payload,
            format="json",
        )

        self.assertEqual(response.status_code, 201, response.data)
        request = CounsellingRequest.objects.get(reference=response.data["reference"])
        self.assertEqual(request.request_type, "COURSE_SELECTION")

    def test_public_submission_accepts_multiple_states_and_cities(self):
        payload = self.get_payload()
        payload["preferred_state"] = None
        payload["preferred_states"] = [
            str(self.state.pk),
            str(self.second_state.pk),
        ]
        payload["preferred_cities"] = [
            str(self.city.pk),
            str(self.second_city.pk),
        ]

        response = self.client.post(
            "/api/admissions/counselling-requests/",
            payload,
            format="json",
        )

        self.assertEqual(response.status_code, 201, response.data)
        request = CounsellingRequest.objects.get(reference=response.data["reference"])
        self.assertSetEqual(set(request.preferred_states.all()), {self.state, self.second_state})
        self.assertSetEqual(set(request.preferred_cities.all()), {self.city, self.second_city})

    def test_selected_cities_must_belong_to_one_of_the_selected_states(self):
        payload = self.get_payload()
        payload["preferred_state"] = None
        payload["preferred_states"] = [str(self.state.pk)]
        payload["preferred_cities"] = [str(self.second_city.pk)]

        response = self.client.post(
            "/api/admissions/counselling-requests/",
            payload,
            format="json",
        )

        self.assertEqual(response.status_code, 400)
        self.assertIn("preferred_cities", response.data)

    def test_callback_request_needs_only_a_name_and_phone_number(self):
        response = self.client.post(
            "/api/admissions/counselling-requests/",
            {
                "parent_name": "Ananya Kamath",
                "phone": "+91 98765 43210",
                "preferred_cities": [],
                "grades": [],
                "message": "Callback requested from the website.",
            },
            format="json",
        )

        self.assertEqual(response.status_code, 201, response.data)
        request = CounsellingRequest.objects.get(reference=response.data["reference"])
        self.assertEqual(request.parent_name, "Ananya Kamath")
        self.assertEqual(request.phone, "919876543210")
        self.assertEqual(request.email, "")
        self.assertEqual(list(request.preferred_cities.all()), [])
        self.assertEqual(list(request.grades.all()), [])

    def test_submission_rejects_unknown_grade_and_mismatched_city(self):
        invalid_grade = self.get_payload()
        invalid_grade["grades"] = ["00000000-0000-0000-0000-000000000000"]
        response = self.client.post(
            "/api/admissions/counselling-requests/",
            invalid_grade,
            format="json",
        )
        self.assertEqual(response.status_code, 400)
        self.assertIn("grades", response.data)

        invalid_city = self.get_payload()
        invalid_city["preferred_state"] = None
        invalid_city["preferred_country"] = "00000000-0000-0000-0000-000000000000"
        response = self.client.post(
            "/api/admissions/counselling-requests/",
            invalid_city,
            format="json",
        )
        self.assertEqual(response.status_code, 400)
        self.assertIn("preferred_country", response.data)

    def test_counselling_rejects_phone_without_a_country_code(self):
        invalid_phone = self.get_payload()
        invalid_phone["phone"] = "9876543210"
        response = self.client.post(
            "/api/admissions/counselling-requests/",
            invalid_phone,
            format="json",
        )
        self.assertEqual(response.status_code, 400)
        self.assertIn("phone", response.data)

    def test_counselling_rejects_invalid_email(self):
        invalid_email = self.get_payload()
        invalid_email["email"] = "not-an-email"
        response = self.client.post(
            "/api/admissions/counselling-requests/",
            invalid_email,
            format="json",
        )
        self.assertEqual(response.status_code, 400)
        self.assertIn("email", response.data)

    def test_guest_enquiry_phone_is_validated_and_normalized(self):
        invalid = AdmissionEnquirySerializer(
            data={"school": str(self.school.pk), "parent_phone": "12345"},
            partial=True,
        )
        self.assertFalse(invalid.is_valid())
        self.assertIn("parent_phone", invalid.errors)

        valid = AdmissionEnquirySerializer(
            data={
                "school": str(self.school.pk),
                "parent_full_name": "Parent Name",
                "parent_email": "parent@example.com",
                "parent_phone": "+91 (98765) 43210",
            },
            partial=True,
        )
        self.assertTrue(valid.is_valid(), valid.errors)
        self.assertEqual(valid.validated_data["parent_phone"], "919876543210")

    def test_guest_enquiry_rejects_invalid_email(self):
        serializer = AdmissionEnquirySerializer(
            data={
                "parent_full_name": "Parent Name",
                "parent_email": "not-an-email",
                "parent_phone": "9876543210",
            },
            partial=True,
        )
        self.assertFalse(serializer.is_valid())
        self.assertIn("parent_email", serializer.errors)

    def test_guest_enquiry_allows_missing_email(self):
        serializer = AdmissionEnquirySerializer(
            data={
                "school": str(self.school.pk),
                "parent_full_name": "Parent Name",
                "parent_phone": "+91 (98765) 43210",
            },
            partial=True,
        )
        self.assertTrue(serializer.is_valid(), serializer.errors)


class AdmissionEnquiryChildOwnershipTests(APITestCase):
    @classmethod
    def setUpTestData(cls):
        cls.parent_user = User.objects.create_user(
            username="enquiry-parent",
            email="parent@example.com",
            password="test-password",
            role=User.ROLE_PARENT,
        )
        cls.parent_profile = ParentProfile.objects.create(user=cls.parent_user)
        cls.other_parent_user = User.objects.create_user(
            username="other-enquiry-parent",
            email="other@example.com",
            password="test-password",
            role=User.ROLE_PARENT,
        )
        cls.other_parent_profile = ParentProfile.objects.create(user=cls.other_parent_user)
        cls.own_child = Child.objects.create(
            parent_profile=cls.parent_profile,
            name="Own Child",
            date_of_birth="2015-03-10",
            gender="FEMALE",
        )
        cls.other_child = Child.objects.create(
            parent_profile=cls.other_parent_profile,
            name="Other Child",
            date_of_birth="2016-04-12",
            gender="MALE",
        )

    def _serializer_for(self, user, child):
        request = APIRequestFactory().post("/api/admissions/enquiries/")
        request.user = user
        return AdmissionEnquirySerializer(
            data={"child": str(child.child_id)},
            context={"request": request},
            partial=True,
        )

    def test_parent_can_select_their_own_child(self):
        serializer = self._serializer_for(self.parent_user, self.own_child)

        self.assertTrue(serializer.is_valid(), serializer.errors)
        self.assertEqual(serializer.validated_data["child"], self.own_child)

    def test_parent_cannot_select_another_parents_child(self):
        serializer = self._serializer_for(self.parent_user, self.other_child)

        self.assertFalse(serializer.is_valid())
        self.assertIn("child", serializer.errors)
