"""Stream optimized school files from Cloudflare R2."""

from __future__ import annotations

import os
import re
from functools import lru_cache
from urllib.parse import urlparse

from pathlib import Path

from django.conf import settings
from django.http import Http404, HttpResponse, HttpResponseRedirect
from django.views.decorators.http import require_http_methods

SAFE_FILENAME = re.compile(
    r"^[A-Za-z0-9._-]+\.(webp|jpg|jpeg|png|gif|avif)$",
    re.IGNORECASE,
)

# These hostnames do not currently serve R2 objects. Redirecting to them
# produces a 404 loop (Apache PHP on www, missing media DNS).
_UNUSABLE_PUBLIC_HOSTS = {
    "boardingedu.com",
    "www.boardingedu.com",
    "media.boardingedu.com",
    "media.boardingeu.com",
}


def school_media_filename(value: str | None) -> str:
    raw = (value or "").strip()
    if not raw:
        return ""
    path = urlparse(raw, scheme="http").path if "://" in raw or raw.startswith("/") else raw
    filename = path.rstrip("/").split("/")[-1]
    return filename if SAFE_FILENAME.match(filename) else ""


def _media_route_prefix(path: str) -> str:
    """Return URL prefix for school or college media."""
    lower = f"{path}/".lower()
    if "/media/colleges/" in lower or "/colleges/" in lower:
        return "/media/colleges"
    if "/media/day-schools/" in lower or "/schools/day-schools/" in lower:
        return "/media/day-schools"
    return "/media/schools"


def _r2_object_keys(filename: str, path: str) -> list[str]:
    keys: list[str] = []
    lower_path = f"{path}/".lower()
    if "/media/colleges/" in lower_path:
        keys.append(f"colleges/{filename}")
    elif "/media/day-schools/" in lower_path:
        keys.append(f"schools/day-schools/{filename}")
    else:
        keys.append(f"schools/{filename}")
    if filename not in keys:
        keys.append(filename)
    return keys


def _local_media_file(filename: str, path: str) -> Path | None:
    explicit = (os.getenv("LOCAL_DAY_SCHOOL_MEDIA_DIR") or "").strip()
    default_day = Path(__file__).resolve().parents[2].parent / "DataScrapping" / "dayedu_media" / "day-schools"
    default_boarding = Path(__file__).resolve().parents[2].parent / "DataScrapping" / "boardingedu_media" / "schools"
    if "/media/day-schools/" in f"{path}/".lower():
        for root in (explicit, str(default_day)):
            if not root:
                continue
            candidate = Path(root) / filename
            if candidate.is_file():
                return candidate
    else:
        boarding_dir = (os.getenv("LOCAL_SCHOOL_MEDIA_DIR") or "").strip() or str(default_boarding)
        candidate = Path(boarding_dir) / filename
        if candidate.is_file():
            return candidate
    return None


def rewrite_school_media_url(value: str | None, request=None) -> str:
    """Point stored school-media URLs at the live Cloudflare public host.

    Falls back to this API's own /media/schools/ or /media/day-schools/ proxy.
    """
    raw = (value or "").strip()
    if not raw:
        return ""
    filename = school_media_filename(raw)
    if not filename:
        return raw
    parsed = urlparse(raw, scheme="http")
    host = (parsed.hostname or "").lower()
    path = parsed.path or raw
    # Full R2 public URLs in the DB are already correct — do not strip day-schools path.
    if (host.endswith(".r2.dev") or host.endswith(".r2.cloudflarestorage.com")) and filename:
        return raw
    route = _media_route_prefix(path)
    is_proxy = (
        "/media/schools/" in f"{path}/"
        or "/media/day-schools/" in f"{path}/"
        or host.endswith(".r2.cloudflarestorage.com")
        or host.endswith(".r2.dev")
        or host in _UNUSABLE_PUBLIC_HOSTS
    )
    if not is_proxy:
        return raw
    if route == "/media/colleges":
        public_url = _public_college_media_url(filename)
        if public_url:
            return public_url
        relative = f"{route}/{filename}"
        return request.build_absolute_uri(relative) if request is not None else relative
    if route == "/media/day-schools":
        day_base = (os.getenv("BOARDINGEDU_DAY_MEDIA_BASE") or "").strip().rstrip("/")
        if day_base and "://" in day_base and urlparse(day_base).hostname not in _UNUSABLE_PUBLIC_HOSTS:
            return f"{day_base}/{filename}"
    else:
        public_url = _public_media_url(filename)
        if public_url:
            return public_url
    relative = f"{route}/{filename}"
    if request is not None:
        return request.build_absolute_uri(relative)
    return relative


def _public_college_media_url(filename: str) -> str:
    base = (
        os.getenv("R2_COLLEGE_MEDIA_BASE")
        or os.getenv("CLOUDFLARE_R2_PUBLIC_BASE")
        or os.getenv("R2_PUBLIC_DOMAIN")
        or ""
    ).strip().rstrip("/")
    if not base:
        return ""
    if "://" not in base:
        base = f"https://{base}"
    host = (urlparse(base).hostname or "").lower()
    if host in _UNUSABLE_PUBLIC_HOSTS:
        return ""
    base = re.sub(r"/(?:schools|colleges)$", "", base, flags=re.IGNORECASE)
    return f"{base}/colleges/{filename}"


def _public_media_base() -> str:
    """Public base for school objects, always ending in /schools.

    Prefers the explicit media base, then the bare public domain. Returns an
    empty string when the host is known to be unusable (legacy PHP hosts).
    """
    base = (
        os.getenv("CLOUDFLARE_R2_PUBLIC_BASE")
        or os.getenv("R2_SCHOOL_MEDIA_BASE")
        or ""
    ).strip().rstrip("/")
    if not base:
        domain = (os.getenv("R2_PUBLIC_DOMAIN") or "").strip()
        if domain:
            base = domain if "://" in domain else f"https://{domain}"
    if not base:
        return ""
    if "://" not in base:
        base = f"https://{base}"
    host = (urlparse(base).hostname or "").lower()
    if host in _UNUSABLE_PUBLIC_HOSTS:
        return ""
    if not base.endswith("/schools"):
        base = f"{base}/schools"
    return base


def _public_media_url(filename: str) -> str:
    base = _public_media_base()
    return f"{base}/{filename}" if base and filename else ""


def _photo_url_text(photo) -> str:
    if photo is None:
        return ""
    if isinstance(photo, dict):
        return f"{photo.get('photo_url') or ''} {photo.get('caption') or ''} {photo.get('category') or ''}"
    return f"{getattr(photo, 'photo_url', '')} {getattr(photo, 'caption', '')} {getattr(photo, 'category', '')}"


def is_logo_school_media(value: str) -> bool:
    text = value.lower()
    return "logo" in text or "watermark" in text


def _is_cover_media(value: str) -> bool:
    text = value.lower()
    return (not is_logo_school_media(text)) and (
        "-cover." in text
        or "/cover." in text
        or "cover.webp" in text
        or " cover" in f" {text}"
        or value.strip().upper().endswith("COVER")
        or "category': 'cover" in text
    )


def cover_image_url_for_school(school) -> str:
    """Prefer the configured cover URL, then cover-marked photos, then a fallback."""
    photos = list(getattr(school, "active_photos", None) or [])
    if not photos:
        manager = getattr(school, "photos", None)
        if manager is not None:
            photos = list(manager.filter(status=True).order_by("sort_order", "created_at"))

    image = (getattr(school, "school_image_url", None) or "").strip()
    if image and not is_logo_school_media(image):
        return image

    for photo in photos:
        blob = _photo_url_text(photo)
        url = (photo.get("photo_url") if isinstance(photo, dict) else getattr(photo, "photo_url", "")) or ""
        if url and _is_cover_media(blob):
            return url

    for photo in photos:
        blob = _photo_url_text(photo)
        url = (photo.get("photo_url") if isinstance(photo, dict) else getattr(photo, "photo_url", "")) or ""
        if url and not is_logo_school_media(blob):
            return url
    return image


MEDIA_URL_KEYS = (
    "school_logo_url",
    "school_image_url",
    "photo_url",
    "thumbnail_url",
    "icon_url",
)


class SchoolMediaUrlMixin:
    def to_representation(self, instance):
        data = super().to_representation(instance)
        request = self.context.get("request")
        for key in MEDIA_URL_KEYS:
            if key in data and data[key]:
                data[key] = rewrite_school_media_url(data[key], request)
        return data


@lru_cache(maxsize=1)
def _r2_client():
    try:
        import boto3
    except ImportError:
        return None

    account_id = (
        os.getenv("CLOUDFLARE_R2_ACCOUNT_ID")
        or os.getenv("R2_ACCOUNT_ID")
        or getattr(settings, "R2_ACCOUNT_ID", "")
    ).strip()
    access_key = (
        os.getenv("CLOUDFLARE_R2_ACCESS_KEY_ID")
        or os.getenv("R2_ACCESS_KEY_ID")
        or getattr(settings, "R2_ACCESS_KEY_ID", "")
    ).strip()
    secret_key = (
        os.getenv("CLOUDFLARE_R2_SECRET_ACCESS_KEY")
        or os.getenv("R2_SECRET_ACCESS_KEY")
        or getattr(settings, "R2_SECRET_ACCESS_KEY", "")
    ).strip()
    if not (account_id and access_key and secret_key):
        return None

    from config.r2_tls import r2_ca_bundle

    return boto3.client(
        "s3",
        endpoint_url=f"https://{account_id}.r2.cloudflarestorage.com",
        aws_access_key_id=access_key,
        aws_secret_access_key=secret_key,
        region_name="auto",
        verify=r2_ca_bundle(),
    )


def _r2_bucket() -> str:
    return (
        os.getenv("CLOUDFLARE_R2_BUCKET")
        or os.getenv("R2_BUCKET_NAME")
        or getattr(settings, "R2_BUCKET_NAME", "")
        or "school-images"
    ).strip()


def _r2_college_bucket() -> str:
    return (
        os.getenv("CLOUDFLARE_R2_COLLEGE_BUCKET")
        or os.getenv("R2_COLLEGE_BUCKET_NAME")
        or getattr(settings, "R2_COLLEGE_BUCKET_NAME", "")
    ).strip()


@require_http_methods(["GET", "HEAD"])
def serve_school_media(request, filename: str, *, media_kind: str = "schools"):
    filename = filename.strip().rstrip("/")
    if not SAFE_FILENAME.match(filename):
        raise Http404("Invalid media name")

    if media_kind == "colleges":
        path_hint = "/media/colleges/"
        public_url = _public_college_media_url(filename)
    elif media_kind == "day-schools":
        path_hint = "/media/day-schools/"
        public_url = _public_media_url(filename)
    else:
        path_hint = "/media/schools/"
        public_url = _public_media_url(filename)
    client = _r2_client()
    bucket = _r2_college_bucket() if media_kind == "colleges" else _r2_bucket()
    if client is None or not bucket:
        local = _local_media_file(filename, path_hint)
        if local:
            data = local.read_bytes()
            response = HttpResponse(data, content_type="image/webp")
            response["Cache-Control"] = "public, max-age=86400"
            return response
        if public_url:
            return HttpResponseRedirect(public_url)
        raise Http404("R2 is not configured")

    from botocore.exceptions import ClientError

    last_error: Exception | None = None
    for key in _r2_object_keys(filename, path_hint):
        try:
            if request.method == "HEAD":
                obj = client.head_object(Bucket=bucket, Key=key)
                response = HttpResponse(status=200, content_type=obj.get("ContentType") or "image/webp")
            else:
                obj = client.get_object(Bucket=bucket, Key=key)
                response = HttpResponse(
                    obj["Body"].read(),
                    content_type=obj.get("ContentType") or "image/webp",
                )
            response["Cache-Control"] = "public, max-age=31536000, immutable"
            response["Access-Control-Allow-Origin"] = "*"
            return response
        except Exception as exc:
            last_error = exc
            if isinstance(exc, ClientError) and exc.response.get("Error", {}).get("Code") in {
                "NoSuchKey",
                "404",
                "NotFound",
            }:
                continue
            if public_url:
                return HttpResponseRedirect(public_url)
            raise Http404("Media unavailable") from exc

    local = _local_media_file(filename, path_hint)
    if local:
        data = local.read_bytes()
        response = HttpResponse(data, content_type="image/webp")
        response["Cache-Control"] = "public, max-age=86400"
        return response
    if public_url:
        return HttpResponseRedirect(public_url)
    raise Http404("Not found") from last_error


def serve_day_school_media(request, filename: str):
    return serve_school_media(request, filename, media_kind="day-schools")


def serve_college_media(request, filename: str):
    return serve_school_media(request, filename, media_kind="colleges")
