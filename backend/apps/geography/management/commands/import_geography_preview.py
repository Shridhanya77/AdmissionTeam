import csv
from datetime import datetime
from pathlib import Path

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from apps.geography.models import City, Country, District, Location, State

PREVIEW = (
    Path(__file__).resolve().parents[5]
    / "documentation"
    / "geography-preview"
)


def read_rows(path):
    with path.open(encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


def parse_date(value, label):
    text = (value or "").strip()
    if not text:
        raise CommandError(f"{label} is missing a collection date.")
    try:
        return datetime.strptime(text, "%Y-%m-%d").date()
    except ValueError as exc:
        raise CommandError(f"{label} has an invalid collection date: {text}") from exc


def require(row, field, label):
    value = (row.get(field) or "").strip()
    if not value:
        raise CommandError(f"{label} is missing {field}.")
    return value


def check_length(value, limit, label):
    if len(value) > limit:
        raise CommandError(f"{label} exceeds {limit} characters: {value[:80]}")


class Command(BaseCommand):
    help = "Load the approved India geography preview. Institutions are not imported."

    def add_arguments(self, parser):
        parser.add_argument(
            "--dry-run",
            action="store_true",
            help="Validate the preview files without writing to the database.",
        )

    def handle(self, *args, **options):
        countries = read_rows(PREVIEW / "countries.csv")
        states = read_rows(PREVIEW / "states.csv")
        districts = read_rows(PREVIEW / "districts.csv")
        cities = read_rows(PREVIEW / "cities.csv")
        locations = read_rows(PREVIEW / "locations.csv")
        if locations:
            raise CommandError("locations.csv has rows. This load does not import localities.")

        country_codes = set()
        for index, row in enumerate(countries, start=2):
            code = require(row, "country_code", f"countries.csv row {index}")
            name = require(row, "country_name", f"countries.csv row {index}")
            slug = require(row, "slug", f"countries.csv row {index}")
            check_length(code, 5, f"countries.csv row {index} country_code")
            check_length(name, 100, f"countries.csv row {index} country_name")
            check_length(slug, 100, f"countries.csv row {index} slug")
            if code in country_codes:
                raise CommandError(f"Duplicate country code {code}.")
            country_codes.add(code)
            parse_date(row.get("collected_on"), f"countries.csv row {index}")

        state_keys = set()
        state_slugs = set()
        for index, row in enumerate(states, start=2):
            country_code = require(row, "country_code", f"states.csv row {index}")
            if country_code not in country_codes:
                raise CommandError(f"states.csv row {index} has unknown country {country_code}.")
            code = require(row, "state_code", f"states.csv row {index}")
            name = require(row, "state_name", f"states.csv row {index}")
            slug = require(row, "slug", f"states.csv row {index}")
            kind = (row.get("kind") or "").strip()
            if kind and kind not in {"STATE", "UNION_TERRITORY"}:
                raise CommandError(f"states.csv row {index} has unknown kind {kind}.")
            check_length(code, 10, f"states.csv row {index} state_code")
            check_length(name, 100, f"states.csv row {index} state_name")
            check_length(slug, 100, f"states.csv row {index} slug")
            key = (country_code, code)
            slug_key = (country_code, slug)
            if key in state_keys or slug_key in state_slugs:
                raise CommandError(f"Duplicate state at states.csv row {index}.")
            state_keys.add(key)
            state_slugs.add(slug_key)
            parse_date(row.get("collected_on"), f"states.csv row {index}")

        district_keys = set()
        district_slugs = set()
        for index, row in enumerate(districts, start=2):
            country_code = require(row, "country_code", f"districts.csv row {index}")
            state_code = require(row, "state_code", f"districts.csv row {index}")
            if (country_code, state_code) not in state_keys:
                raise CommandError(f"districts.csv row {index} has unknown state {state_code}.")
            code = require(row, "district_code", f"districts.csv row {index}")
            name = require(row, "district_name", f"districts.csv row {index}")
            slug = require(row, "slug", f"districts.csv row {index}")
            check_length(code, 32, f"districts.csv row {index} district_code")
            check_length(name, 120, f"districts.csv row {index} district_name")
            check_length(slug, 140, f"districts.csv row {index} slug")
            key = (country_code, state_code, code)
            slug_key = (country_code, state_code, slug)
            if key in district_keys or slug_key in district_slugs:
                raise CommandError(f"Duplicate district at districts.csv row {index}.")
            district_keys.add(key)
            district_slugs.add(slug_key)
            parse_date(row.get("collected_on"), f"districts.csv row {index}")

        city_keys = set()
        city_slugs = set()
        for index, row in enumerate(cities, start=2):
            country_code = require(row, "country_code", f"cities.csv row {index}")
            state_code = require(row, "state_code", f"cities.csv row {index}")
            if (country_code, state_code) not in state_keys:
                raise CommandError(f"cities.csv row {index} has unknown state {state_code}.")
            district_code = (row.get("district_code") or "").strip()
            if district_code and (country_code, state_code, district_code) not in district_keys:
                raise CommandError(f"cities.csv row {index} has unknown district {district_code}.")
            code = require(row, "city_code", f"cities.csv row {index}")
            name = require(row, "city_name", f"cities.csv row {index}")
            slug = require(row, "slug", f"cities.csv row {index}")
            check_length(code, 32, f"cities.csv row {index} city_code")
            check_length(name, 150, f"cities.csv row {index} city_name")
            check_length(slug, 160, f"cities.csv row {index} slug")
            check_length((row.get("kind") or "").strip(), 40, f"cities.csv row {index} kind")
            key = (country_code, state_code, code)
            slug_key = (country_code, state_code, slug)
            if key in city_keys or slug_key in city_slugs:
                raise CommandError(f"Duplicate city at cities.csv row {index}.")
            city_keys.add(key)
            city_slugs.add(slug_key)
            parse_date(row.get("collected_on"), f"cities.csv row {index}")

        summary = {
            "countries": len(countries),
            "states": len(states),
            "districts": len(districts),
            "cities": len(cities),
            "locations": 0,
        }
        if options["dry_run"]:
            self.stdout.write(f"Dry run passed. {summary}")
            return

        with transaction.atomic():
            country_map = {}
            for row in countries:
                country, _created = Country.objects.update_or_create(
                    country_code=row["country_code"].strip(),
                    defaults={
                        "country_name": row["country_name"].strip(),
                        "slug": row["slug"].strip(),
                        "official_code": (row.get("official_code") or "").strip(),
                        "source_name": (row.get("source_name") or "").strip(),
                        "source_url": (row.get("source_url") or "").strip(),
                        "collected_on": parse_date(row.get("collected_on"), "country"),
                        "verification_notes": "Approved geography preview load.",
                        "status": True,
                    },
                )
                country_map[country.country_code] = country

            state_map = {}
            for row in states:
                country = country_map[row["country_code"].strip()]
                state, _created = State.objects.update_or_create(
                    country=country,
                    state_code=row["state_code"].strip(),
                    defaults={
                        "state_name": row["state_name"].strip(),
                        "slug": row["slug"].strip(),
                        "kind": (row.get("kind") or "").strip(),
                        "census_2011_code": (row.get("census_2011_code") or "").strip(),
                        "official_code": (row.get("official_code") or "").strip(),
                        "source_name": (row.get("source_name") or "").strip(),
                        "source_url": (row.get("source_url") or "").strip(),
                        "collected_on": parse_date(row.get("collected_on"), "state"),
                        "verification_notes": "Approved geography preview load.",
                        "status": True,
                    },
                )
                state_map[(country.country_code, state.state_code)] = state

            for row in districts:
                state = state_map[(row["country_code"].strip(), row["state_code"].strip())]
                District.objects.update_or_create(
                    state=state,
                    district_code=row["district_code"].strip(),
                    defaults={
                        "district_name": row["district_name"].strip(),
                        "slug": row["slug"].strip(),
                        "census_2011_code": (row.get("census_2011_code") or "").strip(),
                        "official_code": (row.get("official_code") or "").strip(),
                        "source_name": (row.get("source_name") or "").strip(),
                        "source_url": (row.get("source_url") or "").strip(),
                        "collected_on": parse_date(row.get("collected_on"), "district"),
                        "verification_notes": "Approved geography preview load.",
                        "status": True,
                    },
                )

            for row in cities:
                state = state_map[(row["country_code"].strip(), row["state_code"].strip())]
                City.objects.update_or_create(
                    state=state,
                    city_code=row["city_code"].strip(),
                    defaults={
                        "district": None,
                        "city_name": row["city_name"].strip(),
                        "slug": row["slug"].strip(),
                        "kind": (row.get("kind") or "").strip(),
                        "census_2011_code": (row.get("census_2011_code") or "").strip(),
                        "official_code": (row.get("official_code") or "").strip(),
                        "source_name": (row.get("source_name") or "").strip(),
                        "source_url": (row.get("source_url") or "").strip(),
                        "collected_on": parse_date(row.get("collected_on"), "city"),
                        "verification_notes": "Approved geography preview load.",
                        "status": True,
                    },
                )

        self.stdout.write(
            "Imported geography only. "
            f"countries={Country.objects.count()} "
            f"states={State.objects.count()} "
            f"districts={District.objects.count()} "
            f"cities={City.objects.count()} "
            f"locations={Location.objects.count()}"
        )
