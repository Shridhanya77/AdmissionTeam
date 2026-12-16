import csv
import tempfile
from io import StringIO
from pathlib import Path
from uuid import uuid4

from django.core.cache import cache
from django.core.exceptions import ValidationError
from django.core import mail
from django.core.management import call_command
from django.test import override_settings
from django.urls import reverse
from rest_framework.test import APITestCase

from apps.users.models import User
from apps.geography.models import City, Country, Location, State
from apps.schools.models import Board
from apps.cms.management.commands.export_legacy_listing_seo import (
    infer_listing_type,
    resolve_legacy_listing_target,
)
from apps.notifications.models import EmailDelivery
from apps.notifications.services import send_email_now
from .admin import SEOSettingsAdminForm

from .emailing import render_email, validate_template_text
from .models import CategoryConfiguration, ContentField, EmailTemplate, HomepageBanner, NavigationItem, SectionAppearance, SEOSettings, UrlRedirect, UrlTemplate


class PublicSEOViewTests(APITestCase):
    def test_directory_category_selector_only_offers_requested_categories(self):
        form = SEOSettingsAdminForm()

        self.assertEqual(
            list(form.fields["listing_type"].choices),
            [
                ("", "Select a directory category"),
                ("BOARDING_SCHOOL", "Boarding schools"),
                ("ENGINEERING_COLLEGE", "Engineering colleges"),
                ("MANAGEMENT_COLLEGE", "Management colleges"),
            ],
        )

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

    def test_public_redirect_includes_permanence(self):
        UrlRedirect.objects.create(
            source_path="/old-directory/",
            target_path="/new-directory/",
            is_permanent=True,
        )

        response = self.client.get(
            reverse("cms:cms-public-redirect-list"),
            {"path": "/old-directory"},
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data, {"target": "/new-directory/", "permanent": True})

    def test_returns_configured_boarding_school_listing_filters(self):
        setting = SEOSettings.objects.create(
            key="/best-girls-boarding-schools",
            listing_type="BOARDING_SCHOOL",
            gender="GIRLS",
            listing_ordering="-review_count",
            title="Best girls' boarding schools",
        )

        response = self.client.get(
            reverse("cms:cms-public-seo-list"),
            {"path": setting.key},
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["listing_type"], "BOARDING_SCHOOL")
        self.assertEqual(response.data["gender"], "GIRLS")
        self.assertEqual(response.data["listing_ordering"], "-review_count")

    def test_seeded_landing_pages_have_unique_copy_and_restore(self):
        from apps.cms.seo_landings import sync_seo_landings

        sync_seo_landings()
        boarding = SEOSettings.objects.get(key="/best-boarding-schools-in-india/")
        girls = SEOSettings.objects.get(key="/best-girls-boarding-schools-in-india/")
        engineering = SEOSettings.objects.get(key="/best-engineering-colleges-in-india/")
        self.assertNotEqual(boarding.read_more, girls.read_more)
        self.assertNotEqual(boarding.read_more, engineering.read_more)
        self.assertEqual(girls.gender, "GIRLS")
        self.assertFalse(
            SEOSettings.objects.filter(key="/best-boarding-schools-in-karnataka/").exists()
        )

        boarding.heading = "Temporary heading"
        boarding.save()
        response = self.client.get(
            reverse("cms:cms-public-seo-list"),
            {"path": boarding.key},
        )
        self.assertEqual(response.data["heading"], "Temporary heading")
        boarding.restore_default_copy()
        boarding.refresh_from_db()
        self.assertEqual(boarding.heading, boarding.default_heading)
        self.assertNotEqual(boarding.heading, "Temporary heading")

        boarding.is_active = False
        boarding.save()
        hidden = self.client.get(
            reverse("cms:cms-public-seo-list"),
            {"path": boarding.key},
        )
        self.assertEqual(hidden.data, {})

    def test_returns_all_configured_directory_filters(self):
        country = Country.objects.create(
            country_code="IN",
            country_name="India",
            slug="india-seo-filters",
        )
        state = State.objects.create(
            country=country,
            state_code="DL",
            state_name="Delhi",
            slug="delhi-seo-filters",
        )
        city = City.objects.create(
            state=state,
            city_code="DL-SEO",
            city_name="New Delhi",
            slug="new-delhi-seo-filters",
        )
        location = Location.objects.create(
            city=city,
            location_code="DL-SEO-CENTRAL",
            location_name="Central Delhi",
            slug="central-delhi-seo-filters",
        )
        setting = SEOSettings.objects.create(
            key="/engineering-colleges-in-central-delhi",
            institution_category="COLLEGE",
            listing_type="ENGINEERING_COLLEGE",
            country=country,
            state=state,
            city=city,
            location=location,
            gender="GIRLS",
            affiliation="Delhi University",
            course="B.Tech",
            specialization="Computer Science",
            institution_name="Example",
            min_fee=1000,
            max_fee=50000,
        )

        response = self.client.get(
            reverse("cms:cms-public-seo-list"),
            {"path": setting.key},
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["institution_category"], "COLLEGE")
        self.assertEqual(response.data["country"], country.pk)
        self.assertEqual(response.data["state"], state.pk)
        self.assertEqual(response.data["city"], city.pk)
        self.assertEqual(response.data["location"], location.pk)
        self.assertEqual(response.data["location_name"], location.location_name)
        self.assertEqual(response.data["course"], "B.Tech")
        self.assertEqual(response.data["specialization"], "Computer Science")
        self.assertEqual(response.data["institution_name"], "Example")
        self.assertEqual(str(response.data["min_fee"]), "1000.00")
        self.assertEqual(str(response.data["max_fee"]), "50000.00")

    def test_rejects_directory_filters_with_mismatched_geography(self):
        country = Country.objects.create(
            country_code="IN",
            country_name="India",
            slug="india-seo-invalid",
        )
        other_country = Country.objects.create(
            country_code="US",
            country_name="United States",
            slug="us-seo-invalid",
        )
        state = State.objects.create(
            country=other_country,
            state_code="CA",
            state_name="California",
            slug="california-seo-invalid",
        )
        setting = SEOSettings(
            key="/invalid-geography",
            institution_category="SCHOOL",
            listing_type="BOARDING_SCHOOL",
            country=country,
            state=state,
        )

        with self.assertRaisesMessage(ValidationError, "selected country"):
            setting.full_clean()

    def test_rejects_path_without_leading_slash(self):
        response = self.client.get(
            reverse("cms:cms-public-seo-list"),
            {"path": "about"},
        )

        self.assertEqual(response.status_code, 400)


class WebsiteControlTests(APITestCase):
    def test_listing_type_uses_explicit_legacy_path_before_conflicting_title(self):
        self.assertEqual(
            infer_listing_type(
                "/cbse/boarding-school-in-coimbatore/",
                "Management Colleges in Coimbatore",
            ),
            "BOARDING_SCHOOL",
        )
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

    def test_extended_homepage_copy_is_seeded_and_public(self):
        field = ContentField.objects.get(key="homepage-compare-heading")
        self.assertEqual(field.default_value, "Keep the institutions you are seriously considering.")

        response = self.client.get(reverse("cms:cms-config-list"))

        self.assertEqual(response.status_code, 200)
        public_field = next(item for item in response.data["content"] if item["key"] == field.key)
        self.assertEqual(public_field["value"], field.default_value)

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
        self.assertNotIn("DAY_SCHOOL", numbers)
        self.assertNotIn("backend_api_base_url", response.data["settings"])

    def test_public_config_exposes_seo_urls_selected_for_sitemap(self):
        included = SEOSettings.objects.create(
            key="/best-day-schools-in-karnataka",
            listing_type="BOARDING_SCHOOL",
        )
        SEOSettings.objects.create(
            key="/private-seo-draft",
            listing_type="BOARDING_SCHOOL",
            sitemap_include=False,
        )

        response = self.client.get(reverse("cms:cms-config-list"))

        self.assertEqual(response.status_code, 200)
        seo_keys = {item["key"] for item in response.data["seo"]}
        self.assertIn(included.key, seo_keys)
        self.assertNotIn("/private-seo-draft", seo_keys)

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

    def test_legacy_seo_import_dry_run_and_apply_are_safe_and_idempotent(self):
        suffix = uuid4().hex
        source_path = f"/old-boarding-schools-{suffix}/"
        target_path = f"/boarding-schools-in-karnataka-{suffix}/"
        country = Country.objects.create(
            country_code="TST",
            country_name=f"Test Country {suffix}",
            slug=f"test-country-{suffix}",
        )
        state = State.objects.create(
            country=country,
            state_code=f"TS{suffix[:6]}",
            state_name=f"Test State {suffix}",
            slug=f"test-state-{suffix}",
        )
        city = City.objects.create(
            state=state,
            city_code=f"TC{suffix[:6]}",
            city_name=f"Test City {suffix}",
            slug=f"test-city-{suffix}",
        )
        board = Board.objects.create(
            board_code=f"T{suffix[:5]}",
            board_name=f"Test Board {suffix}",
            slug=f"test-board-{suffix}",
        )
        old_description = "x" * 883
        with tempfile.TemporaryDirectory() as temp_dir:
            csv_path = Path(temp_dir) / "legacy.csv"
            with csv_path.open("w", encoding="utf-8", newline="") as stream:
                writer = csv.DictWriter(
                    stream,
                    fieldnames=(
                        "source_path",
                        "target_path",
                        "listing_type",
                        "filters_json",
                        "title",
                        "description",
                        "keywords_json",
                        "heading",
                        "intro",
                        "read_more",
                    ),
                )
                writer.writeheader()
                writer.writerow({
                    "source_path": source_path,
                    "target_path": target_path,
                    "listing_type": "BOARDING_SCHOOL",
                    "filters_json": (
                        f'{{"country_slug":"{country.slug}","state_slug":"{state.slug}",'
                        f'"city_slug":"{city.slug}","board_slug":"{board.slug}"}}'
                    ),
                    "title": "Old meta title",
                    "description": old_description,
                    "keywords_json": '["boarding schools", "Karnataka"]',
                    "heading": "Old page heading",
                    "intro": "Old introduction",
                    "read_more": "Old read-more copy",
                })
                writer.writerow({
                    "source_path": "/unmapped-old-page/",
                    "target_path": "",
                    "listing_type": "",
                })

            output = StringIO()
            call_command("import_legacy_listing_seo", str(csv_path), stdout=output)
            self.assertFalse(SEOSettings.objects.filter(key=target_path).exists())
            self.assertFalse(UrlRedirect.objects.filter(source_path=source_path).exists())
            self.assertIn("1 page mappings", output.getvalue())
            self.assertIn("1 rows were skipped", output.getvalue())

            call_command("import_legacy_listing_seo", str(csv_path), apply=True, stdout=StringIO())
            call_command("import_legacy_listing_seo", str(csv_path), apply=True, stdout=StringIO())

        setting = SEOSettings.objects.get(key=target_path)
        self.assertEqual(setting.title, "Old meta title")
        self.assertEqual(setting.description, old_description)
        self.assertEqual(setting.keywords, ["boarding schools", "Karnataka"])
        self.assertEqual(setting.read_more, "Old read-more copy")
        self.assertEqual(setting.country_id, country.pk)
        self.assertEqual(setting.state_id, state.pk)
        self.assertEqual(setting.city_id, city.pk)
        self.assertEqual(setting.board_id, board.pk)
        redirect = UrlRedirect.objects.get(source_path=source_path)
        self.assertEqual(redirect.target_path, target_path)
        self.assertTrue(redirect.is_permanent)
        self.assertEqual(SEOSettings.objects.filter(key=target_path).count(), 1)
        self.assertEqual(UrlRedirect.objects.filter(source_path=source_path).count(), 1)

    def test_legacy_city_mapping_skips_ambiguous_names(self):
        suffix = uuid4().hex
        country = Country.objects.create(
            country_code="IN",
            country_name="India",
            slug="india",
        )
        state = State.objects.create(
            country=country,
            state_code=f"TS{suffix[:6]}",
            state_name=f"Test State {suffix}",
            slug=f"test-state-{suffix}",
        )
        city = City.objects.create(
            state=state,
            city_code=f"TC{suffix[:6]}",
            city_name=f"Test City {suffix}",
            slug=f"test-city-{suffix}",
        )
        board = Board.objects.create(
            board_code=f"B{suffix[:5]}",
            board_name=f"Test Board {suffix}",
            slug=f"test-board-{suffix}",
        )
        other_state = State.objects.create(
            country=country,
            state_code=f"OS{suffix[:6]}",
            state_name=f"Other State {suffix}",
            slug=f"other-state-{suffix}",
        )
        City.objects.create(
            state=other_state,
            city_code=f"OC{suffix[:6]}",
            city_name=f"Other Test City {suffix}",
            slug=city.slug,
        )

        target_path, filters, status = resolve_legacy_listing_target(
            f"/boarding-school-in-{city.slug},-{state.slug}"
        )
        self.assertEqual(status, "mapped")
        self.assertEqual(target_path, f"/india/{state.slug}/{city.slug}/boarding/")
        self.assertEqual(filters["city_slug"], city.slug)

        target_path, filters, status = resolve_legacy_listing_target(
            f"/{board.slug}/boarding-school-in-{city.slug},-{state.slug}"
        )
        self.assertEqual(status, "mapped")
        self.assertEqual(
            target_path,
            f"/india/{state.slug}/{city.slug}/board/{board.slug}/boarding/",
        )
        self.assertEqual(filters["board_slug"], board.slug)

        target_path, filters, status = resolve_legacy_listing_target(
            f"/boarding-school-in-{city.slug}"
        )
        self.assertEqual(status, "ambiguous")
        self.assertEqual(target_path, "")
        self.assertEqual(filters, {})

    def test_redirect_only_import_allows_shared_target_and_decodes_source_path(self):
        source_path = "/vendor-details/kings-%26-queens-residential-school/NTc1"
        target_path = "/schools/"
        with tempfile.TemporaryDirectory() as temp_dir:
            csv_path = Path(temp_dir) / "redirects.csv"
            with csv_path.open("w", encoding="utf-8", newline="") as stream:
                writer = csv.DictWriter(
                    stream,
                    fieldnames=("source_path", "target_path", "redirect_only"),
                )
                writer.writeheader()
                writer.writerow({
                    "source_path": source_path,
                    "target_path": target_path,
                    "redirect_only": "true",
                })
                writer.writerow({
                    "source_path": "/old-school-alias/",
                    "target_path": target_path,
                    "redirect_only": "true",
                })
            call_command(
                "import_legacy_listing_seo",
                str(csv_path),
                apply=True,
                stdout=StringIO(),
            )

        encoded_redirect = UrlRedirect.objects.get(source_path="/vendor-details/kings-&-queens-residential-school/NTc1/")
        alias_redirect = UrlRedirect.objects.get(source_path="/old-school-alias/")
        self.assertEqual(encoded_redirect.target_path, target_path)
        self.assertEqual(alias_redirect.target_path, target_path)
        self.assertFalse(SEOSettings.objects.filter(key=target_path).exists())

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

    @override_settings(
        EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend",
        EMAIL_HOST="smtp.gmail.com",
        EMAIL_HOST_USER="sender@gmail.com",
        EMAIL_HOST_PASSWORD="test-app-password",
        EMAIL_PORT=587,
        EMAIL_USE_TLS=True,
        DEFAULT_FROM_EMAIL="sender@gmail.com",
        EMAIL_REPLY_TO="support@admissionteam.com",
        EMAIL_PROVIDER="gmail",
        OTP_EMAIL_PROVIDER="gmail",
    )
    def test_gmail_template_test_send_includes_admissionteam_branding(self):
        self.client.force_authenticate(self.admin)
        template = EmailTemplate.objects.get(key="email_verification_otp")
        template.sender_name = "AdmissionTeam"
        template.sender_email = "sender@gmail.com"
        template.reply_to = "support@admissionteam.com"
        template.save(update_fields=["sender_name", "sender_email", "reply_to"])

        response = self.client.post(
            reverse("cms:cms-email-template-send-test", args=[template.pk]),
        )

        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(len(mail.outbox), 1)
        message = mail.outbox[0]
        self.assertEqual(message.to, [self.admin.email])
        self.assertEqual(message.reply_to, ["support@admissionteam.com"])
        self.assertIn("AdmissionTeam", message.alternatives[0][0])
        self.assertIn("/branding/admissionteam-logo.png", message.alternatives[0][0])

        notification = send_email_now(
            recipient=self.admin.email,
            subject="Registration received",
            notification_type="registration_confirmation",
            heading="Welcome",
            body="Your account is ready.",
            template_key="registration_confirmation",
            template_context={"user_name": "CMS Admin"},
        )

        self.assertEqual(notification.status, EmailDelivery.Status.ACCEPTED)
        self.assertEqual(len(mail.outbox), 2)
        self.assertIn("/branding/admissionteam-logo.png", mail.outbox[1].alternatives[0][0])

    def test_character_limits_are_fixed_and_restore_returns_original_copy(self):
        self.client.force_authenticate(self.admin)
        field = ContentField.objects.get(key="homepage-heading")
        original = "Find the Right School or College for a Brighter Future"
        self.assertEqual(field.default_value, original)
        self.assertEqual(field.max_chars, 70)

        blocked = self.client.patch(
            reverse("cms:cms-content-field-detail", args=[field.pk]),
            {"max_chars": 500, "min_limit": 1, "max_limit": 500, "default_value": "Rewritten original"},
            format="json",
        )
        self.assertEqual(blocked.status_code, 400)
        field.refresh_from_db()
        self.assertEqual(field.max_chars, 70)
        self.assertEqual(field.default_value, original)

        replacement = "Discover the Best Schools and Colleges"
        updated = self.client.patch(
            reverse("cms:cms-content-field-detail", args=[field.pk]),
            {"value": replacement, "status": "published"},
            format="json",
        )
        self.assertEqual(updated.status_code, 200, updated.data)
        cache.clear()
        public = self.client.get(reverse("cms:cms-config-list"))
        heading = next(item for item in public.data["content"] if item["key"] == "homepage-heading")
        self.assertEqual(heading["value"], replacement)

        restored = self.client.post(reverse("cms:cms-content-field-restore", args=[field.pk]))
        self.assertEqual(restored.status_code, 200, restored.data)
        cache.clear()
        public = self.client.get(reverse("cms:cms-config-list"))
        heading = next(item for item in public.data["content"] if item["key"] == "homepage-heading")
        self.assertEqual(heading["value"], original)
        field.refresh_from_db()
        self.assertIsNone(field.override_value)

    def test_section_page_and_website_restore_keep_business_records(self):
        self.client.force_authenticate(self.admin)
        homepage = ContentField.objects.get(key="homepage-heading")
        listing = ContentField.objects.get(key="boarding-schools-heading")
        location = ContentField.objects.get(key="city-college-heading")
        self.client.patch(
            reverse("cms:cms-content-field-detail", args=[homepage.pk]),
            {"value": "Homepage override"},
            format="json",
        )
        self.client.patch(
            reverse("cms:cms-content-field-detail", args=[listing.pk]),
            {"value": "Listing override"},
            format="json",
        )
        self.client.patch(
            reverse("cms:cms-content-field-detail", args=[location.pk]),
            {"value": "Location override"},
            format="json",
        )
        unconfirmed = self.client.post(
            reverse("cms:cms-content-field-restore-defaults"),
            {"scope": "group", "group": "homepage"},
            format="json",
        )
        self.assertEqual(unconfirmed.status_code, 400)
        homepage.refresh_from_db()
        self.assertEqual(homepage.override_value, "Homepage override")

        section = self.client.post(
            reverse("cms:cms-content-field-restore-defaults"),
            {"scope": "group", "group": "homepage", "confirm": "RESTORE SECTION"},
            format="json",
        )
        self.assertEqual(section.status_code, 200, section.data)
        homepage.refresh_from_db()
        listing.refresh_from_db()
        self.assertIsNone(homepage.override_value)
        self.assertEqual(listing.override_value, "Listing override")

        page = self.client.post(
            reverse("cms:cms-content-field-restore-defaults"),
            {"scope": "page", "page": "listings", "confirm": "RESTORE PAGE"},
            format="json",
        )
        self.assertEqual(page.status_code, 200, page.data)
        listing.refresh_from_db()
        location.refresh_from_db()
        self.assertIsNone(listing.override_value)
        self.assertEqual(location.override_value, "Location override")

        branded = self.client.patch(
            reverse("cms:cms-branding-detail", args=[1]),
            {"primary_color": "#112233"},
            format="json",
        )
        self.assertEqual(branded.status_code, 200, branded.data)
        self.assertEqual(branded.data["primary_color"], "#112233")
        users_before = User.objects.count()
        categories_before = CategoryConfiguration.objects.count()
        website = self.client.post(
            reverse("cms:cms-content-field-restore-defaults"),
            {"scope": "website", "confirm": "RESTORE WEBSITE"},
            format="json",
        )
        self.assertEqual(website.status_code, 200, website.data)
        self.assertEqual(User.objects.count(), users_before)
        self.assertEqual(CategoryConfiguration.objects.count(), categories_before)
        self.assertTrue(ContentField.objects.filter(key="homepage-heading").exists())
        location.refresh_from_db()
        self.assertIsNone(location.override_value)
        cache.clear()
        public = self.client.get(reverse("cms:cms-config-list"))
        self.assertEqual(public.data["branding"]["primary_color"], "#173F35")
        hero = next(item for item in public.data["section_styles"] if item["key"] == "homepage-hero")
        self.assertEqual(hero["heading_color"], "")

    def test_hero_colour_override_does_not_replace_the_global_default(self):
        self.client.force_authenticate(self.admin)
        hero = self.client.get(reverse("cms:cms-section-style-list"))
        rows = hero.data["results"] if isinstance(hero.data, dict) and "results" in hero.data else hero.data
        record = next(item for item in rows if item["key"] == "homepage-hero")
        changed = self.client.patch(
            reverse("cms:cms-section-style-detail", args=[record["id"]]),
            {"button_background": "#445566", "heading_color": "#ABCDEF"},
            format="json",
        )
        self.assertEqual(changed.status_code, 200, changed.data)
        cache.clear()
        public = self.client.get(reverse("cms:cms-config-list"))
        self.assertEqual(public.data["branding"]["primary_color"], "#173F35")
        style = next(item for item in public.data["section_styles"] if item["key"] == "homepage-hero")
        self.assertEqual(style["button_background"], "#445566")
        cleared = self.client.post(reverse("cms:cms-section-style-restore", args=[record["id"]]))
        self.assertEqual(cleared.status_code, 200, cleared.data)
        self.assertEqual(cleared.data["button_background"], "")
        self.assertEqual(cleared.data["heading_color"], "")

    def test_staff_admin_cannot_change_content_or_limits(self):
        staff = User.objects.create_user(
            username="cms-staff",
            email="cms-staff@example.test",
            password="secret-pass",
            role=User.ROLE_STAFF_ADMIN,
        )
        self.client.force_authenticate(staff)
        field = ContentField.objects.get(key="homepage-heading")
        response = self.client.patch(
            reverse("cms:cms-content-field-detail", args=[field.pk]),
            {"value": "Staff edit", "max_chars": 10},
            format="json",
        )
        self.assertEqual(response.status_code, 403)

    def test_navigation_label_change_is_public_and_section_can_be_hidden(self):
        self.client.force_authenticate(self.admin)
        item = NavigationItem.objects.get(item_key="nav-explore")
        updated = self.client.patch(
            reverse("cms:cms-menu-item-detail", args=[item.pk]),
            {"label": "Discover"},
            format="json",
        )
        self.assertEqual(updated.status_code, 200, updated.data)
        cache.clear()
        public = self.client.get(reverse("cms:cms-config-list"))
        labels = [
            entry["label"]
            for menu in public.data["menus"]
            for entry in menu["items"]
            if entry["item_key"] == "nav-explore"
        ]
        self.assertEqual(labels, ["Discover"])

        section = SectionAppearance.objects.get(key="homepage-banners")
        hidden = self.client.patch(
            reverse("cms:cms-section-style-detail", args=[section.pk]),
            {"is_enabled": False},
            format="json",
        )
        self.assertEqual(hidden.status_code, 200, hidden.data)
        cache.clear()
        public = self.client.get(reverse("cms:cms-config-list"))
        banners = next(item for item in public.data["section_styles"] if item["key"] == "homepage-banners")
        self.assertIs(banners["is_enabled"], False)
        hero = next(item for item in public.data["section_styles"] if item["key"] == "homepage-hero")
        self.assertIs(hero["is_enabled"], True)
