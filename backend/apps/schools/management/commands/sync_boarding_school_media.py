import csv
import json
import re
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from urllib.parse import urlparse

import boto3
from botocore.exceptions import BotoCoreError, ClientError
from botocore.config import Config
from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils.text import slugify

from apps.schools.models import School, SchoolPhoto
from apps.search.signals import defer_school_search_indexing
from config.r2_tls import r2_ca_bundle
from config.school_media import rewrite_school_media_url

SOURCE_NAME = "BOARDINGEDU"
MAX_GALLERY_PHOTOS = 6
SAFE_WEBP_FILENAME = re.compile(r"^[A-Za-z0-9._-]+\.webp$", re.IGNORECASE)


def _normalized(value):
    return re.sub(r"[^a-z0-9]+", " ", (value or "").lower()).strip()


def _school_key(name, state_slug, city_slug):
    return (
        _normalized(name),
        slugify(state_slug or ""),
        slugify(city_slug or ""),
    )


def _image_filename(url):
    filename = Path(urlparse((url or "").strip()).path).name
    return filename if SAFE_WEBP_FILENAME.fullmatch(filename) else ""


def _read_csv(path):
    try:
        with path.open(encoding="utf-8", newline="") as handle:
            return list(csv.DictReader(handle))
    except OSError as exc:
        raise CommandError(f"Could not read import file {path}: {exc}") from exc


class Command(BaseCommand):
    help = (
        "Upload processed BoardingEdu school images to this project's R2 bucket "
        "and attach their URLs to matching imported boarding schools."
    )

    def add_arguments(self, parser):
        parser.add_argument(
            "--import-dir",
            type=Path,
            default=(
                settings.BASE_DIR.parent.parent
                / "DataScrapping"
                / "boardingedu_import_ready"
            ),
        )
        parser.add_argument(
            "--media-dir",
            type=Path,
            default=(
                settings.BASE_DIR.parent.parent
                / "DataScrapping"
                / "boardingedu_media"
                / "schools"
            ),
        )
        parser.add_argument("--dry-run", action="store_true")
        parser.add_argument("--limit", type=int)

    def _plan(self, import_dir, media_dir, limit):
        if not media_dir.is_dir():
            raise CommandError(f"Processed boarding-school image directory not found: {media_dir}")
        schools_path = import_dir / "schools.csv"
        photos_path = import_dir / "school_photos.csv"
        for path in (schools_path, photos_path):
            if not path.is_file():
                raise CommandError(f"Required import file not found: {path}")

        source_schools = _read_csv(schools_path)
        source_photos = _read_csv(photos_path)
        photos_by_code = defaultdict(list)
        for photo_row in source_photos:
            code = (photo_row.get("school_code") or "").strip()
            if code:
                photos_by_code[code].append(photo_row)
        if source_schools and not {
            "school_name", "state_slug", "city_slug", "school_code",
            "school_logo_url", "school_image_url",
        }.issubset(source_schools[0]):
            raise CommandError(f"{schools_path} does not have the expected school columns.")
        if source_photos and not {
            "school_code", "photo_url", "caption", "alt_text", "category", "sort_order",
        }.issubset(source_photos[0]):
            raise CommandError(f"{photos_path} does not have the expected photo columns.")

        destination_schools = list(
            School.objects.filter(
                official_id_scheme=SOURCE_NAME,
                institution_category=School.CATEGORY_BOARDING_SCHOOL,
            ).select_related("state", "city")
        )
        schools_by_key = defaultdict(list)
        for school in destination_schools:
            schools_by_key[
                _school_key(school.school_name, school.state.slug, school.city.slug)
            ].append(school)

        school_map = {}
        ambiguous_codes = set()
        for row in source_schools:
            code = (row.get("school_code") or "").strip()
            matches = schools_by_key.get(
                _school_key(row.get("school_name"), row.get("state_slug"), row.get("city_slug")),
                [],
            )
            if not code or len(matches) != 1:
                if code and len(matches) > 1:
                    ambiguous_codes.add(code)
                continue
            if code in school_map:
                ambiguous_codes.add(code)
                school_map.pop(code, None)
                continue
            school_map[code] = (row, matches[0])

        for code in ambiguous_codes:
            school_map.pop(code, None)
        if limit is not None:
            school_map = dict(list(school_map.items())[:limit])

        references = []
        photo_counts = defaultdict(int)
        seen_photos = defaultdict(set)
        for code, (school_row, school) in school_map.items():
            for field in ("school_logo_url", "school_image_url"):
                filename = _image_filename(school_row.get(field))
                if filename:
                    references.append((filename, "school"))

            for row in photos_by_code.get(code, []):
                filename = _image_filename(row.get("photo_url"))
                if not filename:
                    continue
                if filename in {
                    _image_filename(school_row.get("school_logo_url")),
                    _image_filename(school_row.get("school_image_url")),
                }:
                    continue
                if filename in seen_photos[code] or photo_counts[code] >= MAX_GALLERY_PHOTOS:
                    continue
                seen_photos[code].add(filename)
                photo_counts[code] += 1
                references.append((filename, "photo"))

        files = {}
        missing = []
        for filename, _kind in references:
            path = media_dir / filename
            if not path.is_file():
                missing.append(filename)
            else:
                files[filename] = path
        if missing:
            raise CommandError(
                f"{len(set(missing))} referenced processed images are missing from {media_dir}; "
                f"examples: {', '.join(sorted(set(missing))[:10])}"
            )

        return {
            "source_school_rows": len(source_schools),
            "matched": school_map,
            "ambiguous_codes": ambiguous_codes,
            "files": files,
            "photos": source_photos,
            "photos_by_code": photos_by_code,
            "photo_counts": photo_counts,
        }

    def _r2_client(self):
        if not all(
            (
                settings.R2_ACCOUNT_ID,
                settings.R2_ACCESS_KEY_ID,
                settings.R2_SECRET_ACCESS_KEY,
                settings.R2_BUCKET_NAME,
            )
        ):
            raise CommandError("Destination Cloudflare R2 credentials and bucket are required.")
        return boto3.client(
            "s3",
            endpoint_url=f"https://{settings.R2_ACCOUNT_ID}.r2.cloudflarestorage.com",
            aws_access_key_id=settings.R2_ACCESS_KEY_ID,
            aws_secret_access_key=settings.R2_SECRET_ACCESS_KEY,
            region_name="auto",
            verify=r2_ca_bundle(),
            config=Config(
                connect_timeout=15,
                read_timeout=60,
                max_pool_connections=12,
                retries={"max_attempts": 5, "mode": "standard"},
            ),
        )

    def _upload(self, files):
        client = self._r2_client()
        try:
            existing = {
                item["Key"]
                for page in client.get_paginator("list_objects_v2").paginate(
                    Bucket=settings.R2_BUCKET_NAME,
                    Prefix="schools/",
                )
                for item in page.get("Contents", [])
            }
        except (BotoCoreError, ClientError) as exc:
            raise CommandError(f"Could not list destination school media in R2: {exc}") from exc

        pending = []
        for filename, path in sorted(files.items()):
            key = f"schools/{filename}"
            if key in existing:
                continue
            pending.append((filename, path, key))

        def upload(item):
            filename, path, key = item
            try:
                client.put_object(
                    Bucket=settings.R2_BUCKET_NAME,
                    Key=key,
                    Body=path.read_bytes(),
                    ContentType="image/webp",
                    CacheControl="public, max-age=31536000, immutable",
                )
            except (BotoCoreError, ClientError, OSError, ValueError) as exc:
                raise CommandError(f"Could not upload {key} to destination R2: {exc}") from exc
            return filename

        uploaded = 0
        with ThreadPoolExecutor(max_workers=8) as executor:
            futures = [executor.submit(upload, item) for item in pending]
            for future in as_completed(futures):
                future.result()
                uploaded += 1
                if uploaded % 100 == 0 or uploaded == len(pending):
                    self.stdout.write(f"Uploaded {uploaded}/{len(pending)} new images...")
                    self.stdout.flush()
        skipped = len(files) - len(pending)
        return uploaded, skipped

    def _attach_urls(self, plan):
        matched = plan["matched"]
        public_urls = {}
        for filename in plan["files"]:
            url = rewrite_school_media_url(f"/media/schools/{filename}")
            if not urlparse(url).scheme or not urlparse(url).netloc:
                raise CommandError(
                    "Configure CLOUDFLARE_R2_PUBLIC_BASE or R2_SCHOOL_MEDIA_BASE "
                    "before attaching public image URLs."
                )
            public_urls[filename] = url

        schools_changed = logos_set = covers_set = photos_created = photos_updated = 0
        with defer_school_search_indexing(), transaction.atomic():
            school_updates = []
            school_ids = [school.pk for _row, school in matched.values()]
            existing_photos = {
                (photo.school_id, _image_filename(photo.photo_url)): photo
                for photo in SchoolPhoto.objects.filter(school_id__in=school_ids)
            }
            photo_creates = []
            photo_updates = []
            allowed_categories = dict(SchoolPhoto.CATEGORY_CHOICES)

            for code, (row, school) in matched.items():
                changed_fields = []
                logo_filename = _image_filename(row.get("school_logo_url"))
                cover_filename = _image_filename(row.get("school_image_url"))
                if logo_filename and school.school_logo_url != public_urls[logo_filename]:
                    school.school_logo_url = public_urls[logo_filename]
                    changed_fields.append("school_logo_url")
                    logos_set += 1
                if cover_filename and school.school_image_url != public_urls[cover_filename]:
                    school.school_image_url = public_urls[cover_filename]
                    changed_fields.append("school_image_url")
                    covers_set += 1
                if changed_fields:
                    school.save(update_fields=changed_fields + ["updated_at"])
                    schools_changed += 1

                seen = set()
                count = 0
                for photo_row in plan["photos_by_code"].get(code, []):
                    filename = _image_filename(photo_row.get("photo_url"))
                    if not filename or filename in {
                        logo_filename,
                        cover_filename,
                    } or filename in seen or count >= MAX_GALLERY_PHOTOS:
                        continue
                    seen.add(filename)
                    count += 1
                    url = public_urls[filename]
                    existing = existing_photos.get((school.pk, filename))
                    if existing:
                        if existing.photo_url != url:
                            existing.photo_url = url
                            photo_updates.append(existing)
                            photos_updated += 1
                        continue
                    category = photo_row.get("category") or "OTHER"
                    photo_creates.append(
                        SchoolPhoto(
                            school=school,
                            photo_url=url,
                            caption=(photo_row.get("caption") or "")[:200],
                            alt_text=(photo_row.get("alt_text") or "")[:250],
                            category=category if category in allowed_categories else "OTHER",
                            sort_order=int(photo_row.get("sort_order") or 0),
                            status=True,
                        )
                    )
                    photos_created += 1

            if photo_updates:
                SchoolPhoto.objects.bulk_update(photo_updates, ["photo_url"], batch_size=500)
            if photo_creates:
                SchoolPhoto.objects.bulk_create(photo_creates, batch_size=500)

        return schools_changed, logos_set, covers_set, photos_created, photos_updated

    def handle(self, *args, **options):
        limit = options["limit"]
        if limit is not None and limit <= 0:
            raise CommandError("--limit must be a positive integer.")

        plan = self._plan(options["import_dir"], options["media_dir"], limit)
        total_bytes = sum(path.stat().st_size for path in plan["files"].values())
        report = {
            "source_school_rows": plan["source_school_rows"],
            "matched_existing_boarding_schools": len(plan["matched"]),
            "unmatched_or_ambiguous_source_schools": (
                plan["source_school_rows"] - len(plan["matched"])
            ),
            "ambiguous_school_codes": len(plan["ambiguous_codes"]),
            "gallery_photos_selected": sum(plan["photo_counts"].values()),
            "unique_image_files": len(plan["files"]),
            "image_bytes": total_bytes,
            "destination_bucket": settings.R2_BUCKET_NAME,
            "destination_prefix": "schools/",
            "dry_run": bool(options["dry_run"]),
        }
        if options["dry_run"]:
            self.stdout.write(json.dumps(report, indent=2))
            return

        self.stdout.write(
            f"Uploading {len(plan['files'])} boarding-school images to "
            f"{settings.R2_BUCKET_NAME}/schools/..."
        )
        self.stdout.flush()
        uploaded, skipped = self._upload(plan["files"])
        (
            schools_changed,
            logos_set,
            covers_set,
            photos_created,
            photos_updated,
        ) = self._attach_urls(plan)
        report.update(
            {
                "uploaded_files": uploaded,
                "already_present_files": skipped,
                "schools_updated": schools_changed,
                "logos_attached": logos_set,
                "covers_attached": covers_set,
                "gallery_photos_created": photos_created,
                "gallery_photo_urls_updated": photos_updated,
                "dry_run": False,
            }
        )
        self.stdout.write(json.dumps(report, indent=2))
