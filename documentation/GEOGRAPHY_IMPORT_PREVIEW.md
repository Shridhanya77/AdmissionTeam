# Geography import preview

Status: imported into the local `admissionteam_db` on 2026-11-24. The data-foundation migration was already applied before this load. Live counts: 1 country, 36 states and union territories, 790 districts, 5050 cities, 0 localities, 0 institutions. The public API returned the same 36 states and 5050 cities with no repeated page. Every city is stored without a district, matching the source.

Generated on 2026-11-24. The Local Government Directory snapshot was observed on 2026-11-23.

## Counts

| Record | Preview rows |
| --- | ---: |
| Countries | 1 |
| States and union territories | 36 |
| Districts | 790 |
| Cities and towns | 5050 |
| Localities | 0 |
| Institutions, photos, fees, courses, placements | 0 |

## Sources

- Country: Census of India 2011 Location Code Directory, https://censusindia.gov.in/nada/index.php/catalog/42648. India is code `00`. The ISO code stored for the parent is `IN`.
- States, districts, and urban local bodies: Local Government Directory, originally published at https://lgdirectory.gov.in/downloadDirectory.do. This preview uses the public snapshot files listed in `validation.json`, observed on 2026-11-23.
- Sub-districts in that snapshot: 7112. They are not cities or localities, so they are not in the files.
- Villages in that snapshot: 677671. They were not converted into localities. A village's parent is a sub-district, and the location table requires a city. Assigning a city would invent a relationship.

## Missing fields

- States without a state/union-territory flag: 0. The flag is stored only when the source file contains it.
- States without a Census 2011 code: 3.
- Districts without a Census 2011 code: 152.
- Cities without a district: 5050. The urban-local-body file has no district column. The district was not guessed from the name.
- Cities without a Census 2011 code: 1192.
- Cities without a local-body type code: 0.

## Foreign keys

- Districts whose state code is not in `states.csv`: 0.
- Cities whose state code is not in `states.csv`: 0.
- Cities with a district parent: 0.
- Locality parent checks: none, because `locations.csv` has no records.

## Duplicates

- state_code: 0 groups.
- state_slug: 0 groups.
- district_code_within_state: 0 groups.
- district_slug_within_state: 0 groups.
- city_code_within_state: 0 groups.
- city_slug_within_state: 0 groups.
- city_name_within_state: 28 groups.

Same official code or same slug inside a parent is blocking. The same city name inside a state is reported and kept, because two local bodies can share a name.

## Length checks

- State values over the proposed column size: 0.
- District values over the proposed column size: 0.
- City values over the proposed column size: 0.

## Files

- `documentation/geography-preview/countries.csv`
- `documentation/geography-preview/states.csv`
- `documentation/geography-preview/districts.csv`
- `documentation/geography-preview/cities.csv`
- `documentation/geography-preview/locations.csv` (header only)
- `documentation/geography-preview/validation.json`

## Rollback, if a later import is approved

Run the load in one database transaction. If validation fails, roll that transaction back.

If the load has already committed, delete only the geography rows from this snapshot, in this order: cities, districts, states, then the India country row if nothing else references it. Match `source_name` and `collected_on` from these files. Do not delete institution rows in that cleanup, and do not run `import_scraped_schools`.

The schema migration is separate. Reversing it drops the new district, provenance, accreditation, boarding-profile, and duplicate-detection columns. Reverse it only before any of those columns hold data you need to keep.

## Approval gate

The preview was approved and loaded with `import_geography_preview`. The command is idempotent on country code, state code, district code, and city code. It does not create institutions, localities, photos, fees, courses, or placements.

No blocking duplicate, foreign-key, or length errors were found. Cities do not have districts in this source, and localities were deliberately left empty.
