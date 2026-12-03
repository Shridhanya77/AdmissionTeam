from io import BytesIO
from uuid import uuid4
from unittest.mock import patch

from django.test import SimpleTestCase, override_settings
from PIL import Image

from apps.schools.management.commands.utils.image_transfer import process_image_and_upload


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
