import os
import sys
from io import BytesIO
from types import ModuleType
from unittest.mock import Mock, patch

from django.http import Http404
from django.test import RequestFactory, SimpleTestCase, override_settings

from config import school_media
from config.school_media import (
    serve_college_media,
    serve_day_school_media,
    serve_school_media,
)


class SchoolMediaBucketTests(SimpleTestCase):
    def setUp(self):
        self.request_factory = RequestFactory()
        self.env_patch = patch.dict(
            os.environ,
            {
                "CLOUDFLARE_R2_BUCKET": "",
                "R2_BUCKET_NAME": "",
                "CLOUDFLARE_R2_COLLEGE_BUCKET": "",
                "R2_COLLEGE_BUCKET_NAME": "",
                "CLOUDFLARE_R2_ACCOUNT_ID": "",
                "R2_ACCOUNT_ID": "",
                "CLOUDFLARE_R2_ACCESS_KEY_ID": "",
                "R2_ACCESS_KEY_ID": "",
                "CLOUDFLARE_R2_SECRET_ACCESS_KEY": "",
                "R2_SECRET_ACCESS_KEY": "",
            },
        )
        self.env_patch.start()
        self.addCleanup(self.env_patch.stop)

    @override_settings(
        R2_BUCKET_NAME="school-images",
        R2_COLLEGE_BUCKET_NAME="college-images",
    )
    @patch("config.school_media._r2_client")
    def test_college_media_is_read_from_college_bucket(self, r2_client):
        self._assert_media_bucket(
            r2_client, serve_college_media, "college.webp", "college-images", "colleges"
        )

    @override_settings(
        R2_BUCKET_NAME="school-images",
        R2_COLLEGE_BUCKET_NAME="college-images",
    )
    @patch("config.school_media._r2_client")
    def test_school_and_day_school_media_remain_in_school_bucket(self, r2_client):
        self._assert_media_bucket(
            r2_client, serve_school_media, "school.webp", "school-images", "schools"
        )
        self._assert_media_bucket(
            r2_client,
            serve_day_school_media,
            "day-school.webp",
            "school-images",
            "schools/day-schools",
        )

    @override_settings(
        R2_BUCKET_NAME="school-images",
        R2_COLLEGE_BUCKET_NAME="",
    )
    @patch("config.school_media._local_media_file", return_value=None)
    @patch("config.school_media._public_college_media_url", return_value="")
    @patch("config.school_media._r2_client")
    def test_missing_college_bucket_does_not_read_school_bucket(
        self, r2_client, _public_url, _local_file
    ):
        with self.assertRaises(Http404):
            serve_college_media(
                self.request_factory.get("/media/colleges/college.webp"),
                "college.webp",
            )

        r2_client.return_value.get_object.assert_not_called()

    def test_r2_client_accepts_django_r2_setting_aliases(self):
        fake_boto3 = ModuleType("boto3")
        fake_boto3.client = Mock()
        school_media._r2_client.cache_clear()
        self.addCleanup(school_media._r2_client.cache_clear)

        with (
            override_settings(
                R2_ACCOUNT_ID="account",
                R2_ACCESS_KEY_ID="access",
                R2_SECRET_ACCESS_KEY="secret",
            ),
            patch.dict(sys.modules, {"boto3": fake_boto3}),
            patch("config.r2_tls.r2_ca_bundle", return_value=True),
        ):
            school_media._r2_client()

        self.assertEqual(
            fake_boto3.client.call_args.kwargs["endpoint_url"],
            "https://account.r2.cloudflarestorage.com",
        )
        self.assertEqual(
            fake_boto3.client.call_args.kwargs["aws_access_key_id"], "access"
        )
        self.assertEqual(
            fake_boto3.client.call_args.kwargs["aws_secret_access_key"], "secret"
        )

    def test_r2_client_accepts_cloudflare_environment_names(self):
        fake_boto3 = ModuleType("boto3")
        fake_boto3.client = Mock()
        school_media._r2_client.cache_clear()
        self.addCleanup(school_media._r2_client.cache_clear)

        with (
            override_settings(
                R2_ACCOUNT_ID="",
                R2_ACCESS_KEY_ID="",
                R2_SECRET_ACCESS_KEY="",
            ),
            patch.dict(
                os.environ,
                {
                    "CLOUDFLARE_R2_ACCOUNT_ID": "legacy-account",
                    "CLOUDFLARE_R2_ACCESS_KEY_ID": "legacy-access",
                    "CLOUDFLARE_R2_SECRET_ACCESS_KEY": "legacy-secret",
                },
            ),
            patch.dict(sys.modules, {"boto3": fake_boto3}),
            patch("config.r2_tls.r2_ca_bundle", return_value=True),
        ):
            school_media._r2_client()

        self.assertEqual(
            fake_boto3.client.call_args.kwargs["endpoint_url"],
            "https://legacy-account.r2.cloudflarestorage.com",
        )
        self.assertEqual(
            fake_boto3.client.call_args.kwargs["aws_access_key_id"], "legacy-access"
        )
        self.assertEqual(
            fake_boto3.client.call_args.kwargs["aws_secret_access_key"],
            "legacy-secret",
        )

    def _assert_media_bucket(self, r2_client, view, filename, bucket, key_prefix):
        client = r2_client.return_value
        client.reset_mock()
        client.get_object.return_value = {
            "Body": BytesIO(b"image"),
            "ContentType": "image/webp",
        }

        response = view(
            self.request_factory.get(f"/media/{key_prefix}/{filename}"),
            filename,
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.content, b"image")
        client.get_object.assert_called_once_with(
            Bucket=bucket, Key=f"{key_prefix}/{filename}"
        )
