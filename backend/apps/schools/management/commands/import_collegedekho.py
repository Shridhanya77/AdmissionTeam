import csv
import hashlib
import json
import os
import re
import unicodedata
from collections import defaultdict
from datetime import date
from pathlib import Path
from urllib.parse import urlparse, urlunparse

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.db.models import Q
from django.utils.text import slugify

from apps.colleges.models import (
    CollegeDetail,
    CollegeProgram,
    CollegeProgramExam,
    CollegeProgramSpecialization,
    InstitutionAccreditation,
)
from apps.geography.models import City, Country, State
from apps.schools.models import (
    Facility,
    InstitutionFactSource,
    School,
    SchoolInstitutionCategory,
    SchoolFacility,
    SchoolPhoto,
    normalized_institution_name,
    website_host,
)
from apps.schools.images import ImagePixelLimitError, optimize_school_image
from apps.schools.management.commands.utils.image_transfer import upload_school_media


DEFAULT_DATA_DIR = (
    Path(__file__).resolve().parents[4]
    / "data_tools"
    / "collegedekho_import"
)

COLLEGE_FILES = {
    "Engineering": "collegedekho_engineering_colleges.csv",
    "Management": "collegedekho_management_colleges.csv",
}
COURSE_FILES = {
    "Engineering": "collegedekho_engineering_courses.csv",
    "Management": "collegedekho_management_courses.csv",
}
CITY_NAME_ALIASES = {
    "mangalore": "Mangaluru",
}
STATE_NAME_ALIASES = {
    "orissa": "Odisha",
    "uttaranchal": "Uttarakhand",
    "nct of delhi": "Delhi",
}
SOURCE_CATEGORIES = {
    "engineering": School.CATEGORY_ENGINEERING_COLLEGE,
    "management": School.CATEGORY_MANAGEMENT_COLLEGE,
}
DEGREE_PREFIXES = (
    ("bachelor of technology", CollegeProgram.DEGREE_BTECH),
    ("b tech", CollegeProgram.DEGREE_BTECH),
    ("btech", CollegeProgram.DEGREE_BTECH),
    ("integrated b tech", CollegeProgram.DEGREE_BTECH),
    ("be", CollegeProgram.DEGREE_BE),
    ("bachelor of engineering", CollegeProgram.DEGREE_BE),
    ("bachelor of enginering", CollegeProgram.DEGREE_BE),
    ("b e", CollegeProgram.DEGREE_BE),
    ("master of technology", CollegeProgram.DEGREE_MTECH),
    ("m tech", CollegeProgram.DEGREE_MTECH),
    ("mtech", CollegeProgram.DEGREE_MTECH),
    ("master of engineering", CollegeProgram.DEGREE_ME),
    ("me", CollegeProgram.DEGREE_ME),
    ("m e", CollegeProgram.DEGREE_ME),
    ("executive mba", CollegeProgram.DEGREE_MBA),
    ("executive master program in business administration", CollegeProgram.DEGREE_MBA),
    ("integrated mba", CollegeProgram.DEGREE_MBA),
    ("global mba", CollegeProgram.DEGREE_MBA),
    ("pgpm", CollegeProgram.DEGREE_MBA),
    ("masters in business administration", CollegeProgram.DEGREE_MBA),
    ("masters of business administration", CollegeProgram.DEGREE_MBA),
    ("post graduate in management masters in business administration", CollegeProgram.DEGREE_MBA),
    ("master of business administration", CollegeProgram.DEGREE_MBA),
    ("m b a", CollegeProgram.DEGREE_MBA),
    ("mba", CollegeProgram.DEGREE_MBA),
    ("post graduate diploma in management", CollegeProgram.DEGREE_PGDM),
    ("executive pgdm", CollegeProgram.DEGREE_PGDM),
    ("pgd", CollegeProgram.DEGREE_PGDM),
    ("pgdm", CollegeProgram.DEGREE_PGDM),
    ("integrated bba", CollegeProgram.DEGREE_BBA),
    ("gdba bba", CollegeProgram.DEGREE_BBA),
    ("bachelor of business administration", CollegeProgram.DEGREE_BBA),
    ("bba", CollegeProgram.DEGREE_BBA),
    ("bachelor of commerce", CollegeProgram.DEGREE_BCOM),
    ("b com", CollegeProgram.DEGREE_BCOM),
    ("master of commerce", CollegeProgram.DEGREE_MCOM),
    ("m com", CollegeProgram.DEGREE_MCOM),
    ("master of computer applications", CollegeProgram.DEGREE_MCA),
    ("master of computer application", CollegeProgram.DEGREE_MCA),
    ("masters in computer applications", CollegeProgram.DEGREE_MCA),
    ("m c a", CollegeProgram.DEGREE_MCA),
    ("mca", CollegeProgram.DEGREE_MCA),
    ("bachelor of computer applications", CollegeProgram.DEGREE_BCA),
    ("bca", CollegeProgram.DEGREE_BCA),
    ("ph d", CollegeProgram.DEGREE_PHD),
    ("phd", CollegeProgram.DEGREE_PHD),
    ("doctor of philosophy", CollegeProgram.DEGREE_PHD),
    ("diploma", CollegeProgram.DEGREE_DIPLOMA),
)
LEVEL_CODES = {
    "undergraduate": CollegeProgram.LEVEL_UG,
    "ug": CollegeProgram.LEVEL_UG,
    "postgraduate": CollegeProgram.LEVEL_PG,
    "pg": CollegeProgram.LEVEL_PG,
    "doctoral": CollegeProgram.LEVEL_DOCTORAL,
    "doctorate": CollegeProgram.LEVEL_DOCTORAL,
    "diploma": CollegeProgram.LEVEL_DIPLOMA,
}


def clean_text(value):
    text = unicodedata.normalize("NFKC", str(value or ""))
    return " ".join(text.replace("\ufffd", " ").split())


def normalized_label(value):
    text = clean_text(value).lower().replace("&", " and ")
    return re.sub(r"[^a-z0-9]+", " ", text).strip()


def degree_type_for(course_name, *, allow_other=False):
    label = normalized_label(course_name)
    for prefix, degree_type in DEGREE_PREFIXES:
        if label == prefix or label.startswith(prefix + " "):
            return degree_type
    if allow_other:
        return CollegeProgram.DEGREE_OTHER
    raise CommandError(f"Cannot map course degree from title: {clean_text(course_name)}")


def degree_level_for(value):
    label = clean_text(value).lower()
    if label not in LEVEL_CODES:
        raise CommandError(f"Unsupported course level: {clean_text(value)}")
    return LEVEL_CODES[label]


def parse_json_list(value, label):
    text = clean_text(value)
    if not text:
        return []
    if normalized_label(text) in {"", "na", "n a", "none", "null"} or text == "-":
        return []
    try:
        items = json.loads(text)
    except json.JSONDecodeError as exc:
        if text.startswith(("[", "{")) and text != "[object Object]":
            raise CommandError(f"{label} is not valid JSON.") from exc
        items = text.split(";")
    if not isinstance(items, list):
        raise CommandError(f"{label} must contain a JSON list.")
    if any(not isinstance(item, (str, int, float)) for item in items):
        raise CommandError(f"{label} contains a non-text value.")
    return [clean_text(item) for item in items if clean_text(item)]


def parse_duration_years(value):
    match = re.fullmatch(r"\s*(\d+)\s*(?:years?|yrs?)\s*", clean_text(value), re.IGNORECASE)
    return int(match.group(1)) if match else None


def parse_collected_date(value, label):
    text = clean_text(value)
    try:
        return date.fromisoformat(text[:10])
    except ValueError as exc:
        raise CommandError(f"{label} has an invalid scraped_at date: {text}") from exc


def parse_accreditations(values):
    mapped = []
    unmapped = []
    for value in values:
        label = clean_text(value)
        if len(label) > 200:
            unmapped.append(label)
            continue
        lower = label.lower()
        if "naac" in lower:
            grade_text = re.sub(r"^.*?\bNAAC\b", "", label, flags=re.IGNORECASE)
            grade_match = re.search(
                r"(A\+\+|A\+|B\+\+|B\+|A|B|C)(?![A-Z0-9])",
                grade_text,
                re.IGNORECASE,
            )
            mapped.append(
                {
                    "body": InstitutionAccreditation.BODY_NAAC,
                    "kind": InstitutionAccreditation.KIND_ACCREDITATION,
                    "grade": grade_match.group(1).upper() if grade_match else "",
                    "label": label,
                }
            )
        elif "aicte" in lower:
            mapped.append(
                {
                    "body": InstitutionAccreditation.BODY_AICTE,
                    "kind": InstitutionAccreditation.KIND_APPROVAL,
                    "grade": "",
                    "label": label,
                }
            )
        elif "ugc" in lower:
            mapped.append(
                {
                    "body": InstitutionAccreditation.BODY_UGC,
                    "kind": InstitutionAccreditation.KIND_RECOGNITION,
                    "grade": "",
                    "label": label,
                }
            )
        else:
            unmapped.append(label)
    return mapped, unmapped


def read_csv_rows(path):
    if not path.is_file():
        raise CommandError(f"Missing input file: {path}")
    with path.open(encoding="utf-8-sig", newline="") as handle:
        return list(csv.DictReader(handle))


def require_url(value, label):
    text = clean_text(value)
    parsed = urlparse(text)
    if parsed.scheme not in {"http", "https"} or not parsed.hostname:
        raise CommandError(f"{label} must be an absolute HTTP(S) URL.")
    if len(text) > 500:
        raise CommandError(f"{label} exceeds 500 characters.")
    return text


def canonical_profile_url(value):
    text = require_url(value, "CollegeDekho profile URL")
    parsed = urlparse(text)
    path = parsed.path.rstrip("/") or "/"
    return urlunparse(
        (parsed.scheme.lower(), parsed.netloc.lower(), path, "", "", "")
    )


def split_semicolon_values(value):
    return [clean_text(item) for item in clean_text(value).split(";") if clean_text(item)]


def fill_blank_fields(instance, values):
    changed = []
    for field, value in values.items():
        if value is None or value == "":
            continue
        current = getattr(instance, field)
        if current is None or current == "":
            setattr(instance, field, value)
            changed.append(field)
    return changed


class Command(BaseCommand):
    help = "Import the CollegeDekho engineering and management exports."

    def add_arguments(self, parser):
        parser.add_argument(
            "--data-dir",
            type=Path,
            default=DEFAULT_DATA_DIR,
            help="Folder containing the CollegeDekho college and course CSV files.",
        )
        parser.add_argument(
            "--asset-root",
            type=Path,
            default=None,
            help="Root folder for local image paths in the college CSV files.",
        )
        parser.add_argument(
            "--commit",
            action="store_true",
            help="Import into the configured database and upload optimized images to R2.",
        )

    def handle(self, *args, **options):
        raise CommandError(
            "CollegeDekho records now belong in the Colleges catalogue. "
            "Use `python manage.py import_collegedekho_colleges` instead."
        )

    def _legacy_handle(self, *args, **options):
        data_dir = options["data_dir"].resolve()
        asset_root = (options["asset_root"] or data_dir).resolve()
        profiles = self._load_bulk_payload(data_dir, asset_root)
        geography, new_cities = self._preflight_geography(profiles)

        category_counts = defaultdict(int)
        course_counts = defaultdict(int)
        available_images = 0
        missing_images = 0
        unmapped_accreditations = set()
        unmapped_degree_titles = defaultdict(int)
        for payload in profiles.values():
            for category in payload["categories"]:
                category_counts[category] += 1
            for category, count in payload["course_counts"].items():
                course_counts[category] += count
            available_images += int(payload["logo_asset"] is not None)
            available_images += int(payload["cover_asset"] is not None)
            available_images += sum(
                asset["path"] is not None for asset in payload["gallery_assets"]
            )
            missing_images += payload["missing_images"]
            unmapped_accreditations.update(payload["unmapped_accreditations"])
            for course in payload["courses"]:
                if course["degree_type"] == CollegeProgram.DEGREE_OTHER:
                    unmapped_degree_titles[course["name"]] += 1

        self.stdout.write(
            f"CollegeDekho preview: {len(profiles)} unique profiles "
            f"({sum(len(p['categories']) > 1 for p in profiles.values())} shared across categories)\n"
            f"  Engineering colleges: {category_counts['Engineering']}; "
            f"Management colleges: {category_counts['Management']}\n"
            f"  Courses: Engineering={course_counts['Engineering']}, "
            f"Management={course_counts['Management']}\n"
            f"  Images available locally: {available_images}; "
            f"source image references without local files: {missing_images}\n"
            f"  Source-reported cities to create: {len(new_cities)}\n"
            f"  Unmapped accreditation labels retained for review: "
            f"{len(unmapped_accreditations)}\n"
            f"  Course titles retained under Other / unclassified: "
            f"{sum(unmapped_degree_titles.values())} rows across "
            f"{len(unmapped_degree_titles)} distinct titles"
        )
        if unmapped_accreditations:
            self.stdout.write(
                self.style.WARNING(
                    "Unmapped accreditation labels: "
                    + ", ".join(sorted(unmapped_accreditations)[:20])
                )
            )
        if unmapped_degree_titles:
            sample = [
                f"{title} ({count})"
                for title, count in sorted(
                    unmapped_degree_titles.items(),
                    key=lambda item: (-item[1], item[0]),
                )[:20]
            ]
            self.stdout.write(
                self.style.WARNING(
                    "Unclassified degree titles (retained verbatim): "
                    + "; ".join(sample)
                )
            )
        if not options["commit"]:
            self.stdout.write(self.style.WARNING("Preview only; no database or R2 writes were made."))
            return

        from django.conf import settings

        if not all(
            (
                settings.R2_ACCOUNT_ID,
                settings.R2_ACCESS_KEY_ID,
                settings.R2_SECRET_ACCESS_KEY,
                settings.R2_BUCKET_NAME,
            )
        ):
            raise CommandError("Cloudflare R2 is not fully configured; no records were imported.")

        self._import_profiles(profiles, geography)

    def _import_profiles(self, profiles, geography):
        from apps.search.meilisearch import update_school_documents_safely
        from apps.search.signals import defer_school_search_indexing
        from django.conf import settings

        totals = defaultdict(int)
        self._skipped_oversized_images = set()
        search_update_ids = set()
        for index, (source_url, payload) in enumerate(sorted(profiles.items()), start=1):
            country, state, city = geography[source_url]
            media = self._prepare_media(payload)
            with defer_school_search_indexing():
                with transaction.atomic():
                    if city is None:
                        city = self._create_source_city(state, payload)
                    school = self._find_existing_school(payload["metadata"], state, city)
                    school, created = self._save_school(
                        payload,
                        (country, state, city),
                        school,
                        media,
                    )
                    totals["schools_created"] += int(created)
                    totals["schools_matched"] += int(not created)
                    if not created:
                        search_update_ids.add(school.school_id)
                    for category in payload["categories"]:
                        SchoolInstitutionCategory.objects.get_or_create(
                            school=school,
                            category=SOURCE_CATEGORIES[category.lower()],
                        )
                    self._source_fact(
                        school,
                        InstitutionFactSource.SCOPE_INSTITUTION,
                        "institution_profile",
                        school.school_id,
                        payload["metadata"]["source_url"],
                        payload["collected_on"],
                        "collegedekho:institution:"
                        + hashlib.sha256(source_url.encode("utf-8")).hexdigest()[:24],
                        verification_notes=self._institution_source_notes(
                            payload,
                            (country, state, city),
                        ),
                    )
                    self._save_college_detail(school, payload)
                    self._save_accreditations(school, payload)
                    program_counts = self._save_programs(
                        school,
                        payload["courses"],
                        payload,
                    )
                    totals["programs_created"] += program_counts["created"]
                    totals["programs_matched"] += program_counts["matched"]
                    facilities, _unmatched = self._match_facilities(payload["facilities"])
                    totals["facility_links_added"] += self._save_facilities(school, facilities)
                    self._save_facility_source(school, payload, facilities)
                    photo_counts = self._save_photos(school, payload, media)
                    totals["photos_created"] += photo_counts["created"]
                    totals["photos_matched"] += photo_counts["matched"]

            if index % 100 == 0 or index == len(profiles):
                self.stdout.write(
                    f"Imported {index}/{len(profiles)} profiles "
                    f"(schools created={totals['schools_created']}, "
                    f"matched={totals['schools_matched']}, "
                    f"photos created={totals['photos_created']})."
                )

        if search_update_ids and settings.MEILI_URL:
            if not update_school_documents_safely(search_update_ids):
                self.stderr.write(
                    self.style.WARNING(
                        "Records imported, but Meilisearch could not refresh the "
                        "existing public school records."
                    )
                )

        self.stdout.write(
            self.style.SUCCESS(
                "CollegeDekho import complete: "
                f"schools created={totals['schools_created']}, "
                f"matched={totals['schools_matched']}; "
                f"programs created={totals['programs_created']}, "
                f"matched={totals['programs_matched']}; "
                f"photos created={totals['photos_created']}, "
                f"matched={totals['photos_matched']}; "
                f"oversized images skipped={len(self._skipped_oversized_images)}; "
                f"facility links added={totals['facility_links_added']}."
            )
        )

    def _load_bulk_payload(self, data_dir, asset_root):
        profiles = {}
        city_fields = ("name", "country", "state", "city", "website", "address", "pincode")
        for category in ("Engineering", "Management"):
            source_category = category.lower()
            rows = read_csv_rows(data_dir / COLLEGE_FILES[category])
            for row_number, row in enumerate(rows, start=2):
                row_category = clean_text(row.get("institution_category")).lower()
                if row_category != source_category:
                    raise CommandError(
                        f"{COLLEGE_FILES[category]} row {row_number} has category "
                        f"{row_category!r}, expected {source_category!r}."
                    )
                source_url = canonical_profile_url(row.get("source_url"))
                if source_url not in profiles:
                    profiles[source_url] = {"category_rows": {}, "courses": []}
                if source_category in profiles[source_url]["category_rows"]:
                    raise CommandError(
                        f"{COLLEGE_FILES[category]} contains duplicate profile "
                        f"{source_url}."
                    )
                row["_source_url"] = source_url
                row["_collected_on"] = parse_collected_date(
                    row.get("scraped_at"),
                    f"{COLLEGE_FILES[category]} row {row_number}",
                )
                row["_image_assets"] = self._image_assets(row, asset_root)
                profiles[source_url]["category_rows"][source_category] = row

        for source_url, profile in profiles.items():
            category_rows = profile["category_rows"]
            primary_row = category_rows.get("engineering") or category_rows["management"]
            metadata = dict(primary_row)
            for field in city_fields:
                values = [
                    clean_text(row.get(field))
                    for row in category_rows.values()
                    if clean_text(row.get(field))
                ]
                if len({normalized_label(value) for value in values}) > 1:
                    raise CommandError(
                        f"Engineering and Management exports disagree on {field} "
                        f"for {source_url}."
                    )
                metadata[field] = values[0] if values else ""
            if not metadata["name"]:
                raise CommandError(f"The college name is missing for {source_url}.")
            for field in ("country", "state", "city"):
                if not metadata[field]:
                    raise CommandError(f"The college {field} is missing for {source_url}.")
            if len(metadata["name"]) > 255:
                raise CommandError(f"The college name exceeds 255 characters: {source_url}.")
            if metadata["website"]:
                metadata["website"] = require_url(
                    metadata["website"],
                    f"Website for {metadata['name']}",
                )
            if len(clean_text(metadata.get("address"))) > 500:
                raise CommandError(f"The address exceeds 500 characters for {source_url}.")
            source_phone = clean_text(metadata.get("phone"))
            phone = source_phone
            if len(phone) > 50:
                phone = re.split(r"(?i)\bfax\b|[,;/|]", phone, maxsplit=1)[0].strip()
                if len(phone) > 50:
                    phone = ""
            if len(clean_text(metadata.get("email"))) > 254:
                raise CommandError(f"The email exceeds 254 characters for {source_url}.")
            if len(clean_text(metadata.get("pincode"))) > 20:
                raise CommandError(f"The pincode exceeds 20 characters for {source_url}.")
            metadata["source_url"] = source_url
            metadata["name"] = clean_text(metadata["name"])
            metadata["description"] = clean_text(metadata.get("description"))
            metadata["address"] = clean_text(metadata.get("address"))
            metadata["phone"] = clean_text(metadata.get("phone"))
            metadata["source_phone"] = source_phone
            if len(metadata["phone"]) > 50:
                metadata["phone"] = phone
            metadata["email"] = clean_text(metadata.get("email"))
            metadata["pincode"] = clean_text(metadata.get("pincode"))
            metadata["website"] = clean_text(metadata.get("website"))

            categories = [
                category
                for category in ("engineering", "management")
                if category in category_rows
            ]
            category_names = [category.title() for category in categories]
            collected_on = max(
                row["_collected_on"] for row in category_rows.values()
            )
            accreditation_values = []
            facility_values = []
            image_assets_by_url = {}
            gallery_urls = []
            logo_url = ""
            cover_url = ""
            for category in categories:
                row = category_rows[category]
                accreditation_values.extend(
                    parse_json_list(
                        row.get("accreditation"),
                        f"{row['_source_url']} accreditation",
                    )
                )
                facility_values.extend(
                    parse_json_list(
                        row.get("facilities"),
                        f"{row['_source_url']} facilities",
                    )
                )
                for url, asset in row["_image_assets"].items():
                    image_assets_by_url.setdefault(url, asset)
                gallery_urls.extend(
                    split_semicolon_values(row.get("image_urls"))
                )
                if not logo_url:
                    logo_url = clean_text(row.get("logo_url"))
                if not cover_url:
                    cover_url = clean_text(row.get("cover_image_url"))

            for label, url in (("logo", logo_url), ("cover", cover_url)):
                if url:
                    require_url(url, f"{label} image URL for {metadata['name']}")
                    image_assets_by_url.setdefault(
                        url,
                        self._image_asset_for_url(url, category_rows.values()),
                    )
            logo_asset = image_assets_by_url.get(logo_url) if logo_url else None
            cover_asset = image_assets_by_url.get(cover_url) if cover_url else None
            gallery_assets = []
            missing_image_urls = set()
            excluded_urls = {url for url in (logo_url, cover_url) if url}
            for url in dict.fromkeys(gallery_urls):
                require_url(url, f"Gallery image URL for {metadata['name']}")
                if url in excluded_urls:
                    continue
                asset = image_assets_by_url.get(url)
                if asset is None:
                    asset = self._image_asset_for_url(
                        url,
                        category_rows.values(),
                    )
                    image_assets_by_url[url] = asset
                if asset["path"] is None:
                    missing_image_urls.add(url)
                gallery_assets.append(asset)
            for url, asset in ((logo_url, logo_asset), (cover_url, cover_asset)):
                if url and (asset is None or asset["path"] is None):
                    missing_image_urls.add(url)

            accreditations, unmapped_accreditations = parse_accreditations(
                list(dict.fromkeys(accreditation_values))
            )
            profile.update(
                {
                    "metadata": metadata,
                    "categories": category_names,
                    "collected_on": collected_on,
                    "courses": [],
                    "course_counts": {category.title(): 0 for category in categories},
                    "accreditations": accreditations,
                    "unmapped_accreditations": unmapped_accreditations,
                    "facilities": list(dict.fromkeys(facility_values)),
                    "logo_asset": logo_asset,
                    "cover_asset": cover_asset,
                    "gallery_assets": gallery_assets,
                    "missing_images": len(missing_image_urls),
                }
            )

        for category in ("Engineering", "Management"):
            rows = read_csv_rows(data_dir / COURSE_FILES[category])
            for row_number, row in enumerate(rows, start=2):
                row_category = clean_text(row.get("institution_category")).lower()
                if row_category != category.lower():
                    raise CommandError(
                        f"{COURSE_FILES[category]} row {row_number} has an unexpected category."
                    )
                source_url = canonical_profile_url(row.get("college_source_url"))
                profile = profiles.get(source_url)
                if profile is None or category.lower() not in profile["category_rows"]:
                    raise CommandError(
                        f"{COURSE_FILES[category]} row {row_number} references an "
                        f"unknown {category} profile: {source_url}."
                    )
                metadata = profile["metadata"]
                row_name = clean_text(row.get("college_name"))
                if normalized_label(row_name) != normalized_label(metadata["name"]):
                    raise CommandError(
                        f"{COURSE_FILES[category]} row {row_number} belongs to "
                        f"{row_name!r}, not {metadata['name']!r}."
                    )
                course_name = clean_text(row.get("course_name"))
                specialization = clean_text(row.get("specialization"))
                if not course_name or len(course_name) > 200:
                    raise CommandError(
                        f"{COURSE_FILES[category]} row {row_number} has an invalid course_name."
                    )
                if len(specialization) > 150:
                    raise CommandError(
                        f"{COURSE_FILES[category]} row {row_number} specialization exceeds 150 characters."
                    )
                exams = parse_json_list(
                    row.get("entrance_exams"),
                    f"{COURSE_FILES[category]} row {row_number} entrance_exams",
                )
                if any(len(exam) > 80 for exam in exams):
                    raise CommandError(
                        f"{COURSE_FILES[category]} row {row_number} has an exam name over 80 characters."
                    )
                if len(", ".join(exams)) > 300:
                    raise CommandError(
                        f"{COURSE_FILES[category]} row {row_number} entrance exam list exceeds 300 characters."
                    )
                source_course_url = clean_text(row.get("course_source_url")) or source_url
                source_course_url = require_url(
                    source_course_url,
                    f"{COURSE_FILES[category]} row {row_number} course URL",
                )
                for field in ("eligibility_source_url", "entrance_exams_source_url"):
                    value = clean_text(row.get(field)) or source_course_url
                    require_url(value, f"{COURSE_FILES[category]} row {row_number} {field}")
                course = {
                    "name": course_name,
                    "degree_type": degree_type_for(course_name, allow_other=True),
                    "degree_level": degree_level_for(row.get("level")),
                    "specialization": specialization,
                    "duration_years": parse_duration_years(row.get("duration")),
                    "fee_source_text": clean_text(row.get("fees")),
                    "eligibility": clean_text(row.get("eligibility")),
                    "exams": exams,
                    "source_url": source_course_url,
                    "eligibility_url": clean_text(row.get("eligibility_source_url"))
                    or source_course_url,
                    "exams_url": clean_text(row.get("entrance_exams_source_url"))
                    or source_course_url,
                }
                profile["courses"].append(course)
                profile["course_counts"][category] += 1

        return profiles

    def _image_assets(self, row, asset_root):
        paths_by_digest = {}
        for value in split_semicolon_values(row.get("image_files")):
            path = self._safe_asset_path(value, asset_root)
            prefix = path.name.split("-", 1)[0].lower()
            if len(prefix) == 12:
                paths_by_digest[prefix] = path
        assets = {}
        for url in split_semicolon_values(row.get("image_urls")):
            digest = hashlib.sha256(url.encode("utf-8")).hexdigest()[:12]
            path = paths_by_digest.get(digest)
            if path is not None and not path.is_file():
                raise CommandError(f"Referenced local image does not exist: {path}")
            assets[url] = {"url": url, "path": path}
        for url in (clean_text(row.get("logo_url")), clean_text(row.get("cover_image_url"))):
            if url and url not in assets:
                digest = hashlib.sha256(url.encode("utf-8")).hexdigest()[:12]
                path = paths_by_digest.get(digest)
                if path is not None and not path.is_file():
                    raise CommandError(f"Referenced local image does not exist: {path}")
                assets[url] = {"url": url, "path": path}
        return assets

    def _image_asset_for_url(self, url, category_rows):
        for row in category_rows:
            asset = row["_image_assets"].get(url)
            if asset is not None:
                return asset
        return {"url": url, "path": None}

    def _safe_asset_path(self, value, asset_root):
        relative = Path(value.replace("\\", os.sep).replace("/", os.sep))
        if relative.is_absolute():
            raise CommandError(f"Image path must be relative to the asset root: {value}")
        root = asset_root.resolve()
        path = (root / relative).resolve()
        try:
            path.relative_to(root)
        except ValueError as exc:
            raise CommandError(f"Image path escapes the asset root: {value}") from exc
        return path

    def _preflight_geography(self, profiles):
        india = Country.objects.filter(country_name__iexact="India").first()
        if india is None:
            raise CommandError("No India country record exists in the configured database.")
        states = list(State.objects.filter(country=india))
        self._state_cache = {
            normalized_label(state.state_name): state
            for state in states
        }
        for alias, canonical in STATE_NAME_ALIASES.items():
            state = self._state_cache.get(normalized_label(canonical))
            if state is not None:
                self._state_cache[normalized_label(alias)] = state

        self._city_cache = {
            (city.state_id, normalized_label(city.city_name)): city
            for city in City.objects.filter(state__in=states)
        }
        geography = {}
        missing_cities = set()
        for source_url, payload in profiles.items():
            metadata = payload["metadata"]
            state_key = normalized_label(metadata["state"])
            state = self._state_cache.get(state_key)
            if state is None:
                raise CommandError(
                    f"No existing state matches {metadata['state']!r} for "
                    f"{metadata['name']!r}."
                )
            city_name = CITY_NAME_ALIASES.get(
                normalized_label(metadata["city"]),
                metadata["city"],
            )
            city = self._city_cache.get((state.state_id, normalized_label(city_name)))
            if city is None:
                missing_cities.add((state.state_id, state.state_name, city_name))
            geography[source_url] = (india, state, city)
        return geography, missing_cities

    def _create_source_city(self, state, payload):
        metadata = payload["metadata"]
        source_name = metadata["city"]
        city_key = (state.state_id, normalized_label(source_name))
        city = self._city_cache.get(city_key)
        if city is not None:
            return city

        digest = hashlib.sha256(
            f"{state.state_id}:{normalized_label(source_name)}".encode("utf-8")
        ).hexdigest()
        base_slug = slugify(source_name) or f"source-city-{digest[:8]}"
        slug = base_slug
        if City.objects.filter(state=state, slug=slug).exists():
            slug = f"{base_slug[:145]}-{digest[:8]}"
        city = City.objects.create(
            state=state,
            city_code=f"CDK-{digest[:20]}",
            city_name=source_name,
            slug=slug,
            kind="SOURCE_REPORTED",
            source_name="CollegeDekho",
            source_url=metadata["source_url"],
            collected_on=payload["collected_on"],
            verification_notes=(
                "City name reported by CollegeDekho. No district was inferred."
            ),
        )
        self._city_cache[city_key] = city
        return city

    def _find_existing_school(self, metadata, state, city):
        source_matches = list(
            School.objects.filter(
                fact_sources__source_name="CollegeDekho",
                fact_sources__source_url__iexact=metadata["source_url"],
            ).distinct()[:2]
        )
        if len(source_matches) > 1:
            raise CommandError(
                f"Multiple schools already reference CollegeDekho profile "
                f"{metadata['source_url']}."
            )
        if source_matches:
            return source_matches[0]

        name = normalized_institution_name(metadata["name"])
        matches = list(
            School.objects.filter(
                Q(normalized_name=name) | Q(school_name__iexact=metadata["name"]),
                state=state,
                city=city,
            )
            .exclude(institution_category=School.CATEGORY_BOARDING_SCHOOL)
            .exclude(category_links__category=School.CATEGORY_BOARDING_SCHOOL)
            .distinct()[:2]
        )
        if len(matches) > 1:
            raise CommandError(
                f"Multiple non-boarding schools match {metadata['name']!r} in "
                f"{city.city_name}; resolve the duplicate before importing."
            )
        return matches[0] if matches else None

    def _prepare_media(self, payload):
        cover = self._publish_asset(payload["cover_asset"], "cover")
        logo = self._publish_asset(payload["logo_asset"], "logo")
        gallery = []
        for asset in payload["gallery_assets"]:
            if asset["path"] is None:
                continue
            media_url = self._publish_asset(asset, "gallery")
            if media_url is not None:
                gallery.append((asset, media_url))
        return {"cover_url": cover, "logo_url": logo, "gallery": gallery}

    def _publish_asset(self, asset, role):
        if asset is None or asset["path"] is None:
            return None
        if not hasattr(self, "_media_cache"):
            self._media_cache = {}
            self._uploaded_object_cache = {}
        cache_key = (str(asset["path"]), role)
        if cache_key in self._media_cache:
            return self._media_cache[cache_key]

        source_bytes = asset["path"].read_bytes()
        watermark_opacity = {"cover": 0.20, "gallery": 0.30}.get(role, 0.30)
        try:
            optimized = optimize_school_image(
                source_bytes,
                add_watermark=role != "logo",
                watermark_opacity=watermark_opacity,
            )
        except ImagePixelLimitError as exc:
            self._media_cache[cache_key] = None
            if not hasattr(self, "_skipped_oversized_images"):
                self._skipped_oversized_images = set()
            if cache_key not in self._skipped_oversized_images:
                self._skipped_oversized_images.add(cache_key)
                self.stderr.write(
                    self.style.WARNING(
                        f"Skipped oversized {role} image {asset['url']}: {exc}"
                    )
                )
            return None
        digest = hashlib.sha256(optimized).hexdigest()
        if digest not in self._uploaded_object_cache:
            filename = f"cdk-{digest}.webp"
            self._uploaded_object_cache[digest] = upload_school_media(
                optimized,
                filename,
                content_type="image/webp",
                skip_existing=True,
            )
        media_url = self._uploaded_object_cache[digest]
        self._media_cache[cache_key] = media_url
        return media_url

    def _save_photos(self, school, payload, media):
        counts = {"created": 0, "matched": 0}
        for sort_order, (asset, photo_url) in enumerate(media["gallery"]):
            _photo, created = SchoolPhoto.objects.get_or_create(
                school=school,
                photo_url=photo_url,
                defaults={
                    "caption": "Campus image",
                    "alt_text": payload["metadata"]["name"],
                    "source_url": asset["url"],
                    "collected_on": payload["collected_on"],
                    "rights_note": (
                        "User confirmed permission to modify and publicly republish "
                        "this CollegeDekho image."
                    ),
                    "category": "CAMPUS",
                    "sort_order": sort_order,
                },
            )
            counts["created" if created else "matched"] += 1
        return counts

    def _handle_legacy_import(self, *args, **options):
        payload = self._load_payload(options["data_dir"])
        geography = self._find_geography(payload["metadata"])
        school = self._find_school(payload["metadata"])
        facilities, unmatched_facilities = self._match_facilities(payload["facilities"])

        school_label = "new institution" if school is None else (
            f"existing School ({school.school_code})"
        )
        self.stdout.write(
            f"CollegeDekho preview: {payload['metadata']['name']}\n"
            f"  target: {school_label}\n"
            f"  geography: {geography[0].country_name} / "
            f"{geography[1].state_name} / {geography[2].city_name}\n"
            f"  courses: {len(payload['courses'])} "
            f"(Engineering={payload['course_counts']['Engineering']}, "
            f"Management={payload['course_counts']['Management']})\n"
            f"  facilities matched to existing master records: {len(facilities)}; "
            f"unmatched: {len(unmatched_facilities)}"
        )
        if payload["unmapped_accreditations"]:
            self.stdout.write(
                self.style.WARNING(
                    "  accreditation labels requiring manual mapping: "
                    + ", ".join(payload["unmapped_accreditations"])
                )
            )
        if unmatched_facilities:
            self.stdout.write(
                self.style.WARNING(
                    "  facilities not mapped to existing masters: "
                    + ", ".join(unmatched_facilities)
                )
            )
        if not options["commit"]:
            self.stdout.write(self.style.WARNING("Preview only; no database rows were changed."))
            return

        with transaction.atomic():
            school, created = self._save_school(payload, geography, school)
            self._source_fact(
                school,
                InstitutionFactSource.SCOPE_INSTITUTION,
                "institution_profile",
                school.school_id,
                payload["metadata"]["source_url"],
                payload["collected_on"],
                "collegedekho:institution-profile",
                verification_notes=self._institution_source_notes(payload, geography),
            )
            self._save_college_detail(school, payload)
            self._save_accreditations(school, payload)
            program_counts = self._save_programs(school, payload["courses"], payload)
            facility_count = self._save_facilities(school, facilities)
            self._save_facility_source(school, payload, facilities)

        self.stdout.write(
            self.style.SUCCESS(
                f"Imported {school.school_name} ({'created' if created else 'updated'}); "
                f"programs created={program_counts['created']}, "
                f"programs matched={program_counts['matched']}, "
                f"facility links added={facility_count}. "
                f"School remains {school.verification_status.lower()} for review."
            )
        )

    def _load_payload(self, data_dir):
        college_rows = {}
        course_rows = {}
        for category in ("Engineering", "Management"):
            rows = read_csv_rows(data_dir / COLLEGE_FILES[category])
            if len(rows) != 1:
                raise CommandError(
                    f"{COLLEGE_FILES[category]} must contain exactly one college row; "
                    f"found {len(rows)}."
                )
            college_rows[category] = rows[0]
            course_rows[category] = read_csv_rows(data_dir / COURSE_FILES[category])

        metadata = dict(college_rows["Engineering"])
        for field in (
            "name",
            "source_url",
            "country",
            "state",
            "city",
            "website",
            "address",
            "pincode",
            "ownership",
            "established_year",
        ):
            engineering_value = clean_text(college_rows["Engineering"].get(field))
            management_value = clean_text(college_rows["Management"].get(field))
            if (
                engineering_value
                and management_value
                and normalized_label(engineering_value) != normalized_label(management_value)
            ):
                raise CommandError(f"Engineering and Management CSVs disagree on {field}.")
            if not engineering_value:
                metadata[field] = management_value
        metadata["name"] = clean_text(metadata.get("name"))
        if not metadata["name"]:
            raise CommandError("The college name is missing.")
        metadata["source_url"] = require_url(metadata.get("source_url"), "College source URL")
        metadata["website"] = clean_text(metadata.get("website"))
        if metadata["website"]:
            metadata["website"] = require_url(metadata["website"], "Institution website")
        for field in ("country", "state", "city"):
            metadata[field] = clean_text(metadata.get(field))
            if not metadata[field]:
                raise CommandError(f"The college {field} is missing.")

        collected_on = parse_collected_date(
            college_rows["Engineering"].get("scraped_at"),
            COLLEGE_FILES["Engineering"],
        )
        courses = []
        course_counts = {}
        accreditation_values = []
        facility_values = []
        for category in ("Engineering", "Management"):
            accreditation_values.extend(
                parse_json_list(
                    college_rows[category].get("accreditation"),
                    f"{COLLEGE_FILES[category]} accreditation",
                )
            )
            facility_values.extend(
                parse_json_list(
                    college_rows[category].get("facilities"),
                    f"{COLLEGE_FILES[category]} facilities",
                )
            )
            rows = course_rows[category]
            course_counts[category] = len(rows)
            for index, row in enumerate(rows, start=2):
                row_name = clean_text(row.get("college_name"))
                if normalized_label(row_name) != normalized_label(metadata["name"]):
                    raise CommandError(
                        f"{COURSE_FILES[category]} row {index} belongs to {row_name!r}, "
                        f"not {metadata['name']!r}."
                    )
                if clean_text(row.get("institution_category")).lower() != category.lower():
                    raise CommandError(
                        f"{COURSE_FILES[category]} row {index} has an unexpected category."
                    )
                course_name = clean_text(row.get("course_name"))
                if not course_name or len(course_name) > 200:
                    raise CommandError(
                        f"{COURSE_FILES[category]} row {index} has an invalid course_name."
                    )
                degree_type = degree_type_for(course_name)
                level = degree_level_for(row.get("level"))
                specialization = clean_text(row.get("specialization"))
                if len(specialization) > 150:
                    raise CommandError(
                        f"{COURSE_FILES[category]} row {index} specialization exceeds 150 characters."
                    )
                exams = parse_json_list(
                    row.get("entrance_exams"),
                    f"{COURSE_FILES[category]} row {index} entrance_exams",
                )
                if any(len(exam) > 80 for exam in exams):
                    raise CommandError(
                        f"{COURSE_FILES[category]} row {index} has an exam name over 80 characters."
                    )
                if len(", ".join(exams)) > 300:
                    raise CommandError(
                        f"{COURSE_FILES[category]} row {index} entrance exam list exceeds 300 characters."
                    )
                source_url = clean_text(row.get("course_source_url")) or metadata["source_url"]
                source_url = require_url(source_url, f"{COURSE_FILES[category]} row {index} course URL")
                college_source_url = clean_text(row.get("college_source_url"))
                if college_source_url and require_url(
                    college_source_url, f"{COURSE_FILES[category]} row {index} college URL"
                ) != metadata["source_url"]:
                    raise CommandError(
                        f"{COURSE_FILES[category]} row {index} points to a different college profile."
                    )
                eligibility_url = (
                    clean_text(row.get("eligibility_source_url")) or source_url
                )
                exams_url = clean_text(row.get("entrance_exams_source_url")) or source_url
                courses.append(
                    {
                        "name": course_name,
                        "degree_type": degree_type,
                        "degree_level": level,
                        "specialization": specialization,
                        "duration_years": parse_duration_years(row.get("duration")),
                        "fee_source_text": clean_text(row.get("fees")),
                        "eligibility": clean_text(row.get("eligibility")),
                        "exams": exams,
                        "source_url": source_url,
                        "eligibility_url": require_url(
                            eligibility_url, f"{COURSE_FILES[category]} row {index} eligibility URL"
                        ),
                        "exams_url": require_url(
                            exams_url, f"{COURSE_FILES[category]} row {index} exam URL"
                        ),
                    }
                )

        accreditation_values = list(dict.fromkeys(accreditation_values))
        facility_values = list(dict.fromkeys(facility_values))
        accreditations, unmapped_accreditations = parse_accreditations(accreditation_values)
        return {
            "metadata": metadata,
            "courses": courses,
            "course_counts": course_counts,
            "collected_on": collected_on,
            "accreditations": accreditations,
            "unmapped_accreditations": unmapped_accreditations,
            "facilities": facility_values,
        }

    def _find_geography(self, metadata):
        country = self._one(
            Country.objects.filter(country_name__iexact=metadata["country"]),
            f"country {metadata['country']!r}",
        )
        state = self._one(
            State.objects.filter(country=country, state_name__iexact=metadata["state"]),
            f"state {metadata['state']!r} in {country.country_name}",
        )
        city_name = CITY_NAME_ALIASES.get(
            normalized_label(metadata["city"]),
            metadata["city"],
        )
        city = self._one(
            City.objects.filter(state=state, city_name__iexact=city_name),
            f"city {metadata['city']!r} in {state.state_name}",
        )
        return country, state, city

    def _institution_source_notes(self, payload, geography):
        source_city = payload["metadata"]["city"]
        canonical_city = geography[2].city_name
        note = "Captured from CollegeDekho; requires independent verification before publication."
        if normalized_label(source_city) != normalized_label(canonical_city):
            note += f" Source city {source_city!r} mapped to canonical city {canonical_city!r}."
        source_phone = payload["metadata"].get("source_phone", "")
        if source_phone and source_phone != payload["metadata"].get("phone", ""):
            if payload["metadata"].get("phone", ""):
                note += (
                    f" The School phone field stores the first contact; the full "
                    f"source phone value is {source_phone!r}."
                )
            else:
                note += (
                    f" The source phone value exceeds the School field limit and was "
                    f"retained here instead: {source_phone!r}."
                )
        unmapped_accreditations = payload.get("unmapped_accreditations", [])
        if unmapped_accreditations:
            note += (
                " Accreditation values not mapped to structured master records: "
                + ", ".join(unmapped_accreditations)
                + "."
            )
        return note

    def _one(self, queryset, label):
        matches = list(queryset[:2])
        if not matches:
            raise CommandError(
                f"No existing geography record matches {label}. "
                "Add or map the geography before importing the institution."
            )
        if len(matches) > 1:
            raise CommandError(f"Multiple geography records match {label}; resolve the ambiguity first.")
        return matches[0]

    def _find_school(self, metadata):
        normalized_name = normalized_institution_name(metadata["name"])
        host = website_host(metadata.get("website"))
        conditions = Q(normalized_name=normalized_name) | Q(school_name__iexact=metadata["name"])
        if host:
            conditions |= Q(website_host=host)
        matches = list(School.objects.filter(conditions).distinct()[:2])
        if len(matches) > 1:
            raise CommandError(
                "More than one School matches the CollegeDekho name or website. "
                "Resolve the duplicate records before importing."
            )
        return matches[0] if matches else None

    def _match_facilities(self, names):
        matched = []
        unmatched = []
        for name in names:
            rows = list(Facility.objects.filter(facility_name__iexact=name)[:2])
            if len(rows) == 1:
                matched.append((name, rows[0]))
            elif not rows:
                unmatched.append(name)
            else:
                unmatched.append(f"{name} (ambiguous master)")
        return matched, unmatched

    def _save_school(self, payload, geography, existing, media=None):
        metadata = payload["metadata"]
        country, state, city = geography
        media = media or {"logo_url": "", "cover_url": ""}
        categories = [
            SOURCE_CATEGORIES[category.lower()]
            for category in ("Engineering", "Management")
            if category in payload["categories"]
        ]
        values = {
            "institution_category": categories[0],
            "school_name": metadata["name"],
            "country": country,
            "state": state,
            "city": city,
            "address": metadata["address"],
            "pincode": metadata["pincode"],
            "phone": metadata["phone"],
            "email": metadata["email"],
            "website": metadata["website"],
            "established_year": self._year(metadata.get("established_year")),
            "about": metadata["description"],
            "school_logo_url": media["logo_url"] or "",
            "school_image_url": media["cover_url"] or "",
        }
        if existing is None:
            school = School(
                school_code=(
                    "CDK-"
                    + hashlib.sha256(metadata["source_url"].encode("utf-8")).hexdigest()[:20]
                ),
                slug="",
                status=True,
                **values,
            )
            school.save()
            return school, True

        if existing.institution_category == School.CATEGORY_BOARDING_SCHOOL:
            raise CommandError(
                f"CollegeDekho profile {metadata['source_url']} matches boarding "
                f"school {existing.school_code}; refusing to merge categories."
            )
        changed = fill_blank_fields(existing, values)
        if changed:
            existing.save(update_fields=changed)
        return existing, False

    def _year(self, value):
        text = clean_text(value)
        if not text:
            return None
        if not re.fullmatch(r"\d{4}", text):
            raise CommandError(f"Invalid established year: {text}")
        return int(text)

    def _source_fact(
        self,
        school,
        scope,
        key,
        related_id,
        source_url,
        collected_on,
        import_key,
        verification_notes=None,
    ):
        fact, _created = InstitutionFactSource.objects.get_or_create(
            school=school,
            import_key=import_key,
            defaults={
                "fact_scope": scope,
                "fact_key": key,
                "related_id": related_id,
                "source_name": "CollegeDekho",
                "source_url": source_url,
                "collected_on": collected_on,
                "verification_status": InstitutionFactSource.STATUS_SOURCE_CAPTURED,
                "verification_notes": verification_notes or (
                    "Captured from CollegeDekho; requires independent verification "
                    "before publication."
                ),
            },
        )
        return fact

    def _save_college_detail(self, school, payload):
        metadata = payload["metadata"]
        detail, _created = CollegeDetail.objects.get_or_create(school=school)
        ownership = {
            "private": CollegeDetail.OWNERSHIP_PRIVATE,
            "government": CollegeDetail.OWNERSHIP_GOVERNMENT,
            "public": CollegeDetail.OWNERSHIP_GOVERNMENT,
            "deemed": CollegeDetail.OWNERSHIP_DEEMED,
            "autonomous": CollegeDetail.OWNERSHIP_AUTONOMOUS,
            "central": CollegeDetail.OWNERSHIP_CENTRAL,
        }.get(clean_text(metadata.get("ownership")).lower())
        grades = [
            item["grade"]
            for item in payload["accreditations"]
            if item["body"] == InstitutionAccreditation.BODY_NAAC and item["grade"]
        ]
        approvals = sorted(
            {
                item["body"]
                for item in payload["accreditations"]
                if item["body"] in {
                    InstitutionAccreditation.BODY_AICTE,
                    InstitutionAccreditation.BODY_UGC,
                }
            }
        )
        changed = fill_blank_fields(
            detail,
            {
                "ownership_type": ownership,
                "naac_grade": grades[0] if grades else None,
                "approval_bodies": ", ".join(approvals),
            },
        )
        if changed:
            detail.save(update_fields=changed)
        self._source_fact(
            school,
            InstitutionFactSource.SCOPE_COLLEGE_DETAIL,
            "college_detail",
            school.school_id,
            metadata["source_url"],
            payload["collected_on"],
            "collegedekho:college-detail",
        )
        return detail

    def _save_accreditations(self, school, payload):
        for item in payload["accreditations"]:
            import_key = "collegedekho:accreditation:" + hashlib.sha256(
                item["label"].encode("utf-8")
            ).hexdigest()[:24]
            fact = self._source_fact(
                school,
                InstitutionFactSource.SCOPE_ACCREDITATION,
                item["body"].lower(),
                school.school_id,
                payload["metadata"]["source_url"],
                payload["collected_on"],
                import_key,
            )
            accreditation = InstitutionAccreditation.objects.filter(
                school=school,
                program__isnull=True,
                body=item["body"],
                kind=item["kind"],
                grade_or_status=item["grade"],
                scope_label=item["label"],
            ).first()
            if accreditation is None:
                InstitutionAccreditation.objects.create(
                    school=school,
                    body=item["body"],
                    kind=item["kind"],
                    grade_or_status=item["grade"],
                    scope_label=item["label"],
                    fact_source=fact,
                    source_name="CollegeDekho",
                    source_url=payload["metadata"]["source_url"],
                    collected_on=payload["collected_on"],
                    verification_notes="Captured from CollegeDekho; pending independent verification.",
                )

    def _save_programs(self, school, courses, payload):
        counts = {"created": 0, "matched": 0}
        for course in courses:
            matches = list(
                CollegeProgram.objects.filter(
                    institution=school,
                    degree_type=course["degree_type"],
                    program_name=course["name"],
                )[:2]
            )
            if len(matches) > 1:
                raise CommandError(
                    f"Multiple existing program rows match {course['name']!r}; "
                    "resolve the duplicates before importing."
                )
            values = {
                "specialization": course["specialization"],
                "degree_level": course["degree_level"],
                "duration_years": course["duration_years"],
                "eligibility_criteria": course["eligibility"],
                "accepted_exams": ", ".join(course["exams"]),
            }
            if matches:
                program = matches[0]
                changed = fill_blank_fields(program, values)
                if changed:
                    program.save(update_fields=changed)
                counts["matched"] += 1
            else:
                program = CollegeProgram.objects.create(
                    institution=school,
                    degree_type=course["degree_type"],
                    program_name=course["name"],
                    **values,
                )
                counts["created"] += 1

            source_digest = hashlib.sha256(
                f"{course['degree_type']}:{course['name']}:{course['source_url']}".encode("utf-8")
            ).hexdigest()[:24]
            program_notes = None
            if course["degree_type"] == CollegeProgram.DEGREE_OTHER:
                program_notes = (
                    "The CollegeDekho program title is retained verbatim. It did not "
                    "match the supported structured degree families and was classified "
                    "as Other / unclassified pending taxonomy review."
                )
            program_fact = self._source_fact(
                school,
                InstitutionFactSource.SCOPE_PROGRAM,
                "program_details",
                program.program_id,
                course["source_url"],
                payload["collected_on"],
                f"collegedekho:program:{source_digest}:details",
                verification_notes=program_notes,
            )
            if course["eligibility"]:
                self._source_fact(
                    school,
                    InstitutionFactSource.SCOPE_PROGRAM,
                    "eligibility_criteria",
                    program.program_id,
                    course["eligibility_url"],
                    payload["collected_on"],
                    f"collegedekho:program:{source_digest}:eligibility",
                )
            if course["fee_source_text"]:
                self._source_fact(
                    school,
                    InstitutionFactSource.SCOPE_FEE,
                    "source_fee_amount_unclassified",
                    program.program_id,
                    course["source_url"],
                    payload["collected_on"],
                    f"collegedekho:program:{source_digest}:fee",
                    verification_notes=(
                        f"CollegeDekho lists {course['fee_source_text']!r}; "
                        "the annual/total fee basis is not stated in the source, so "
                        "structured tuition fields remain blank pending verification."
                    ),
                )
            if course["specialization"]:
                CollegeProgramSpecialization.objects.get_or_create(
                    program=program,
                    name=course["specialization"],
                    defaults={"fact_source": program_fact},
                )
            if course["exams"]:
                exam_fact = self._source_fact(
                    school,
                    InstitutionFactSource.SCOPE_EXAM,
                    "entrance_exams",
                    program.program_id,
                    course["exams_url"],
                    payload["collected_on"],
                    f"collegedekho:program:{source_digest}:exams",
                )
                for sort_order, exam_name in enumerate(course["exams"]):
                    CollegeProgramExam.objects.get_or_create(
                        program=program,
                        exam_name=exam_name,
                        defaults={
                            "sort_order": sort_order,
                            "fact_source": exam_fact,
                        },
                    )
        return counts

    def _save_facilities(self, school, facilities):
        added = 0
        for _name, facility in facilities:
            _link, created = SchoolFacility.objects.get_or_create(
                school=school,
                facility=facility,
                defaults={"available": True},
            )
            added += int(created)
        return added

    def _save_facility_source(self, school, payload, matched_facilities):
        names = payload["facilities"]
        if not names:
            return
        matched_names = {name for name, _facility in matched_facilities}
        matched = [name for name in names if name in matched_names]
        unmatched = [name for name in names if name not in matched_names]
        notes = "CollegeDekho lists these facilities: " + ", ".join(names) + "."
        if matched:
            notes += " Exact existing facility masters linked: " + ", ".join(matched) + "."
        if unmatched:
            notes += (
                " These names were not linked because no exact facility master exists: "
                + ", ".join(unmatched)
                + ". They need taxonomy review."
            )
        self._source_fact(
            school,
            InstitutionFactSource.SCOPE_INSTITUTION,
            "facilities",
            school.school_id,
            payload["metadata"]["source_url"],
            payload["collected_on"],
            "collegedekho:facilities",
            verification_notes=notes,
        )
