"""Optimize school images the same way the photo manager does."""

from io import BytesIO

from PIL import Image, ImageChops, ImageOps
from django.conf import settings
from django.core.exceptions import ValidationError

MAX_IMAGE_BYTES = 15 * 1024 * 1024
MAX_IMAGE_PIXELS = 40_000_000
MAX_IMAGE_SIZE = 1600
WEBP_QUALITY = 80
WATERMARK_PATH = settings.BASE_DIR / "assets" / "branding" / "admissionteam-logo.png"


class ImagePixelLimitError(ValidationError):
    pass


class ImageProcessingError(ValidationError):
    pass


def optimize_school_image(image_bytes, *, add_watermark, watermark_opacity=0.30):
    if not 0 <= watermark_opacity <= 1:
        raise ValidationError("Watermark opacity must be between 0 and 1.")
    if len(image_bytes) > MAX_IMAGE_BYTES:
        raise ValidationError("The image exceeds the 15 MB limit.")
    try:
        with BytesIO(image_bytes) as source:
            with Image.open(source) as opened:
                if opened.width * opened.height > MAX_IMAGE_PIXELS:
                    if opened.format != "JPEG":
                        raise ImagePixelLimitError(
                            "The image exceeds the 40-megapixel limit."
                        )
                    opened.draft("RGB", (MAX_IMAGE_SIZE, MAX_IMAGE_SIZE))
                    if opened.width * opened.height > MAX_IMAGE_PIXELS:
                        raise ImagePixelLimitError(
                            "The image exceeds the 40-megapixel limit after JPEG reduction."
                        )
                image = ImageOps.exif_transpose(opened)
                if image.mode not in ("RGB", "RGBA"):
                    image = image.convert("RGBA" if "transparency" in image.info else "RGB")
                image.thumbnail((MAX_IMAGE_SIZE, MAX_IMAGE_SIZE), Image.Resampling.LANCZOS)

        if add_watermark:
            if not WATERMARK_PATH.is_file():
                raise ValidationError(f"Watermark asset is missing: {WATERMARK_PATH}")
            with Image.open(WATERMARK_PATH) as opened_watermark:
                original_mode = opened_watermark.mode
                watermark = opened_watermark.convert("RGBA")
                if original_mode == "RGB":
                    red, green, blue = watermark.convert("RGB").split()
                    corners = [
                        watermark.getpixel(point)[:3]
                        for point in (
                            (0, 0),
                            (watermark.width - 1, 0),
                            (0, watermark.height - 1),
                            (watermark.width - 1, watermark.height - 1),
                        )
                    ]
                    background = tuple(
                        sorted(pixel[channel] for pixel in corners)[len(corners) // 2]
                        for channel in range(3)
                    )
                    differences = [
                        ImageChops.difference(channel, Image.new("L", watermark.size, color))
                        for channel, color in zip((red, green, blue), background)
                    ]
                    distance = ImageChops.lighter(
                        ImageChops.lighter(differences[0], differences[1]),
                        differences[2],
                    )
                    watermark.putalpha(distance.point(lambda value: max(0, min(255, round((value - 12) * 255 / 48)))))
            scale = min(
                image.width * 0.30 / watermark.width,
                image.height * 0.30 / watermark.height,
            )
            watermark_size = (
                max(1, round(watermark.width * scale)),
                max(1, round(watermark.height * scale)),
            )
            watermark = watermark.resize(watermark_size, Image.Resampling.LANCZOS)
            alpha = watermark.getchannel("A")
            watermark.putalpha(alpha.point(lambda value: round(value * watermark_opacity)))
            position = (
                (image.width - watermark.width) // 2,
                (image.height - watermark.height) // 2,
            )
            base = image.convert("RGBA")
            base.alpha_composite(watermark, position)
            image = base

        output = BytesIO()
        image.save(output, format="WEBP", quality=WEBP_QUALITY, method=6)
        return output.getvalue()
    except ValidationError:
        raise
    except Image.DecompressionBombError as exc:
        raise ImagePixelLimitError(
            "The image exceeds Pillow's decompression-bomb limit."
        ) from exc
    except (OSError, ValueError) as exc:
        raise ImageProcessingError(f"Could not process this image: {exc}") from exc
