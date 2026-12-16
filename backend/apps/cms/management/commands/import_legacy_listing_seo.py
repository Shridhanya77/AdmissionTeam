import csv
import json
from pathlib import Path
from urllib.parse import unquote, urlsplit

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from apps.fees.models import AcademicYear
from apps.geography.models import City, Country, State
from apps.schools.models import Board

from apps.cms.models import SEOSettings, UrlRedirect


FILTER_FIELDS = {
    "country",
    "country_slug",
    "state",
    "state_slug",
    "city",
    "city_slug",
    "location",
    "board",
    "board_slug",
    "gender",
    "affiliation",
    "course",
    "specialization",
    "institution_name",
    "min_fee",
    "max_fee",
    "listing_ordering",
}
FILTER_FOREIGN_KEYS = {
    "country": "country_id",
    "state": "state_id",
    "city": "city_id",
    "location": "location_id",
    "board": "board_id",
}
RELATED_SLUG_FIELDS = (
    ("country_slug", "country", Country),
    ("state_slug", "state", State),
    ("city_slug", "city", City),
    ("board_slug", "board", Board),
)
SEO_FIELDS = (
    "title",
    "description",
    "canonical_url",
    "og_title",
    "og_description",
    "robots",
    "heading",
    "intro",
    "read_more",
)


def normalise_path(value, field):
    parsed = urlsplit(value.strip())
    if parsed.scheme or parsed.netloc:
        if parsed.hostname not in {"admissionteam.com", "www.admissionteam.com"}:
            raise CommandError(f"{field} must be a path on the old site, not an external URL.")
        value = unquote(parsed.path)
    else:
        value = unquote(parsed.path)
    if not value.startswith("/"):
        value = f"/{value}"
    value = "/" + "/".join(segment for segment in value.split("/") if segment)
    return value if value == "/" or value.endswith("/") else f"{value}/"


def parse_json_cell(value, field, expected_type):
    if not value:
        return expected_type()
    try:
        parsed = json.loads(value)
    except json.JSONDecodeError as error:
        raise CommandError(f"{field} must contain valid JSON: {error}") from error
    if not isinstance(parsed, expected_type):
        raise CommandError(f"{field} must be a JSON {expected_type.__name__}.")
    return parsed


def resolve_slug_filters(filters, line_number):
    resolved = dict(filters)
    for slug_field, filter_field, model in RELATED_SLUG_FIELDS:
        slug = resolved.pop(slug_field, None)
        if not slug:
            continue
        matches = model.objects.filter(status=True, slug=slug)
        if filter_field == "state" and resolved.get("country"):
            matches = matches.filter(country_id=resolved["country"])
        elif filter_field == "city":
            if resolved.get("state"):
                matches = matches.filter(state_id=resolved["state"])
            elif resolved.get("country"):
                matches = matches.filter(state__country_id=resolved["country"])
        records = list(matches[:2])
        if len(records) != 1:
            raise CommandError(
                f"Line {line_number}: {slug_field} {slug!r} does not resolve to exactly one active location."
            )
        resolved[filter_field] = str(records[0].pk)
    return resolved


class Command(BaseCommand):
    help = "Dry-run or import reviewed legacy listing SEO and URL redirect mappings."

    def add_arguments(self, parser):
        parser.add_argument("csv_file")
        parser.add_argument(
            "--apply",
            action="store_true",
            help="Persist validated SEO settings and redirects. Without this flag the command is a dry run.",
        )

    def handle(self, *args, **options):
        csv_path = Path(options["csv_file"])
        if not csv_path.is_file():
            raise CommandError(f"CSV file not found: {csv_path}")

        with csv_path.open(encoding="utf-8-sig", newline="") as stream:
            rows = list(csv.DictReader(stream))
        if not rows:
            raise CommandError("The CSV contains no data rows.")

        prepared = []
        unresolved = 0
        seen_sources = {}
        seen_targets = {}
        for line_number, row in enumerate(rows, start=2):
            source_value = row.get("source_path") or row.get("source_url") or ""
            if not source_value.strip():
                raise CommandError(f"Line {line_number}: source_path or source_url is required.")
            source_path = normalise_path(source_value, "source_path")
            target_value = (row.get("target_path") or "").strip()
            if not target_value:
                unresolved += 1
                continue
            target_path = normalise_path(target_value, "target_path")
            if source_path in seen_sources and seen_sources[source_path] != target_path:
                raise CommandError(f"Line {line_number}: source path {source_path} maps to multiple targets.")
            seen_sources[source_path] = target_path

            redirect_only_value = (row.get("redirect_only") or "").strip().lower()
            if redirect_only_value not in {"", "0", "1", "false", "true", "no", "yes"}:
                raise CommandError(f"Line {line_number}: redirect_only must be true or false.")
            redirect_only = redirect_only_value in {"1", "true", "yes"}
            listing_type = (row.get("listing_type") or "").strip()
            filters = parse_json_cell(row.get("filters_json", ""), "filters_json", dict)
            unknown_filters = set(filters) - FILTER_FIELDS
            if unknown_filters:
                raise CommandError(
                    f"Line {line_number}: unsupported listing filters: {', '.join(sorted(unknown_filters))}."
                )
            filters = resolve_slug_filters(filters, line_number)
            if not redirect_only:
                signature = (
                    listing_type,
                    tuple(sorted((field, str(value)) for field, value in filters.items())),
                )
                previous = seen_targets.get(target_path)
                if previous is not None and previous != signature:
                    raise CommandError(
                        f"Line {line_number}: conflicting SEO filters map to {target_path}."
                    )
                seen_targets[target_path] = signature

            if source_path != target_path:
                redirect = UrlRedirect.objects.filter(source_path=source_path).first()
                if redirect is None:
                    redirect = UrlRedirect(source_path=source_path)
                redirect.target_path = target_path
                redirect.is_permanent = True
                redirect.is_active = True
                redirect.note = "Imported from the legacy AdmissionTeam site."
                redirect.full_clean()
            if redirect_only:
                prepared.append((None, source_path, target_path, {}, None))
                continue

            allowed_listing_types = {choice[0] for choice in SEOSettings.LISTING_TYPE_CHOICES}
            if listing_type not in allowed_listing_types:
                raise CommandError(f"Line {line_number}: unsupported listing_type {listing_type!r}.")

            keywords = parse_json_cell(row.get("keywords_json", ""), "keywords_json", list)
            if any(not isinstance(keyword, str) for keyword in keywords):
                raise CommandError(f"Line {line_number}: keywords_json must contain only strings.")
            defaults = {
                field: (row.get(field) or "").strip()
                for field in SEO_FIELDS
            }
            defaults["robots"] = defaults["robots"] or "index,follow"
            defaults["keywords"] = keywords
            defaults["listing_type"] = listing_type
            defaults["sitemap_include"] = True
            defaults["is_active"] = True
            defaults.update(filters)

            academic_year_code = (row.get("academic_year_code") or "").strip()
            academic_year = None
            if academic_year_code:
                academic_year = AcademicYear.objects.filter(year_code=academic_year_code).first()
                if academic_year is None:
                    raise CommandError(f"Line {line_number}: unknown academic year {academic_year_code!r}.")
                defaults["academic_year"] = academic_year

            setting = SEOSettings.objects.filter(key=target_path).first()
            if setting is None:
                setting = SEOSettings(key=target_path)
            for field, value in defaults.items():
                setattr(setting, FILTER_FOREIGN_KEYS.get(field, field), value)
            setting.full_clean()
            prepared.append((setting, source_path, target_path, filters, academic_year))

        if not prepared:
            raise CommandError("No rows with a reviewed target_path were found.")

        redirect_map = {
            source_path: target_path
            for _, source_path, target_path, _, _ in prepared
            if source_path != target_path
        }
        for source_path in redirect_map:
            seen = set()
            cursor = source_path
            while cursor in redirect_map:
                if cursor in seen:
                    raise CommandError(f"The CSV contains a redirect loop beginning at {source_path}.")
                seen.add(cursor)
                cursor = redirect_map[cursor]

        if options["apply"]:
            with transaction.atomic():
                for setting, source_path, target_path, filters, academic_year in prepared:
                    if setting is not None:
                        current = SEOSettings.objects.filter(key=target_path).first()
                        if current:
                            for field in SEO_FIELDS:
                                value = getattr(setting, field)
                                if value:
                                    setattr(current, field, value)
                            if setting.keywords:
                                current.keywords = setting.keywords
                            if setting.listing_type:
                                current.listing_type = setting.listing_type
                            for field, value in filters.items():
                                setattr(current, FILTER_FOREIGN_KEYS.get(field, field), value)
                            if academic_year:
                                current.academic_year = academic_year
                            current.sitemap_include = True
                            current.is_active = True
                            current.full_clean()
                            current.save()
                        else:
                            setting.save()
                    if source_path != target_path:
                        current_redirect = UrlRedirect.objects.filter(source_path=source_path).first()
                        if current_redirect:
                            current_redirect.target_path = target_path
                            current_redirect.is_permanent = True
                            current_redirect.is_active = True
                            current_redirect.note = "Imported from the legacy AdmissionTeam site."
                            current_redirect.full_clean()
                            current_redirect.save()
                        else:
                            UrlRedirect.objects.create(
                                source_path=source_path,
                                target_path=target_path,
                                is_permanent=True,
                                is_active=True,
                                note="Imported from the legacy AdmissionTeam site.",
                            )

        action = "Imported" if options["apply"] else "Validated (dry run)"
        self.stdout.write(
            self.style.SUCCESS(
                f"{action} {len(prepared)} page mappings; {unresolved} rows were skipped "
                "because target_path was blank. "
                + ("Database was updated." if options["apply"] else "No database changes were made.")
            )
        )
