from datetime import date
from decimal import Decimal
from importlib import import_module
from io import BytesIO
from types import ModuleType, SimpleNamespace
from unittest.mock import Mock, patch
from botocore.exceptions import ClientError
from django.apps import apps
from django.contrib import admin
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.exceptions import ValidationError as DjangoValidationError
from django.forms.utils import ErrorDict
from django.core.management.base import CommandError
from django.db import connection
from django.http import QueryDict
from django.urls import reverse
from django.test import RequestFactory, SimpleTestCase, TestCase, override_settings
from rest_framework.exceptions import ValidationError
from rest_framework.test import APIClient
from PIL import Image

from apps.admissions.models import CounsellingRequest
from apps.cms.models import EmailTemplate
from apps.colleges.models import (
    College,
    CollegeProgram,
    CollegeProgramExam,
    CollegeProgramSpecialization,
)
from apps.fees.models import AcademicYear, FeeItem, FeeStructure
from apps.fees.admin import FeeItemInline
from apps.geography.models import City, Country, Location, State
from apps.users.models import ParentProfile, ParentShortlist, SchoolAdminProfile, User
from apps.notifications.models import EmailDelivery
from .management.commands.manage_school_photos import Command as ManageSchoolPhotosCommand
from config.admin_dashboard import _grade_catalog_rows, _grade_group
from config.school_media import cover_image_url_for_school
from .admin import (
    FeaturedPromotionAdminForm,
    FeaturedPromotionAdmin,
    SchoolAdmin,
    SchoolAdminForm,
    SchoolFacilityAdmin,
    SchoolGradeAdmin,
    SchoolGradeInline,
    SchoolPhotoInline,
)
from .management.commands.import_scraped_schools import Command as ImportScrapedSchoolsCommand
from .models import (
    Board,
    Facility,
    FeaturedPromotion,
    Grade,
    InstitutionFactSource,
    School,
    SchoolAdmissionResource,
    SchoolContentChange,
    SchoolFacility,
    SchoolFAQ,
    SchoolGrade,
    SchoolPhoto,
    SchoolType,
    SchoolVerificationEvent,
    SchoolVideo,
    SchoolClaimRequest,
    SchoolClaimDocument,
    SchoolOwnership,
)
from .profile_changes import review_school_profile_change
from .content_changes import review_school_content_change, submit_school_content_change
from .public_urls import public_school_url
from .templatetags.school_cards import school_card
from .serializers import (
    SchoolDetailSerializer,
    SchoolListSerializer,
    SchoolPortalSerializer,
    SchoolRegistrationSerializer,
)
from .seo import school_seo_keywords
from .utils import unique_school_slug
from .test_support import publish_school
from .views import SchoolFilter, SchoolViewSet


class SchoolClaimWorkflowTests(TestCase):
    def setUp(self):
        self.country = Country.objects.create(country_name="India", slug="india", status=True)
        self.state = State.objects.create(state_name="Karnataka", slug="karnataka", country=self.country, status=True)
        self.city = City.objects.create(city_name="Bengaluru", slug="bengaluru", state=self.state, status=True)
        self.school = School.objects.create(
            school_code="CLAIM-TEST",
            school_name="Claim Test School",
            slug="claim-test-school",
            country=self.country,
            state=self.state,
            city=self.city,
            address="Test address",
            institution_category=School.CATEGORY_BOARDING_SCHOOL,
        )
        self.college = College.objects.create(
            college_code="CLAIM-COLLEGE-TEST",
            college_name="Claim Test College",
            slug="claim-test-college",
            country=self.country,
            state=self.state,
            city=self.city,
        )
        self.applicant = User.objects.create_user(username="claim-parent", password="Test@12345", role=User.ROLE_PARENT)
        self.superadmin = User.objects.create_superuser(username="claim-super", password="Test@12345", role=User.ROLE_SUPER_ADMIN)

    def test_existing_school_registration_uses_parent_account_and_does_not_duplicate_school(self):
        client = APIClient()
        school_count = School.objects.count()
        with patch("apps.schools.claim_api.verify_turnstile"), patch(
            "apps.notifications.otp.issue_otp", return_value="123456"
        ):
            response = client.post(
                reverse("schools:school-claim-register"),
                {
                    "school_id": str(self.school.pk),
                    "full_name": "Claim Applicant",
                    "designation": "Principal",
                    "email": "claim-applicant@example.test",
                    "username": "claim-applicant",
                    "phone": "+919876543210",
                    "password": "Strong-Password-983!",
                    "password_confirm": "Strong-Password-983!",
                },
                format="json",
            )
        self.assertEqual(response.status_code, 201, response.data)
        applicant = User.objects.get(username="claim-applicant")
        self.assertEqual(applicant.role, User.ROLE_SCHOOL_CLAIMANT)
        self.assertFalse(applicant.is_email_verified)
        self.assertFalse(SchoolAdminProfile.objects.filter(user=applicant).exists())
        self.assertEqual(School.objects.count(), school_count)
        self.assertFalse(SchoolClaimRequest.objects.filter(applicant=applicant).exists())

    def test_existing_college_registration_uses_parent_account_and_does_not_duplicate_college(self):
        client = APIClient()
        college_count = College.objects.count()
        with patch("apps.schools.claim_api.verify_turnstile"), patch(
            "apps.notifications.otp.issue_otp", return_value="123456"
        ):
            response = client.post(
                reverse("schools:school-claim-register"),
                {
                    "college_id": str(self.college.pk),
                    "full_name": "College Claim Applicant",
                    "designation": "Principal",
                    "email": "college-claim-applicant@example.test",
                    "username": "college-claim-applicant",
                    "phone": "+919876543211",
                    "password": "Strong-Password-983!",
                    "password_confirm": "Strong-Password-983!",
                },
                format="json",
            )
        self.assertEqual(response.status_code, 201, response.data)
        applicant = User.objects.get(username="college-claim-applicant")
        self.assertEqual(applicant.role, User.ROLE_SCHOOL_CLAIMANT)
        self.assertFalse(SchoolAdminProfile.objects.filter(user=applicant).exists())
        self.assertEqual(College.objects.count(), college_count)

    def test_college_claim_approval_grants_access_to_only_selected_college(self):
        claim = SchoolClaimRequest.objects.create(
            college=self.college,
            applicant=self.applicant,
            applicant_full_name="College Applicant",
            designation="Principal",
            official_email="college-principal@example.com",
            mobile_number="+919999999998",
            school_name=self.college.college_name,
            relationship="Principal",
            reason="Authorized college representative",
        )
        client = APIClient()
        client.force_authenticate(self.superadmin)
        pending_status = client.get(
            reverse("schools:school-claim-status"),
            {"college": str(self.college.pk)},
        )
        self.assertEqual(pending_status.data["status"], "PENDING")
        another_applicant = User.objects.create_user(
            username="claim-college-other",
            password="Test@12345",
            role=User.ROLE_PARENT,
        )
        from django.db import IntegrityError, transaction
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                SchoolClaimRequest.objects.create(
                    college=self.college,
                    applicant=another_applicant,
                    applicant_full_name="Another College Applicant",
                    designation="Director",
                    official_email="college-director@example.com",
                    mobile_number="+919999999997",
                    school_name=self.college.college_name,
                    relationship="Director",
                    reason="Competing college claim",
                )
        response = client.post(reverse("schools:school-claim-approve", kwargs={"pk": claim.pk}))
        self.assertEqual(response.status_code, 200, response.data)

        self.applicant.refresh_from_db()
        profile = SchoolAdminProfile.objects.get(user=self.applicant)
        ownership = SchoolOwnership.objects.get(college=self.college, is_active=True)
        status_response = client.get(
            reverse("schools:school-claim-status"),
            {"college": str(self.college.pk)},
        )
        self.assertEqual(self.applicant.role, User.ROLE_SCHOOL_ADMIN)
        self.assertIsNone(profile.school)
        self.assertEqual(profile.college, self.college)
        self.assertEqual(ownership.owner, self.applicant)
        self.assertEqual(status_response.status_code, 200)
        self.assertEqual(status_response.data["status"], "VERIFIED")
        self.assertTrue(status_response.data["claimed"])

    def test_claim_admin_actions_are_superadmin_only(self):
        model_admin = admin.site._registry[SchoolClaimRequest]
        super_request = RequestFactory().get("/admin/")
        super_request.user = self.superadmin
        super_actions = model_admin.get_actions(super_request)
        self.assertIn("approve_claims", super_actions)

        staff = User.objects.create_user(username="claim-staff", password="Test@12345", role=User.ROLE_STAFF_ADMIN)
        staff_request = RequestFactory().get("/admin/")
        staff_request.user = staff
        staff_actions = model_admin.get_actions(staff_request)
        self.assertNotIn("approve_claims", staff_actions)
        self.assertNotIn("reject_claims", staff_actions)
        self.assertNotIn("suspend_claim_ownership", staff_actions)
        self.assertNotIn("revoke_claim_ownership", staff_actions)

    @override_settings(
        EMAIL_PROVIDER="resend",
        RESEND_API_KEY="",
        DEFAULT_FROM_EMAIL="",
    )
    def test_claim_admin_detail_rejection_requires_reason_and_reports_failed_email(self):
        claim = SchoolClaimRequest.objects.create(
            school=self.school,
            applicant=self.applicant,
            applicant_full_name="Test Applicant",
            designation="Principal",
            official_email="principal@example.com",
            mobile_number="+919999999999",
            school_name=self.school.school_name,
            relationship="Principal",
            reason="Authorized representative",
        )
        self.applicant.email = "claim-account@example.com"
        self.applicant.save(update_fields=["email"])
        self.client.force_login(self.superadmin)
        change_url = reverse("admin:schools_schoolclaimrequest_change", args=[claim.pk])

        page = self.client.get(change_url)
        self.assertEqual(page.status_code, 200)
        self.assertContains(page, "Approve claim")
        self.assertContains(page, "Reject claim")
        self.assertContains(page, "Request information")

        staff_reviewer = User.objects.create_user(
            username="claim-detail-reviewer",
            password="Test@12345",
            role=User.ROLE_STAFF_ADMIN,
            is_staff=True,
        )
        from django.contrib.auth.models import Permission

        staff_reviewer.user_permissions.add(
            Permission.objects.get(
                codename="view_schoolclaimrequest",
                content_type__app_label="schools",
            )
        )
        self.client.force_login(staff_reviewer)
        staff_page = self.client.get(change_url)
        self.assertEqual(staff_page.status_code, 200)
        self.assertNotContains(staff_page, "Approve claim")
        unauthorized_action = self.client.post(
            change_url,
            {"_claim_admin_action": "approve"},
        )
        self.assertEqual(unauthorized_action.status_code, 403)
        claim.refresh_from_db()
        self.assertEqual(claim.status, SchoolClaimRequest.STATUS_PENDING)

        self.client.force_login(self.superadmin)
        missing_reason = self.client.post(
            change_url,
            {"_claim_admin_action": "reject", "claim_action_note": ""},
        )
        self.assertEqual(missing_reason.status_code, 302)
        claim.refresh_from_db()
        self.assertEqual(claim.status, SchoolClaimRequest.STATUS_PENDING)

        rejected = self.client.post(
            change_url,
            {
                "_claim_admin_action": "reject",
                "claim_action_note": "The authorization document could not be verified.",
            },
            follow=True,
        )
        claim.refresh_from_db()
        self.assertEqual(claim.status, SchoolClaimRequest.STATUS_REJECTED)
        self.assertEqual(
            claim.applicant_message,
            "The authorization document could not be verified.",
        )
        delivery = EmailDelivery.objects.get(
            notification_type="school_claim_rejected",
            recipient="claim-account@example.com",
        )
        self.assertEqual(delivery.status, EmailDelivery.Status.FAILED)
        self.assertEqual(delivery.error_code, "email_not_configured")
        self.assertContains(rejected, "was not accepted by the provider")

    @override_settings(
        EMAIL_PROVIDER="resend",
        RESEND_API_KEY="",
        DEFAULT_FROM_EMAIL="",
    )
    def test_claim_admin_detail_can_approve_suspend_reinstate_and_revoke(self):
        claim = SchoolClaimRequest.objects.create(
            school=self.school,
            applicant=self.applicant,
            applicant_full_name="Test Applicant",
            designation="Principal",
            official_email="principal@example.com",
            mobile_number="+919999999999",
            school_name=self.school.school_name,
            relationship="Principal",
            reason="Authorized representative",
        )
        self.client.force_login(self.superadmin)
        change_url = reverse("admin:schools_schoolclaimrequest_change", args=[claim.pk])

        approved = self.client.post(
            change_url,
            {"_claim_admin_action": "approve"},
        )
        self.assertEqual(approved.status_code, 302)
        claim.refresh_from_db()
        self.applicant.refresh_from_db()
        self.assertEqual(claim.status, SchoolClaimRequest.STATUS_APPROVED)
        self.assertEqual(self.applicant.role, User.ROLE_SCHOOL_ADMIN)
        self.assertContains(self.client.get(change_url), "Suspend access")

        missing_reason = self.client.post(
            change_url,
            {"_claim_admin_action": "suspend", "claim_action_note": ""},
        )
        self.assertEqual(missing_reason.status_code, 302)
        self.applicant.refresh_from_db()
        self.assertTrue(self.applicant.is_active)

        self.client.post(
            change_url,
            {
                "_claim_admin_action": "suspend",
                "claim_action_note": "Suspending pending verification of current documents.",
            },
        )
        ownership = SchoolOwnership.objects.get(claim=claim, is_active=True)
        self.applicant.refresh_from_db()
        self.assertTrue(ownership.is_suspended)
        self.assertFalse(self.applicant.is_active)
        self.assertContains(self.client.get(change_url), "Reinstate access")

        self.client.post(
            change_url,
            {
                "_claim_admin_action": "reinstate",
                "claim_action_note": "Verification completed.",
            },
        )
        ownership.refresh_from_db()
        self.applicant.refresh_from_db()
        self.assertFalse(ownership.is_suspended)
        self.assertTrue(self.applicant.is_active)

        self.client.post(
            change_url,
            {
                "_claim_admin_action": "revoke",
                "claim_action_note": "Authority could not be confirmed.",
            },
        )
        claim.refresh_from_db()
        ownership.refresh_from_db()
        self.assertEqual(claim.status, SchoolClaimRequest.STATUS_REVOKED)
        self.assertFalse(ownership.is_active)

    def test_admin_bulk_approval_does_not_replace_an_existing_school_owner(self):
        existing_claim = SchoolClaimRequest.objects.create(
            school=self.school,
            applicant=self.applicant,
            applicant_full_name="Test Applicant",
            designation="Principal",
            official_email="principal@example.com",
            mobile_number="+919999999999",
            school_name=self.school.school_name,
            relationship="Principal",
            reason="Authorized representative",
        )
        client = APIClient()
        client.force_authenticate(self.superadmin)
        approval = client.post(
            reverse("schools:school-claim-approve", kwargs={"pk": existing_claim.pk})
        )
        self.assertEqual(approval.status_code, 200, approval.data)

        other_applicant = User.objects.create_user(
            username="claim-other-owner",
            password="Test@12345",
            role=User.ROLE_PARENT,
        )
        competing_claim = SchoolClaimRequest.objects.create(
            school=self.school,
            applicant=other_applicant,
            applicant_full_name="Another Applicant",
            designation="Director",
            official_email="director@example.com",
            mobile_number="+918888888888",
            school_name=self.school.school_name,
            relationship="Director",
            reason="Competing claim",
        )
        model_admin = admin.site._registry[SchoolClaimRequest]
        request = RequestFactory().post("/admin/")
        request.user = self.superadmin
        with patch.object(model_admin, "message_user"):
            model_admin.approve_claims(
                request,
                SchoolClaimRequest.objects.filter(pk=competing_claim.pk),
            )
        competing_claim.refresh_from_db()
        other_applicant.refresh_from_db()
        self.assertEqual(competing_claim.status, SchoolClaimRequest.STATUS_PENDING)
        self.assertEqual(other_applicant.role, User.ROLE_PARENT)
        self.assertTrue(
            SchoolOwnership.objects.filter(
                school=self.school,
                owner=self.applicant,
                claim=existing_claim,
                is_active=True,
            ).exists()
        )

    def test_superadmin_can_suspend_and_reinstate_approved_ownership(self):
        claim = SchoolClaimRequest.objects.create(
            school=self.school,
            applicant=self.applicant,
            applicant_full_name="Test Applicant",
            designation="Principal",
            official_email="principal@example.com",
            mobile_number="+919999999999",
            school_name=self.school.school_name,
            relationship="Principal",
            reason="Authorized representative",
        )
        client = APIClient()
        client.force_authenticate(self.superadmin)
        with patch("apps.notifications.services.get_email_provider") as provider:
            provider.return_value.send.return_value = "ownership-email-id"
            approved = client.post(
                reverse("schools:school-claim-approve", kwargs={"pk": claim.pk})
            )
            self.assertEqual(approved.status_code, 200, approved.data)
            ownership = SchoolOwnership.objects.get(claim=claim, is_active=True)

            staff_client = APIClient()
            staff_client.force_authenticate(
                User.objects.create_user(
                    username="claim-suspension-staff",
                    password="Test@12345",
                    role=User.ROLE_STAFF_ADMIN,
                )
            )
            forbidden = staff_client.post(
                reverse("schools:school-claim-suspend-ownership", kwargs={"pk": claim.pk}),
                {"reason": "Not authorized."},
                format="json",
            )
            self.assertEqual(forbidden.status_code, 403)

            missing_reason = client.post(
                reverse("schools:school-claim-suspend-ownership", kwargs={"pk": claim.pk}),
                {"reason": "  "},
                format="json",
            )
            self.assertEqual(missing_reason.status_code, 400)
            self.applicant.refresh_from_db()
            self.assertTrue(self.applicant.is_active)

            with self.captureOnCommitCallbacks(execute=True):
                suspended = client.post(
                    reverse("schools:school-claim-suspend-ownership", kwargs={"pk": claim.pk}),
                    {"reason": "Ownership documents require further review."},
                    format="json",
                )
            self.assertEqual(suspended.status_code, 200, suspended.data)
            self.assertTrue(suspended.data["ownership_suspended"])
            self.assertEqual(
                suspended.data["suspension_reason"],
                "Ownership documents require further review.",
            )
            self.applicant.refresh_from_db()
            ownership.refresh_from_db()
            self.assertFalse(self.applicant.is_active)
            self.assertTrue(ownership.is_active)
            self.assertTrue(ownership.is_suspended)

            claim_status = client.get(
                reverse("schools:school-claim-status"),
                {"school": str(self.school.pk)},
            )
            self.assertTrue(claim_status.data["claimed"])
            self.assertEqual(claim_status.data["status"], "VERIFIED")

            with self.captureOnCommitCallbacks(execute=True):
                reactivated = client.post(
                    reverse("schools:school-claim-reinstate-ownership", kwargs={"pk": claim.pk}),
                    {"note": "The documents have been reviewed."},
                    format="json",
                )
        self.assertEqual(reactivated.status_code, 200, reactivated.data)
        self.assertFalse(reactivated.data["ownership_suspended"])
        self.applicant.refresh_from_db()
        ownership.refresh_from_db()
        self.assertTrue(self.applicant.is_active)
        self.assertFalse(ownership.is_suspended)
        self.assertTrue(ownership.is_active)
        self.assertTrue(
            claim.audit_logs.filter(action="OWNERSHIP_SUSPENDED").exists()
        )
        self.assertTrue(
            claim.audit_logs.filter(action="OWNERSHIP_REINSTATED").exists()
        )
        self.assertEqual(
            EmailDelivery.objects.filter(
                notification_type__in=[
                    "school_claim_approved",
                    "school_admin_access_suspended",
                    "school_admin_access_reinstated",
                ],
                status=EmailDelivery.Status.ACCEPTED,
            ).count(),
            3,
        )

    def test_claim_approval_uses_the_editable_html_email_template(self):
        claim = SchoolClaimRequest.objects.create(
            school=self.school,
            applicant=self.applicant,
            applicant_full_name="Test Applicant",
            designation="Principal",
            official_email="principal@example.com",
            mobile_number="+919999999999",
            school_name=self.school.school_name,
            relationship="Principal",
            reason="Authorized representative",
        )
        EmailTemplate.objects.filter(key="school_claim_approved").update(
            subject="Custom approval for {institution_name}",
            text_body="Hello {user_name}, {institution_name} was approved.",
            html_body="<h1>Hello {user_name}</h1><p>{institution_name} was approved.</p>",
        )
        client = APIClient()
        client.force_authenticate(self.superadmin)
        with patch("apps.notifications.services.get_email_provider") as provider:
            provider.return_value.send.return_value = "template-message-id"
            response = client.post(
                reverse("schools:school-claim-approve", kwargs={"pk": claim.pk})
            )

        self.assertEqual(response.status_code, 200, response.data)
        sent = provider.return_value.send.call_args.kwargs
        self.assertEqual(sent["subject"], "Custom approval for Claim Test School")
        self.assertIn("Test Applicant", sent["text"])
        self.assertIn("Claim Test School", sent["html"])
        self.assertEqual(
            EmailDelivery.objects.get(
                notification_type="school_claim_approved"
            ).subject,
            "Custom approval for Claim Test School",
        )

    def test_active_claim_constraint_blocks_a_second_applicant_for_same_school(self):
        SchoolClaimRequest.objects.create(
            school=self.school,
            applicant=self.applicant,
            applicant_full_name="Test Applicant",
            designation="Principal",
            official_email="principal@example.com",
            mobile_number="+919999999999",
            school_name=self.school.school_name,
            relationship="Principal",
            reason="Authorized representative",
        )
        another_applicant = User.objects.create_user(
            username="claim-parent-two",
            password="Test@12345",
            role=User.ROLE_PARENT,
        )
        from django.db import IntegrityError, transaction
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                SchoolClaimRequest.objects.create(
                    school=self.school,
                    applicant=another_applicant,
                    applicant_full_name="Another Applicant",
                    designation="Director",
                    official_email="director@example.com",
                    mobile_number="+918888888888",
                    school_name=self.school.school_name,
                    relationship="Director",
                    reason="Another claim",
                )

    def test_duplicate_claim_is_blocked_and_superadmin_approval_assigns_role(self):
        first = SchoolClaimRequest.objects.create(
            school=self.school,
            applicant=self.applicant,
            applicant_full_name="Test Applicant",
            designation="Principal",
            official_email="principal@example.com",
            mobile_number="+919999999999",
            school_name=self.school.school_name,
            relationship="Principal",
            reason="Authorized representative",
        )
        from django.db import IntegrityError, transaction
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                SchoolClaimRequest.objects.create(
                    school=self.school,
                    applicant=self.applicant,
                    applicant_full_name="Duplicate Applicant",
                    designation="Principal",
                    official_email="principal@example.com",
                    mobile_number="+919999999999",
                    school_name=self.school.school_name,
                    relationship="Principal",
                    reason="Duplicate",
                )

        client = APIClient()
        client.force_authenticate(self.superadmin)
        response = client.post(reverse("schools:school-claim-approve", kwargs={"pk": first.pk}))
        self.assertEqual(response.status_code, 200)
        self.applicant.refresh_from_db()
        self.assertEqual(self.applicant.role, User.ROLE_SCHOOL_ADMIN)
        self.assertTrue(SchoolOwnership.objects.filter(school=self.school, owner=self.applicant, is_active=True).exists())

    def test_additional_information_status_and_audit_support_full_status_value(self):
        claim = SchoolClaimRequest.objects.create(
            school=self.school,
            applicant=self.applicant,
            applicant_full_name="Test Applicant",
            designation="Principal",
            official_email="principal@example.com",
            mobile_number="+919999999999",
            school_name=self.school.school_name,
            relationship="Principal",
            reason="Authorized representative",
        )
        client = APIClient()
        client.force_authenticate(self.superadmin)
        response = client.post(
            reverse("schools:school-claim-request-information", kwargs={"pk": claim.pk}),
            {"note": "Please provide a current authorization letter from the school."},
            format="json",
        )
        self.assertEqual(response.status_code, 200, response.data)
        claim.refresh_from_db()
        self.assertEqual(claim.status, SchoolClaimRequest.STATUS_INFO_REQUESTED)
        audit = claim.audit_logs.get(action="INFO_REQUESTED")
        self.assertEqual(audit.to_status, SchoolClaimRequest.STATUS_INFO_REQUESTED)

    def test_rejected_claim_cannot_be_approved_or_revoke_another_ownership(self):
        rejected_applicant = User.objects.create_user(
            username="claim-rejected-parent",
            password="Test@12345",
            role=User.ROLE_PARENT,
        )
        rejected_claim = SchoolClaimRequest.objects.create(
            school=self.school,
            applicant=rejected_applicant,
            applicant_full_name="Rejected Applicant",
            designation="Director",
            official_email="rejected@example.com",
            mobile_number="+918888888888",
            school_name=self.school.school_name,
            relationship="Director",
            reason="Rejected application",
            status=SchoolClaimRequest.STATUS_REJECTED,
        )
        client = APIClient()
        client.force_authenticate(self.superadmin)
        approve_response = client.post(
            reverse("schools:school-claim-approve", kwargs={"pk": rejected_claim.pk})
        )
        self.assertEqual(approve_response.status_code, 409)
        self.assertFalse(SchoolOwnership.objects.filter(school=self.school, is_active=True).exists())

        valid_claim = SchoolClaimRequest.objects.create(
            school=self.school,
            applicant=self.applicant,
            applicant_full_name="Test Applicant",
            designation="Principal",
            official_email="principal@example.com",
            mobile_number="+919999999999",
            school_name=self.school.school_name,
            relationship="Principal",
            reason="Authorized representative",
        )
        self.assertEqual(
            client.post(reverse("schools:school-claim-approve", kwargs={"pk": valid_claim.pk})).status_code,
            200,
        )
        stale_revoke_response = client.post(
            reverse("schools:school-claim-revoke", kwargs={"pk": rejected_claim.pk}),
            {"note": "Attempt to revoke stale claim"},
            format="json",
        )
        self.assertEqual(stale_revoke_response.status_code, 409)
        self.assertTrue(
            SchoolOwnership.objects.filter(
                school=self.school,
                owner=self.applicant,
                claim=valid_claim,
                is_active=True,
            ).exists()
        )


class PublicSchoolUrlTests(SimpleTestCase):
    @override_settings(
        FRONTEND_URL="https://boardingedu-bay.vercel.app",
        PUBLIC_SITE_URL="https://www.boardingedu.com",
        PUBLIC_FRONTEND_URL="https://boardingedu-bay.vercel.app",
    )
    def test_public_school_url_uses_deployed_vercel_domain_and_canonical_profile_path(self):
        school = SimpleNamespace(
            country=SimpleNamespace(slug="india", country_name="India"),
            state=SimpleNamespace(slug="karnataka", state_name="Karnataka"),
            city=SimpleNamespace(slug="bengaluru", city_name="Bengaluru"),
            slug="sample-public-school",
        )

        self.assertEqual(
            public_school_url(school),
            "https://boardingedu-bay.vercel.app/india/karnataka/bengaluru/sample-public-school/",
        )


class SchoolCardPublicUrlTests(SimpleTestCase):
    @override_settings(PUBLIC_FRONTEND_URL="https://boardingedu.test")
    def test_school_card_uses_canonical_deployed_profile_url_and_sanitizes_slug(self):
        school = SimpleNamespace(
            pk="school-id",
            verification_status="VERIFIED",
            school_types=SimpleNamespace(all=lambda: []),
            school_image_url="",
            school_logo_url="",
            school_name="Sample Academy",
            country=SimpleNamespace(slug="india?", country_name="India"),
            state=SimpleNamespace(slug="karna?taka", state_name="Karnataka"),
            city=SimpleNamespace(slug="bengaluru", city_name="Bengaluru"),
            slug="sample?academy",
        )

        profile_url = school_card(school)["profile_url"]

        self.assertEqual(
            profile_url,
            "https://boardingedu.test/india/karna-taka/bengaluru/sample-academy/",
        )
        self.assertNotIn("?", profile_url)

    def test_school_card_hides_profile_url_before_publication(self):
        for status in ("PENDING", "UNVERIFIED"):
            school = SimpleNamespace(
                pk="school-id",
                verification_status=status,
                status=False,
                published_at=None,
                school_types=SimpleNamespace(all=lambda: []),
                school_image_url="",
                school_logo_url="",
                school_name="Sample Academy",
            )
            self.assertEqual(school_card(school)["profile_url"], "")


class ImportedSchoolSlugTests(SimpleTestCase):
    def test_duplicate_school_name_uses_numeric_slug_suffix_not_school_code(self):
        taken = {"green-valley-school"}

        slug = ImportScrapedSchoolsCommand._unique_slug("green-valley-school", taken)

        self.assertEqual(slug, "green-valley-school-2")
        self.assertNotIn("sch001", slug)


class SchoolRegistrationContactValidationTests(SimpleTestCase):
    def test_login_phone_requires_country_code_and_exactly_ten_digits(self):
        serializer = SchoolRegistrationSerializer()

        with self.assertRaises(ValidationError):
            serializer.validate_phone("9876543210")

        with self.assertRaises(ValidationError):
            serializer.validate_phone("+91 98765 4321099")

        self.assertEqual(
            serializer.validate_phone("+91 98765 43210"),
            "919876543210",
        )

    def test_optional_school_phone_uses_the_same_validation(self):
        serializer = SchoolRegistrationSerializer()

        with self.assertRaises(ValidationError):
            serializer.validate_school_phone("9876543210")

        self.assertEqual(
            serializer.validate_school_phone("+91 135 123 4567"),
            "911351234567",
        )

    def test_school_portal_validates_phone_and_email(self):
        serializer = SchoolPortalSerializer()

        with self.assertRaises(ValidationError):
            serializer.validate_phone("9876543210")

        with self.assertRaises(ValidationError):
            serializer.fields["email"].run_validation("not-an-email")


class SchoolApplicationRegistrationTests(TestCase):
    def test_registration_creates_a_pending_application_visible_to_admin(self):
        country = Country.objects.create(
            country_code="IN",
            country_name="India",
            slug="india-school-application",
        )
        state = State.objects.create(
            country=country,
            state_code="KA",
            state_name="Karnataka",
            slug="karnataka-school-application",
        )
        city = City.objects.create(
            state=state,
            city_code="BLR",
            city_name="Bengaluru",
            slug="bengaluru-school-application",
            status=True,
        )
        email_response = Mock(status_code=200, ok=True)
        email_response.json.return_value = {
            "success": True,
            "result": {
                "delivered": ["application-contact@example.test"],
                "queued": [],
                "message_id": "application-test",
            },
        }

        with override_settings(
            OTP_BACKEND="memory",
            OTP_EMAIL_PROVIDER="cloudflare",
            CLOUDFLARE_EMAIL_API_TOKEN="test-token",
            CLOUDFLARE_EMAIL_ACCOUNT_ID="test-account",
            CLOUDFLARE_EMAIL_FROM="no-reply@boardingedu.com",
        ), patch("apps.notifications.otp.generate_code", return_value="654321"), patch(
            "apps.notifications.email_provider.requests.post",
            return_value=email_response,
        ):
            registration = APIClient().post(
                "/api/schools/schools/register/",
                {
                    "school_name": "New Applicant Academy",
                    "city": str(city.pk),
                    "address": "Bengaluru",
                    "contact_full_name": "Principal Applicant",
                    "username": "applicant-principal",
                    "email": "application-contact@example.test",
                    "phone": "+91 98765 43210",
                    "password": "application-password-123",
                    "password_confirm": "application-password-123",
                },
                format="json",
            )

        self.assertEqual(registration.status_code, 201, registration.data)
        self.assertTrue(registration.data.get("otp_required"))
        school = School.objects.get(school_name="New Applicant Academy")
        applicant = User.objects.get(username="applicant-principal")
        self.assertEqual(school.verification_status, "PENDING")
        self.assertFalse(school.status)
        self.assertFalse(applicant.is_email_verified)
        self.assertEqual(
            SchoolAdminProfile.objects.get(user=applicant).school,
            school,
        )

        admin_user = User.objects.create_user(
            username="application-reviewer",
            password="test-password",
            role=User.ROLE_STAFF_ADMIN,
            is_staff=True,
        )
        school.is_featured = True
        school.save(update_fields=["is_featured"])
        admin_client = APIClient()
        admin_client.force_login(admin_user)
        dashboard = admin_client.get(reverse("admin:index"))
        self.assertContains(dashboard, "Institutions need a verification decision")
        self.assertContains(
            dashboard,
            f'{reverse("admin:index")}?section=pending',
        )
        self.assertNotContains(dashboard, "Featured Schools")
        self.assertContains(
            dashboard,
            f'{reverse("admin:schools_school_changelist")}?is_featured__exact=1',
        )
        self.assertContains(
            dashboard,
            f'href="{reverse("admin:schools_school_changelist")}?is_featured__exact=1"><span>Featured schools</span>',
        )
        pending_section = admin_client.get(
            reverse("admin:index"),
            {"section": "pending"},
        )
        self.assertContains(pending_section, "Schools awaiting verification")
        self.assertContains(pending_section, school.school_name)
        self.assertContains(pending_section, "Save decision")
        queue = admin_client.get(
            reverse("admin:schools_school_verification_queue")
        )
        self.assertContains(queue, school.school_name)


class CollegeRegistrationTests(TestCase):
    def setUp(self):
        country = Country.objects.create(
            country_code="IN", country_name="India", slug="college-signup-india"
        )
        state = State.objects.create(
            country=country,
            state_code="KA",
            state_name="Karnataka",
            slug="college-signup-karnataka",
        )
        self.city = City.objects.create(
            state=state,
            city_code="BLR",
            city_name="Bengaluru",
            slug="college-signup-bengaluru",
            status=True,
        )

    def test_engineering_college_registration_creates_pending_college_admin(self):
        serializer = SchoolRegistrationSerializer(
            data={
                "institution_category": School.CATEGORY_ENGINEERING_COLLEGE,
                "school_name": "Applicant Institute of Technology",
                "city": str(self.city.pk),
                "address": "Bengaluru",
                "contact_full_name": "College Applicant",
                "username": "college-applicant",
                "email": "college-applicant@example.test",
                "phone": "+91 98765 43210",
                "password": "college-password-123",
                "password_confirm": "college-password-123",
            }
        )
        self.assertTrue(serializer.is_valid(), serializer.errors)

        college = serializer.save()
        applicant = User.objects.get(username="college-applicant")
        profile = SchoolAdminProfile.objects.get(user=applicant)

        self.assertIsInstance(college, College)
        self.assertEqual(college.verification_status, "PENDING")
        self.assertFalse(college.status)
        self.assertEqual(profile.college, college)
        self.assertIsNone(profile.school)
        self.assertTrue(
            college.category_assignments.filter(
                category__category=College.CATEGORY_ENGINEERING
            ).exists()
        )


class SchoolBulkEntryAdminTests(SimpleTestCase):
    def test_school_and_fee_inlines_offer_multiple_rows_per_save(self):
        self.assertEqual(SchoolGradeInline.extra, 5)
        self.assertEqual(FeeItemInline.extra, 5)
        self.assertIn("seats_available", SchoolGradeInline.fields)
        self.assertIn("amount", FeeItemInline.fields)
        self.assertIn("grade", FeeItemInline.fields)


class SchoolAdminGradeGroupingTests(SimpleTestCase):
    def test_grade_names_are_grouped_into_school_levels(self):
        self.assertEqual(_grade_group("Nursery"), "EARLY")
        self.assertEqual(_grade_group("Class 4"), "PRIMARY")
        self.assertEqual(_grade_group("Grade 7"), "MIDDLE")
        self.assertEqual(_grade_group("Standard 10"), "SECONDARY")
        self.assertEqual(_grade_group("Grade 12"), "SENIOR")
        self.assertEqual(_grade_group("Foundation"), "OTHER")

    def test_grade_catalog_combines_early_years_before_lkg(self):
        pre_nursery = SimpleNamespace(
            grade_id="00000000-0000-0000-0000-000000000001",
            grade_code="PN",
            grade_name="Pre Nursery",
        )
        nursery = SimpleNamespace(
            grade_id="00000000-0000-0000-0000-000000000002",
            grade_code="NUR",
            grade_name="Nursery",
        )
        lkg = SimpleNamespace(
            grade_id="00000000-0000-0000-0000-000000000003",
            grade_code="LKG",
            grade_name="LKG",
        )

        catalog = _grade_catalog_rows([pre_nursery, nursery, lkg], set(), "EARLY")

        self.assertEqual(
            catalog,
            [
                {
                    "id": (
                        "00000000-0000-0000-0000-000000000001,"
                        "00000000-0000-0000-0000-000000000002"
                    ),
                    "name": "Pre-Nursery/Nursery",
                },
                {"id": lkg.grade_id, "name": "LKG"},
            ],
        )


class SchoolContentAdminNavigationTests(SimpleTestCase):
    def test_school_admin_facility_and_grade_links_open_the_school_workspace(self):
        request_factory = RequestFactory()
        request = request_factory.get("/admin/schools/schoolfacility/")
        request.user = SimpleNamespace(
            is_authenticated=True,
            is_superuser=False,
            role=User.ROLE_SCHOOL_ADMIN,
            school_admin_profile=SimpleNamespace(school_id="school-id"),
        )
        school = SimpleNamespace(slug="school-id", school_name="School")

        with patch.object(
            School.objects,
            "filter",
            return_value=Mock(first=Mock(return_value=school)),
        ):
            facility_response = SchoolFacilityAdmin(
                SchoolFacility, admin.site
            ).changelist_view(request)
            grade_response = SchoolGradeAdmin(
                SchoolGrade, admin.site
            ).changelist_view(request)

        self.assertEqual(
            facility_response.url,
            reverse("admin:school_workspace_subsection", kwargs={
                "school_slug": "school-id",
                "section_slug": "facilities",
                "subsection_slug": "academic",
            }),
        )
        self.assertEqual(
            grade_response.url,
            reverse("admin:school_workspace_subsection", kwargs={
                "school_slug": "school-id",
                "section_slug": "grades",
                "subsection_slug": "early",
            }),
        )

    def test_platform_facility_and_grade_links_open_the_school_selector(self):
        request = RequestFactory().get("/admin/schools/schoolgrade/")
        request.user = SimpleNamespace(is_authenticated=True, is_superuser=True)

        facility_response = SchoolFacilityAdmin(
            SchoolFacility, admin.site
        ).changelist_view(request)
        grade_response = SchoolGradeAdmin(
            SchoolGrade, admin.site
        ).changelist_view(request)

        self.assertEqual(
            facility_response.url,
            reverse(
                "admin:school_workspace_select",
                kwargs={"section_slug": "facilities"},
            ),
        )
        self.assertEqual(
            grade_response.url,
            reverse(
                "admin:school_workspace_select",
                kwargs={"section_slug": "grades"},
            ),
        )


@override_settings(PUBLIC_FRONTEND_URL="https://boardingedu-bay.vercel.app")
class SchoolWorkspaceSelectionTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        country = Country.objects.create(
            country_code="IN",
            country_name="India",
            slug="india-admin-workspace",
        )
        state = State.objects.create(
            country=country,
            state_code="KA",
            state_name="Karnataka",
            slug="karnataka-admin-workspace",
        )
        city = City.objects.create(
            state=state,
            city_code="BLR",
            city_name="Bengaluru",
            slug="bengaluru-admin-workspace",
        )
        cls.school = School.objects.create(
            school_code="ADM-FAC-1",
            school_name="Admin Facilities School",
            slug="admin-facilities-school",
            country=country,
            state=state,
            city=city,
            address="Bengaluru",
            status=True,
            verification_status="VERIFIED",
        )
        cls.facility = Facility.objects.create(
            facility_code="ADM-LIB",
            category="ACADEMIC",
            facility_name="Library",
            slug="admin-library",
        )
        SchoolFacility.objects.create(
            school=cls.school,
            facility=cls.facility,
            available=True,
        )
        grade = Grade.objects.create(
            grade_code="ADM-G1",
            grade_name="Grade 1",
            sort_order=1,
        )
        SchoolGrade.objects.create(school=cls.school, grade=grade)
        cls.admin_user = User.objects.create_superuser(
            username="workspace-admin",
            email="workspace-admin@example.test",
            password="secret-pass",
            role=User.ROLE_SUPER_ADMIN,
        )

    def setUp(self):
        self.client.force_login(self.admin_user)

    def test_platform_admin_can_select_school_and_view_facilities(self):
        selector = self.client.get(
            reverse(
                "admin:school_workspace_select",
                kwargs={"section_slug": "facilities"},
            ),
        )
        self.assertEqual(selector.status_code, 200)
        self.assertContains(selector, self.school.school_name)
        self.assertContains(selector, "Open facilities")

        response = self.client.post(
            reverse(
                "admin:school_workspace_select",
                kwargs={"section_slug": "facilities"},
            ),
            {"school_id": self.school.pk},
        )
        self.assertEqual(response.status_code, 302)
        workspace = self.client.get(response.url)
        self.assertEqual(workspace.status_code, 200)
        self.assertContains(workspace, "Library")
        self.assertContains(workspace, "Classrooms &amp; laboratories")
        self.assertContains(
            workspace,
            "https://boardingedu-bay.vercel.app/india-admin-workspace/"
            "karnataka-admin-workspace/bengaluru-admin-workspace/admin-facilities-school/",
        )

    def test_facility_action_keeps_the_selected_school(self):
        response = self.client.post(
            reverse(
                "admin:school_workspace_subsection",
                kwargs={
                    "school_slug": self.school.slug,
                    "section_slug": "facilities",
                    "subsection_slug": "academic",
                },
            ),
            {
                "school_id": self.school.pk,
                "facility": self.facility.pk,
                "campus": "ACADEMIC",
                "campus_action": "yes",
            },
        )

        self.assertEqual(response.status_code, 302)
        self.assertEqual(
            response.url,
            reverse(
                "admin:school_workspace_subsection",
                kwargs={
                    "school_slug": self.school.slug,
                    "section_slug": "facilities",
                    "subsection_slug": "academic",
                },
            ),
        )
        workspace = self.client.get(response.url)
        self.assertContains(workspace, self.school.school_name)

    def test_legacy_query_navigation_redirects_to_clean_school_slug_path(self):
        response = self.client.get(
            reverse("admin:school_workspace"),
            {
                "section": "facilities",
                "campus": "ACADEMIC",
                "school_id": self.school.pk,
            },
        )

        self.assertRedirects(
            response,
            reverse(
                "admin:school_workspace_subsection",
                kwargs={
                    "school_slug": self.school.slug,
                    "section_slug": "facilities",
                    "subsection_slug": "academic",
                },
            ),
        )

    def test_platform_admin_can_select_school_and_view_grades(self):
        workspace = self.client.get(
            reverse(
                "admin:school_workspace_subsection",
                kwargs={
                    "school_slug": self.school.slug,
                    "section_slug": "grades",
                    "subsection_slug": "primary",
                },
            ),
        )

        self.assertEqual(workspace.status_code, 200)
        self.assertContains(workspace, "Grades offered")
        self.assertContains(workspace, "Grade 1")


class AdminRelatedModalTests(TestCase):
    def test_related_add_popup_can_render_in_a_same_origin_frame(self):
        user = User.objects.create_superuser(
            username="related-modal-admin",
            email="related-modal-admin@example.test",
            password="secret-pass",
            role=User.ROLE_SUPER_ADMIN,
        )
        self.client.force_login(user)

        response = self.client.get(
            reverse("admin:geography_country_add"),
            {"_popup": "1"},
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.headers.get("X-Frame-Options"), "SAMEORIGIN")

    def test_school_add_page_renders_for_super_admin(self):
        user = User.objects.create_superuser(
            username="school-add-admin",
            email="school-add-admin@example.test",
            password="secret-pass",
            role=User.ROLE_SUPER_ADMIN,
        )
        self.client.force_login(user)

        response = self.client.get(reverse("admin:schools_school_add"))

        self.assertEqual(response.status_code, 200)


class SchoolImageAdminTests(SimpleTestCase):
    def test_school_images_are_entered_as_urls_without_upload_fields(self):
        identity_fields = SchoolAdmin.fieldsets[0][1]["fields"]
        self.assertIn("school_logo_url", identity_fields)
        self.assertIn("school_image_url", identity_fields)
        self.assertNotIn("school_logo_upload", identity_fields)
        self.assertNotIn("school_image_upload", identity_fields)
        self.assertIn("photo_url", SchoolPhotoInline.fields)
        self.assertNotIn("photo_upload", SchoolPhotoInline.fields)


class SchoolAdminDeletePermissionTests(SimpleTestCase):
    def setUp(self):
        self.model_admin = SchoolAdmin(School, admin.site)

    def test_super_admin_can_delete_schools(self):
        user = SimpleNamespace(
            is_authenticated=True,
            is_superuser=False,
            role=User.ROLE_SUPER_ADMIN,
        )

        self.assertTrue(self.model_admin.has_delete_permission(SimpleNamespace(user=user)))

    def test_staff_admin_requires_explicit_delete_permission(self):
        user = SimpleNamespace(
            is_authenticated=True,
            is_superuser=False,
            role=User.ROLE_STAFF_ADMIN,
            has_perm=lambda permission: False,
        )

        self.assertFalse(self.model_admin.has_delete_permission(SimpleNamespace(user=user)))

    def test_school_admin_cannot_delete_assigned_school(self):
        user = SimpleNamespace(
            is_authenticated=True,
            is_superuser=False,
            role=User.ROLE_SCHOOL_ADMIN,
            school_admin_profile=SimpleNamespace(school_id="school-id"),
        )

        self.assertFalse(self.model_admin.has_delete_permission(SimpleNamespace(user=user)))


@override_settings(
    CACHES={
        "default": {
            "BACKEND": "django.core.cache.backends.locmem.LocMemCache",
        },
    },
    STORAGES={
        "default": {"BACKEND": "django.core.files.storage.InMemoryStorage"},
        "staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"},
    }
)
class BoardingEduBulkVerificationAdminTests(TestCase):
    def setUp(self):
        country = Country.objects.create(
            country_code="IN",
            country_name="India",
            slug="india-bulk-review",
        )
        state = State.objects.create(
            country=country,
            state_code="KB",
            state_name="Karnataka",
            slug="karnataka-bulk-review",
        )
        city = City.objects.create(
            state=state,
            city_code="BLB",
            city_name="Bengaluru",
            slug="bengaluru-bulk-review",
        )
        self.school = School.objects.create(
            school_code="BE-BULK-REVIEW",
            school_name="BoardingEdu Bulk Review School",
            slug="boardingedu-bulk-review-school",
            country=country,
            state=state,
            city=city,
            address="Bengaluru",
            institution_category=School.CATEGORY_BOARDING_SCHOOL,
            official_id_scheme="BOARDINGEDU",
            official_id="bulk-review-source-id",
            verification_status="UNVERIFIED",
        )
        self.evidence = InstitutionFactSource.objects.create(
            school=self.school,
            fact_scope=InstitutionFactSource.SCOPE_INSTITUTION,
            fact_key="institution_profile",
            source_name="BoardingEdu",
            source_url="https://boardingedu.com/",
            collected_on=date(2026, 11, 28),
            import_key="bulk-review-evidence",
        )
        self.admin_user = User.objects.create_user(
            username="boardingedu-bulk-superadmin",
            password="test-password",
            role=User.ROLE_SUPER_ADMIN,
            is_staff=True,
        )
        self.client.force_login(self.admin_user)
        self.url = reverse("admin:schools_school_bulk_publish_unverified")

    def test_bulk_review_page_requires_explicit_independent_review_attestation(self):
        response = self.client.get(self.url)

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "all 1 unverified School record")
        self.assertContains(response, "confirm_independent_review")

        response = self.client.post(self.url)

        self.assertEqual(response.status_code, 302)
        self.school.refresh_from_db()
        self.evidence.refresh_from_db()
        self.assertEqual(self.school.verification_status, "UNVERIFIED")
        self.assertEqual(
            self.evidence.verification_status,
            InstitutionFactSource.STATUS_SOURCE_CAPTURED,
        )
        self.assertFalse(SchoolVerificationEvent.objects.filter(school=self.school).exists())

    def test_verification_queue_shows_all_unverified_school_control(self):
        response = self.client.get(
            reverse("admin:schools_school_verification_queue")
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Select all unverified schools (1)")

    @patch("apps.search.meilisearch.update_school_documents_safely", return_value=True)
    def test_superadmin_bulk_action_verifies_all_unverified_schools_with_audit(
        self, update_search_index
    ):
        other_school = School.objects.create(
            school_code="SCH-BULK-REVIEW",
            school_name="Other Unverified School",
            slug="other-unverified-bulk-review",
            country=self.school.country,
            state=self.school.state,
            city=self.school.city,
            address="Bengaluru",
            institution_category=School.CATEGORY_MANAGEMENT_COLLEGE,
            verification_status="UNVERIFIED",
        )
        pending_school = School.objects.create(
            school_code="SCH-BULK-PENDING",
            school_name="Pending School",
            slug="pending-bulk-review",
            country=self.school.country,
            state=self.school.state,
            city=self.school.city,
            address="Bengaluru",
            verification_status="PENDING",
            status=False,
        )

        with self.captureOnCommitCallbacks(execute=True):
            response = self.client.post(
                self.url,
                {"confirm_independent_review": "yes"},
            )

        self.assertEqual(response.status_code, 302)
        self.school.refresh_from_db()
        other_school.refresh_from_db()
        pending_school.refresh_from_db()
        self.evidence.refresh_from_db()
        self.assertEqual(self.school.verification_status, "VERIFIED")
        self.assertEqual(other_school.verification_status, "VERIFIED")
        self.assertTrue(self.school.status)
        self.assertTrue(other_school.status)
        self.assertIsNotNone(self.school.published_at)
        self.assertFalse(pending_school.status)
        self.assertEqual(pending_school.verification_status, "PENDING")
        self.assertEqual(
            self.evidence.verification_status,
            InstitutionFactSource.STATUS_VERIFIED,
        )
        self.assertEqual(self.evidence.verified_by, self.admin_user)
        event = SchoolVerificationEvent.objects.get(school=self.school)
        self.assertEqual(event.actor, self.admin_user)
        self.assertIn("independent review", event.note)
        self.assertTrue(
            SchoolVerificationEvent.objects.filter(
                school=other_school,
                actor=self.admin_user,
            ).exists()
        )
        self.assertEqual(
            update_search_index.call_count,
            1,
        )
        indexed_ids = update_search_index.call_args.args[0]
        self.assertEqual(set(indexed_ids), {self.school.pk, other_school.pk})

    def test_legacy_boardingedu_bulk_url_uses_general_school_review(self):
        legacy_url = reverse("admin:schools_school_boardingedu_bulk_publish")

        response = self.client.get(legacy_url)

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "unverified School record")

    def test_staff_admin_cannot_use_superadmin_bulk_action(self):
        staff_user = User.objects.create_user(
            username="boardingedu-bulk-staff",
            password="test-password",
            role=User.ROLE_STAFF_ADMIN,
            is_staff=True,
        )
        self.client.force_login(staff_user)

        response = self.client.get(self.url)

        self.assertEqual(response.status_code, 403)


class FeaturedPromotionAdminPermissionTests(SimpleTestCase):
    def setUp(self):
        self.model_admin = FeaturedPromotionAdmin(FeaturedPromotion, admin.site)

    @staticmethod
    def request(user):
        return SimpleNamespace(user=user)

    def test_staff_admin_requires_explicit_promotion_model_permissions(self):
        permissions = set()
        staff_user = SimpleNamespace(
            is_authenticated=True,
            is_superuser=False,
            role=User.ROLE_STAFF_ADMIN,
            has_perm=lambda permission: permission in permissions,
        )
        request = self.request(staff_user)

        self.assertFalse(self.model_admin.has_module_permission(request))
        self.assertFalse(self.model_admin.has_add_permission(request))

        permissions.add("schools.view_featuredpromotion")
        self.assertTrue(self.model_admin.has_module_permission(request))
        self.assertTrue(self.model_admin.has_view_permission(request))
        self.assertFalse(self.model_admin.has_add_permission(request))

        permissions.add("schools.add_featuredpromotion")
        self.assertTrue(self.model_admin.has_add_permission(request))

    def test_school_admin_cannot_manage_platform_promotions(self):
        school_user = SimpleNamespace(
            is_authenticated=True,
            is_superuser=False,
            role=User.ROLE_SCHOOL_ADMIN,
            has_perm=lambda permission: True,
        )
        request = self.request(school_user)

        self.assertFalse(self.model_admin.has_module_permission(request))
        self.assertFalse(self.model_admin.has_view_permission(request))
        self.assertFalse(self.model_admin.has_add_permission(request))
        self.assertFalse(self.model_admin.has_change_permission(request))
        self.assertFalse(self.model_admin.has_delete_permission(request))

    def test_super_admin_can_manage_all_promotions(self):
        admin_user = SimpleNamespace(
            is_authenticated=True,
            is_superuser=False,
            role=User.ROLE_SUPER_ADMIN,
        )
        request = self.request(admin_user)

        self.assertTrue(self.model_admin.has_module_permission(request))
        self.assertTrue(self.model_admin.has_view_permission(request))
        self.assertTrue(self.model_admin.has_add_permission(request))
        self.assertTrue(self.model_admin.has_change_permission(request))
        self.assertTrue(self.model_admin.has_delete_permission(request))


class FeaturedPromotionAdminFormTests(SimpleTestCase):
    def test_oversized_banner_is_reported_as_a_form_validation_error(self):
        from django import forms

        from .images import MAX_IMAGE_BYTES

        form = FeaturedPromotionAdminForm()
        form.cleaned_data = {
            "banner_upload": SimpleUploadedFile(
                "oversized.jpg",
                b"x" * (MAX_IMAGE_BYTES + 1),
                content_type="image/jpeg",
            )
        }

        with self.assertRaises(forms.ValidationError) as raised:
            form.clean_banner_upload()

        self.assertIn("15 MB limit", str(raised.exception))

    def test_banner_storage_failure_is_reported_as_a_form_error(self):
        form = FeaturedPromotionAdminForm()
        form._errors = ErrorDict()
        form.cleaned_data = {
            "banner_upload": SimpleUploadedFile(
                "banner.jpg",
                b"processed image",
                content_type="image/jpeg",
            ),
            "banner_url": "",
        }
        form.optimized_banner = b"optimized image"
        storage_error = ClientError(
            {"Error": {"Code": "AccessDenied", "Message": "Upload failed"}},
            "PutObject",
        )

        with patch(
            "django.core.files.storage.default_storage.save",
            side_effect=storage_error,
        ), self.assertLogs("apps.schools.admin", level="ERROR"):
            form.clean()

        self.assertIn("banner_upload", form.errors)
        self.assertIn(
            "Write permission for the configured bucket",
            str(form.errors["banner_upload"]),
        )


class SchoolAdminIdentityFieldsTests(SimpleTestCase):
    def test_school_code_is_read_only_after_creation_but_slug_is_editable(self):
        model_admin = SchoolAdmin(School, admin.site)
        request = SimpleNamespace(
            user=SimpleNamespace(
                is_superuser=True,
                role=User.ROLE_SUPER_ADMIN,
            )
        )
        existing_school = SimpleNamespace(pk="existing-school")

        self.assertIn(
            "school_code",
            model_admin.get_readonly_fields(request, existing_school),
        )
        self.assertNotIn("slug", model_admin.get_readonly_fields(request, existing_school))
        self.assertNotIn("school_code", model_admin.get_readonly_fields(request))
        self.assertNotIn("slug", model_admin.get_readonly_fields(request))
        self.assertEqual(model_admin.get_prepopulated_fields(request, existing_school), {})
        self.assertIn("slug", model_admin.get_prepopulated_fields(request))

    def test_school_admin_phone_validation_accepts_country_code_and_ten_digits(self):
        form = SchoolAdminForm()
        form.cleaned_data = {"phone": "+91 98765 43210"}
        self.assertEqual(form.clean_phone(), "+91 9876543210")

    def test_school_admin_phone_validation_rejects_phone_without_country_code(self):
        form = SchoolAdminForm()
        form.cleaned_data = {"phone": "9876543210"}
        with self.assertRaises(DjangoValidationError):
            form.clean_phone()


class SchoolPhotoCommandImageTests(SimpleTestCase):
    def test_images_are_optimized_to_webp_and_gallery_images_are_watermarked(self):
        source = BytesIO()
        Image.new("RGB", (1800, 900), color=(235, 235, 235)).save(source, format="JPEG")
        command = ManageSchoolPhotosCommand()

        cover = command._optimize_image(source.getvalue(), add_watermark=False)
        gallery = command._optimize_image(source.getvalue(), add_watermark=True)

        with Image.open(BytesIO(cover)) as cover_image:
            self.assertEqual(cover_image.format, "WEBP")
            self.assertEqual(cover_image.size, (1600, 800))
            cover_pixels = cover_image.convert("RGB").tobytes()
        with Image.open(BytesIO(gallery)) as gallery_image:
            self.assertEqual(gallery_image.format, "WEBP")
            self.assertEqual(gallery_image.size, (1600, 800))
            self.assertNotEqual(gallery_image.convert("RGB").tobytes(), cover_pixels)

    def test_image_download_rejects_non_https_urls(self):
        command = ManageSchoolPhotosCommand()

        with patch("apps.schools.management.commands.manage_school_photos.requests.get") as get:
            with self.assertRaises(CommandError):
                command._download_image("http://example.com/image.jpg")

        get.assert_not_called()

    def test_optimized_images_upload_to_configured_r2_bucket(self):
        command = ManageSchoolPhotosCommand()
        client = Mock()
        boto3 = ModuleType("boto3")
        boto3.client = Mock(return_value=client)
        with (
            override_settings(
                R2_ACCOUNT_ID="account",
                R2_ACCESS_KEY_ID="access-key",
                R2_SECRET_ACCESS_KEY="secret-key",
                R2_BUCKET_NAME="school-images",
            ),
            patch.dict("sys.modules", {"boto3": boto3}),
        ):
            command._upload_to_r2("school-cover-123.webp", b"optimized")

        boto3.client.assert_called_once()
        client_kwargs = boto3.client.call_args.kwargs
        self.assertEqual(client_kwargs["endpoint_url"], "https://account.r2.cloudflarestorage.com")
        self.assertEqual(client_kwargs["aws_access_key_id"], "access-key")
        self.assertEqual(client_kwargs["aws_secret_access_key"], "secret-key")
        self.assertEqual(client_kwargs["region_name"], "auto")
        self.assertTrue(client_kwargs["verify"])
        client.put_object.assert_called_once_with(
            Bucket="school-images",
            Key="schools/school-cover-123.webp",
            Body=b"optimized",
            ContentType="image/webp",
            CacheControl="public, max-age=31536000, immutable",
        )


class SchoolClassificationTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.country = Country.objects.create(
            country_code='IN',
            country_name='India',
            slug='india',
        )
        cls.state = State.objects.create(
            country=cls.country,
            state_code='KA',
            state_name='Karnataka',
            slug='karnataka',
        )
        cls.city = City.objects.create(
            state=cls.state,
            city_code='BLR',
            city_name='Bengaluru',
            slug='bengaluru',
        )
        cls.cbse = Board.objects.create(
            board_code='CBSE',
            board_name='CBSE',
            slug='cbse',
        )
        cls.ib = Board.objects.create(
            board_code='IB',
            board_name='International Baccalaureate',
            slug='ib',
        )
        cls.day = SchoolType.objects.get(
            type_code='DAY',
        )
        cls.day_boarding = SchoolType.objects.get(
            type_code='DAY-BOARDING',
        )
        cls.boarding = SchoolType.objects.get(
            type_code='BOARDING',
        )
        cls.full_boarding = SchoolType.objects.create(
            type_code='FULL-BOARDING',
            type_name='Full Boarding',
            slug='full-boarding',
        )

    def test_school_keywords_cover_distinct_parent_searches(self):
        school = self.create_school('SEOKEY')
        school.school_name = 'Green Valley Academy'
        school.save(update_fields=['school_name'])
        school.boards.add(self.cbse)
        school.school_types.add(self.boarding)

        keywords = school_seo_keywords(school)

        self.assertLessEqual(len(keywords), 12)
        self.assertEqual(len(keywords), len({item.lower() for item in keywords}))
        self.assertIn('Green Valley Academy admissions', keywords)
        self.assertIn('Green Valley Academy fees', keywords)
        self.assertIn('CBSE schools in Bengaluru', keywords)
        self.assertIn('Boarding School in Bengaluru', keywords)
        self.assertFalse(any(keywords.count(item) > 1 for item in keywords))

    def test_unique_school_slug_excludes_the_school_being_updated(self):
        school = self.create_school('EXISTING')

        self.assertEqual(
            unique_school_slug(school.school_name, school.school_id),
            'existing-school',
        )


    def test_inactive_school_is_not_available_by_public_slug(self):
        school = self.create_school('INACTIVE')
        school.status = False
        school.save(update_fields=['status'])

        response = self.client.get(
            f'/api/schools/schools/by-slug/{school.slug}/'
        )

        self.assertEqual(response.status_code, 404)

    def test_unverified_schools_stay_out_of_the_public_directory(self):
        school = self.create_school('UNVERIFIED-PUBLIC')
        school.verification_status = "UNVERIFIED"
        school.save(update_fields=["verification_status", "normalized_name", "website_host"])
        inactive = self.create_school('INACTIVE-PUBLIC')
        inactive.status = False
        inactive.save(update_fields=['status', 'normalized_name', 'website_host'])

        list_response = self.client.get('/api/schools/schools/')
        detail_response = self.client.get(
            f'/api/schools/schools/{school.pk}/'
        )
        inactive_response = self.client.get(
            f'/api/schools/schools/by-slug/{inactive.slug}/'
        )

        self.assertEqual(list_response.status_code, 200)
        school_codes = {
            item['school_code'] for item in list_response.data['results']
        }
        self.assertNotIn(school.school_code, school_codes)
        self.assertNotIn(inactive.school_code, school_codes)
        self.assertEqual(detail_response.status_code, 404)
        self.assertEqual(inactive_response.status_code, 404)

    def test_canonical_school_types_include_day_boarding_as_its_own_type(self):
        self.assertEqual(self.day.type_name, 'Day School')
        self.assertEqual(self.day_boarding.type_name, 'Day Boarding School')
        self.assertEqual(self.boarding.type_name, 'Boarding School')

    def test_featured_school_is_returned_and_filterable(self):
        featured = self.create_school('FEATURED')
        featured.is_featured = True
        featured.save(update_fields=['is_featured'])
        regular = self.create_school('REGULAR')

        featured_filter = SchoolFilter(
            QueryDict('is_featured=true'),
            queryset=School.objects.all(),
        )
        self.assertTrue(featured_filter.is_valid(), featured_filter.errors)
        self.assertSetEqual(
            set(featured_filter.qs.values_list('school_code', flat=True)),
            {'FEATURED'},
        )
        response = self.client.get(
            '/api/schools/schools/',
            {'is_featured': 'true', 'status': 'true'},
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            [item['school_code'] for item in response.data['results']],
            ['FEATURED'],
        )
        self.assertTrue(SchoolListSerializer(featured).data['is_featured'])
        self.assertFalse(SchoolListSerializer(regular).data['is_featured'])
        self.assertTrue(SchoolDetailSerializer(featured).data['is_featured'])
        serializer = SchoolDetailSerializer(
            featured,
            data={'is_featured': False},
            partial=True,
        )
        self.assertTrue(serializer.is_valid(), serializer.errors)
        serializer.save()
        featured.refresh_from_db()
        self.assertTrue(featured.is_featured)

    def test_public_school_contacts_require_featured_status_or_active_subscription(self):
        from datetime import timedelta
        from django.utils import timezone
        from apps.subscriptions.models import SchoolSubscription, SubscriptionPlan

        school = self.create_school("CONTACT-ACCESS")
        school.phone = "+919876543210"
        school.email = "admissions@contact-access.test"
        school.save(update_fields=["phone", "email"])

        listing = SchoolListSerializer(school).data
        self.assertNotIn("phone", listing)
        self.assertNotIn("email", listing)

        profile_url = f"/api/schools/schools/by-slug/{school.slug}/"
        hidden = self.client.get(profile_url)
        self.assertFalse(hidden.data["contact_details_visible"])
        self.assertEqual(hidden.data["phone"], "")
        self.assertEqual(hidden.data["email"], "")

        school.is_featured = True
        school.save(update_fields=["is_featured"])
        featured = self.client.get(profile_url)
        self.assertTrue(featured.data["contact_details_visible"])
        self.assertEqual(featured.data["phone"], "+919876543210")
        self.assertEqual(featured.data["email"], "admissions@contact-access.test")

        school.is_featured = False
        school.save(update_fields=["is_featured"])
        now = timezone.now()
        plan = SubscriptionPlan.objects.create(name="Contact visibility plan")
        expired_subscription = SchoolSubscription.objects.create(
            school=school,
            plan=plan,
            status=SchoolSubscription.STATUS_ACTIVE,
            starts_at=now - timedelta(days=31),
            expires_at=now - timedelta(minutes=1),
        )
        expired = self.client.get(profile_url)
        expired_subscription.refresh_from_db()
        self.assertEqual(expired_subscription.status, SchoolSubscription.STATUS_EXPIRED)
        self.assertFalse(expired.data["contact_details_visible"])
        self.assertEqual(expired.data["phone"], "")

        SchoolSubscription.objects.create(
            school=school,
            plan=plan,
            status=SchoolSubscription.STATUS_ACTIVE,
            starts_at=now - timedelta(minutes=1),
            expires_at=now + timedelta(days=30),
        )
        subscribed = self.client.get(profile_url)
        self.assertTrue(subscribed.data["contact_details_visible"])
        self.assertEqual(subscribed.data["phone"], "+919876543210")
        self.assertEqual(subscribed.data["email"], "admissions@contact-access.test")

    def test_expired_or_inactive_promotions_are_hidden_from_the_public_filter(self):
        from datetime import date, timedelta

        active = self.create_school("PROMO-ACTIVE")
        expired = self.create_school("PROMO-EXPIRED")
        paused = self.create_school("PROMO-PAUSED")
        today = date.today()
        FeaturedPromotion.objects.create(
            school=active,
            heading="Open Day at the School",
            description="Open day this month",
            highlights="Science labs\nSports grounds",
            priority=5,
            is_active=True,
        )
        FeaturedPromotion.objects.create(
            school=expired,
            description="Last year's campaign",
            is_active=True,
            starts_on=today - timedelta(days=30),
            ends_on=today - timedelta(days=1),
        )
        expired.is_featured = True
        expired.save(update_fields=["is_featured"])
        FeaturedPromotion.objects.create(
            school=paused,
            description="Paused campaign",
            is_active=False,
        )

        response = self.client.get("/api/schools/schools/", {"is_featured": "true"})
        codes = [item["school_code"] for item in response.data["results"]]
        self.assertEqual(codes, ["PROMO-ACTIVE"])
        promotion = response.data["results"][0]["promotion"]
        self.assertEqual(promotion["label"], "FEATURED")
        self.assertEqual(promotion["heading"], "Open Day at the School")
        self.assertEqual(promotion["description"], "Open day this month")
        self.assertEqual(promotion["highlights"], ["Science labs", "Sports grounds"])
        active.refresh_from_db()
        paused.refresh_from_db()
        self.assertTrue(active.is_featured)
        self.assertFalse(paused.is_featured)

    def test_featured_priority_precedes_requested_school_sorting(self):
        low_priority = self.create_school("PROMO-LOW")
        high_priority = self.create_school("PROMO-HIGH")
        low_priority.school_name = "A School"
        high_priority.school_name = "Z School"
        low_priority.save(update_fields=["school_name"])
        high_priority.save(update_fields=["school_name"])
        FeaturedPromotion.objects.create(school=low_priority, priority=1)
        FeaturedPromotion.objects.create(school=high_priority, priority=10)

        response = self.client.get(
            "/api/schools/schools/",
            {"is_featured": "true", "ordering": "school_name"},
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            [school["school_code"] for school in response.data["results"]],
            ["PROMO-HIGH", "PROMO-LOW"],
        )

    def test_type_migration_merges_legacy_full_boarding_school_assignments(self):
        school = self.create_school('MIGRATE-FULL-BOARDING')
        school.school_types.add(self.full_boarding)
        counselling_request = CounsellingRequest.objects.create(
            parent_name='Parent',
            email='parent@example.com',
            phone='1234567890',
        )
        counselling_request.school_types.add(self.full_boarding)
        academic_year = AcademicYear.objects.create(
            year_code='MIGRATION-2026',
            year_name='Migration test year',
            start_date=date(2026, 1, 1),
            end_date=date(2026, 12, 31),
        )
        fee_structure = FeeStructure.objects.create(
            structure_code='MIGRATION-STRUCTURE',
            structure_name='Migration test fees',
            school=school,
            academic_year=academic_year,
            effective_from=date(2026, 1, 1),
        )
        fee_item = FeeItem.objects.create(
            fee_structure=fee_structure,
            item_code='HOSTEL',
            item_name='Hostel fee',
            school_type=self.full_boarding,
        )

        migration = import_module(
            'apps.schools.migrations.0009_canonical_school_types_and_featured'
        )
        migration.canonicalize_school_types(
            apps,
            SimpleNamespace(connection=connection),
        )

        self.assertEqual(SchoolType.objects.count(), 3)
        self.assertSetEqual(set(school.school_types.all()), {self.boarding})
        self.assertSetEqual(set(counselling_request.school_types.all()), {self.boarding})
        fee_item.refresh_from_db()
        self.assertEqual(fee_item.school_type, self.boarding)
        self.assertFalse(SchoolType.objects.filter(type_name='Full Boarding').exists())

    def create_school(self, code):
        school = School.objects.create(
            school_code=code,
            school_name=f'{code} School',
            slug=f'{code.lower()}-school',
            country=self.country,
            state=self.state,
            city=self.city,
            address='Bengaluru',
        )
        return publish_school(school)

    def test_school_directory_top_choice_uses_current_shortlists(self):
        chosen = self.create_school("CHOICE-A")
        other = self.create_school("CHOICE-B")
        parent = User.objects.create_user(username="school-choice-parent")
        profile = ParentProfile.objects.create(user=parent)
        ParentShortlist.objects.create(parent_profile=profile, school=chosen)

        response = APIClient().get(
            "/api/schools/schools/",
            {"ordering": "-shortlist_count"},
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["results"][0]["school_id"], str(chosen.school_id))
        self.assertEqual(response.data["results"][0]["shortlist_count"], 1)
        self.assertEqual(response.data["results"][1]["school_id"], str(other.school_id))

    def test_school_ownership_is_available_for_listing_when_verified(self):
        school = self.create_school("GOVERNMENT")
        school.ownership_type = School.OWNERSHIP_GOVERNMENT
        school.save(update_fields=["ownership_type"])

        listing = SchoolListSerializer(school).data
        detail = SchoolDetailSerializer(school).data

        self.assertEqual(listing["ownership_type_display"], "Government")
        self.assertEqual(detail["ownership_type_display"], "Government")

    def test_school_accepts_multiple_boards_and_types(self):
        payload = {
            'school_code': 'MULTI',
            'school_name': 'Multi Classification School',
            'country': str(self.country.pk),
            'state': str(self.state.pk),
            'city': str(self.city.pk),
            'address': 'Bengaluru',
            'boards': [str(self.cbse.pk), str(self.ib.pk)],
            'school_types': [str(self.day.pk), str(self.boarding.pk)],
        }

        serializer = SchoolDetailSerializer(data=payload)
        self.assertTrue(serializer.is_valid(), serializer.errors)
        school = serializer.save()

        self.assertSetEqual(set(school.boards.all()), {self.cbse, self.ib})
        self.assertSetEqual(set(school.school_types.all()), {self.day, self.boarding})

        detail = SchoolDetailSerializer(school).data
        self.assertEqual(len(detail['boards_detail']), 2)
        self.assertEqual(len(detail['school_types_detail']), 2)

        listing = SchoolListSerializer(school).data
        self.assertEqual(len(listing['boards_detail']), 2)
        self.assertEqual(len(listing['school_types_detail']), 2)
        self.assertIsNone(listing['location_slug'])

    def test_school_accepts_legacy_single_classification_input(self):
        school = self.create_school('LEGACY')
        serializer = SchoolDetailSerializer(
            school,
            data={
                'board': str(self.cbse.pk),
                'school_type': str(self.day.pk),
            },
            partial=True,
        )

        self.assertTrue(serializer.is_valid(), serializer.errors)
        updated_school = serializer.save()
        self.assertEqual(list(updated_school.boards.all()), [self.cbse])
        self.assertEqual(list(updated_school.school_types.all()), [self.day])

    def test_school_logo_url_is_returned_in_list_and_detail_payloads(self):
        school = self.create_school('WITH-LOGO')
        school.school_logo_url = 'https://example.com/school-logo.png'
        school.school_image_url = 'https://example.com/school-building.jpg'
        school.save(update_fields=['school_logo_url', 'school_image_url'])

        self.assertEqual(SchoolListSerializer(school).data['school_logo_url'], school.school_logo_url)
        self.assertEqual(SchoolListSerializer(school).data['school_image_url'], school.school_image_url)
        self.assertEqual(SchoolDetailSerializer(school).data['school_logo_url'], school.school_logo_url)
        self.assertEqual(SchoolDetailSerializer(school).data['school_image_url'], school.school_image_url)

    def test_school_detail_includes_only_active_photos_in_display_order(self):
        school = self.create_school('WITH-PHOTOS')
        second = SchoolPhoto.objects.create(
            school=school,
            photo_url='https://example.com/second.jpg',
            caption='Library',
            sort_order=2,
        )
        first = SchoolPhoto.objects.create(
            school=school,
            photo_url='https://example.com/first.jpg',
            caption='Campus',
            sort_order=1,
        )
        SchoolPhoto.objects.create(
            school=school,
            photo_url='https://example.com/hidden.jpg',
            status=False,
        )

        photos = SchoolDetailSerializer(school).data['photos_detail']
        self.assertEqual(
            [photo['photo_id'] for photo in photos],
            [str(first.photo_id), str(second.photo_id)],
        )
        self.assertEqual(photos[0]['caption'], 'Campus')

    def test_school_detail_includes_only_active_admission_resources(self):
        school = self.create_school('WITH-ADMISSION-RESOURCES')
        brochure = SchoolAdmissionResource.objects.create(
            school=school,
            resource_type=SchoolAdmissionResource.RESOURCE_BROCHURE,
            title='Admissions brochure',
            document_url='https://example.com/admissions.pdf',
        )
        requirement = SchoolAdmissionResource.objects.create(
            school=school,
            resource_type=SchoolAdmissionResource.RESOURCE_REQUIRED_DOCUMENT,
            title='Birth certificate',
        )
        SchoolAdmissionResource.objects.create(
            school=school,
            resource_type=SchoolAdmissionResource.RESOURCE_REQUIRED_DOCUMENT,
            title='Hidden requirement',
            status=False,
        )

        resources = SchoolDetailSerializer(school).data['admission_resources_detail']
        self.assertEqual(
            [resource['resource_id'] for resource in resources],
            [str(brochure.resource_id), str(requirement.resource_id)],
        )
        self.assertEqual(resources[0]['document_url'], brochure.document_url)

    def test_selected_school_image_url_takes_precedence_over_cover_marked_photo(self):
        school = self.create_school('SELECTED-COVER')
        selected = SchoolPhoto.objects.create(
            school=school,
            photo_url='https://example.com/selected.jpg',
            caption='Main building',
        )
        SchoolPhoto.objects.create(
            school=school,
            photo_url='https://example.com/old-cover.jpg',
            caption='Cover',
        )
        school.school_image_url = selected.photo_url
        school.save(update_fields=['school_image_url'])

        self.assertEqual(cover_image_url_for_school(school), selected.photo_url)

    def test_selected_cover_stays_visible_when_hidden_from_gallery(self):
        school = self.create_school('HIDDEN-COVER')
        selected = SchoolPhoto.objects.create(
            school=school,
            photo_url='https://example.com/selected.jpg',
            status=False,
        )
        SchoolPhoto.objects.create(
            school=school,
            photo_url='https://example.com/old-cover.jpg',
            caption='Cover',
        )
        school.school_image_url = selected.photo_url
        school.save(update_fields=['school_image_url'])

        self.assertEqual(cover_image_url_for_school(school), selected.photo_url)

    def test_add_gallery_image_uploads_and_saves_category(self):
        school = self.create_school('GALLERY-UPLOAD')
        command = ManageSchoolPhotosCommand()
        with (
            patch.object(command, "_download_image", return_value=b"source"),
            patch.object(
                command,
                "_optimize_image",
                return_value=b"optimized",
            ) as optimize,
            patch.object(command, "_upload_to_r2") as upload,
            patch(
                "apps.schools.management.commands.manage_school_photos.rewrite_school_media_url",
                return_value="https://media.example.com/gallery.webp",
            ),
            patch("builtins.input", return_value="y"),
        ):
            command._add_image(
                school,
                "gallery",
                "https://images.example.com/library.jpg",
                category="LIBRARY",
                caption="Library",
                alt_text="School library",
            )

        photo = SchoolPhoto.objects.get(school=school)
        self.assertEqual(photo.photo_url, "https://media.example.com/gallery.webp")
        self.assertEqual(photo.category, "LIBRARY")
        self.assertEqual(photo.caption, "Library")
        self.assertEqual(photo.alt_text, "School library")
        optimize.assert_called_once_with(b"source", add_watermark=True)
        upload.assert_called_once()

    def test_add_cover_and_logo_images_updates_school_fields_without_watermark(self):
        school = self.create_school('COVER-LOGO-UPLOAD')
        command = ManageSchoolPhotosCommand()
        for role, field in (
            ("cover", "school_image_url"),
            ("logo", "school_logo_url"),
        ):
            expected_url = f"https://media.example.com/{role}.webp"
            with self.subTest(role=role):
                with (
                    patch.object(command, "_download_image", return_value=b"source"),
                    patch.object(command, "_optimize_image", return_value=b"optimized") as optimize,
                    patch.object(command, "_upload_to_r2"),
                    patch(
                        "apps.schools.management.commands.manage_school_photos.rewrite_school_media_url",
                        return_value=expected_url,
                    ),
                    patch("builtins.input", return_value="y"),
                ):
                    command._add_image(
                        school,
                        role,
                        f"https://images.example.com/{role}.jpg",
                    )

            school.refresh_from_db()
            self.assertEqual(getattr(school, field), expected_url)
            optimize.assert_called_once_with(b"source", add_watermark=False)

    def test_school_detail_and_listing_include_school_media(self):
        school = self.create_school('WITH-MEDIA')
        photo = SchoolPhoto.objects.create(
            school=school,
            photo_url='https://example.com/campus.jpg',
            caption='Campus',
        )
        SchoolVideo.objects.create(
            school=school,
            video_url='https://youtu.be/example',
            caption='Campus tour',
        )
        SchoolVideo.objects.create(
            school=school,
            video_url='https://youtu.be/hidden',
            status=False,
        )

        detail_response = self.client.get(
            f'/api/schools/schools/by-slug/{school.slug}/'
        )
        list_response = self.client.get('/api/schools/schools/')

        self.assertEqual(detail_response.status_code, 200)
        self.assertEqual(
            detail_response.data['photos_detail'][0]['photo_id'],
            str(photo.photo_id),
        )
        self.assertEqual(len(detail_response.data['videos_detail']), 1)
        self.assertEqual(list_response.status_code, 200)
        self.assertEqual(list_response.data['results'][0]['videos_count'], 1)
        self.assertIn('updated_at', list_response.data['results'][0])
        self.assertEqual(
            list_response.data['results'][0]['school_photos'][0]['photo_id'],
            str(photo.photo_id),
        )

    def test_grade_filter_matches_active_school_grade_offerings(self):
        grade = Grade.objects.create(
            grade_code='G6',
            grade_name='Grade 6',
            sort_order=6,
        )
        offered = self.create_school('GRADE-A')
        not_offered = self.create_school('GRADE-B')
        SchoolGrade.objects.create(school=offered, grade=grade, is_active=True)
        SchoolGrade.objects.create(school=not_offered, grade=grade, is_active=False)

        params = QueryDict("", mutable=True)
        params.setlist("grade", [str(grade.pk)])
        school_filter = SchoolFilter(params, queryset=School.objects.all())

        self.assertTrue(school_filter.is_valid(), school_filter.errors)
        self.assertSetEqual(set(school_filter.qs), {offered})

    def test_school_list_without_grade_filter_returns_school_records(self):
        self.create_school('LIST-A')
        self.create_school('LIST-B')

        response = self.client.get('/api/schools/schools/')

        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.data['results']), 2)

    def test_repeated_board_and_type_filters_match_any_within_each_group(self):
        both = self.create_school('BOTH')
        both.boards.add(self.cbse, self.ib)
        both.school_types.add(self.day, self.boarding)

        cbse_day = self.create_school('CBDAY')
        cbse_day.boards.add(self.cbse)
        cbse_day.school_types.add(self.day)

        ib_boarding = self.create_school('IBBOARD')
        ib_boarding.boards.add(self.ib)
        ib_boarding.school_types.add(self.boarding)

        params = QueryDict('', mutable=True)
        params.setlist('board', [str(self.cbse.pk), str(self.ib.pk)])
        params.setlist('school_type', [str(self.day.pk), str(self.boarding.pk)])
        result = SchoolFilter(params, queryset=School.objects.all())

        self.assertTrue(result.is_valid(), result.errors)
        self.assertSetEqual(
            set(result.qs.values_list('school_code', flat=True)),
            {'BOTH', 'CBDAY', 'IBBOARD'},
        )
        self.assertEqual(result.qs.count(), 3)

        params.setlist('school_type', [str(self.boarding.pk)])
        boarding_result = SchoolFilter(params, queryset=School.objects.all())
        self.assertTrue(boarding_result.is_valid(), boarding_result.errors)
        self.assertSetEqual(
            set(boarding_result.qs.values_list('school_code', flat=True)),
            {'BOTH', 'IBBOARD'},
        )

    def test_location_groups_match_selected_countries_and_states(self):
        maharashtra = State.objects.create(
            country=self.country,
            state_code='MH',
            state_name='Maharashtra',
            slug='maharashtra',
        )
        mumbai = City.objects.create(
            state=maharashtra,
            city_code='MUM',
            city_name='Mumbai',
            slug='mumbai',
        )
        maharashtra_school = School.objects.create(
            school_code='MH-SCHOOL',
            school_name='Maharashtra School',
            slug='maharashtra-school',
            country=self.country,
            state=maharashtra,
            city=mumbai,
            address='Mumbai',
        )
        maharashtra_school.school_types.add(self.boarding)
        karnataka_school = self.create_school('KA-SCHOOL')
        karnataka_school.school_types.add(self.day)

        other_country = Country.objects.create(
            country_code='US',
            country_name='United States',
            slug='united-states',
        )
        california = State.objects.create(
            country=other_country,
            state_code='CA',
            state_name='California',
            slug='california',
        )
        los_angeles = City.objects.create(
            state=california,
            city_code='LA',
            city_name='Los Angeles',
            slug='los-angeles',
        )
        other_country_school = School.objects.create(
            school_code='US-SCHOOL',
            school_name='United States School',
            slug='united-states-school',
            country=other_country,
            state=california,
            city=los_angeles,
            address='Los Angeles',
        )
        other_country_school.school_types.add(self.day)

        params = QueryDict('', mutable=True)
        params.setlist(
            'location_group',
            [
                f'{self.country.pk}|{self.state.pk},{maharashtra.pk}',
                str(other_country.pk),
            ],
        )
        result = SchoolFilter(params, queryset=School.objects.all())

        self.assertTrue(result.is_valid(), result.errors)
        self.assertSetEqual(
            set(result.qs.values_list('school_code', flat=True)),
            {'KA-SCHOOL', 'MH-SCHOOL', 'US-SCHOOL'},
        )

        params.setlist('location_group', [str(self.country.pk)])
        country_only = SchoolFilter(params, queryset=School.objects.all())
        self.assertTrue(country_only.is_valid(), country_only.errors)
        self.assertSetEqual(
            set(country_only.qs.values_list('school_code', flat=True)),
            {'KA-SCHOOL', 'MH-SCHOOL'},
        )

        params.setlist('location_group', [f'{self.country.pk}|{maharashtra.pk}'])
        params.setlist('school_type', [str(self.boarding.pk)])
        boarding_in_selected_state = SchoolFilter(
            params,
            queryset=School.objects.all(),
        )
        self.assertTrue(
            boarding_in_selected_state.is_valid(),
            boarding_in_selected_state.errors,
        )
        self.assertSetEqual(
            set(boarding_in_selected_state.qs.values_list('school_code', flat=True)),
            {'MH-SCHOOL'},
        )

        params.setlist('location_group', [f'{self.country.pk}|{california.pk}'])
        invalid_group = SchoolFilter(params, queryset=School.objects.all())
        self.assertTrue(invalid_group.is_valid(), invalid_group.errors)
        self.assertFalse(invalid_group.qs.exists())

    def test_location_filters_follow_the_country_state_city_locality_hierarchy(self):
        whitefield = Location.objects.create(
            city=self.city,
            location_code='WHF',
            location_name='Whitefield',
            slug='whitefield',
        )
        day_school = self.create_school('DAY-WHITEFIELD')
        day_school.location = whitefield
        day_school.save()
        day_school.school_types.add(self.day)

        boarding_school = self.create_school('BOARDING-WHITEFIELD')
        boarding_school.location = whitefield
        boarding_school.save()
        boarding_school.school_types.add(self.boarding)

        mumbai_state = State.objects.create(
            country=self.country,
            state_code='MH',
            state_name='Maharashtra',
            slug='maharashtra',
        )
        mumbai = City.objects.create(
            state=mumbai_state,
            city_code='MUM',
            city_name='Mumbai',
            slug='mumbai',
        )
        other_city_school = School.objects.create(
            school_code='DAY-MUMBAI',
            school_name='Mumbai School',
            slug='mumbai-school',
            country=self.country,
            state=mumbai_state,
            city=mumbai,
            address='Mumbai',
        )
        other_city_school.school_types.add(self.day)

        base = {
            'country': str(self.country.pk),
            'school_type': str(self.day.pk),
        }
        params = QueryDict('', mutable=True)
        for key, value in base.items():
            params[key] = value
        country_scope = SchoolFilter(params, queryset=School.objects.all())
        self.assertTrue(country_scope.is_valid(), country_scope.errors)
        self.assertSetEqual(set(country_scope.qs.values_list('school_code', flat=True)), {'DAY-WHITEFIELD', 'DAY-MUMBAI'})

        params['state'] = str(self.state.pk)
        state_scope = SchoolFilter(params, queryset=School.objects.all())
        self.assertTrue(state_scope.is_valid(), state_scope.errors)
        self.assertSetEqual(set(state_scope.qs.values_list('school_code', flat=True)), {'DAY-WHITEFIELD'})

        params['state'] = str(mumbai_state.pk)
        other_state_scope = SchoolFilter(params, queryset=School.objects.all())
        self.assertTrue(other_state_scope.is_valid(), other_state_scope.errors)
        self.assertSetEqual(
            set(other_state_scope.qs.values_list('school_code', flat=True)),
            {'DAY-MUMBAI'},
        )
        params['state'] = str(self.state.pk)

        params['city'] = str(self.city.pk)
        city_scope = SchoolFilter(params, queryset=School.objects.all())
        self.assertTrue(city_scope.is_valid(), city_scope.errors)
        self.assertSetEqual(set(city_scope.qs.values_list('school_code', flat=True)), {'DAY-WHITEFIELD'})

        params['city'] = str(mumbai.pk)
        invalid_city_scope = SchoolFilter(params, queryset=School.objects.all())
        self.assertTrue(invalid_city_scope.is_valid(), invalid_city_scope.errors)
        self.assertFalse(invalid_city_scope.qs.exists())
        params['city'] = str(self.city.pk)

        params['location'] = str(whitefield.pk)
        locality_scope = SchoolFilter(params, queryset=School.objects.all())
        self.assertTrue(locality_scope.is_valid(), locality_scope.errors)
        self.assertSetEqual(set(locality_scope.qs.values_list('school_code', flat=True)), {'DAY-WHITEFIELD'})

        params.setlist('school_type', [str(self.boarding.pk)])
        params.pop('city')
        params.pop('location')
        residential_city_scope = SchoolFilter(params, queryset=School.objects.all())
        self.assertTrue(residential_city_scope.is_valid(), residential_city_scope.errors)
        self.assertSetEqual(
            set(residential_city_scope.qs.values_list('school_code', flat=True)),
            {'BOARDING-WHITEFIELD'},
        )

    def test_home_residential_category_respects_selected_locations_and_combines_boarding_types(self):
        whitefield = Location.objects.create(
            city=self.city,
            location_code='WHF',
            location_name='Whitefield',
            slug='whitefield',
        )
        residential = self.create_school('LOCAL-DAY-BOARDING')
        residential.location = whitefield
        residential.save()
        residential.school_types.add(self.day_boarding)
        full_boarding = self.create_school('LOCAL-FULL-BOARDING')
        full_boarding.location = whitefield
        full_boarding.save()
        full_boarding.school_types.add(self.full_boarding)
        day_school = self.create_school('LOCAL-DAY')
        day_school.location = whitefield
        day_school.save()
        day_school.school_types.add(self.day)
        legacy_school = self.create_school('CITY-BOARDING')
        legacy_school.location = whitefield
        legacy_school.save()
        legacy_school.school_types.add(self.boarding)

        other_state = State.objects.create(
            country=self.country,
            state_code='MH',
            state_name='Maharashtra',
            slug='maharashtra',
        )
        stale_city = City.objects.create(
            state=other_state,
            city_code='MUM',
            city_name='Mumbai',
            slug='mumbai',
        )
        other_state_residential = publish_school(School.objects.create(
            school_code='OTHER-BOARDING',
            school_name='Other State Boarding School',
            slug='other-state-boarding-school',
            country=self.country,
            state=other_state,
            city=stale_city,
            address='Mumbai',
        ))
        other_state_residential.school_types.add(self.day_boarding)

        params = QueryDict('', mutable=True)
        params.update({
            'country': str(self.country.pk),
            'state': str(self.state.pk),
            'city': str(self.city.pk),
            'location': str(whitefield.pk),
            'home_category': 'boarding-schools',
        })
        result = SchoolFilter(params, queryset=School.objects.all())

        self.assertTrue(result.is_valid(), result.errors)
        self.assertSetEqual(
            set(result.qs.values_list('school_code', flat=True)),
            {'LOCAL-DAY-BOARDING', 'LOCAL-FULL-BOARDING', 'CITY-BOARDING'},
        )
        response = self.client.get('/api/schools/schools/', params)
        self.assertEqual(response.status_code, 200)
        self.assertSetEqual(
            {item['school_code'] for item in response.data['results']},
            {'LOCAL-DAY-BOARDING', 'LOCAL-FULL-BOARDING', 'CITY-BOARDING'},
        )
        params['home_category'] = 'residential-school'
        legacy_category = SchoolFilter(params, queryset=School.objects.all())
        self.assertTrue(legacy_category.is_valid(), legacy_category.errors)
        self.assertSetEqual(
            set(legacy_category.qs.values_list('school_code', flat=True)),
            {'LOCAL-DAY-BOARDING', 'LOCAL-FULL-BOARDING', 'CITY-BOARDING'},
        )

        params['city'] = str(stale_city.pk)
        mismatched_state_scope = SchoolFilter(params, queryset=School.objects.all())
        self.assertTrue(mismatched_state_scope.is_valid(), mismatched_state_scope.errors)
        self.assertFalse(mismatched_state_scope.qs.exists())

        params.pop('state')
        params.pop('location')
        country_scope = SchoolFilter(params, queryset=School.objects.all())
        self.assertTrue(country_scope.is_valid(), country_scope.errors)
        self.assertSetEqual(
            set(country_scope.qs.values_list('school_code', flat=True)),
            {'OTHER-BOARDING'},
        )

        params['state'] = str(self.state.pk)
        params['home_category'] = 'day-school'
        params['city'] = str(self.city.pk)
        params['location'] = str(whitefield.pk)
        day_school_result = SchoolFilter(params, queryset=School.objects.all())
        self.assertTrue(day_school_result.is_valid(), day_school_result.errors)
        self.assertSetEqual(
            set(day_school_result.qs.values_list('school_code', flat=True)),
            {'LOCAL-DAY', 'LOCAL-DAY-BOARDING'},
        )

        params.pop('home_category')
        params['city'] = str(stale_city.pk)
        params['school_type'] = str(self.full_boarding.pk)
        legacy_residential_result = SchoolFilter(params, queryset=School.objects.all())
        self.assertTrue(legacy_residential_result.is_valid(), legacy_residential_result.errors)
        self.assertSetEqual(
            set(legacy_residential_result.qs.values_list('school_code', flat=True)),
            set(),
        )

        # Existing school-type queries continue to respect location filters.
        params['city'] = str(self.city.pk)
        params['school_type'] = str(self.boarding.pk)
        legacy_filter_result = SchoolFilter(params, queryset=School.objects.all())
        self.assertTrue(legacy_filter_result.is_valid(), legacy_filter_result.errors)
        self.assertSetEqual(
            set(legacy_filter_result.qs.values_list('school_code', flat=True)),
            {'CITY-BOARDING'},
        )

    def test_school_type_filters_distinguish_day_boarding_and_full_boarding(self):
        day_school = self.create_school('TYPE-DAY')
        day_school.school_types.add(self.day)
        boarding_school = self.create_school('TYPE-BOARDING')
        boarding_school.school_types.add(self.boarding)
        full_boarding_school = self.create_school('TYPE-FULL-BOARDING')
        full_boarding_school.school_types.add(self.full_boarding)

        for school_type, expected in (
            (self.day, 'TYPE-DAY'),
            (self.boarding, 'TYPE-BOARDING'),
            (self.full_boarding, 'TYPE-FULL-BOARDING'),
        ):
            params = QueryDict('', mutable=True)
            params['school_type'] = str(school_type.pk)
            result = SchoolFilter(params, queryset=School.objects.all())
            self.assertTrue(result.is_valid(), result.errors)
            self.assertSetEqual(
                set(result.qs.values_list('school_code', flat=True)),
                {expected},
            )

    def test_fee_range_filters_only_published_current_year_totals(self):
        current_year = AcademicYear.objects.create(
            year_code='2026-27',
            year_name='Academic Year 2026-27',
            start_date=date(2026, 4, 1),
            end_date=date(2027, 3, 31),
            is_current=True,
        )
        affordable = self.create_school('AFFORDABLE')
        published_structure = FeeStructure.objects.create(
            structure_code='AFFORDABLE-2026',
            structure_name='Published fees',
            school=affordable,
            academic_year=current_year,
            effective_from=date(2026, 4, 1),
            status=True,
            published=True,
        )
        FeeItem.objects.create(
            fee_structure=published_structure,
            item_code='TUITION',
            item_name='Tuition',
            amount=Decimal('750000'),
        )

        expensive = self.create_school('EXPENSIVE')
        expensive_structure = FeeStructure.objects.create(
            structure_code='EXPENSIVE-2026',
            structure_name='Published fees',
            school=expensive,
            academic_year=current_year,
            effective_from=date(2026, 4, 1),
            status=True,
            published=True,
        )
        FeeItem.objects.create(
            fee_structure=expensive_structure,
            item_code='TUITION',
            item_name='Tuition',
            amount=Decimal('2500000'),
        )

        params = QueryDict('min_fee=500000&max_fee=1000000')
        result = SchoolFilter(params, queryset=School.objects.all())
        self.assertTrue(result.is_valid(), result.errors)
        self.assertSetEqual(
            set(result.qs.values_list('school_code', flat=True)),
            {'AFFORDABLE'},
        )

    def test_academic_year_filter_uses_that_years_published_fees(self):
        selected_year = AcademicYear.objects.create(
            year_code='2027-28',
            year_name='Academic Year 2027-28',
            start_date=date(2027, 4, 1),
            end_date=date(2028, 3, 31),
            is_current=False,
        )
        current_year = AcademicYear.objects.create(
            year_code='2026-27',
            year_name='Academic Year 2026-27',
            start_date=date(2026, 4, 1),
            end_date=date(2027, 3, 31),
            is_current=True,
        )
        matching = self.create_school('YEAR-MATCH')
        for year, amount in (
            (current_year, Decimal('500000')),
            (selected_year, Decimal('900000')),
        ):
            structure = FeeStructure.objects.create(
                structure_code=f'YEAR-MATCH-{year.year_code}',
                structure_name='Published fees',
                school=matching,
                academic_year=year,
                effective_from=year.start_date,
                status=True,
                published=True,
            )
            FeeItem.objects.create(
                fee_structure=structure,
                item_code='TUITION',
                item_name='Tuition',
                amount=amount,
            )

        other = self.create_school('YEAR-OTHER')
        other_structure = FeeStructure.objects.create(
            structure_code='YEAR-OTHER-2026',
            structure_name='Published fees',
            school=other,
            academic_year=current_year,
            effective_from=current_year.start_date,
            status=True,
            published=True,
        )
        FeeItem.objects.create(
            fee_structure=other_structure,
            item_code='TUITION',
            item_name='Tuition',
            amount=Decimal('900000'),
        )

        result = SchoolFilter(
            QueryDict('academic_year=2027-28&min_fee=800000&max_fee=1000000'),
            queryset=School.objects.all(),
        )
        self.assertTrue(result.is_valid(), result.errors)
        self.assertSetEqual(
            set(result.qs.values_list('school_code', flat=True)),
            {'YEAR-MATCH'},
        )
        self.assertEqual(
            result.qs.get(school_code='YEAR-MATCH').annual_fee,
            Decimal('900000.00'),
        )

    def test_school_list_api_returns_current_published_annual_fee(self):
        current_year = AcademicYear.objects.create(
            year_code='2026-27',
            year_name='Academic Year 2026-27',
            start_date=date(2026, 4, 1),
            end_date=date(2027, 3, 31),
            is_current=True,
        )
        school = self.create_school('FEEAPI')
        structure = FeeStructure.objects.create(
            structure_code='FEEAPI-2026',
            structure_name='Published fees',
            school=school,
            academic_year=current_year,
            effective_from=date(2026, 4, 1),
            status=True,
            published=True,
        )
        FeeItem.objects.create(
            fee_structure=structure,
            item_code='TUITION',
            item_name='Tuition',
            amount=Decimal('850000'),
        )

        school = SchoolViewSet().get_queryset().get(pk=school.pk)

        self.assertEqual(
            SchoolListSerializer(school).data['annual_fee'],
            Decimal('850000.00'),
        )

    def verification_client(self, role):
        user = User.objects.create_user(
            username=f'verifier-{role.lower()}',
            password='test-password',
            role=role,
        )
        client = APIClient()
        client.force_authenticate(user=user)
        return client, user

    def test_staff_admin_can_change_verification_status_with_audit_note(self):
        school = self.create_school('VERIFY-SCHOOL')
        school.verification_status = 'UNVERIFIED'
        school.save(update_fields=['verification_status'])
        client, actor = self.verification_client(User.ROLE_STAFF_ADMIN)

        response = client.post(
            f'/api/schools/schools/{school.pk}/verification/',
            {'status': 'VERIFIED', 'note': 'Ownership documents reviewed.'},
            format='json',
        )

        self.assertEqual(response.status_code, 200)
        school.refresh_from_db()
        self.assertEqual(school.verification_status, 'VERIFIED')
        event = SchoolVerificationEvent.objects.get(school=school)
        self.assertEqual(event.previous_status, 'UNVERIFIED')
        self.assertEqual(event.new_status, 'VERIFIED')
        self.assertEqual(event.note, 'Ownership documents reviewed.')
        self.assertEqual(event.actor, actor)

    def test_verification_queue_includes_unreviewed_college_and_excludes_rejected(self):
        unreviewed = self.create_school('VERIFY-API-UNREVIEWED')
        unreviewed.institution_category = School.CATEGORY_MANAGEMENT_COLLEGE
        unreviewed.verification_status = 'UNVERIFIED'
        unreviewed.save(update_fields=['institution_category', 'verification_status'])
        client, actor = self.verification_client(User.ROLE_STAFF_ADMIN)

        rejected = self.create_school('VERIFY-API-REJECTED')
        rejected.verification_status = 'PENDING'
        rejected.save(update_fields=['verification_status'])
        SchoolVerificationEvent.objects.create(
            school=rejected,
            previous_status='PENDING',
            new_status='UNVERIFIED',
            note='Review rejected.',
            actor=actor,
        )
        rejected.verification_status = 'UNVERIFIED'
        rejected.save(update_fields=['verification_status'])

        response = client.get('/api/schools/schools/verification-queue/')

        self.assertEqual(response.status_code, 200)
        queued_ids = {row['school_id'] for row in response.data['results']}
        self.assertIn(str(unreviewed.pk), queued_ids)
        self.assertNotIn(str(rejected.pk), queued_ids)

    def test_staff_admin_can_preview_an_unverified_college(self):
        school = self.create_school('VERIFY-ADMIN-PREVIEW')
        school.institution_category = School.CATEGORY_MANAGEMENT_COLLEGE
        school.verification_status = 'UNVERIFIED'
        school.save(update_fields=['institution_category', 'verification_status'])
        engineering = CollegeProgram.objects.create(
            institution=school,
            degree_type=CollegeProgram.DEGREE_BTECH,
            program_name='B.Tech in Computer Science',
            specialization='Artificial Intelligence',
            duration_years=4,
            eligibility_criteria='10+2 with Physics, Chemistry and Mathematics.',
            accepted_exams='JEE Main',
        )
        CollegeProgramSpecialization.objects.create(
            program=engineering,
            name='Data Science',
        )
        CollegeProgramExam.objects.create(program=engineering, exam_name='KCET')
        InstitutionFactSource.objects.create(
            school=school,
            fact_scope=InstitutionFactSource.SCOPE_FEE,
            fact_key='source_fee_amount_unclassified',
            related_id=engineering.program_id,
            source_name='CollegeDekho',
            source_url='https://www.collegedekho.com/colleges/srinivas-university-mangalore-admission',
            collected_on=date(2026, 11, 24),
            verification_status=InstitutionFactSource.STATUS_SOURCE_CAPTURED,
            verification_notes=(
                "CollegeDekho lists '534000 INR'; the annual/total fee basis is not "
                "stated in the source, so structured tuition fields remain blank pending verification."
            ),
            import_key='test-unclassified-fee',
        )
        CollegeProgram.objects.create(
            institution=school,
            degree_type=CollegeProgram.DEGREE_MBA,
            program_name='MBA in Finance',
            specialization='Finance',
            duration_years=2,
            annual_tuition_fee=Decimal('250000.00'),
            eligibility_criteria='Graduation with 50 percent.',
            accepted_exams='CAT',
        )
        admin_client, _ = self.verification_client(User.ROLE_STAFF_ADMIN)
        super_client, _ = self.verification_client(User.ROLE_SUPER_ADMIN)
        public_client, _ = self.verification_client(User.ROLE_PARENT)
        school_admin_client, _ = self.verification_client(User.ROLE_SCHOOL_ADMIN)
        anonymous = APIClient()

        admin_response = admin_client.get(f'/api/schools/schools/{school.pk}/')
        super_response = super_client.get(f'/api/schools/schools/{school.pk}/')
        public_response = public_client.get(f'/api/schools/schools/{school.pk}/')
        school_admin_response = school_admin_client.get(f'/api/schools/schools/{school.pk}/')
        anonymous_response = anonymous.get(f'/api/schools/schools/{school.pk}/')
        public_slug = public_client.get(f'/api/schools/schools/by-slug/{school.slug}/')
        public_list = public_client.get('/api/schools/schools/')

        self.assertEqual(admin_response.status_code, 200)
        self.assertEqual(super_response.status_code, 200)
        self.assertEqual(admin_response.data['institution_category'], School.CATEGORY_MANAGEMENT_COLLEGE)
        self.assertEqual(admin_response.data['verification_status'], 'UNVERIFIED')
        self.assertEqual(admin_response.data['school_name'], school.school_name)
        programs = {
            program['program_name']: program
            for program in admin_response.data['college_programs']
        }
        self.assertEqual(set(programs), {'B.Tech in Computer Science', 'MBA in Finance'})
        btech = programs['B.Tech in Computer Science']
        self.assertEqual(btech['duration_years'], 4)
        self.assertEqual(
            btech['eligibility_criteria'],
            '10+2 with Physics, Chemistry and Mathematics.',
        )
        self.assertEqual(btech['specializations'], ['Artificial Intelligence', 'Data Science'])
        self.assertIn('JEE Main', btech['entrance_exams'])
        self.assertIn('KCET', btech['entrance_exams'])
        self.assertEqual(btech['source_fee_text'], '534000 INR')
        self.assertIsNone(btech['annual_tuition_fee'])
        mba = programs['MBA in Finance']
        self.assertEqual(mba['duration_years'], 2)
        self.assertEqual(mba['specializations'], ['Finance'])
        self.assertIn('CAT', mba['entrance_exams'])
        self.assertEqual(mba['annual_tuition_fee'], '250000.00')
        self.assertNotIn('source_fee_text', mba)
        self.assertEqual(
            super_response.data['college_programs'][0]['program_id'],
            admin_response.data['college_programs'][0]['program_id'],
        )
        for response in (
            public_response,
            school_admin_response,
            anonymous_response,
            public_slug,
        ):
            self.assertEqual(response.status_code, 404)
        listed_ids = {row['school_id'] for row in public_list.data['results']}
        self.assertNotIn(str(school.pk), listed_ids)
        school.refresh_from_db()
        self.assertEqual(school.verification_status, 'UNVERIFIED')
        self.assertFalse(school.fact_sources.filter(verification_status='VERIFIED', fact_key='source_fee_amount_unclassified').exists())

    def test_unverified_preview_covers_the_three_institution_categories(self):
        staff_client, _ = self.verification_client(User.ROLE_STAFF_ADMIN)
        parent_client, _ = self.verification_client(User.ROLE_PARENT)
        for category in (
            School.CATEGORY_BOARDING_SCHOOL,
            School.CATEGORY_ENGINEERING_COLLEGE,
            School.CATEGORY_MANAGEMENT_COLLEGE,
        ):
            school = self.create_school(f'PREVIEW-{category}')
            school.institution_category = category
            school.verification_status = 'UNVERIFIED'
            school.save(update_fields=['institution_category', 'verification_status'])

            staff_response = staff_client.get(f'/api/schools/schools/{school.pk}/')
            parent_response = parent_client.get(f'/api/schools/schools/{school.pk}/')

            self.assertEqual(staff_response.status_code, 200, category)
            self.assertEqual(staff_response.data['institution_category'], category)
            self.assertEqual(staff_response.data['verification_status'], 'UNVERIFIED')
            self.assertEqual(parent_response.status_code, 404, category)
            school.refresh_from_db()
            self.assertEqual(school.verification_status, 'UNVERIFIED')

    def test_imported_fee_text_stays_off_the_public_school_payload(self):
        school = self.create_school('PUBLIC-FEE-HIDDEN')
        school.institution_category = School.CATEGORY_ENGINEERING_COLLEGE
        school.save(update_fields=['institution_category'])
        program = CollegeProgram.objects.create(
            institution=school,
            degree_type=CollegeProgram.DEGREE_BTECH,
            program_name='B.Tech in Civil Engineering',
            duration_years=4,
            annual_tuition_fee=Decimal('180000.00'),
        )
        InstitutionFactSource.objects.create(
            school=school,
            fact_scope=InstitutionFactSource.SCOPE_FEE,
            fact_key='source_fee_amount_unclassified',
            related_id=program.program_id,
            source_name='CollegeDekho',
            source_url='https://www.collegedekho.com/example',
            collected_on=date(2026, 11, 24),
            verification_notes="CollegeDekho lists '180000 INR'; basis not stated.",
            import_key='test-public-fee-hidden',
        )
        parent_client, _ = self.verification_client(User.ROLE_PARENT)

        response = parent_client.get(f'/api/schools/schools/{school.pk}/')

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data['verification_status'], 'VERIFIED')
        self.assertNotIn('source_fee_text', response.data['college_programs'][0])
        self.assertEqual(response.data['college_programs'][0]['annual_tuition_fee'], '180000.00')

    def test_parent_cannot_access_verification_queue_or_change_status(self):
        school = self.create_school('PRIVATE-VERIFY')
        client, _ = self.verification_client(User.ROLE_PARENT)

        queue_response = client.get(
            '/api/schools/schools/verification-queue/',
        )
        change_response = client.post(
            f'/api/schools/schools/{school.pk}/verification/',
            {'status': 'VERIFIED', 'note': 'Not authorized.'},
            format='json',
        )

        self.assertEqual(queue_response.status_code, 403)
        self.assertEqual(change_response.status_code, 403)
        self.assertFalse(SchoolVerificationEvent.objects.exists())

    def test_verification_change_requires_a_note(self):
        school = self.create_school('VERIFY-NOTE')
        school.verification_status = "UNVERIFIED"
        school.save(update_fields=["verification_status"])
        client, _ = self.verification_client(User.ROLE_SUPER_ADMIN)

        response = client.post(
            f'/api/schools/schools/{school.pk}/verification/',
            {'status': 'VERIFIED', 'note': '  '},
            format='json',
        )

        self.assertEqual(response.status_code, 400)
        school.refresh_from_db()
        self.assertEqual(school.verification_status, 'UNVERIFIED')
        self.assertFalse(SchoolVerificationEvent.objects.exists())

    def test_generic_school_api_cannot_change_verification_status(self):
        school = self.create_school('VERIFY-API-READONLY')
        school.verification_status = "UNVERIFIED"
        school.save(update_fields=["verification_status"])
        user = User.objects.create_user(
            username='school-editor',
            password='test-password',
            role=User.ROLE_STAFF_ADMIN,
        )
        change_school_permission = apps.get_model(
            'auth', 'Permission'
        ).objects.get(codename='change_school')
        user.user_permissions.add(change_school_permission)
        client = APIClient()
        client.force_authenticate(user=user)

        response = client.patch(
            f'/api/schools/schools/{school.pk}/',
            {'verification_status': 'VERIFIED'},
            format='json',
        )

        self.assertEqual(response.status_code, 200)
        school.refresh_from_db()
        self.assertEqual(school.verification_status, 'UNVERIFIED')
        self.assertFalse(SchoolVerificationEvent.objects.exists())

    def test_admin_verification_queue_allows_staff_admin_decisions(self):
        school = self.create_school('VERIFY-ADMIN')
        school.institution_category = School.CATEGORY_MANAGEMENT_COLLEGE
        school.verification_status = 'UNVERIFIED'
        school.save(update_fields=['institution_category', 'verification_status'])
        admin_user = User.objects.create_user(
            username='verification-admin',
            password='test-password',
            role=User.ROLE_STAFF_ADMIN,
            is_staff=True,
        )
        self.client.force_login(admin_user)
        url = reverse('admin:schools_school_verification_queue')

        queue_response = self.client.get(url)
        decision_response = self.client.post(
            url,
            {
                'school_id': str(school.pk),
                'status': 'VERIFIED',
                'note': 'Admin panel documents approved.',
            },
        )

        self.assertEqual(queue_response.status_code, 200)
        self.assertContains(queue_response, school.school_name)
        self.assertEqual(decision_response.status_code, 302)
        school.refresh_from_db()
        self.assertEqual(school.verification_status, 'VERIFIED')
        self.assertEqual(
            SchoolVerificationEvent.objects.get(school=school).actor,
            admin_user,
        )
        self.assertEqual(
            SchoolVerificationEvent.objects.get(school=school).previous_status,
            'UNVERIFIED',
        )

    def test_admin_verification_queue_allows_django_superuser(self):
        school = self.create_school('VERIFY-SUPERUSER')
        school.verification_status = 'PENDING'
        school.save(update_fields=['verification_status'])
        admin_user = User.objects.create_superuser(
            username='legacy-superuser',
            email='legacy-superuser@example.com',
            password='test-password',
        )
        self.client.force_login(admin_user)

        response = self.client.get(reverse('admin:schools_school_verification_queue'))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, school.school_name)

    def test_admin_verification_queue_rejects_other_staff_roles(self):
        admin_user = User.objects.create_user(
            username='non-verification-admin',
            password='test-password',
            role=User.ROLE_PARENT,
            is_staff=True,
        )
        self.client.force_login(admin_user)

        response = self.client.get(
            reverse('admin:schools_school_verification_queue')
        )

        self.assertEqual(response.status_code, 403)


class SchoolProfileReviewWorkflowTests(TestCase):
    def setUp(self):
        country = Country.objects.create(
            country_code="IN",
            country_name="India",
            slug="india-profile-review",
        )
        state = State.objects.create(
            country=country,
            state_code="KA",
            state_name="Karnataka",
            slug="karnataka-profile-review",
        )
        city = City.objects.create(
            state=state,
            city_code="BLR",
            city_name="Bengaluru",
            slug="bengaluru-profile-review",
        )
        self.school = School.objects.create(
            school_code="PROFILE-REVIEW",
            school_name="Profile Review School",
            slug="profile-review-school",
            country=country,
            state=state,
            city=city,
            address="Old address",
            phone="919000000000",
            about="Approved profile",
            verification_status="VERIFIED",
        )
        self.school_admin = User.objects.create_user(
            username="profile-review-school-admin",
            email="profile-review-school-admin@example.test",
            password="secret-pass",
            role=User.ROLE_SCHOOL_ADMIN,
        )
        SchoolAdminProfile.objects.create(user=self.school_admin, school=self.school)
        self.reviewer = User.objects.create_user(
            username="profile-review-superadmin",
            email="profile-review-superadmin@example.test",
            password="secret-pass",
            role=User.ROLE_SUPER_ADMIN,
            is_staff=True,
        )

    def test_api_submissions_stay_draft_until_approved_and_merge(self):
        client = APIClient()
        client.force_authenticate(user=self.school_admin)

        first = client.patch(
            "/api/schools/schools/mine/",
            {"about": "Proposed profile"},
            format="json",
        )
        self.assertEqual(first.status_code, 202, first.data)
        self.assertEqual(first.data["about"], "Approved profile")
        self.assertEqual(
            first.data["pending_profile_change"]["changed_fields"],
            ["about"],
        )

        second = client.patch(
            "/api/schools/schools/mine/",
            {"phone": "919111111111"},
            format="json",
        )
        self.assertEqual(second.status_code, 202, second.data)
        self.school.refresh_from_db()
        self.assertEqual(self.school.about, "Approved profile")
        self.assertEqual(self.school.phone, "919000000000")

        pending = self.school.profile_changes.get(status="PENDING")
        self.assertEqual(pending.changes["about"], "Proposed profile")
        self.assertEqual(pending.changes["phone"], "919111111111")

        review_school_profile_change(
            pending.change_id,
            self.reviewer,
            approve=True,
            note="Reviewed",
        )
        self.school.refresh_from_db()
        self.assertEqual(self.school.about, "Proposed profile")
        self.assertEqual(self.school.phone, "919111111111")
        self.assertEqual(self.school.verification_status, "VERIFIED")

    def test_rejected_submission_does_not_change_live_profile(self):
        client = APIClient()
        client.force_authenticate(user=self.school_admin)
        response = client.patch(
            "/api/schools/schools/mine/",
            {"about": "Rejected profile"},
            format="json",
        )
        self.assertEqual(response.status_code, 202, response.data)

        pending = self.school.profile_changes.get(status="PENDING")
        review_school_profile_change(
            pending.change_id,
            self.reviewer,
            approve=False,
            note="Please correct the description.",
        )
        self.school.refresh_from_db()
        self.assertEqual(self.school.about, "Approved profile")
        pending.refresh_from_db()
        self.assertEqual(pending.status, "REJECTED")
        self.assertEqual(pending.review_note, "Please correct the description.")

    def test_student_teacher_ratio_is_exposed_and_requires_approval(self):
        self.school.student_teacher_ratio = 18
        self.school.save(update_fields=["student_teacher_ratio"])
        self.assertEqual(
            SchoolDetailSerializer(self.school).data["student_teacher_ratio"],
            18,
        )

        client = APIClient()
        client.force_authenticate(user=self.school_admin)
        response = client.patch(
            "/api/schools/schools/mine/",
            {"student_teacher_ratio": 24},
            format="json",
        )
        self.assertEqual(response.status_code, 202, response.data)
        self.assertEqual(response.data["student_teacher_ratio"], 18)
        pending = self.school.profile_changes.get(status="PENDING")
        self.assertEqual(pending.changes["student_teacher_ratio"], 24)

        review_school_profile_change(
            pending.change_id,
            self.reviewer,
            approve=True,
            note="Ratio verified",
        )
        self.school.refresh_from_db()
        self.assertEqual(self.school.student_teacher_ratio, 24)

        invalid_response = client.patch(
            "/api/schools/schools/mine/",
            {"student_teacher_ratio": 0},
            format="json",
        )
        self.assertEqual(invalid_response.status_code, 400)

    def test_only_super_admin_can_approve_school_content_changes(self):
        facility = Facility.objects.create(
            facility_code="REVIEW-LAB",
            category="ACADEMIC",
            facility_name="Review laboratory",
            slug="review-laboratory",
        )
        pending = submit_school_content_change(
            self.school,
            self.school_admin,
            SchoolContentChange.TYPE_FACILITY,
            f"FACILITY:{facility.pk}",
            {
                "facility_id": str(facility.pk),
                "available": True,
                "quantity_or_capacity": 2,
                "description": "Two laboratories",
            },
            target_id=facility.pk,
        )
        queue_url = reverse("admin:schools_school_profile_review_queue")
        staff_reviewer = User.objects.create_user(
            username="content-review-staff",
            password="secret-pass",
            role=User.ROLE_STAFF_ADMIN,
            is_staff=True,
        )
        staff_client = APIClient()
        staff_client.force_login(staff_reviewer)
        self.assertEqual(staff_client.get(queue_url).status_code, 403)

        reviewer_client = APIClient()
        reviewer_client.force_login(self.reviewer)
        self.assertContains(reviewer_client.get(queue_url), "Review laboratory")
        with override_settings(
            OTP_BACKEND="memory",
            OTP_EXPIRY_SECONDS=300,
            OTP_RESEND_COOLDOWN=60,
            OTP_MAX_ATTEMPTS=5,
        ):
            from apps.notifications.otp import get_store

            get_store().values.clear()
            with patch("apps.notifications.otp.generate_code", return_value="123456"), patch(
                "apps.notifications.otp._send"
            ):
                response = reviewer_client.post(
                    queue_url,
                    {
                        "content_change_id": str(pending.pk),
                        "action": "approve",
                        "review_note": "Approved.",
                    },
                )
                self.assertEqual(response.status_code, 302)
                self.assertFalse(
                    SchoolFacility.objects.filter(
                        school=self.school, facility=facility
                    ).exists()
                )

                sent = reviewer_client.post(
                    queue_url,
                    {
                        "content_change_id": str(pending.pk),
                        "action": "send_code",
                    },
                )
                self.assertEqual(sent.status_code, 302)
                submit_school_content_change(
                    self.school,
                    self.school_admin,
                    pending.content_type,
                    pending.change_key,
                    {
                        "facility_id": str(facility.pk),
                        "available": True,
                        "quantity_or_capacity": 2,
                        "description": "Updated during review",
                    },
                    action=pending.action,
                    target_id=facility.pk,
                )
                stale_code = reviewer_client.post(
                    queue_url,
                    {
                        "content_change_id": str(pending.pk),
                        "action": "verify_code",
                        "verification_code": "123456",
                    },
                )
                self.assertEqual(stale_code.status_code, 302)
                pending.refresh_from_db()
                self.assertIsNone(pending.verification_verified_at)
                sent = reviewer_client.post(
                    queue_url,
                    {
                        "content_change_id": str(pending.pk),
                        "action": "send_code",
                    },
                )
                self.assertEqual(sent.status_code, 302)
                verified = reviewer_client.post(
                    queue_url,
                    {
                        "content_change_id": str(pending.pk),
                        "action": "verify_code",
                        "verification_code": "123456",
                    },
                )
                self.assertEqual(verified.status_code, 302)
                response = reviewer_client.post(
                    queue_url,
                    {
                        "content_change_id": str(pending.pk),
                        "action": "approve",
                        "review_note": "Approved.",
                    },
                )
                self.assertEqual(response.status_code, 302)
            get_store().values.clear()

        self.assertEqual(
            SchoolFacility.objects.get(school=self.school, facility=facility).description,
            "Updated during review",
        )

    def test_college_profile_changes_require_email_code_before_approval(self):
        college = College.objects.create(
            college_code="CLG-OTP-TEST",
            college_name="College OTP Test",
            slug="college-otp-test",
            country=self.school.country,
            state=self.school.state,
            city=self.school.city,
            about="Current college profile",
        )
        college_admin = User.objects.create_user(
            username="college-profile-admin",
            email="college-profile-admin@example.test",
            password="secret-pass",
            role=User.ROLE_SCHOOL_ADMIN,
        )
        SchoolAdminProfile.objects.create(user=college_admin, college=college)
        admin_client = APIClient()
        admin_client.force_authenticate(user=college_admin)
        submitted = admin_client.post(
            "/api/dashboards/college/",
            {"about": "Proposed college profile"},
            format="json",
        )
        self.assertEqual(submitted.status_code, 201, submitted.data)
        pending = college.profile_changes.get(status="PENDING")

        queue_url = reverse("admin:schools_school_profile_review_queue")
        reviewer_client = APIClient()
        reviewer_client.force_login(self.reviewer)
        with override_settings(
            OTP_BACKEND="memory",
            OTP_EXPIRY_SECONDS=300,
            OTP_RESEND_COOLDOWN=60,
            OTP_MAX_ATTEMPTS=5,
        ):
            from apps.notifications.otp import get_store

            get_store().values.clear()
            with patch("apps.notifications.otp.generate_code", return_value="654321"), patch(
                "apps.notifications.otp._send"
            ):
                response = reviewer_client.post(
                    queue_url,
                    {
                        "college_change_id": str(pending.pk),
                        "action": "approve",
                    },
                )
                self.assertEqual(response.status_code, 302)
                college.refresh_from_db()
                self.assertEqual(college.about, "Current college profile")

                sent = reviewer_client.post(
                    queue_url,
                    {
                        "college_change_id": str(pending.pk),
                        "action": "send_code",
                    },
                )
                self.assertEqual(sent.status_code, 302)
                verified = reviewer_client.post(
                    queue_url,
                    {
                        "college_change_id": str(pending.pk),
                        "action": "verify_code",
                        "verification_code": "654321",
                    },
                )
                self.assertEqual(verified.status_code, 302)
                response = reviewer_client.post(
                    queue_url,
                    {
                        "college_change_id": str(pending.pk),
                        "action": "approve",
                    },
                )
                self.assertEqual(response.status_code, 302)
            get_store().values.clear()

        college.refresh_from_db()
        self.assertEqual(college.about, "Proposed college profile")

    def test_django_video_inline_waits_for_super_admin_approval(self):
        video = SchoolVideo(
            school=self.school,
            video_url="https://youtu.be/school-tour",
            caption="Campus tour",
            status=False,
        )
        formset = SimpleNamespace(
            model=SchoolVideo,
            save=Mock(return_value=[video]),
            deleted_objects=[],
        )
        form = SimpleNamespace(instance=self.school)
        request = SimpleNamespace(user=self.school_admin)

        SchoolAdmin(School, admin.site).save_related(
            request, form, [formset], change=True
        )

        self.assertFalse(SchoolVideo.objects.filter(pk=video.pk).exists())
        pending = SchoolContentChange.objects.get(
            school=self.school,
            content_type=SchoolContentChange.TYPE_VIDEO,
            status=SchoolContentChange.STATUS_PENDING,
        )
        review_school_content_change(
            pending.pk,
            self.reviewer,
            approve=True,
            note="Approved.",
        )
        self.assertTrue(SchoolVideo.objects.filter(pk=video.pk, status=False).exists())


class SchoolFAQApiTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.country = Country.objects.create(
            country_code='IN',
            country_name='India',
            slug='india',
        )
        cls.state = State.objects.create(
            country=cls.country,
            state_code='MH',
            state_name='Maharashtra',
            slug='maharashtra',
        )
        cls.city = City.objects.create(
            state=cls.state,
            city_code='MUM',
            city_name='Mumbai',
            slug='mumbai',
        )
        cls.location = Location.objects.create(
            city=cls.city,
            location_code='SOU',
            location_name='South Mumbai',
            slug='south-mumbai',
        )
        cls.board = Board.objects.create(
            board_code='FAQ-CBSE',
            board_name='CBSE',
            slug='faq-cbse',
        )
        cls.school_type = SchoolType.objects.get(type_code='DAY')
        cls.global_faq = SchoolFAQ.objects.create(
            question='How do I compare schools?',
            answer='Review their profiles.',
            status=True,
        )
        cls.state_faq = SchoolFAQ.objects.create(
            question='Which schools are in Maharashtra?',
            answer='Explore the directory.',
            country=cls.country,
            state=cls.state,
            status=True,
        )
        SchoolFAQ.objects.create(
            question='What is available in South Mumbai?',
            answer='Browse local schools.',
            country=cls.country,
            state=cls.state,
            city=cls.city,
            location=cls.location,
            status=True,
        )
        SchoolFAQ.objects.create(
            question='Unpublished question',
            answer='This should not be public.',
        )

    def test_faq_list_is_public_and_matches_the_requested_scope(self):
        response = self.client.get(
            '/api/schools/faqs/',
            {
                'country': str(self.country.pk),
                'state': str(self.state.pk),
                'board': str(self.board.pk),
                'school_type': str(self.school_type.pk),
            },
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            {item['faq_id'] for item in response.data},
            {str(self.global_faq.pk), str(self.state_faq.pk)},
        )

    def test_city_and_locality_faqs_require_matching_scope(self):
        response = self.client.get(
            '/api/schools/faqs/',
            {
                'country': str(self.country.pk),
                'state': str(self.state.pk),
                'city': str(self.city.pk),
                'location': str(self.location.pk),
            },
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.data), 3)
