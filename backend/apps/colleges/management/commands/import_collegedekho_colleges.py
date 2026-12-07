import csv
import hashlib
import json
import os
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils.text import slugify

from apps.colleges.models import (
    College,
    CollegeCategory,
    CollegeCategoryAssignment,
    CollegeDetail,
    CollegeFacility,
    CollegePhoto,
    CollegeProgram,
    CollegeProgramExam,
    CollegeProgramSpecialization,
    CollegeSourceRecord,
    InstitutionAccreditation,
)
from apps.schools.images import (
    ImagePixelLimitError,
    ImageProcessingError,
    optimize_school_image,
)
from apps.schools.models import Facility
from apps.schools.management.commands.import_collegedekho import (
    COLLEGE_FILES,
    COURSE_FILES,
    Command as ExportParser,
    canonical_profile_url,
    clean_text,
)
from apps.schools.management.commands.utils.image_transfer import upload_college_media


DEFAULT_DATA_DIR = (
    Path(__file__).resolve().parents[6]
    / "AdmissionTeam_Reusable_Scraper"
    / "AdmissionTeam_Reusable_Scraper"
    / "output"
)
DETAIL_DATASETS = ("placements", "cutoffs", "scholarships", "faculty")
CATEGORY_MAP = {
    "Engineering": College.CATEGORY_ENGINEERING,
    "Management": College.CATEGORY_MANAGEMENT,
}


def _row_hash(row):
    payload = json.dumps(row, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(payload.encode("utf-8")).hexdigest(), payload


def _collected_date(value):
    text = clean_text(value)
    if not text:
        return None
    try:
        return date.fromisoformat(text[:10])
    except ValueError as exc:
        raise CommandError(f"Invalid source collected_on date: {text}") from exc


def _next_college_code(existing_codes):
    sequences = [
        int(code[3:])
        for code in existing_codes
        if code.startswith("CLG") and code[3:].isdigit()
    ]
    return f"CLG{max(sequences, default=0) + 1:04d}"


class Command(BaseCommand):
    help = "Import CollegeDekho exports into the separate Colleges catalogue."

    def add_arguments(self, parser):
        parser.add_argument(
            "--data-dir",
            type=Path,
            default=DEFAULT_DATA_DIR,
            help="Folder containing the current CollegeDekho CSV exports and images.",
        )
        parser.add_argument(
            "--commit",
            action="store_true",
            help="Write records to the configured database and upload available images to R2.",
        )
        parser.add_argument(
            "--publish-after-verify",
            action="store_true",
            help=(
                "After each record and its image URLs are read back from the "
                "database, mark the College verified and publish it."
            ),
        )

    def handle(self, *args, **options):
        if options["publish_after_verify"] and not options["commit"]:
            raise CommandError("--publish-after-verify requires --commit.")

        self.publish_after_verify = options["publish_after_verify"]
        data_dir = options["data_dir"].resolve()
        parser = ExportParser()
        parser.stdout = self.stdout
        parser.stderr = self.stderr
        profiles = parser._load_bulk_payload(data_dir, data_dir)
        geography, new_cities = parser._preflight_geography(profiles)
        source_rows = self._load_source_rows(data_dir, profiles)

        dataset_counts = {
            dataset: len(rows)
            for dataset, rows in source_rows.items()
        }
        image_count = sum(
            int(payload["logo_asset"] is not None)
            + int(payload["cover_asset"] is not None)
            + sum(asset["path"] is not None for asset in payload["gallery_assets"])
            for payload in profiles.values()
        )
        self.stdout.write(
            f"CollegeDekho preview: {len(profiles)} unique College records\n"
            f"  Engineering: {sum('Engineering' in p['categories'] for p in profiles.values())}; "
            f"Management: {sum('Management' in p['categories'] for p in profiles.values())}\n"
            f"  Courses: {sum(len(p['courses']) for p in profiles.values())}\n"
            f"  Additional source rows: "
            + ", ".join(f"{name}={count}" for name, count in dataset_counts.items())
            + f"\n  Images available locally: {image_count}; "
            f"cities to create: {len(new_cities)}"
        )
        if self.skipped_empty_status_rows:
            skipped = ", ".join(
                f"{name}={count}"
                for name, count in sorted(self.skipped_empty_status_rows.items())
            )
            self.stdout.write(
                f"\n  Unassociated 'no data captured' status rows excluded: {skipped}"
            )
        if not options["commit"]:
            self.stdout.write(self.style.WARNING("Preview only; no database or R2 writes were made."))
            return

        if image_count and not all(
            (
                settings.R2_ACCOUNT_ID,
                settings.R2_ACCESS_KEY_ID,
                settings.R2_SECRET_ACCESS_KEY,
                settings.R2_BUCKET_NAME,
                settings.R2_COLLEGE_BUCKET_NAME,
            )
        ):
            raise CommandError("Cloudflare R2 is not fully configured; no records were imported.")

        self.skipped_images = 0
        with ThreadPoolExecutor(max_workers=2) as image_executor:
            self._import_profiles(
                profiles,
                geography,
                source_rows,
                parser,
                image_executor,
            )
        if self.skipped_images:
            self.stdout.write(
                self.style.WARNING(
                    f"Skipped {self.skipped_images} image(s) that exceeded "
                    "safe limits or could not be decoded."
                )
            )

    def _load_source_rows(self, data_dir, profiles):
        known_urls = set(profiles)
        self.skipped_empty_status_rows = {}
        rows_by_dataset = {"profiles": [], "courses": []}
        for category in CATEGORY_MAP:
            for dataset, filename in (
                ("profiles", COLLEGE_FILES[category]),
                ("courses", COURSE_FILES[category]),
            ):
                for row_number, row in enumerate(self._read_csv(data_dir / filename), start=2):
                    source_url = canonical_profile_url(
                        row.get("source_url") or row.get("college_source_url")
                    )
                    if source_url not in known_urls:
                        raise CommandError(
                            f"{filename} row {row_number} references an unknown college profile."
                        )
                    rows_by_dataset[dataset].append((source_url, row))

        for category in CATEGORY_MAP:
            for dataset in DETAIL_DATASETS:
                filename = f"collegedekho_{category.lower()}_{dataset}.csv"
                for row_number, row in enumerate(self._read_csv(data_dir / filename), start=2):
                    raw_source_url = clean_text(row.get("college_source_url"))
                    if not raw_source_url and (
                        clean_text(row.get("record_type")).lower() == "status"
                        and clean_text(row.get("field")).lower() == "data_status"
                        and clean_text(row.get("value")).lower()
                        == "no data captured for this section"
                    ):
                        self.skipped_empty_status_rows[filename] = (
                            self.skipped_empty_status_rows.get(filename, 0) + 1
                        )
                        continue
                    if not raw_source_url:
                        raise CommandError(
                            f"{filename} row {row_number} has no college profile URL."
                        )
                    source_url = canonical_profile_url(raw_source_url)
                    if source_url not in known_urls:
                        raise CommandError(
                            f"{filename} row {row_number} references an unknown college profile."
                        )
                    rows_by_dataset.setdefault(dataset, []).append((source_url, row))

        aggregate_jsonl = data_dir / "collegedekho_all_colleges.jsonl"
        for category in CATEGORY_MAP:
            path = data_dir / f"collegedekho_{category.lower()}_colleges.jsonl"
            self._validate_jsonl_profiles(
                path,
                expected_urls={
                    source_url
                    for source_url, payload in profiles.items()
                    if category in payload["categories"]
                },
            )
        self._validate_jsonl_profiles(
            aggregate_jsonl,
            expected_urls=known_urls,
            imported_rows=rows_by_dataset.setdefault("profiles_jsonl", []),
        )

        return rows_by_dataset

    def _validate_jsonl_profiles(self, path, *, expected_urls, imported_rows=None):
        if not path.is_file():
            raise CommandError(f"Missing input file: {path}")
        found_urls = set()
        with path.open("rb") as handle:
            while True:
                offset = handle.tell()
                line = handle.readline()
                if not line:
                    break
                try:
                    row = json.loads(line)
                except json.JSONDecodeError as exc:
                    raise CommandError(
                        f"{path.name} contains invalid JSON at line "
                        f"{len(found_urls) + 1}."
                    ) from exc
                if not isinstance(row, dict):
                    raise CommandError(
                        f"{path.name} line {len(found_urls) + 1} must be a JSON object."
                    )
                source_url = canonical_profile_url(row.get("source_url"))
                if not source_url or source_url in found_urls:
                    raise CommandError(
                        f"{path.name} contains a missing or duplicate profile URL."
                    )
                found_urls.add(source_url)
                if imported_rows is not None:
                    imported_rows.append(
                        (
                            source_url,
                            {
                                "_jsonl_path": str(path),
                                "_jsonl_offset": offset,
                            },
                        )
                    )
        if found_urls != expected_urls:
            missing = len(expected_urls - found_urls)
            unexpected = len(found_urls - expected_urls)
            raise CommandError(
                f"{path.name} does not match the CSV profile set "
                f"(missing={missing}, unexpected={unexpected})."
            )
        return found_urls

    def _read_csv(self, path):
        if not path.is_file():
            raise CommandError(f"Missing input file: {path}")
        with path.open(encoding="utf-8-sig", newline="") as handle:
            return list(csv.DictReader(handle))

    def _import_profiles(self, profiles, geography, source_rows, parser, image_executor):
        category_records = {
            source_category: CollegeCategory.objects.get_or_create(
                category=college_category
            )[0]
            for source_category, college_category in CATEGORY_MAP.items()
        }
        image_cache = {}
        source_rows_by_url = {}
        for dataset, rows in source_rows.items():
            for source_url, row in rows:
                source_rows_by_url.setdefault(source_url, []).append((dataset, row))
        totals = {
            "created": 0,
            "matched": 0,
            "programs": 0,
            "facilities": 0,
            "source_rows": 0,
            "photos": 0,
            "published": 0,
        }
        completed_profiles = set(
            CollegeSourceRecord.objects.filter(dataset="profiles_jsonl").values_list(
                "college_id",
                "payload_hash",
            )
        )
        existing_codes = list(
            College.objects.order_by().values_list("college_code", flat=True)
        )

        for source_url, payload in sorted(profiles.items()):
            country, state, city = geography[source_url]
            if city is None:
                city = parser._create_source_city(state, payload)

            college, created = self._find_college(payload)
            profile_row = next(
                (
                    row
                    for dataset, row in source_rows_by_url.get(source_url, ())
                    if dataset == "profiles_jsonl"
                ),
                None,
            )
            if not created and profile_row is not None:
                profile_hash, _ = self._source_record_values(
                    "profiles_jsonl",
                    profile_row,
                )
                if (college.pk, profile_hash) in completed_profiles:
                    assigned_categories = set(
                        CollegeCategoryAssignment.objects.filter(
                            college=college
                        ).values_list("category__category", flat=True)
                    )
                    expected_categories = {
                        CATEGORY_MAP[category]
                        for category in payload["categories"]
                    }
                    if expected_categories <= assigned_categories:
                        with transaction.atomic():
                            self._save_detail(college, payload)
                            totals["programs"] += self._save_programs(college, payload)
                            self._save_accreditations(college, payload)
                            totals["facilities"] += self._save_facilities(college, payload)
                            totals["source_rows"] += self._save_source_records(
                                college,
                                source_rows_by_url.get(source_url, ()),
                            )
                        if self.publish_after_verify:
                            self._verify_and_publish(
                                college.pk,
                                payload["metadata"],
                                expected_logo_url=college.logo_url,
                                expected_cover_image_url=college.cover_image_url,
                            )
                            totals["published"] += 1
                        totals["matched"] += 1
                        continue

            media = self._prepare_media(
                college,
                payload,
                image_cache,
                image_executor,
            )
            if self.publish_after_verify:
                self._verify_media_import_complete(source_url, payload, media)
            with transaction.atomic():
                college_code = _next_college_code(existing_codes)
                college, created = self._save_college(
                    college,
                    payload,
                    (country, state, city),
                    media,
                    college_code=college_code,
                    publish_after_verify=self.publish_after_verify,
                )
                if created:
                    existing_codes.append(college.college_code)
                    self._move_profile_source_records(source_url, college)
                totals["created"] += int(created)
                totals["matched"] += int(not created)
                for category in payload["categories"]:
                    assignment, _ = CollegeCategoryAssignment.objects.get_or_create(
                        college=college,
                        category=category_records[category],
                    )
                self._save_detail(college, payload)
                totals["programs"] += self._save_programs(college, payload)
                self._save_accreditations(college, payload)
                totals["facilities"] += self._save_facilities(college, payload)
                totals["photos"] += self._save_photos(college, payload, media)
                totals["source_rows"] += self._save_source_records(
                    college,
                    source_rows_by_url.get(source_url, ()),
                )

            if self.publish_after_verify:
                self._verify_and_publish(
                    college.pk,
                    payload["metadata"],
                    expected_logo_url=college.logo_url,
                    expected_cover_image_url=college.cover_image_url,
                    expected_gallery_urls={
                        image_url
                        for _sort_order, _asset, image_url in media["gallery"]
                    },
                )
                totals["published"] += 1

        self.stdout.write(
            self.style.SUCCESS(
                "CollegeDekho College import complete: "
                f"created={totals['created']}, matched={totals['matched']}, "
                f"programs={totals['programs']}, facilities={totals['facilities']}, "
                f"source rows={totals['source_rows']}, "
                f"photos={totals['photos']}, published={totals['published']}."
            )
        )

    def _find_college(self, payload):
        metadata = payload["metadata"]
        source_url = metadata["source_url"]
        matches = list(
            College.objects.filter(source_url__iexact=source_url)[:2]
        )
        if len(matches) > 1:
            raise CommandError(
                f"Multiple College records match {metadata['name']!r}; resolve duplicates first."
            )
        return (matches[0] if matches else None), not matches

    def _move_profile_source_records(self, source_url, college):
        CollegeSourceRecord.objects.filter(source_url=source_url).exclude(
            college=college
        ).update(college=college)

    def _save_college(
        self,
        existing,
        payload,
        geography,
        media,
        *,
        college_code,
        publish_after_verify=False,
    ):
        metadata = payload["metadata"]
        country, state, city = geography
        source_url = metadata["source_url"]
        values = {
            "college_code": college_code,
            "college_name": metadata["name"],
            "country": country,
            "state": state,
            "city": city,
            "address": metadata["address"],
            "locality": metadata["locality"],
            "pincode": metadata["pincode"],
            "phone": metadata["phone"],
            "email": metadata["email"],
            "website": metadata["website"],
            "about": metadata["description"],
            "established_year": self._year(metadata.get("established_year")),
            "ownership": clean_text(metadata.get("ownership")),
            "institution_type": clean_text(metadata.get("institution_type")),
            "source_name": "CollegeDekho",
            "source_url": source_url,
            "logo_url": media["logo_url"] or "",
            "cover_image_url": media["cover_url"] or "",
        }
        created = existing is None
        if created:
            if publish_after_verify:
                values["status"] = False
            base_slug = slugify(metadata["name"])[:290] or "college"
            slug = base_slug
            if College.objects.filter(slug=slug).exists():
                slug = f"{base_slug}-{college_code[-8:].lower()}"
            existing = College.objects.create(slug=slug, **values)
        else:
            changed = []
            for field, value in values.items():
                if value and not getattr(existing, field):
                    setattr(existing, field, value)
                    changed.append(field)
            if changed:
                existing.save(update_fields=changed)
        return existing, created

    def _verify_and_publish(
        self,
        college_id,
        metadata,
        *,
        expected_logo_url=None,
        expected_cover_image_url=None,
        expected_gallery_urls=(),
    ):
        with transaction.atomic():
            college = College.objects.select_for_update().get(pk=college_id)
            expected_source_url = canonical_profile_url(metadata["source_url"])
            if (
                college.college_name != metadata["name"]
                or canonical_profile_url(college.source_url) != expected_source_url
            ):
                raise CommandError(
                    f"College {college_id} did not match its saved profile data."
                )

            for field, expected_url in (
                ("logo_url", expected_logo_url),
                ("cover_image_url", expected_cover_image_url),
            ):
                if expected_url is not None and getattr(college, field) != expected_url:
                    raise CommandError(
                        f"College {college_id} did not retain its {field}."
                    )

            saved_gallery_urls = set(
                CollegePhoto.objects.filter(college_id=college_id).values_list(
                    "image_url",
                    flat=True,
                )
            )
            if not set(expected_gallery_urls) <= saved_gallery_urls:
                raise CommandError(
                    f"College {college_id} did not retain all gallery image URLs."
                )

            college.status = True
            college.verification_status = "VERIFIED"
            college.save(update_fields=["status", "verification_status", "updated_at"])
            return college

    def _verify_media_import_complete(self, source_url, payload, media):
        assets = [
            payload["logo_asset"],
            payload["cover_asset"],
            *payload["gallery_assets"],
        ]
        expected_uploads = sum(
            asset is not None and asset["path"] is not None
            for asset in assets
        )
        imported_uploads = (
            int(bool(media["logo_url"]))
            + int(bool(media["cover_url"]))
            + len(media["gallery"])
        )
        if imported_uploads != expected_uploads:
            raise CommandError(
                f"College {source_url} has images that failed to import; "
                "publication was withheld."
            )

    def _save_detail(self, college, payload):
        metadata = payload["metadata"]
        ownership = {
            "private": CollegeDetail.OWNERSHIP_PRIVATE,
            "government": CollegeDetail.OWNERSHIP_GOVERNMENT,
            "public": CollegeDetail.OWNERSHIP_GOVERNMENT,
            "deemed": CollegeDetail.OWNERSHIP_DEEMED,
            "autonomous": CollegeDetail.OWNERSHIP_AUTONOMOUS,
            "central": CollegeDetail.OWNERSHIP_CENTRAL,
        }.get(clean_text(metadata.get("ownership")).lower())
        detail, _ = CollegeDetail.objects.get_or_create(college=college)
        if ownership and not detail.ownership_type:
            detail.ownership_type = ownership
            detail.save(update_fields=["ownership_type"])
        affiliation = clean_text(metadata.get("affiliation"))
        if affiliation:
            self._save_source_record(
                college,
                "affiliations",
                {
                    "source": "CollegeDekho",
                    "source_url": metadata["source_url"],
                    "collected_on": payload["collected_on"].isoformat(),
                    "value": affiliation,
                },
                fact_scope="AFFILIATION",
                fact_key="affiliation",
                source_url=metadata["source_url"],
                collected_on=payload["collected_on"],
            )

    def _save_programs(self, college, payload):
        count = 0
        for course in payload["courses"]:
            program, created = CollegeProgram.objects.get_or_create(
                institution=college,
                program_name=course["name"],
                degree_type=course["degree_type"],
                specialization=course["specialization"],
                defaults={
                    "degree_level": course["degree_level"],
                    "duration_years": course["duration_years"],
                    "eligibility_criteria": course["eligibility"],
                    "accepted_exams": ", ".join(course["exams"]),
                    "fee_source_text": course["fee_source_text"],
                    "fee_source_url": course["source_url"] if course["fee_source_text"] else "",
                    "source_url": course.get("source_url", ""),
                    "eligibility_source_url": course.get("eligibility_url", ""),
                    "entrance_exams_source_url": course.get("exams_url", ""),
                },
            )
            count += int(created)
            if not created:
                updates = {}
                for field, value in (
                    ("degree_level", course.get("degree_level")),
                    ("duration_years", course.get("duration_years")),
                    ("eligibility_criteria", course.get("eligibility", "")),
                    ("accepted_exams", ", ".join(course.get("exams", []))),
                    ("fee_source_text", course.get("fee_source_text", "")),
                    (
                        "fee_source_url",
                        course.get("source_url", "") if course.get("fee_source_text") else "",
                    ),
                    ("source_url", course.get("source_url", "")),
                    ("eligibility_source_url", course.get("eligibility_url", "")),
                    ("entrance_exams_source_url", course.get("exams_url", "")),
                ):
                    if value is not None and value != "" and not getattr(program, field):
                        updates[field] = value
                if updates:
                    for field, value in updates.items():
                        setattr(program, field, value)
                    program.save(update_fields=list(updates) + ["updated_at"])
            for index, name in enumerate(course["specialization"].split(";")):
                name = clean_text(name)
                if name:
                    CollegeProgramSpecialization.objects.get_or_create(
                        program=program,
                        name=name,
                        defaults={"sort_order": index},
                    )
            for index, name in enumerate(course["exams"]):
                CollegeProgramExam.objects.get_or_create(
                    program=program,
                    exam_name=name,
                    defaults={"sort_order": index},
                )
        return count

    def _save_facilities(self, college, payload):
        names = list(dict.fromkeys(clean_text(name) for name in payload["facilities"] if clean_text(name)))
        added = 0
        for name in names:
            matches = list(Facility.objects.filter(facility_name__iexact=name)[:2])
            if len(matches) == 1:
                _link, created = CollegeFacility.objects.get_or_create(
                    college=college,
                    facility=matches[0],
                    defaults={"available": True},
                )
                added += int(created)

        if names:
            metadata = payload["metadata"]
            self._save_source_record(
                college,
                "facilities",
                {
                    "source": "CollegeDekho",
                    "source_url": metadata["source_url"],
                    "collected_on": payload["collected_on"].isoformat(),
                    "facilities": names,
                },
                fact_scope="FACILITIES",
                fact_key="facilities",
                source_url=metadata["source_url"],
                collected_on=payload["collected_on"],
            )
        return added

    def _save_accreditations(self, college, payload):
        for item in payload.get("accreditations", []):
            source, _ = self._save_source_record(
                college,
                "accreditations",
                {"label": item["label"], "source_url": payload["metadata"]["source_url"]},
                fact_scope=CollegeSourceRecord.SCOPE_ACCREDITATION,
                fact_key=item["body"].lower(),
                source_url=payload["metadata"]["source_url"],
                collected_on=payload["collected_on"],
            )
            InstitutionAccreditation.objects.get_or_create(
                college=college,
                body=item["body"],
                kind=item["kind"],
                grade_or_status=item["grade"],
                defaults={"fact_source": source},
            )

    def _save_source_record(
        self,
        college,
        dataset,
        row,
        *,
        fact_scope="",
        fact_key="",
        source_url="",
        collected_on=None,
    ):
        payload_hash, defaults = self._source_record_values(
            dataset,
            row,
            fact_scope=fact_scope,
            fact_key=fact_key,
            source_url=source_url,
            collected_on=collected_on,
        )
        return CollegeSourceRecord.objects.get_or_create(
            college=college,
            dataset=dataset,
            payload_hash=payload_hash,
            defaults=defaults,
        )

    def _save_source_records(self, college, rows):
        records = []
        for dataset, row in rows:
            payload_hash, values = self._source_record_values(dataset, row)
            records.append(
                CollegeSourceRecord(
                    college=college,
                    dataset=dataset,
                    payload_hash=payload_hash,
                    **values,
                )
            )
        CollegeSourceRecord.objects.bulk_create(
            records,
            batch_size=500,
            ignore_conflicts=True,
        )
        return len(records)

    def _source_record_values(
        self,
        dataset,
        row,
        *,
        fact_scope="",
        fact_key="",
        source_url="",
        collected_on=None,
    ):
        if "_jsonl_path" in row:
            path = Path(row["_jsonl_path"])
            with path.open("rb") as handle:
                handle.seek(row["_jsonl_offset"])
                row = json.loads(handle.readline())
        payload_hash, serialized = _row_hash(row)
        source_url = (
            source_url
            or clean_text(row.get("source_url"))
            or clean_text(row.get("college_source_url"))
        )
        if source_url:
            source_url = canonical_profile_url(source_url)
        collected_on = collected_on or _collected_date(row.get("collected_on"))
        return payload_hash, {
            "fact_scope": fact_scope or dataset.upper()[:32],
            "fact_key": fact_key or dataset,
            "source_name": clean_text(row.get("source")) or "CollegeDekho",
            "source_url": source_url,
            "collected_on": collected_on,
            "section_name": clean_text(row.get("section_name")),
            "section_type": clean_text(row.get("section_type")),
            "record_type": clean_text(row.get("record_type")),
            "heading": clean_text(row.get("heading")),
            "page_title": clean_text(row.get("page_title")),
            "field": clean_text(row.get("field")),
            "value": clean_text(row.get("value")),
            "verification_notes": (
                "Captured from CollegeDekho; requires independent verification "
                "before publication."
            ),
            "payload": json.loads(serialized),
        }

    def _prepare_media(self, college, payload, cache, image_executor):
        media = {"logo_url": "", "cover_url": "", "gallery": []}
        assets = [
            ("logo", payload["logo_asset"]),
            ("cover", payload["cover_asset"]),
        ] + [
            ("gallery", asset)
            for asset in payload["gallery_assets"]
        ]
        futures = {}
        for role, asset in assets:
            if asset is None or asset["path"] is None:
                continue
            key = (str(asset["path"]), role)
            if key not in futures:
                futures[key] = image_executor.submit(
                    self._publish_asset,
                    college,
                    asset,
                    role,
                    cache,
                )

        for role, asset in assets[:2]:
            if asset is not None and asset["path"] is not None:
                media[f"{role}_url"] = self._image_url(
                    futures[(str(asset["path"]), role)],
                    asset,
                )

        for index, asset in enumerate(payload["gallery_assets"]):
            if asset is None or asset["path"] is None:
                continue
            url = self._image_url(
                futures[(str(asset["path"]), "gallery")],
                asset,
            )
            if url:
                media["gallery"].append((index, asset, url))
        return media

    def _image_url(self, future, asset):
        try:
            return future.result()
        except (ImagePixelLimitError, ImageProcessingError) as exc:
            self.skipped_images += 1
            self.stderr.write(
                self.style.WARNING(
                    f"Skipping unprocessable image {asset['url']}: {exc}"
                )
            )
            return ""

    def _publish_asset(self, college, asset, role, cache):
        if asset is None or asset["path"] is None:
            return ""
        key = (str(asset["path"]), role)
        if key in cache:
            return cache[key]
        source_bytes = asset["path"].read_bytes()
        optimized = optimize_school_image(
            source_bytes,
            add_watermark=role != "logo",
            watermark_opacity={"cover": 0.20, "gallery": 0.30}.get(role, 0.30),
        )
        digest = hashlib.sha256(optimized).hexdigest()
        filename = f"cdk-{digest}.webp"
        cache[key] = upload_college_media(
            optimized,
            filename,
            content_type="image/webp",
            skip_existing=True,
        )
        return cache[key]

    def _save_photos(self, college, payload, media):
        created = 0
        for sort_order, asset, image_url in media["gallery"]:
            _photo, was_created = CollegePhoto.objects.get_or_create(
                college=college,
                image_url=image_url,
                defaults={
                    "source_url": asset["url"],
                    "category": "CAMPUS",
                    "sort_order": sort_order,
                },
            )
            created += int(was_created)
        return created

    def _year(self, value):
        text = clean_text(value)
        if not text:
            return None
        if not text.isdigit() or len(text) != 4:
            raise CommandError(f"Invalid established year: {text}")
        return int(text)
