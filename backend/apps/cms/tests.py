from django.core.cache import cache
from django.urls import reverse
from rest_framework.test import APITestCase

from apps.users.models import User

from .emailing import render_email, validate_template_text
from .models import CategoryConfiguration, ContentField, EmailTemplate, HomepageBanner, SEOSettings, UrlRedirect, UrlTemplate


class PublicSEOViewTests(APITestCase):
    def test_returns_seo_for_normalized_path(self):
        setting = SEOSettings.objects.create(
            key="/cms-test-page",
            title="About AdmissionTeam",
            description="Learn about AdmissionTeam.",
        )

        response = self.client.get(
            reverse("cms:cms-public-seo-list"),
            {"path": "/cms-test-page/"},
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["title"], setting.title)
        self.assertEqual(response.data["description"], setting.description)

    def test_returns_empty_object_for_unknown_page(self):
        response = self.client.get(
            reverse("cms:cms-public-seo-list"),
            {"path": "/unconfigured"},
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data, {})

    def test_rejects_path_without_leading_slash(self):
        response = self.client.get(
            reverse("cms:cms-public-seo-list"),
            {"path": "about"},
        )

        self.assertEqual(response.status_code, 400)


class WebsiteControlTests(APITestCase):
    def setUp(self):
        cache.clear()
        self.admin = User.objects.create_user(
            username="cms-super",
            email="cms-super@example.test",
            password="secret-pass",
            role=User.ROLE_SUPER_ADMIN,
            is_superuser=True,
        )
        self.parent = User.objects.create_user(
            username="cms-parent",
            email="cms-parent@example.test",
            password="secret-pass",
            role=User.ROLE_PARENT,
        )

    def test_parent_cannot_manage_website_settings(self):
        self.client.force_authenticate(self.parent)
        response = self.client.get(reverse("cms:cms-banner-list"))
        self.assertEqual(response.status_code, 403)

    def test_character_limit_blocks_overlong_text(self):
        self.client.force_authenticate(self.admin)
        field = ContentField.objects.get(key="homepage-heading")
        response = self.client.patch(
            reverse("cms:cms-content-field-detail", args=[field.pk]),
            {"value": "x" * (field.max_chars + 1)},
            format="json",
        )
        self.assertEqual(response.status_code, 400)

    def test_public_config_hides_draft_banners_and_exposes_category_numbers(self):
        HomepageBanner.objects.create(
            number=1,
            internal_name="Draft",
            heading="Hidden",
            status=HomepageBanner.STATUS_DRAFT,
            is_active=True,
        )
        HomepageBanner.objects.create(
            number=2,
            internal_name="Live",
            heading="Visible",
            status=HomepageBanner.STATUS_PUBLISHED,
            is_active=True,
        )
        cache.clear()
        response = self.client.get(reverse("cms:cms-config-list"))
        self.assertEqual(response.status_code, 200)
        headings = [banner["heading"] for banner in response.data["banners"]]
        self.assertEqual(headings, ["Visible"])
        numbers = {item["category"]: item["contact_number"] for item in response.data["categories"]}
        self.assertEqual(numbers["BOARDING_SCHOOL"], "9999999999")
        self.assertEqual(numbers["DAY_SCHOOL"], "9999999999")
        self.assertNotIn("backend_api_base_url", response.data["settings"])

    def test_url_dry_run_does_not_rewrite_records_and_rejects_unknown_routes(self):
        self.client.force_authenticate(self.admin)
        template = UrlTemplate.objects.get(key="school_detail")
        rejected = self.client.post(
            reverse("cms:cms-url-template-dry-run", args=[template.pk]),
            {"pattern": "/schools/{state}/{city}/{slug}/"},
            format="json",
        )
        self.assertEqual(rejected.status_code, 400)
        preview = self.client.post(
            reverse("cms:cms-url-template-dry-run", args=[template.pk]),
            {"pattern": template.pattern},
            format="json",
        )
        self.assertEqual(preview.status_code, 200)
        self.assertFalse(preview.data["slugs_modified"])
        self.assertEqual(preview.data["institution_records_modified"], 0)
        unconfirmed = self.client.post(
            reverse("cms:cms-url-template-apply", args=[template.pk]),
            {"pattern": template.pattern},
            format="json",
        )
        self.assertEqual(unconfirmed.status_code, 400)

    def test_redirects_reject_loops(self):
        self.client.force_authenticate(self.admin)
        first = self.client.post(
            reverse("cms:cms-redirect-list"),
            {"source_path": "/old-page/", "target_path": "/new-page/", "is_permanent": True},
            format="json",
        )
        self.assertEqual(first.status_code, 201, first.data)
        loop = self.client.post(
            reverse("cms:cms-redirect-list"),
            {"source_path": "/new-page/", "target_path": "/old-page/"},
            format="json",
        )
        self.assertEqual(loop.status_code, 400)
        self.assertEqual(UrlRedirect.objects.count(), 1)

    def test_email_template_rejects_unknown_variables_and_keeps_otp_expiry(self):
        self.client.force_authenticate(self.admin)
        response = self.client.post(
            reverse("cms:cms-email-template-list"),
            {
                "key": "login_otp",
                "name": "Login OTP",
                "subject": "Code",
                "content": "Hello {not_a_real_variable}",
            },
            format="json",
        )
        self.assertEqual(response.status_code, 400)
        template = EmailTemplate.objects.get(key="email_verification_otp")
        rendered = render_email(template, {"otp_code": "123456", "site_name": "AdmissionTeam"})
        self.assertIn("123456", rendered["text"])
        self.assertIn("expir", rendered["text"].lower())
        with self.assertRaises(Exception):
            validate_template_text("login_otp", "Ignore {password}")
