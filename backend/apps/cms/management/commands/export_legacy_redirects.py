import csv
import json
import re
import unicodedata
from collections import defaultdict
from pathlib import Path
from urllib.parse import unquote, urlsplit

from django.core.management.base import BaseCommand, CommandError
from django.utils.text import slugify
from openpyxl import load_workbook
from openpyxl.utils.exceptions import InvalidFileException

from apps.colleges.models import College
from apps.colleges.querysets import public_college_queryset
from apps.cms.management.commands.export_legacy_listing_seo import (
    infer_listing_type,
    resolve_legacy_listing_target,
)
from apps.cms.management.commands.import_legacy_listing_seo import normalise_path
from apps.schools.models import School, normalized_institution_name
from apps.schools.querysets import public_school_queryset


ALLOWED_HOSTS = {"admissionteam.com", "www.admissionteam.com"}
CSV_FIELDS = (
    "source_url",
    "source_path",
    "target_path",
    "mapping_status",
    "source_status",
    "redirect_only",
    "listing_type",
    "filters_json",
    "title",
    "description",
    "keywords_json",
    "heading",
    "intro",
    "read_more",
    "robots",
    "academic_year_code",
)
STATIC_TARGETS = {
    "/contact-us/": "/contact/",
    "/privacy-policy/": "/privacy/",
    "/forgot-password/": "/reset-password/",
    "/find-best-college/": "/colleges/",
}
UUID_PATTERN = re.compile(
    r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$",
    re.IGNORECASE,
)


def seo_slug(value):
    normalized = unicodedata.normalize("NFKD", value or "")
    ascii_value = normalized.encode("ascii", "ignore").decode("ascii")
    ascii_value = ascii_value.lower().strip().replace("?", "").replace("&", " and ")
    return re.sub(r"[^a-z0-9]+", "-", ascii_value).strip("-")


def unique_candidates(values):
    return list({(kind, str(obj.pk)): (kind, obj) for kind, obj in values}.values())


def build_profile_indexes():
    by_slug = defaultdict(list)
    by_name = defaultdict(list)
    for kind, queryset, name_field in (
        ("school", public_school_queryset().select_related("country", "state", "city"), "school_name"),
        ("college", public_college_queryset().select_related("country", "state", "city"), "college_name"),
    ):
        for institution in queryset:
            by_slug[seo_slug(institution.slug)].append((kind, institution))
            by_slug[slugify(institution.slug)].append((kind, institution))
            by_name[normalized_institution_name(getattr(institution, name_field))].append(
                (kind, institution)
            )
    return by_slug, by_name


def profile_target(kind, institution):
    country = seo_slug(institution.country.slug)
    state = seo_slug(institution.state.slug)
    city = seo_slug(institution.city.slug)
    slug = institution.slug
    name = institution.school_name if kind == "school" else institution.college_name
    if kind == "school" and UUID_PATTERN.fullmatch(slug):
        slug = name
    profile_slug = seo_slug(slug or name)
    resource = "school" if kind == "school" else "college"
    return f"/{country}/{state}/{city}/{resource}/{profile_slug}/"


def resolve_profile_target(path, indexes):
    parts = [unquote(part) for part in path.strip("/").split("/")]
    if len(parts) != 3 or parts[0].casefold() != "vendor-details":
        return "", "unsupported"
    old_slug = parts[1]
    by_slug, by_name = indexes
    candidates = unique_candidates(
        by_slug.get(seo_slug(old_slug), [])
        + by_slug.get(slugify(old_slug), [])
    )
    if not candidates:
        candidates = unique_candidates(
            by_name.get(normalized_institution_name(old_slug.replace("-", " ")), [])
        )
    if len(candidates) != 1:
        return "", "ambiguous_profile" if candidates else "unmatched_profile"
    kind, institution = candidates[0]
    return profile_target(kind, institution), "mapped_profile"


def clean_text(value):
    return " ".join(str(value or "").split())


class Command(BaseCommand):
    help = "Export redirect candidates from the old URL crawl workbook."

    def add_arguments(self, parser):
        parser.add_argument("workbook")
        parser.add_argument("--output", default="legacy_all_redirects.csv")
        parser.add_argument("--listing-copy-csv", default="")

    def handle(self, *args, **options):
        workbook_path = Path(options["workbook"])
        if not workbook_path.is_file():
            raise CommandError(f"Workbook not found: {workbook_path}")
        try:
            workbook = load_workbook(workbook_path, read_only=True, data_only=True)
        except (OSError, InvalidFileException) as error:
            raise CommandError(f"Could not read the URL crawl workbook: {error}") from error
        if "Full URL Crawl" not in workbook.sheetnames:
            raise CommandError("The workbook must contain a 'Full URL Crawl' sheet.")

        worksheet = workbook["Full URL Crawl"]
        row_iterator = worksheet.iter_rows(values_only=True)
        headers = next(row_iterator, None)
        if not headers:
            raise CommandError("The 'Full URL Crawl' sheet is empty.")
        header_indexes = {str(value).strip(): index for index, value in enumerate(headers) if value}
        required_headers = {"Address", "Status Code", "Title 1", "Meta Description 1"}
        missing_headers = required_headers - set(header_indexes)
        if missing_headers:
            raise CommandError(
                "The 'Full URL Crawl' sheet is missing columns: "
                + ", ".join(sorted(missing_headers))
            )

        listing_copy = {}
        listing_copy_path = options["listing_copy_csv"]
        if listing_copy_path:
            copy_path = Path(listing_copy_path)
            if not copy_path.is_file():
                raise CommandError(f"Listing copy CSV not found: {copy_path}")
            with copy_path.open(encoding="utf-8-sig", newline="") as stream:
                for copy_row in csv.DictReader(stream):
                    source = copy_row.get("source_path") or copy_row.get("source_url") or ""
                    if source.strip():
                        listing_copy[normalise_path(source, "source_path")] = copy_row

        profile_indexes = build_profile_indexes()
        rows = []
        seen_sources = {}
        for workbook_row in row_iterator:
            source_url = clean_text(workbook_row[header_indexes["Address"]])
            if not source_url:
                continue
            parsed = urlsplit(source_url)
            if parsed.hostname and parsed.hostname.casefold() not in ALLOWED_HOSTS:
                raise CommandError(f"Workbook contains a non-legacy URL: {source_url}")
            if not parsed.hostname:
                raise CommandError(f"Workbook URL is missing a host: {source_url}")
            source_path = normalise_path(source_url, "source_path")
            source_status = clean_text(workbook_row[header_indexes["Status Code"]])
            title = clean_text(workbook_row[header_indexes["Title 1"]])
            description = clean_text(workbook_row[header_indexes["Meta Description 1"]])
            if title.casefold() == "error":
                title = ""
            row = {
                "source_url": source_url,
                "source_path": source_path,
                "target_path": "",
                "mapping_status": "",
                "source_status": source_status,
                "redirect_only": "true",
                "listing_type": "",
                "filters_json": "{}",
                "title": "",
                "description": "",
                "keywords_json": "[]",
                "heading": "",
                "intro": "",
                "read_more": "",
                "robots": "index,follow",
                "academic_year_code": "",
            }

            if source_path.startswith("/vendor-details/"):
                target_path, status = resolve_profile_target(source_path, profile_indexes)
                row["target_path"] = target_path
                row["mapping_status"] = status
            elif source_path in STATIC_TARGETS:
                row["target_path"] = STATIC_TARGETS[source_path]
                row["mapping_status"] = "mapped_static"
            else:
                target_path, filters, status = resolve_legacy_listing_target(source_path)
                if target_path:
                    listing_type = infer_listing_type(source_path, title)
                    row["target_path"] = target_path
                    row["filters_json"] = json.dumps(filters, ensure_ascii=False)
                    row["mapping_status"] = "mapped_listing" if listing_type else "mapped_static"
                    if listing_type:
                        row["redirect_only"] = "false"
                        row["listing_type"] = listing_type
                        row["title"] = title[:240]
                        row["description"] = description[:1000]
                        row["intro"] = description
                        copy_row = listing_copy.get(source_path)
                        if copy_row:
                            for field in ("title", "description", "heading", "intro", "read_more", "robots"):
                                value = clean_text(copy_row.get(field))
                                if value:
                                    row[field] = value
                            row["keywords_json"] = copy_row.get("keywords_json") or "[]"
                    else:
                        row["redirect_only"] = "true"
                else:
                    row["mapping_status"] = status

            if row["target_path"] and len(row["target_path"]) > 500:
                row["target_path"] = ""
                row["mapping_status"] = "target_too_long"
            if row["target_path"] and row["redirect_only"] == "false" and len(row["target_path"]) > 240:
                row["target_path"] = ""
                row["mapping_status"] = "seo_key_too_long"

            previous = seen_sources.get(source_path)
            if previous is not None:
                if previous["target_path"] != row["target_path"]:
                    previous["target_path"] = ""
                    previous["mapping_status"] = "source_conflict"
                continue
            seen_sources[source_path] = row
            rows.append(row)

        self._mark_target_collisions(rows)
        output = Path(options["output"])
        output.parent.mkdir(parents=True, exist_ok=True)
        with output.open("w", encoding="utf-8-sig", newline="") as stream:
            writer = csv.DictWriter(stream, fieldnames=CSV_FIELDS)
            writer.writeheader()
            writer.writerows(rows)

        counts = defaultdict(int)
        for row in rows:
            counts[row["mapping_status"]] += 1
        summary = ", ".join(f"{key}: {value}" for key, value in sorted(counts.items()))
        self.stdout.write(
            self.style.SUCCESS(
                f"Exported {len(rows)} old URLs to {output}. Mapping status: {summary}."
            )
        )

    def _mark_target_collisions(self, rows):
        by_target = defaultdict(list)
        for row in rows:
            if row["target_path"] and row["redirect_only"] == "false":
                signature = (
                    row["listing_type"],
                    row["filters_json"],
                )
                by_target[row["target_path"]].append((row, signature))

        for target_path, entries in by_target.items():
            signatures = {signature for _, signature in entries}
            if len(signatures) > 1:
                for row, _ in entries:
                    row["target_path"] = ""
                    row["mapping_status"] = "target_collision"
                continue
            entries.sort(
                key=lambda entry: (
                    entry[0]["source_status"] != "200",
                    not bool(entry[0]["title"] or entry[0]["description"]),
                )
            )
            for row, _ in entries[1:]:
                row["redirect_only"] = "true"
                row["listing_type"] = ""
                row["filters_json"] = "{}"
                for field in ("title", "description", "keywords_json", "heading", "intro", "read_more"):
                    row[field] = "" if field != "keywords_json" else "[]"
