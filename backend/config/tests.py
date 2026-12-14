from datetime import datetime, timezone as datetime_timezone
from pathlib import Path
from unittest.mock import MagicMock, patch

from django.contrib.staticfiles import finders
from django.template.loader import get_template
from django.test import SimpleTestCase, TestCase

from config.admin_dashboard import _enquiry_trend, build_stats


class AdminDashboardTrendTests(SimpleTestCase):
    def test_trend_includes_current_month_in_six_month_window(self):
        query = MagicMock()
        query.annotate.return_value = query
        query.values.return_value = query
        query.order_by.return_value = [
            {"bucket": datetime(2026, 1, 1, tzinfo=datetime_timezone.utc), "n": 3}
        ]

        with patch(
            "apps.admissions.models.AdmissionEnquiry.objects.filter",
            return_value=query,
        ):
            months = _enquiry_trend(
                datetime(2026, 1, 15, 12, tzinfo=datetime_timezone.utc)
            )

        self.assertEqual(
            [month["label"] for month in months],
            ["Aug", "Sep", "Oct", "Nov", "Dec", "Jan"],
        )
        self.assertEqual(months[-1]["value"], 3)
        self.assertEqual(len(months), 6)


class AdminDashboardTemplateTests(SimpleTestCase):
    def test_admin_home_has_school_analytics_and_no_lead_desks(self):
        source = get_template("admin/index.html").template.source
        analytics = get_template("admin/includes/analytics.html").template.source

        self.assertIn('class="be-enquiry-chart"', analytics)
        self.assertIn('class="be-segmented-chart"', analytics)
        self.assertIn('class="be-role-chart"', analytics)
        self.assertNotIn("Counselling lead desk", source)
        self.assertNotIn("Admission enquiry desk", source)
        self.assertIn("s.pending_schools", source)
        self.assertIn("review_action", source)
        self.assertIn("s.featured_schools", source)
        self.assertIn("s.popular_schools", source)
        self.assertIn("s.section_users", source)
        self.assertIn("s.college_total", source)
        self.assertIn("s.pending_reviews", source)


class SchoolAllRecordsTemplateTests(SimpleTestCase):
    def test_records_template_has_school_scoped_cards(self):
        source = get_template("admin/records_index.html").template.source
        self.assertIn("School profile", source)
        self.assertIn("Admission leads", source)
        self.assertIn("Fees &amp; admissions", source)
        self.assertIn("be-record-index__grid", source)


class UnfoldAdminConfigurationTests(SimpleTestCase):
    def test_admissionteam_branding_is_configured(self):
        from django.conf import settings

        unfold = settings.UNFOLD
        self.assertEqual(unfold["SITE_HEADER"], "AdmissionTeam")
        self.assertEqual(unfold["SITE_TITLE"], "AdmissionTeam Administration")
        self.assertIn("admissionteam-unfold.css", unfold["STYLES"][0])
        self.assertIn("SIDEBAR", unfold)

    def test_sidebar_restores_all_sections_and_keeps_directory_dropdowns(self):
        from django.conf import settings

        self.assertTrue(settings.UNFOLD["SIDEBAR"]["show_all_applications"])
        navigation = settings.UNFOLD["SIDEBAR"]["navigation"]
        groups = {group.get("title"): group for group in navigation}
        expected_groups = {
            "DASHBOARD",
            "INSTITUTION MANAGEMENT",
            "VERIFICATION",
            "MODERATION",
            "USER MANAGEMENT",
            "CONTENT",
            "WEBSITE CONTROL CENTER",
            "BILLING",
            "SYSTEM",
        }
        self.assertTrue(expected_groups.issubset(groups))
        for title in expected_groups:
            with self.subTest(section=title):
                self.assertTrue(groups[title]["collapsible"])

        dashboard = groups["DASHBOARD"]["items"]
        self.assertEqual([item["title"] for item in dashboard], ["Overview", "Analytics"])
        institution_management = groups["INSTITUTION MANAGEMENT"]["items"]
        self.assertEqual(
            [item["title"] for item in institution_management],
            ["All Institutions", "Schools", "Colleges", "College Programs"],
        )
        schools = institution_management[1]["items"]
        colleges = institution_management[2]["items"]
        self.assertEqual(
            [item["title"] for item in schools],
            [
                "All schools",
                "Approved schools",
                "Pending schools",
                "Featured schools",
                "Claimed schools",
            ],
        )
        self.assertEqual(
            [item["title"] for item in colleges],
            [
                "All colleges",
                "Approved colleges",
                "Pending colleges",
                "Featured colleges",
                "Claimed colleges",
            ],
        )
        self.assertEqual(
            schools[-1]["link"],
            "/admin/schools/school/?ownership__is_active__exact=1",
        )
        self.assertEqual(
            colleges[-1]["link"],
            "/admin/colleges/college/?claim_ownership__is_active__exact=1",
        )
        self.assertIn(
            "Subscription plans",
            [item["title"] for item in groups["BILLING"]["items"]],
        )
        self.assertIn(
            "Users",
            [item["title"] for item in groups["USER MANAGEMENT"]["items"]],
        )
        self.assertIn(
            "Blog posts",
            [item["title"] for item in groups["CONTENT"]["items"]],
        )
        self.assertIn(
            "Platform Settings",
            [item["title"] for item in groups["WEBSITE CONTROL CENTER"]["items"]],
        )
        moderation = groups["MODERATION"]["items"]
        self.assertEqual(
            [item["title"] for item in moderation],
            ["Reviews", "Claims"],
        )

    def test_url_template_admin_rejects_patterns_not_served_by_the_site(self):
        from apps.cms.admin import UrlTemplateAdminForm

        form = UrlTemplateAdminForm(
            data={
                "key": "school_detail",
                "label": "School profiles",
                "pattern": "/schools/{state}/{city}/{slug}/",
                "trailing_slash": "on",
                "is_active": "on",
                "notes": "",
            }
        )

        with patch("apps.cms.models.UrlTemplate.validate_unique"):
            self.assertFalse(form.is_valid())
        self.assertIn("pattern", form.errors)

    def test_claimed_institution_filters_resolve_to_ownership_records(self):
        from apps.colleges.models import College
        from apps.schools.models import School

        self.assertIn(
            "school_ownerships",
            str(School.objects.filter(ownership__is_active__exact=1).query),
        )
        self.assertIn(
            "school_ownerships",
            str(College.objects.filter(claim_ownership__is_active__exact=1).query),
        )

    def test_sidebar_link_colors_are_readable_in_unfold(self):
        css_path = finders.find("admin/css/admissionteam-unfold.css")
        self.assertIsNotNone(css_path)
        source = Path(css_path).read_text(encoding="utf-8")
        self.assertIn("#nav-sidebar #nav-sidebar-inner a:not(.active)", source)
        self.assertIn("color: #334155", source)


class InstitutionSelectorTests(TestCase):
    def test_platform_admin_sees_school_and_college_choices(self):
        from apps.users.models import User

        super_admin = User.objects.create_user(
            username="institution-selector-admin",
            password="test-password",
            role=User.ROLE_SUPER_ADMIN,
            is_staff=True,
            is_superuser=True,
        )
        self.client.force_login(super_admin)

        response = self.client.get("/admin/institutions/")

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Choose an institution type")
        self.assertContains(response, "Schools")
        self.assertContains(response, "Colleges")
        self.assertContains(response, "/admin/schools/school/")
        self.assertContains(response, "/admin/colleges/college/")

    def test_school_admin_cannot_open_institution_selector(self):
        from apps.users.models import User

        school_admin = User.objects.create_user(
            username="institution-selector-school-admin",
            password="test-password",
            role=User.ROLE_SCHOOL_ADMIN,
            is_staff=True,
        )
        self.client.force_login(school_admin)

        response = self.client.get("/admin/institutions/")

        self.assertIn(response.status_code, (302, 403))


class PhaseTwoDashboardTests(TestCase):
    def test_dashboard_reports_database_driven_phase_two_metrics(self):
        stats = build_stats()

        self.assertGreaterEqual(stats["total_institutions"], 0)
        self.assertGreaterEqual(stats["academic_programs"], 0)
        self.assertGreaterEqual(stats["imported_records"], 0)
        self.assertEqual(len(stats["institution_category_distribution"]), 3)
        self.assertEqual(len(stats["weekly_institution_additions"]), 8)
        self.assertEqual(len(stats["monthly_import_activity"]), 6)
        self.assertIn("institution_state_distribution", stats)
        self.assertIn("institution_city_distribution", stats)
        self.assertIn("institution_verification", stats)
        self.assertIn("recent_admin_activity", stats)


class PhaseThreeInstitutionAdminTests(TestCase):
    def test_college_admin_exposes_phase_three_management_fields(self):
        from apps.colleges.admin import CollegeAdmin
        from apps.colleges.models import College
        from django.contrib import admin

        model_admin = CollegeAdmin(College, admin.site)
        self.assertIn("category_names", model_admin.list_display)
        self.assertIn("logo_preview", model_admin.list_display)
        self.assertIn("is_featured", model_admin.list_display)
        self.assertIn("is_featured", model_admin.list_filter)
        self.assertIn("detail__university_affiliation", model_admin.search_fields)
        self.assertIn("categories", model_admin.list_filter)
        self.assertEqual(len(model_admin.inlines), 1)

    def test_school_admin_exposes_institution_category_filter(self):
        from apps.schools.admin import SchoolAdmin
        from apps.schools.models import School
        from django.contrib import admin

        model_admin = SchoolAdmin(School, admin.site)
        self.assertIn("institution_category", model_admin.list_filter)

class PhaseFiveToEightTests(TestCase):
   def test_academic_admin_includes_specializations_exams_and_cutoffs(self):
       from django.contrib import admin
       from apps.colleges.admin import CollegeProgramAdmin
       from apps.colleges.models import CollegeProgram

       model_admin = CollegeProgramAdmin(CollegeProgram, admin.site)
       names = {inline.model.__name__ for inline in model_admin.inlines}
       self.assertIn("CollegeProgramSpecialization", names)
       self.assertIn("CollegeProgramExam", names)
       self.assertIn("CollegeCutoff", names)

   def test_reports_require_platform_administrator(self):
       from apps.users.models import User

       school_admin = User.objects.create_user(
           username="phase-eight-school-admin",
           password="test-password",
           role=User.ROLE_SCHOOL_ADMIN,
           is_staff=True,
       )
       self.client.force_login(school_admin)
       response = self.client.get("/admin/reports/")
       self.assertIn(response.status_code, (302, 403))

       super_admin = User.objects.create_user(
           username="phase-eight-super-admin",
           password="test-password",
           role=User.ROLE_SUPER_ADMIN,
           is_staff=True,
           is_superuser=True,
       )
       self.client.force_login(super_admin)
       response = self.client.get("/admin/reports/")
       self.assertEqual(response.status_code, 200)

   def test_staff_role_cannot_become_superuser_through_admin_save(self):
       from django.test import RequestFactory
       from apps.users.admin import UserAdmin
       from apps.users.models import User
       from django.contrib import admin

       staff = User.objects.create_user(
           username="phase-six-staff",
           password="test-password",
           role=User.ROLE_STAFF_ADMIN,
           is_staff=True,
       )
       model_admin = UserAdmin(User, admin.site)
       request = RequestFactory().post("/")
       request.user = staff
       staff.is_superuser = True
       model_admin.save_model(request, staff, None, True)
       staff.refresh_from_db()
       self.assertFalse(staff.is_superuser)


class HealthProbeTests(TestCase):
    def test_healthz_reports_ok_and_version(self):
        response = self.client.get("/healthz")
        self.assertEqual(response.status_code, 200)
        payload = response.json()
        self.assertEqual(payload["status"], "ok")
        self.assertIn("version", payload)

    def test_readyz_reports_each_dependency(self):
        response = self.client.get("/readyz")
        self.assertIn(response.status_code, (200, 503))
        payload = response.json()
        self.assertIn("status", payload)
        self.assertIn("checks", payload)
        self.assertIn("database", payload["checks"])
        self.assertTrue(payload["checks"]["database"]["critical"])

    def test_readyz_is_ready_when_database_is_available(self):
        response = self.client.get("/readyz")
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.json()["checks"]["database"]["ok"])

    def test_healthz_rejects_non_get_methods(self):
        response = self.client.post("/healthz")
        self.assertEqual(response.status_code, 405)
