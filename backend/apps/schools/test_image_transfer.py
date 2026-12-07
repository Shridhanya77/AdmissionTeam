from io import BytesIO
from uuid import uuid4
from unittest.mock import patch

from botocore.exceptions import ClientError
from django.test import SimpleTestCase, override_settings
from PIL import Image

from apps.schools.management.commands.utils.image_transfer import (
    process_image_and_upload,
    upload_college_media,
    upload_school_media,
)


class SchoolImageTransferTests(SimpleTestCase):
    @override_settings(
        R2_ACCOUNT_ID="account",
        R2_ACCESS_KEY_ID="access",
        R2_SECRET_ACCESS_KEY="secret",
        R2_BUCKET_NAME="school-images",
    )
    @patch("apps.schools.management.commands.utils.image_transfer._r2_client")
    def test_logo_upload_uses_a_stable_school_media_key_without_watermark(self, r2_client):
        source = BytesIO()
        Image.new("RGBA", (40, 30), (10, 20, 30, 128)).save(source, format="PNG")
        source_bytes = source.getvalue()
        school_id = uuid4()

        with patch(
            "apps.schools.management.commands.utils.image_transfer.rewrite_school_media_url",
            return_value="https://media.example/schools/logo.png",
        ) as rewrite:
            result = process_image_and_upload(source_bytes, "logo", school_id)

        self.assertEqual(result, "https://media.example/schools/logo.png")
        call = r2_client.return_value.put_object.call_args.kwargs
        self.assertEqual(call["Bucket"], "school-images")
        self.assertTrue(call["Key"].startswith(f"schools/{school_id}-logo-"))
        self.assertEqual(call["ContentType"], "image/png")
        self.assertEqual(call["Body"][:8], b"\x89PNG\r\n\x1a\n")
        rewrite.assert_called_once()

    def test_photo_transfer_is_refused_without_clean_image_review(self):
        with self.assertRaisesRegex(ValueError, "photos require review"):
            process_image_and_upload(b"image-bytes", "cover", uuid4())

    @override_settings(
        R2_ACCOUNT_ID="account",
        R2_ACCESS_KEY_ID="access",
        R2_SECRET_ACCESS_KEY="secret",
        R2_BUCKET_NAME="school-images",
        R2_COLLEGE_BUCKET_NAME="college-images",
    )
    @patch("apps.schools.management.commands.utils.image_transfer._r2_client")
    def test_school_media_upload_uses_school_bucket_for_check_and_write(self, r2_client):
        r2_client.return_value.head_object.side_effect = ClientError(
            {"Error": {"Code": "NoSuchKey"}}, "HeadObject"
        )

        with patch(
            "apps.schools.management.commands.utils.image_transfer.rewrite_school_media_url",
            return_value="/media/schools/school.webp",
        ):
            result = upload_school_media(
                b"school-image", "school.webp", skip_existing=True
            )

        self.assertEqual(result, "/media/schools/school.webp")
        r2_client.return_value.head_object.assert_called_once_with(
            Bucket="school-images", Key="schools/school.webp"
        )
        self.assertEqual(
            r2_client.return_value.put_object.call_args.kwargs["Bucket"],
            "school-images",
        )

    @override_settings(
        R2_ACCOUNT_ID="account",
        R2_ACCESS_KEY_ID="access",
        R2_SECRET_ACCESS_KEY="secret",
        R2_BUCKET_NAME="school-images",
        R2_COLLEGE_BUCKET_NAME="college-images",
    )
    @patch("apps.schools.management.commands.utils.image_transfer._r2_client")
    def test_college_media_upload_uses_college_bucket_for_check_and_write(self, r2_client):
        r2_client.return_value.head_object.side_effect = ClientError(
            {"Error": {"Code": "NoSuchKey"}}, "HeadObject"
        )

        with patch(
            "apps.schools.management.commands.utils.image_transfer.rewrite_school_media_url",
            return_value="/media/colleges/college.webp",
        ):
            result = upload_college_media(
                b"college-image", "college.webp", skip_existing=True
            )

        self.assertEqual(result, "/media/colleges/college.webp")
        r2_client.return_value.head_object.assert_called_once_with(
            Bucket="college-images", Key="colleges/college.webp"
        )
        self.assertEqual(
            r2_client.return_value.put_object.call_args.kwargs["Bucket"],
            "college-images",
        )

    @override_settings(
        R2_ACCOUNT_ID="account",
        R2_ACCESS_KEY_ID="access",
        R2_SECRET_ACCESS_KEY="secret",
        R2_BUCKET_NAME="school-images",
        R2_COLLEGE_BUCKET_NAME="",
    )
    @patch("apps.schools.management.commands.utils.image_transfer._r2_client")
    def test_missing_college_bucket_does_not_block_school_upload(self, r2_client):
        with patch(
            "apps.schools.management.commands.utils.image_transfer.rewrite_school_media_url",
            return_value="/media/schools/school.webp",
        ):
            upload_school_media(b"school-image", "school.webp")

        with self.assertRaisesRegex(RuntimeError, "not configured"):
            upload_college_media(b"college-image", "college.webp")

        r2_client.return_value.put_object.assert_called_once()
