"""Build a geography-only import preview from the Local Government Directory.

This script does not connect to PostgreSQL and does not insert rows.
It writes CSV and JSON files under documentation/geography-preview/.
"""

from __future__ import annotations

import csv
import json
import re
import unicodedata
import urllib.request
from collections import Counter, defaultdict
from datetime import date
from pathlib import Path

import pyarrow.parquet as pq

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "documentation" / "geography-preview"
INDEX_URL = "https://ramseraph.github.io/opendata/lgd/data/metadata.json"
LGD_ORIGIN = "https://lgdirectory.gov.in/downloadDirectory.do"
CENSUS_DIRECTORY = "https://censusindia.gov.in/nada/index.php/catalog/42648"
SOURCE_NAME = "Local Government Directory"
PREVIEW_GENERATED_ON = "2026-11-24"
EMPTY_CENSUS = {"", "0", "00", "000", "0000"}

COUNTRY_FIELDS = [
    "country_code",
    "country_name",
    "slug",
    "official_code",
    "source_name",
    "source_url",
    "collected_on",
]
STATE_FIELDS = [
    "country_code",
    "state_code",
    "state_name",
    "slug",
    "kind",
    "census_2011_code",
    "official_code",
    "source_name",
    "source_url",
    "collected_on",
]
DISTRICT_FIELDS = [
    "country_code",
    "state_code",
    "district_code",
    "district_name",
    "slug",
    "census_2011_code",
    "official_code",
    "source_name",
    "source_url",
    "collected_on",
]
CITY_FIELDS = [
    "country_code",
    "state_code",
    "district_code",
    "city_code",
    "city_name",
    "slug",
    "kind",
    "census_2011_code",
    "official_code",
    "source_name",
    "source_url",
    "collected_on",
]
LOCATION_FIELDS = [
    "country_code",
    "state_code",
    "city_code",
    "location_code",
    "location_name",
    "slug",
    "official_code",
    "source_name",
    "source_url",
    "collected_on",
]


def slugify(value, limit):
    text = unicodedata.normalize("NFKD", value or "")
    text = text.encode("ascii", "ignore").decode("ascii")
    text = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")
    return text[:limit]


def unique_slug(base, used, code, limit):
    candidate = (base or f"code-{code.lower()}")[:limit].strip("-")
    if candidate not in used:
        used.add(candidate)
        return candidate
    suffix = f"-{code.lower()}"
    suffixed = f"{candidate[: max(1, limit - len(suffix))]}{suffix}"[:limit].strip("-")
    if suffixed not in used:
        used.add(suffixed)
        return suffixed
    n = 2
    while True:
        extra = f"-{n}"
        attempt = f"{candidate[: max(1, limit - len(extra))]}{extra}"[:limit].strip("-")
        if attempt not in used:
            used.add(attempt)
            return attempt
        n += 1


def cell(value):
    if value is None:
        return ""
    return str(value).strip()


def census_code(value):
    text = cell(value)
    if text in EMPTY_CENSUS:
        return ""
    return text


def load_index():
    with urllib.request.urlopen(INDEX_URL, timeout=90) as response:
        return json.load(response)


def dataset_file(index, name):
    daily = index["datasets"][name]["daily"]
    return daily


def download_table(url, destination):
    destination.parent.mkdir(parents=True, exist_ok=True)
    urllib.request.urlretrieve(url, destination)
    return pq.read_table(destination)


def rows_of(table):
    return table.to_pylist()


def write_csv(path, fields, rows):
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def blank_count(rows, field):
    return sum(1 for row in rows if not cell(row.get(field)))


def length_violations(rows, limits):
    found = []
    for index, row in enumerate(rows, start=2):
        for field, limit in limits.items():
            value = cell(row.get(field))
            if len(value) > limit:
                found.append(
                    {
                        "csv_row": index,
                        "field": field,
                        "length": len(value),
                        "limit": limit,
                        "value": value[:80],
                    }
                )
    return found


def duplicate_groups(rows, key_fields):
    grouped = defaultdict(list)
    for index, row in enumerate(rows, start=2):
        key = tuple(cell(row.get(field)) for field in key_fields)
        if any(key):
            grouped[key].append(index)
    return [
        {"key": dict(zip(key_fields, key)), "csv_rows": indexes}
        for key, indexes in grouped.items()
        if len(indexes) > 1
    ]


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    cache = OUT / "_source_cache"
    index = load_index()
    states_meta = dataset_file(index, "states")
    districts_meta = dataset_file(index, "districts")
    cities_meta = dataset_file(index, "urban_local_bodies")
    villages_meta = dataset_file(index, "villages")
    subdistricts_meta = dataset_file(index, "subdistricts")

    states_table = download_table(states_meta["file"]["url"], cache / "states.parquet")
    districts_table = download_table(districts_meta["file"]["url"], cache / "districts.parquet")
    cities_table = download_table(cities_meta["file"]["url"], cache / "urban_local_bodies.parquet")

    observed_on = states_meta["observed_on"]
    state_source_rows = rows_of(states_table)
    district_source_rows = rows_of(districts_table)
    city_source_rows = rows_of(cities_table)

    state_columns = set(states_table.column_names)
    kind_column = next(
        (
            name
            for name in (
                "state_or_ut",
                "state_type",
                "is_ut",
                "kind",
            )
            if name in state_columns
        ),
        "",
    )

    countries = [
        {
            "country_code": "IN",
            "country_name": "India",
            "slug": "india",
            "official_code": "00",
            "source_name": "Census of India 2011 Location Code Directory",
            "source_url": CENSUS_DIRECTORY,
            "collected_on": PREVIEW_GENERATED_ON,
        }
    ]

    state_slugs = set()
    states = []
    for source in state_source_rows:
        code = cell(source.get("state_code"))
        name = cell(source.get("state_name"))
        kind = ""
        if kind_column:
            raw_kind = cell(source.get(kind_column)).upper()
            if raw_kind in {"S", "STATE"}:
                kind = "STATE"
            elif raw_kind in {"U", "UT", "UNION_TERRITORY"}:
                kind = "UNION_TERRITORY"
        states.append(
            {
                "country_code": "IN",
                "state_code": code,
                "state_name": name,
                "slug": unique_slug(slugify(name, 100), state_slugs, code, 100),
                "kind": kind,
                "census_2011_code": census_code(source.get("state_census_2011_code") or source.get("census_2011_code")),
                "official_code": code,
                "source_name": SOURCE_NAME,
                "source_url": states_meta["file"]["url"],
                "collected_on": observed_on,
            }
        )

    state_codes = {row["state_code"] for row in states}
    district_slugs = defaultdict(set)
    districts = []
    unresolved_districts = []
    for source in district_source_rows:
        state_code = cell(source.get("state_code"))
        code = cell(source.get("district_code"))
        name = cell(source.get("district_name"))
        if state_code not in state_codes:
            unresolved_districts.append(
                {"state_code": state_code, "district_code": code, "district_name": name}
            )
        districts.append(
            {
                "country_code": "IN",
                "state_code": state_code,
                "district_code": code,
                "district_name": name,
                "slug": unique_slug(slugify(name, 140), district_slugs[state_code], code, 140),
                "census_2011_code": census_code(
                    source.get("district_census_2011_code") or source.get("census_2011_code")
                ),
                "official_code": code,
                "source_name": SOURCE_NAME,
                "source_url": districts_meta["file"]["url"],
                "collected_on": districts_meta["observed_on"],
            }
        )

    city_slugs = defaultdict(set)
    cities = []
    unresolved_cities = []
    for source in city_source_rows:
        state_code = cell(source.get("state_code"))
        code = cell(source.get("local_body_code"))
        name = cell(source.get("local_body_name"))
        if state_code not in state_codes:
            unresolved_cities.append(
                {"state_code": state_code, "city_code": code, "city_name": name}
            )
        cities.append(
            {
                "country_code": "IN",
                "state_code": state_code,
                "district_code": "",
                "city_code": code,
                "city_name": name,
                "slug": unique_slug(slugify(name, 160), city_slugs[state_code], code, 160),
                "kind": cell(source.get("local_body_type_code")),
                "census_2011_code": census_code(source.get("local_body_census_2011_code")),
                "official_code": code,
                "source_name": SOURCE_NAME,
                "source_url": cities_meta["file"]["url"],
                "collected_on": cities_meta["observed_on"],
            }
        )

    write_csv(OUT / "countries.csv", COUNTRY_FIELDS, countries)
    write_csv(OUT / "states.csv", STATE_FIELDS, states)
    write_csv(OUT / "districts.csv", DISTRICT_FIELDS, districts)
    write_csv(OUT / "cities.csv", CITY_FIELDS, cities)
    write_csv(OUT / "locations.csv", LOCATION_FIELDS, [])

    state_limits = {
        "state_code": 10,
        "state_name": 100,
        "slug": 100,
        "census_2011_code": 16,
        "official_code": 32,
    }
    district_limits = {
        "district_code": 32,
        "district_name": 120,
        "slug": 140,
        "census_2011_code": 16,
        "official_code": 32,
    }
    city_limits = {
        "city_code": 32,
        "city_name": 150,
        "slug": 160,
        "kind": 40,
        "census_2011_code": 32,
        "official_code": 32,
    }

    report = {
        "generated_on": PREVIEW_GENERATED_ON,
        "database_written": False,
        "institution_rows": 0,
        "sources": {
            "country": {
                "name": "Census of India 2011 Location Code Directory",
                "url": CENSUS_DIRECTORY,
                "note": "India is listed there as location code 00. ISO 3166-1 alpha-2 code is IN.",
            },
            "states": {
                "name": SOURCE_NAME,
                "origin": LGD_ORIGIN,
                "file": states_meta["file"]["url"],
                "observed_on": states_meta["observed_on"],
                "rows": states_meta["rows"],
                "sha256": states_meta["file"]["sha256"],
                "columns": states_table.column_names,
            },
            "districts": {
                "name": SOURCE_NAME,
                "origin": LGD_ORIGIN,
                "file": districts_meta["file"]["url"],
                "observed_on": districts_meta["observed_on"],
                "rows": districts_meta["rows"],
                "sha256": districts_meta["file"]["sha256"],
                "columns": districts_table.column_names,
            },
            "cities": {
                "name": SOURCE_NAME,
                "origin": LGD_ORIGIN,
                "dataset": "urban_local_bodies",
                "file": cities_meta["file"]["url"],
                "observed_on": cities_meta["observed_on"],
                "rows": cities_meta["rows"],
                "sha256": cities_meta["file"]["sha256"],
                "columns": cities_table.column_names,
                "note": "Urban local bodies are the city and town records in this preview. The file has no district column, so district_code is blank.",
            },
            "not_used": {
                "subdistricts": {
                    "rows": subdistricts_meta["rows"],
                    "observed_on": subdistricts_meta["observed_on"],
                    "reason": "Sub-districts are tehsils, talukas, or mandals. They are not cities and not localities, so they were not placed in either table.",
                },
                "villages": {
                    "rows": villages_meta["rows"],
                    "observed_on": villages_meta["observed_on"],
                    "reason": "LGD villages are real, but each village belongs to a sub-district, not to an urban local body. The location table requires a city parent. Linking a village to a city would invent that relationship, so no locality rows were created.",
                },
            },
        },
        "counts": {
            "countries": len(countries),
            "states_and_union_territories": len(states),
            "districts": len(districts),
            "cities_and_towns": len(cities),
            "localities": 0,
            "institutions": 0,
        },
        "missing_fields": {
            "states_missing_kind": blank_count(states, "kind"),
            "states_missing_census_2011_code": blank_count(states, "census_2011_code"),
            "states_missing_name_or_code": sum(
                1 for row in states if not row["state_code"] or not row["state_name"]
            ),
            "districts_missing_census_2011_code": blank_count(districts, "census_2011_code"),
            "districts_missing_name_or_code": sum(
                1 for row in districts if not row["district_code"] or not row["district_name"]
            ),
            "cities_missing_district": blank_count(cities, "district_code"),
            "cities_missing_census_2011_code": blank_count(cities, "census_2011_code"),
            "cities_missing_kind": blank_count(cities, "kind"),
            "cities_missing_name_or_code": sum(
                1 for row in cities if not row["city_code"] or not row["city_name"]
            ),
        },
        "foreign_keys": {
            "districts_with_unknown_state": unresolved_districts,
            "cities_with_unknown_state": unresolved_cities,
            "cities_with_district": sum(1 for row in cities if row["district_code"]),
            "locations_with_unknown_city": [],
        },
        "duplicates": {
            "state_code": duplicate_groups(states, ["state_code"]),
            "state_slug": duplicate_groups(states, ["slug"]),
            "district_code_within_state": duplicate_groups(districts, ["state_code", "district_code"]),
            "district_slug_within_state": duplicate_groups(districts, ["state_code", "slug"]),
            "city_code_within_state": duplicate_groups(cities, ["state_code", "city_code"]),
            "city_slug_within_state": duplicate_groups(cities, ["state_code", "slug"]),
            "city_name_within_state": duplicate_groups(cities, ["state_code", "city_name"]),
        },
        "length_violations": {
            "states": length_violations(states, state_limits),
            "districts": length_violations(districts, district_limits),
            "cities": length_violations(cities, city_limits),
        },
        "kind_values": {
            "states": dict(Counter(row["kind"] or "(blank)" for row in states)),
            "cities": dict(Counter(row["kind"] or "(blank)" for row in cities)),
        },
        "samples": {
            "states": states[:3],
            "districts": districts[:3],
            "cities": cities[:3],
        },
    }

    blocking = []
    if unresolved_districts or unresolved_cities:
        blocking.append("A district or city points at a state code that is not in states.csv.")
    if report["missing_fields"]["states_missing_name_or_code"]:
        blocking.append("A state is missing its name or code.")
    if report["missing_fields"]["districts_missing_name_or_code"]:
        blocking.append("A district is missing its name or code.")
    if report["missing_fields"]["cities_missing_name_or_code"]:
        blocking.append("A city is missing its name or code.")
    for label, groups in report["duplicates"].items():
        if groups and "name_within_state" not in label:
            blocking.append(f"Duplicate key: {label} ({len(groups)} groups).")
    for label, groups in report["length_violations"].items():
        if groups:
            blocking.append(f"Value exceeds the proposed column length: {label} ({len(groups)}).")
    report["blocking"] = blocking
    report["ready_for_import_approval"] = not blocking

    (OUT / "validation.json").write_text(
        json.dumps(report, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    write_markdown(report)
    for cached in cache.glob("*"):
        cached.unlink()
    cache.rmdir()
    print(json.dumps({
        "counts": report["counts"],
        "blocking": blocking,
        "missing_kind_states": report["missing_fields"]["states_missing_kind"],
        "state_columns": states_table.column_names,
        "district_columns": districts_table.column_names,
        "missing": report["missing_fields"],
        "duplicate_name_groups": len(report["duplicates"]["city_name_within_state"]),
    }, indent=2))


def write_markdown(report):
    counts = report["counts"]
    missing = report["missing_fields"]
    lines = [
        "# Geography import preview",
        "",
        "Status: preview only. No migration has been applied. No row has been inserted.",
        "",
        f"Generated on {report['generated_on']}. The Local Government Directory snapshot was observed on {report['sources']['states']['observed_on']}.",
        "",
        "## Counts",
        "",
        "| Record | Preview rows |",
        "| --- | ---: |",
        f"| Countries | {counts['countries']} |",
        f"| States and union territories | {counts['states_and_union_territories']} |",
        f"| Districts | {counts['districts']} |",
        f"| Cities and towns | {counts['cities_and_towns']} |",
        f"| Localities | {counts['localities']} |",
        f"| Institutions, photos, fees, courses, placements | {counts['institutions']} |",
        "",
        "## Sources",
        "",
        f"- Country: Census of India 2011 Location Code Directory, {CENSUS_DIRECTORY}. India is code `00`. The ISO code stored for the parent is `IN`.",
        f"- States, districts, and urban local bodies: Local Government Directory, originally published at {LGD_ORIGIN}. This preview uses the public snapshot files listed in `validation.json`, observed on {report['sources']['states']['observed_on']}.",
        f"- Sub-districts in that snapshot: {report['sources']['not_used']['subdistricts']['rows']}. They are not cities or localities, so they are not in the files.",
        f"- Villages in that snapshot: {report['sources']['not_used']['villages']['rows']}. They were not converted into localities. A village's parent is a sub-district, and the location table requires a city. Assigning a city would invent a relationship.",
        "",
        "## Missing fields",
        "",
        f"- States without a state/union-territory flag: {missing['states_missing_kind']}. The flag is stored only when the source file contains it.",
        f"- States without a Census 2011 code: {missing['states_missing_census_2011_code']}.",
        f"- Districts without a Census 2011 code: {missing['districts_missing_census_2011_code']}.",
        f"- Cities without a district: {missing['cities_missing_district']}. The urban-local-body file has no district column. The district was not guessed from the name.",
        f"- Cities without a Census 2011 code: {missing['cities_missing_census_2011_code']}.",
        f"- Cities without a local-body type code: {missing['cities_missing_kind']}.",
        "",
        "## Foreign keys",
        "",
        f"- Districts whose state code is not in `states.csv`: {len(report['foreign_keys']['districts_with_unknown_state'])}.",
        f"- Cities whose state code is not in `states.csv`: {len(report['foreign_keys']['cities_with_unknown_state'])}.",
        f"- Cities with a district parent: {report['foreign_keys']['cities_with_district']}.",
        "- Locality parent checks: none, because `locations.csv` has no records.",
        "",
        "## Duplicates",
        "",
    ]
    for name, groups in report["duplicates"].items():
        lines.append(f"- {name}: {len(groups)} groups.")
    lines.extend(
        [
            "",
            "Same official code or same slug inside a parent is blocking. The same city name inside a state is reported and kept, because two local bodies can share a name.",
            "",
            "## Length checks",
            "",
            f"- State values over the proposed column size: {len(report['length_violations']['states'])}.",
            f"- District values over the proposed column size: {len(report['length_violations']['districts'])}.",
            f"- City values over the proposed column size: {len(report['length_violations']['cities'])}.",
            "",
            "## Files",
            "",
            "- `documentation/geography-preview/countries.csv`",
            "- `documentation/geography-preview/states.csv`",
            "- `documentation/geography-preview/districts.csv`",
            "- `documentation/geography-preview/cities.csv`",
            "- `documentation/geography-preview/locations.csv` (header only)",
            "- `documentation/geography-preview/validation.json`",
            "",
            "## Rollback, if a later import is approved",
            "",
            "Run the load in one database transaction. If validation fails, roll that transaction back.",
            "",
            "If the load has already committed, delete only the geography rows from this snapshot, in this order: cities, districts, states, then the India country row if nothing else references it. Match `source_name` and `collected_on` from these files. Do not delete institution rows in that cleanup, and do not run `import_scraped_schools`.",
            "",
            "The schema migration is separate. Reversing it drops the new district, provenance, accreditation, boarding-profile, and duplicate-detection columns. Reverse it only before any of those columns hold data you need to keep.",
            "",
            "## Approval gate",
            "",
        ]
    )
    if report["blocking"]:
        lines.append("This preview is not ready to load:")
        lines.extend(f"- {item}" for item in report["blocking"])
    else:
        lines.append(
            "No blocking duplicate, foreign-key, or length errors were found. Cities do not have districts in this source, and localities were deliberately left empty. Nothing will be imported until you approve this preview separately."
        )
    lines.append("")
    path = ROOT / "documentation" / "GEOGRAPHY_IMPORT_PREVIEW.md"
    path.write_text("\n".join(lines), encoding="utf-8")


if __name__ == "__main__":
    main()
