from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from django.test import SimpleTestCase
from PIL import Image

from apps.schools.images import (
    ImagePixelLimitError,
    ImageProcessingError,
    WATERMARK_PATH,
    optimize_school_image,
)


class SchoolImageOptimizerTests(SimpleTestCase):
    def test_images_over_the_pixel_limit_are_rejected_explicitly(self):
        source = BytesIO()
        Image.new("RGB", (10, 10), (0, 0, 255)).save(source, format="PNG")

        with patch("apps.schools.images.MAX_IMAGE_PIXELS", 99):
            with self.assertRaises(ImagePixelLimitError):
                optimize_school_image(source.getvalue(), add_watermark=False)

    def test_corrupt_image_data_raises_processing_error(self):
        with self.assertRaises(ImageProcessingError):
            optimize_school_image(b"not an image", add_watermark=False)

    def test_watermark_uses_available_admissionteam_asset_and_is_centered(self):
        self.assertEqual(WATERMARK_PATH.name, "admissionteam-logo.png")
        self.assertTrue(WATERMARK_PATH.is_file())

        with TemporaryDirectory() as directory:
            watermark_path = Path(directory) / "watermark.png"
            Image.new("RGBA", (10, 4), (255, 0, 0, 255)).save(watermark_path)

            source = BytesIO()
            Image.new("RGB", (100, 60), (0, 0, 255)).save(source, format="PNG")

            with patch("apps.schools.images.WATERMARK_PATH", watermark_path):
                result = optimize_school_image(source.getvalue(), add_watermark=True)

        with Image.open(BytesIO(result)) as optimized:
            image = optimized.convert("RGB")
            center = image.getpixel((50, 30))
            corner = image.getpixel((2, 2))

        self.assertGreater(center[0], corner[0] + 40)
        self.assertGreater(corner[2], center[2] + 30)
        self.assertGreater(center[0], 60)
        self.assertLess(center[0], 100)

    def test_rgb_watermark_background_is_transparent(self):
        with TemporaryDirectory() as directory:
            watermark_path = Path(directory) / "watermark.png"
            watermark = Image.new("RGB", (10, 4), (250, 248, 238))
            for x in range(3, 7):
                for y in range(1, 3):
                    watermark.putpixel((x, y), (255, 0, 0))
            watermark.save(watermark_path)

            source = BytesIO()
            Image.new("RGB", (100, 60), (0, 0, 255)).save(source, format="PNG")

            with patch("apps.schools.images.WATERMARK_PATH", watermark_path):
                result = optimize_school_image(source.getvalue(), add_watermark=True)

        with Image.open(BytesIO(result)) as optimized:
            image = optimized.convert("RGB")
            background = image.getpixel((35, 24))
            mark = image.getpixel((50, 30))

        self.assertLess(background[0], 40)
        self.assertGreater(background[2], 200)
        self.assertGreater(mark[0], background[0] + 30)

    def test_watermark_opacity_can_be_selected_per_image_role(self):
        with TemporaryDirectory() as directory:
            watermark_path = Path(directory) / "watermark.png"
            Image.new("RGBA", (10, 4), (255, 0, 0, 255)).save(watermark_path)
            source = BytesIO()
            Image.new("RGB", (100, 60), (0, 0, 255)).save(source, format="PNG")

            with patch("apps.schools.images.WATERMARK_PATH", watermark_path):
                cover = optimize_school_image(
                    source.getvalue(),
                    add_watermark=True,
                    watermark_opacity=0.20,
                )
                gallery = optimize_school_image(
                    source.getvalue(),
                    add_watermark=True,
                    watermark_opacity=0.30,
                )
                logo = optimize_school_image(source.getvalue(), add_watermark=False)

        with Image.open(BytesIO(cover)) as optimized_cover:
            cover_center = optimized_cover.convert("RGB").getpixel((50, 30))
        with Image.open(BytesIO(gallery)) as optimized_gallery:
            gallery_center = optimized_gallery.convert("RGB").getpixel((50, 30))
        with Image.open(BytesIO(logo)) as optimized_logo:
            logo_center = optimized_logo.convert("RGB").getpixel((50, 30))

        self.assertGreater(gallery_center[0], cover_center[0] + 15)
        self.assertLess(logo_center[0], 30)
        self.assertGreater(logo_center[2], 200)
