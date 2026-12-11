from datetime import date, timedelta
from unittest.mock import call, patch

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import Client
from django.urls import reverse
from rest_framework.test import APIClient

from django.test import TestCase
from django.utils import timezone

from apps.fees.models import AcademicYear
from apps.geography.models import City, Country, State
from apps.notifications.models import AdminPanelNotification, ParentNotification
from apps.schools.models import School, SchoolEngagement
from apps.subscriptions.models import SchoolSubscription, SubscriptionPlan
from apps.users.models import ParentProfile, SchoolAdminProfile, User

from .models import AdmissionEnquiry, Child


class ApplicationTrackingTests(TestCase):
    def setUp(self):
        self.country = Country.objects.create(country_code="IN", country_name="India", slug="india-track")
        self.state = State.objects.create(country=self.country, state_code="KA", state_name="Karnataka", slug="karnataka-track")
        self.city = City.objects.create(state=self.state, city_code="BLR", city_name="Bengaluru", slug="bengaluru-track")
        self.year = AcademicYear.objects.create(
            year_code="2026-27-track",
            year_name="2026-27",
            start_date=date(2026, 4, 1),
            end_date=date(2027, 3, 31),
            is_current=True,
            status=True,
        )
        self.school = School.objects.create(
            school_code="TRACK1",
            school_name="Tracking School",
            slug="tracking-school",
            country=self.country,
            state=self.state,
            city=self.city,
            address="Bengaluru",
            phone="0800000000",
            email="admissions@tracking.example",
            website="https://tracking.example",
            verification_status="VERIFIED",
        )
        self.other = School.objects.create(
            school_code="TRACK2",
            school_name="Other Tracking School",
            slug="other-tracking-school",
            country=self.country,
            state=self.state,
            city=self.city,
            address="Bengaluru",
            verification_status="VERIFIED",
        )
        enquiry_plan = SubscriptionPlan.objects.create(
            name="Tracking enquiry access",
            lead_access=True,
            enquiry_access=True,
            duration_days=30,
        )
        SchoolSubscription.objects.create(
            school=self.school,
            plan=enquiry_plan,
            status=SchoolSubscription.STATUS_ACTIVE,
            starts_at=timezone.now() - timedelta(days=1),
            expires_at=timezone.now() + timedelta(days=30),
        )
        self.parent = User.objects.create_user(
            username="track-parent",
            email="parent@tracking.example",
            password="secret-pass",
            role=User.ROLE_PARENT,
            first_name="Ada",
            last_name="Parent",
            phone="919876543210",
        )
        ParentProfile.objects.create(user=self.parent)
        self.other_parent = User.objects.create_user(
            username="other-track-parent",
            email="other@tracking.example",
            password="secret-pass",
            role=User.ROLE_PARENT,
        )
        ParentProfile.objects.create(user=self.other_parent)
        self.school_admin = User.objects.create_user(
            username="track-school",
            email="school-admin@tracking.example",
            password="secret-pass",
            role=User.ROLE_SCHOOL_ADMIN,
        )
        SchoolAdminProfile.objects.create(user=self.school_admin, school=self.school)
        self.other_school_admin = User.objects.create_user(
            username="other-track-school",
            email="other-school-admin@tracking.example",
            password="secret-pass",
            role=User.ROLE_SCHOOL_ADMIN,
        )
        SchoolAdminProfile.objects.create(user=self.other_school_admin, school=self.other)
        self.platform_admin = User.objects.create_user(
            username="track-platform-admin",
            email="platform-admin@tracking.example",
            password="secret-pass",
            role=User.ROLE_STAFF_ADMIN,
        )
        self.parent_client = APIClient()
        self.parent_client.force_authenticate(self.parent)
        self.other_client = APIClient()
        self.other_client.force_authenticate(self.other_parent)
        self.school_client = APIClient()
        self.school_client.force_authenticate(self.school_admin)

    def _submit(self):
        return self.parent_client.post(
            "/api/admissions/enquiries/",
            {
                "school": str(self.school.school_id),
                "academic_year": str(self.year.academic_year_id),
                "message": "Please consider our application.",
                "child_name": "Asha",
            },
            format="json",
        )

    def test_enquiry_appears_once_and_starts_locked_to_the_parent(self):
        created = self._submit()
        self.assertEqual(created.status_code, 201, created.data)
        again = self._submit()
        self.assertEqual(again.status_code, 200, again.data)
        self.assertEqual(created.data["enquiry_id"], again.data["enquiry_id"])
        self.assertEqual(AdmissionEnquiry.objects.filter(parent_profile=self.parent.parent_profile).count(), 1)
        self.assertEqual(
            SchoolEngagement.objects.filter(
                school=self.school,
                event_type=SchoolEngagement.EVENT_ENQUIRY_SUBMIT,
            ).count(),
            1,
        )

        listing = self.parent_client.get("/api/admissions/applications/")
        self.assertEqual(listing.status_code, 200)
        self.assertEqual(listing.data[0]["application_status"], "SUBMITTED")
        self.assertEqual(listing.data[0]["school"]["school_name"], "Tracking School")

        blocked = self.parent_client.patch(
            f"/api/admissions/enquiries/{created.data['enquiry_id']}/",
            {"status": "CONVERTED", "application_status": "OFFERED"},
            format="json",
        )
        self.assertEqual(blocked.status_code, 200, blocked.data)
        enquiry = AdmissionEnquiry.objects.get(enquiry_id=created.data["enquiry_id"])
        self.assertEqual(enquiry.status, "NEW")
        self.assertEqual(enquiry.application_status, "SUBMITTED")

        hidden = self.other_client.get(f"/api/admissions/applications/{enquiry.enquiry_id}/")
        self.assertEqual(hidden.status_code, 404)

    def test_guests_and_non_parent_accounts_can_create_admission_enquiries(self):
        payload = {
            "school": str(self.school.school_id),
            "academic_year": str(self.year.academic_year_id),
            "message": "Please consider our application.",
            "child_name": "Asha",
            "parent_full_name": "Guest Parent",
            "parent_email": "guest@tracking.example",
            "parent_phone": "919876543210",
        }

        guest_response = APIClient().post(
            "/api/admissions/enquiries/",
            payload,
            format="json",
        )
        self.assertEqual(guest_response.status_code, 201, guest_response.data)
        self.assertIsNone(guest_response.data["parent_profile_id"])

        payload["school"] = str(self.other.school_id)
        payload["parent_email"] = "school-admin-guest@tracking.example"
        school_admin_response = self.school_client.post(
            "/api/admissions/enquiries/",
            payload,
            format="json",
        )
        self.assertEqual(school_admin_response.status_code, 201, school_admin_response.data)
        self.assertIsNone(school_admin_response.data["parent_profile_id"])

    @patch("apps.notifications.services.send_platform_enquiry_notification")
    @patch("apps.notifications.services.send_school_enquiry_notification")
    @patch("apps.notifications.services.send_admission_enquiry_confirmation")
    def test_parent_enquiries_notify_school_and_platform_admins(
        self,
        parent_confirmation,
        school_notification,
        platform_notification,
    ):
        with self.captureOnCommitCallbacks(execute=True) as callbacks:
            response = self._submit()

        self.assertEqual(response.status_code, 201, response.data)
        self.assertGreaterEqual(len(callbacks), 5)
        school_notification.assert_has_calls([
            call("admissions@tracking.example", "Tracking School", response.data["enquiry_code"]),
            call("school-admin@tracking.example", "Tracking School", response.data["enquiry_code"]),
        ], any_order=True)
        platform_notification.assert_called_once_with(
            "platform-admin@tracking.example",
            "Tracking School",
            response.data["enquiry_code"],
        )
        panel_notifications = AdminPanelNotification.objects.all()
        self.assertSetEqual(
            set(panel_notifications.values_list("recipient_id", flat=True)),
            {self.school_admin.pk, self.platform_admin.pk},
        )
        self.assertFalse(panel_notifications.filter(recipient=self.other_school_admin).exists())
        parent_confirmation.assert_called_once_with(
            "parent@tracking.example",
            "Tracking School",
            response.data["enquiry_code"],
        )

    def test_counselling_notifications_are_limited_to_platform_and_selected_school(self):
        payload = {
            "parent_name": "Guest Parent",
            "email": "guest@tracking.example",
            "phone": "+91 98765 43210",
            "preferred_country": str(self.country.pk),
            "preferred_state": str(self.state.pk),
            "preferred_cities": [str(self.city.pk)],
            "preferred_school": str(self.school.pk),
        }
        with self.captureOnCommitCallbacks(execute=True):
            response = APIClient().post(
                "/api/admissions/counselling-requests/",
                payload,
                format="json",
            )
        self.assertEqual(response.status_code, 201, response.data)
        self.assertTrue(
            AdminPanelNotification.objects.filter(
                recipient=self.school_admin,
                title="New counselling request",
            ).exists()
        )
        self.assertTrue(
            AdminPanelNotification.objects.filter(
                recipient=self.platform_admin,
                title="New counselling request",
            ).exists()
        )
        self.assertFalse(
            AdminPanelNotification.objects.filter(
                recipient=self.other_school_admin,
                title="New counselling request",
            ).exists()
        )

        payload.pop("preferred_school")
        with self.captureOnCommitCallbacks(execute=True):
            response = APIClient().post(
                "/api/admissions/counselling-requests/",
                payload,
                format="json",
            )
        self.assertEqual(response.status_code, 201, response.data)
        self.assertEqual(
            AdminPanelNotification.objects.filter(
                recipient=self.school_admin,
                title="New counselling request",
            ).count(),
            1,
        )
        self.assertEqual(
            AdminPanelNotification.objects.filter(
                recipient=self.platform_admin,
                title="New counselling request",
            ).count(),
            2,
        )

    def test_panel_notification_endpoint_only_returns_the_signed_in_admins_rows(self):
        school_notice = AdminPanelNotification.objects.create(
            recipient=self.school_admin,
            school=self.school,
            title="New admission enquiry",
            body="Tracking School received a new enquiry.",
        )
        AdminPanelNotification.objects.create(
            recipient=self.school_admin,
            school=self.other,
            title="New admission enquiry",
            body="A different school received an enquiry.",
        )
        AdminPanelNotification.objects.create(
            recipient=self.other_school_admin,
            school=self.other,
            title="New admission enquiry",
            body="Another school received a new enquiry.",
        )
        AdminPanelNotification.objects.create(
            recipient=self.platform_admin,
            title="New admission enquiry",
            body="A new enquiry was submitted.",
        )

        school_client = Client()
        school_client.force_login(self.school_admin)
        response = school_client.get(
            reverse("admin:panel_notifications"),
            {"after": 0},
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            [item["id"] for item in response.json()["results"]],
            [school_notice.pk],
        )

        platform_client = Client()
        platform_client.force_login(self.platform_admin)
        response = platform_client.get(
            reverse("admin:panel_notifications"),
            {"after": 0},
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            len(response.json()["results"]),
            1,
        )
        self.assertContains(
            platform_client.get(reverse("admin:index")),
            "panel-notifications",
        )
        school_page = school_client.get(
            reverse("admin:school_workspace"),
            follow=True,
        )
        self.assertEqual(school_page.status_code, 200)
        self.assertContains(school_page, "panel-notifications")

    def test_school_status_update_is_visible_on_the_parent_timeline(self):
        created = self._submit()
        enquiry_id = created.data["enquiry_id"]
        updated = self.school_client.post(
            f"/api/dashboards/school/enquiries/{enquiry_id}/status/",
            {
                "application_status": "DOCUMENTS_REQUIRED",
                "remarks": "Please share the birth certificate.",
                "instructions": "Upload a PDF.",
            },
            format="json",
        )
        self.assertEqual(updated.status_code, 200, updated.data)
        detail = self.parent_client.get(f"/api/admissions/applications/{enquiry_id}/")
        self.assertEqual(detail.status_code, 200)
        self.assertEqual(detail.data["application_status"], "DOCUMENTS_REQUIRED")
        self.assertTrue(any(event["remarks"] == "Please share the birth certificate." for event in detail.data["timeline"]))
        self.assertTrue(ParentNotification.objects.filter(user=self.parent, enquiry_id=enquiry_id).exists())

        upload = self.parent_client.post(
            f"/api/admissions/applications/{enquiry_id}/documents/",
            {
                "document_type": "BIRTH_CERTIFICATE",
                "file": SimpleUploadedFile("birth.pdf", b"%PDF-1.4", content_type="application/pdf"),
            },
            format="multipart",
        )
        self.assertEqual(upload.status_code, 201, upload.data)
        rejected = self.parent_client.post(
            f"/api/admissions/applications/{enquiry_id}/documents/",
            {
                "document_type": "BIRTH_CERTIFICATE",
                "file": SimpleUploadedFile("notes.txt", b"hello", content_type="text/plain"),
            },
            format="multipart",
        )
        self.assertEqual(rejected.status_code, 400)

        guest = APIClient()
        self.assertEqual(guest.get("/api/admissions/applications/").status_code, 401)
        self.assertIn("birth.pdf", upload.data["original_name"])
        self.assertNotIn("http", str(upload.data))

    def test_parent_can_manage_only_their_own_child_profiles(self):
        created = self.parent_client.post(
            "/api/admissions/children/",
            {
                "name": "Asha",
                "dob": "2014-06-02",
                "gender": "FEMALE",
                "parent_profile": self.other_parent.parent_profile.pk,
            },
            format="json",
        )
        self.assertEqual(created.status_code, 201, created.data)
        child = Child.objects.get(child_id=created.data["child_id"])
        self.assertEqual(child.parent_profile_id, self.parent.parent_profile.pk)

        updated = self.parent_client.patch(
            f"/api/admissions/children/{child.child_id}/",
            {
                "name": "Asha Updated",
                "parent_profile": self.other_parent.parent_profile.pk,
            },
            format="json",
        )
        self.assertEqual(updated.status_code, 200, updated.data)
        child.refresh_from_db()
        self.assertEqual(child.name, "Asha Updated")
        self.assertEqual(child.parent_profile_id, self.parent.parent_profile.pk)

        hidden = self.other_client.get("/api/admissions/children/")
        self.assertEqual(hidden.status_code, 200)
        self.assertEqual(hidden.data["results"], [])
        blocked = self.other_client.patch(
            f"/api/admissions/children/{child.child_id}/",
            {"name": "Not yours"},
            format="json",
        )
        self.assertEqual(blocked.status_code, 404)
