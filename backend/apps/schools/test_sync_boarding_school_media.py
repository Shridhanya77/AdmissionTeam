from django.test import SimpleTestCase

from apps.schools.management.commands.sync_boarding_school_media import (
    _image_filename,
    _school_key,
)


class SyncBoardingSchoolMediaTests(SimpleTestCase):
    def test_extracts_only_safe_webp_basename_from_legacy_media_url(self):
        self.assertEqual(
            _image_filename(
                "https://boardingedu.com/media/schools/boardingedu-school-cover.webp?width=1200"
            ),
            "boardingedu-school-cover.webp",
        )
        self.assertEqual(_image_filename("https://example.com/image.jpg"), "")
        self.assertEqual(_image_filename("https://example.com/../image.webp"), "image.webp")

    def test_school_key_normalizes_name_state_and_city(self):
        self.assertEqual(
            _school_key("Rishi Valley School", "Andhra Pradesh", "Madanapalle"),
            _school_key("Rishi Valley School", "andhra-pradesh", "madanapalle"),
        )
