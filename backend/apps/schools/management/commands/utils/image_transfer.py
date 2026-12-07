import hashlib
from functools import lru_cache
from io import BytesIO
from uuid import UUID

import boto3
from botocore.exceptions import BotoCoreError, ClientError
from PIL import Image, ImageOps
from django.conf import settings

from config.r2_tls import r2_ca_bundle
from config.school_media import rewrite_school_media_url

MAX_IMAGE_BYTES = 15 * 1024 * 1024
MAX_IMAGE_PIXELS = 40_000_000
MAX_IMAGE_SIZE = 2000


def process_image_and_upload(
    image_bytes: bytes,
    asset_type: str,
    school_id: UUID,
) -> str:
    if asset_type != "logo":
        raise ValueError("Only logos are copied automatically; school photos require review.")
    if len(image_bytes) > MAX_IMAGE_BYTES:
        raise ValueError("The source logo exceeds the 15 MB limit.")

    with BytesIO(image_bytes) as source:
        with Image.open(source) as opened:
            if opened.width * opened.height > MAX_IMAGE_PIXELS:
                raise ValueError("The source logo exceeds the 40-megapixel limit.")
            image = ImageOps.exif_transpose(opened)
            image.thumbnail((MAX_IMAGE_SIZE, MAX_IMAGE_SIZE), Image.Resampling.LANCZOS)
            has_alpha = image.mode in {"RGBA", "LA"} or "transparency" in image.info
            image = image.convert("RGBA" if has_alpha else "RGB")

    output_format = "PNG" if has_alpha else "WEBP"
    output = BytesIO()
    save_options = {"optimize": True} if output_format == "PNG" else {
        "quality": 85,
        "method": 6,
    }
    image.save(output, format=output_format, **save_options)
    body = output.getvalue()
    suffix = "png" if output_format == "PNG" else "webp"
    content_type = "image/png" if suffix == "png" else "image/webp"
    digest = hashlib.sha256(image_bytes).hexdigest()[:20]
    filename = f"{school_id}-logo-{digest}.{suffix}"

    return upload_school_media(body, filename, content_type=content_type)


def upload_school_media(
    image_bytes: bytes,
    filename: str,
    *,
    content_type: str = "image/webp",
    skip_existing: bool = False,
) -> str:
    return _upload_media(
        image_bytes,
        filename,
        "schools",
        "/media/schools",
        settings.R2_BUCKET_NAME,
        content_type=content_type,
        skip_existing=skip_existing,
    )


def upload_college_media(
    image_bytes: bytes,
    filename: str,
    *,
    content_type: str = "image/webp",
    skip_existing: bool = False,
) -> str:
    return _upload_media(
        image_bytes,
        filename,
        "colleges",
        "/media/colleges",
        settings.R2_COLLEGE_BUCKET_NAME,
        content_type=content_type,
        skip_existing=skip_existing,
    )


def _upload_media(
    image_bytes: bytes,
    filename: str,
    namespace: str,
    route: str,
    destination_bucket: str,
    *,
    content_type: str,
    skip_existing: bool,
) -> str:
    required = (
        settings.R2_ACCOUNT_ID,
        settings.R2_ACCESS_KEY_ID,
        settings.R2_SECRET_ACCESS_KEY,
        destination_bucket,
    )
    if not all(required):
        raise RuntimeError("Destination Cloudflare R2 is not configured.")

    client = _r2_client()
    key = f"{namespace}/{filename}"
    try:
        if skip_existing:
            try:
                client.head_object(Bucket=destination_bucket, Key=key)
            except ClientError as exc:
                code = exc.response.get("Error", {}).get("Code")
                if code not in {"NoSuchKey", "404", "NotFound"}:
                    raise
                client.put_object(
                    Bucket=destination_bucket,
                    Key=key,
                    Body=image_bytes,
                    ContentType=content_type,
                    CacheControl="public, max-age=31536000, immutable",
                )
        else:
            client.put_object(
                Bucket=destination_bucket,
                Key=key,
                Body=image_bytes,
                ContentType=content_type,
                CacheControl="public, max-age=31536000, immutable",
            )
    except (BotoCoreError, ClientError, ValueError) as exc:
        raise RuntimeError(f"Could not upload {namespace} media to R2: {exc}") from exc
    return rewrite_school_media_url(f"{route}/{filename}")


@lru_cache(maxsize=1)
def _r2_client():
    return boto3.client(
        "s3",
        endpoint_url=f"https://{settings.R2_ACCOUNT_ID}.r2.cloudflarestorage.com",
        aws_access_key_id=settings.R2_ACCESS_KEY_ID,
        aws_secret_access_key=settings.R2_SECRET_ACCESS_KEY,
        region_name="auto",
        verify=r2_ca_bundle(),
    )
