"""
Management command to import BoardingEdu schools into AdmissionTeam.

Usage examples:
  $ python manage.py import_boardingedu --source-data path/to/data.json --dry-run --print-json
  $ python manage.py import_boardingedu --source-data path/to/data.csv --delete-dummy
"""

import csv
import json
import codecs
import pathlib
import datetime
from typing import List, Dict, Any

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils.text import slugify

from apps.schools.models import School, SchoolType, GalleryImage
from apps.geography.models import Country, State, City

# Import the image utilities we create elsewhere
from .utils.watermark import process_image_and_upload

# Adjust this to point at the root of the original BoardingEdu media folder
SOURCE_ROOT = pathlib.Path(r"D:\MY FILES\Music\BoardingEdu")


class Command(BaseCommand):
    help = "Import BoardingEdu schools into AdmissionTeam"

    def add_arguments(self, parser):
        parser.add_argument(
            "--source-data",
            type=str,
            required=True,
            help="Path to a JSON or CSV file exported from BoardingEdu containing school records.",
        )
        parser.add_argument(
            "--dry-run",
            action="store_true",
            help="Do not write to the DB or upload images.",
        )
        parser.add_argument(
            "--limit",
            type=int,
            default=None,
            help="Maximum number of records to process.",
        )
        parser.add_argument(
            "--print-json",
            action="store_true",
            help="Print a JSON report of what would be imported (useful with --dry-run).",
        )
        parser.add_argument(
            "--delete-dummy",
            action="store_true",
            help="Delete the placeholder dummy school before importing.",
        )
        parser.add_argument(
            "--batch-size",
            type=int,
            default=100,
            help="Number of records to commit per transaction batch.",
        )

    # --------------------------------------------------------------------
    # Helper methods
    # --------------------------------------------------------------------
    def _load_source(self, path: pathlib.Path) -> List[Dict[str, Any]]:
    if path.suffix.lower() == ".json":
        # ---------- try UTF‑8 ----------
        try:
            with path.open("r", encoding="utf-8") as f:
                return json.load(f)
        except UnicodeDecodeError:
            # ---------- try UTF‑16‑LE ----------
            try:
                with path.open("r", encoding="utf-16") as f:
                    return json.load(f)
            except UnicodeDecodeError:
                # ---------- final fallback ----------
                with path.open("r", encoding="latin-1") as f:
                    return json.load(f)
    elif path.suffix.lower() == ".csv":
        # CSV files are usually UTF‑8; if you hit encoding issues, apply the same pattern.
        try:
            with path.open("r", encoding="utf-8") as f:
                reader = csv.DictReader(f)
                return list(reader)
        except UnicodeDecodeError:
            with path.open("r", encoding="utf-16") as f:
                reader = csv.DictReader(f)
                return list(reader)
    else:
        raise CommandError("Unsupported source file type – use .json or .csv")

    def _delete_dummy(self):
        """Delete the placeholder dummy school if it exists."""
        dummy = School.objects.filter(school_name__icontains="dummy").first()
        if dummy:
            dummy.delete()
            self.stdout.write(self.style.SUCCESS("Dummy school removed"))
        else:
            self.stdout.write(self.style.NOTICE("No dummy school found"))

    def _commit_batch(
        self,
        batch: List[tuple],
        created: int,
        updated: int,
        skipped: int,
    ) -> tuple:
        """Commit a batch of schools within a transaction."""
        with transaction.atomic():
            for school, is_new, st_objs in batch:
                school.save()
                if st_objs:
                    school.school_types.set(st_objs)
                if is_new:
                    created += 1
                else:
                    updated += 1
        return created, updated, skipped

    # --------------------------------------------------------------------
    # Main command logic
    # --------------------------------------------------------------------
    def handle(self, *args, **options):
        source_path = pathlib.Path(options["source_data"])
        if not source_path.exists():
            raise CommandError(f"Source file not found: {source_path}")

        if options["delete_dummy"]:
            self._delete_dummy()

        records = self._load_source(source_path)

        if options["limit"]:
            records = records[: options["limit"]]

        manifest_rows: List[Dict[str, Any]] = []
        created, updated, skipped = 0, 0, 0
        batch: List[tuple] = []

        for idx, rec in enumerate(records, start=1):
            # ------------------------------------------------------------
            # 1️⃣ Resolve or create the School instance (upsert logic)
            # ------------------------------------------------------------
            school_code = rec.get("school_code") or f"MIGRATE-{rec.get('id') or idx}"
            try:
                school = School.objects.get(school_code=school_code)
                is_new = False
            except School.DoesNotExist:
                school = School(school_code=school_code)
                is_new = True

            # ------------------------------------------------------------
            # 2️⃣ Map simple fields
            # ------------------------------------------------------------
            school.school_name = rec.get("name", "Unnamed School")
            school.slug = rec.get("slug") or slugify(school.school_name)
            school.address = rec.get("address", "")
            school.phone = rec.get("phone", "")
            school.email = rec.get("email", "")
            school.website = rec.get("website", "")
            school.about = rec.get("description", "")
            school.principal_name = rec.get("principal_name", "")
            school.gender = rec.get("gender", School.GENDER_COED)
            school.institution_category = School.CATEGORY_BOARDING_SCHOOL

            # ------------------------------------------------------------
            # 3️⃣ Geography lookup (Country/State/City)
            # ------------------------------------------------------------
            country_name = rec.get("country")
            state_name = rec.get("state")
            city_name = rec.get("city")
            try:
                school.country = Country.objects.get(name__iexact=country_name)
                school.state = State.objects.get(
                    name__iexact=state_name, country=school.country
                )
                school.city = City.objects.get(
                    name__iexact=city_name, state=school.state
                )
            except Exception as exc:
                self.stderr.write(
                    self.style.WARNING(
                        f"Geography lookup failed for record {school_code}: {exc}"
                    )
                )
                # leave fields empty – validation will flag later

            # ------------------------------------------------------------
            # 4️⃣ Many‑to‑many SchoolType handling
            # ------------------------------------------------------------
            school_type_codes = rec.get("school_type_codes", [])
            school_type_objs = []
            for code in school_type_codes:
                try:
                    st = SchoolType.objects.get(type_code=code)
                    school_type_objs.append(st)
                except SchoolType.DoesNotExist:
                    self.stderr.write(
                        self.style.WARNING(
                            f"Missing SchoolType {code} – skipping for {school_code}"
                        )
                    )

            # ------------------------------------------------------------
            # 5️⃣ Image handling (covers, logos, gallery) – only when not dry‑run
            # ------------------------------------------------------------
            if not options["dry_run"]:
                # Cover image (watermarked, 30 % opacity)
                cover_rel = rec.get("cover_image")
                if cover_rel:
                    src_path = SOURCE_ROOT / cover_rel
                    dest_url = process_image_and_upload(
                        src_path=src_path,
                        asset_type="cover",
                        school_slug=school.slug,
                        school_id=school.id,
                    )
                    school.school_image_url = dest_url
                    manifest_rows.append(
                        {
                            "source_path": str(src_path),
                            "asset_type": "cover",
                            "school_slug": school.slug,
                            "dest_url": dest_url,
                        }
                    )

                # Logo image (no watermark)
                logo_rel = rec.get("logo_image")
                if logo_rel:
                    src_path = SOURCE_ROOT / logo_rel
                    dest_url = process_image_and_upload(
                        src_path=src_path,
                        asset_type="logo",
                        school_slug=school.slug,
                        school_id=school.id,
                    )
                    school.school_logo_url = dest_url
                    manifest_rows.append(
                        {
                            "source_path": str(src_path),
                            "asset_type": "logo",
                            "school_slug": school.slug,
                            "dest_url": dest_url,
                        }
                    )

                # Gallery images (watermarked, 50 % opacity)
                gallery_rels = rec.get("gallery_images", [])
                for rel in gallery_rels:
                    src_path = SOURCE_ROOT / rel
                    dest_url = process_image_and_upload(
                        src_path=src_path,
                        asset_type="gallery",
                        school_slug=school.slug,
                        school_id=school.id,
                    )
                    # Create a GalleryImage record (if the model exists)
                    GalleryImage.objects.create(
                        school=school,
                        image_url=dest_url,
                        alt_text=rec.get("name", ""),
                    )
                    manifest_rows.append(
                        {
                            "source_path": str(src_path),
                            "asset_type": "gallery",
                            "school_slug": school.slug,
                            "dest_url": dest_url,
                        }
                    )

            # ------------------------------------------------------------
            # 6️⃣ Queue the school for batch commit
            # ------------------------------------------------------------
            batch.append((school, is_new, school_type_objs))
            if len(batch) >= options["batch_size"]:
                created, updated, skipped = self._commit_batch(
                    batch, created, updated, skipped
                )
                batch.clear()
                self.stdout.write(
                    self.style.SUCCESS(f"Processed {idx}/{len(records)} records…")
                )

        # Commit any remaining items
        if batch:
            created, updated, skipped = self._commit_batch(
                batch, created, updated, skipped
            )

        # ------------------------------------------------------------
        # 7️⃣ Write image manifest CSV
        # ------------------------------------------------------------
        manifest_path = (
            pathlib.Path("backend") / "imports"
        ) / f"import_manifest_{datetime.datetime.now():%Y%m%d_%H%M%S}.csv"
        manifest_path.parent.mkdir(parents=True, exist_ok=True)
        with manifest_path.open("w", newline="", encoding="utf-8") as mf:
            fieldnames = ["source_path", "asset_type", "school_slug", "dest_url"]
            writer = csv.DictWriter(mf, fieldnames=fieldnames)
            writer.writeheader()
            writer.writerows(manifest_rows)

        self.stdout.write(self.style.SUCCESS(f"Image manifest written to {manifest_path}"))

        # ------------------------------------------------------------
        # 8️⃣ Final JSON report (if requested)
        # ------------------------------------------------------------
        report = {
            "total_records": len(records),
            "created": created,
            "updated": updated,
            "skipped": skipped,
            "dry_run": options["dry_run"],
            "manifest": str(manifest_path),
        }

        if options["print_json"]:
            self.stdout.write(json.dumps(report, indent=2))
        else:
            self.stdout.write(
                self.style.SUCCESS(
                    f"Import finished – created {created}, updated {updated}, skipped {skipped}."
                )
            )