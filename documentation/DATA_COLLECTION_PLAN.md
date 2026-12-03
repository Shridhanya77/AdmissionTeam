# AdmissionTeam data-collection and import plan

Status: waiting for approval. No import file has been loaded. No sample below is a real institution.

The public site must keep honest empty states until a record passes the rules in this plan. Missing fees, ratings, placements, and location counts stay blank. They are never shown as zero.

## 1. Proposed structure

Use the current shared `schools` row as the institution. Category-specific facts stay in related tables.

```text
Country
  └── State
        └── City
              └── Location (locality, optional)

School  (shared institution)
  ├── institution_category
  ├── CollegeDetail            (management and engineering only)
  ├── CollegeProgram
  │     ├── CollegeProgramSpecialization   (proposed)
  │     └── CollegeCutoff
  ├── CollegePlacement
  ├── BoardingSchoolProfile              (proposed)
  ├── SchoolType, Board, Grade, Facility
  ├── FeeStructure / FeeItem
  ├── SchoolPhoto
  └── InstitutionSource                  (proposed, one row per fact set)
```

`InstitutionSource` is the important addition. Each imported fact set stores:

- source name
- source URL
- collected on
- academic year, when the fact is yearly
- verification status: `Source captured`, `Awaiting verification`, `Verified`
- verified on and verified by, when a person has checked it
- notes

A public page may show a fact only when its source row exists. Placement, fee, cutoff, accreditation, and intake stay hidden when the source is missing.

Proposed accreditation rows, instead of one text field:

- body: AICTE, UGC, NAAC, NBA, university, or another named body
- kind: approval, recognition, accreditation, or rank
- scope: institution or named programme
- status or grade
- year or validity
- source row

Proposed boarding profile, one-to-one with the institution:

- boarding pattern: full, weekly, day boarding
- gender already lives on `School`
- classes and boards stay in `SchoolGrade` and `Board`
- hostel, meals, and sports stay in facilities only when the source states them

Do not create a second college database or a second geography tree.

## 2. Required fields

### Geography

Import order is country, then state, then city, then locality.

| Field | Required | Rule |
| --- | --- | --- |
| Country name and ISO code | Yes | India is `IN` / `india` |
| State or UT name | Yes | Official name |
| State code | Yes | Unique inside the country. Prefer the census or GST state code |
| State slug | Yes | Unique inside the country |
| City name | Yes | Official spelling |
| City code and slug | Yes | Unique inside the state |
| Locality | No | Only when a published institution needs it |
| Status | Yes | Inactive places stay out of public menus |

A city is not given an institution count in the file. The site counts published institutions.

### Every institution

| Field | Required before publish |
| --- | --- |
| Official name | Yes |
| Category | Yes. No default |
| Country, state, city | Yes |
| Address | Yes, from the stated source |
| Source URL and collection date | Yes |
| Slug and institution code | Generated. Not typed by hand if they would collide |
| Website, phone, email | No. Blank when the source does not give them |
| About, logo, cover | No |
| Verification status | Starts as `UNVERIFIED` |

### Boarding school, in addition

| Field | Required before publish |
| --- | --- |
| At least one school type | Yes: boarding, day boarding, or both |
| Board | Yes when the affiliation list names it |
| Classes | Only classes named by the source |
| Fees | Only an academic year and amount from the source |
| Hostel, meals, sports | Only when the source states them |

### Management or engineering college, in addition

| Field | Required before publish |
| --- | --- |
| `CollegeDetail` row | Yes |
| Ownership and affiliation | Only when the source states them |
| At least one programme | Yes for a public college profile |
| Degree and programme name | Yes |
| Intake, fees, exams, accreditation, placement | Only with a source and academic year |

## 3. Reliable sources

Use the issuing body's own publication. Record the exact URL and the date it was read. Do not copy a ranking site into an approval field.

| Data | Source | Use |
| --- | --- | --- |
| States and union territories | Census of India and the Local Government Directory | Official names and codes |
| Cities and towns | Census and Local Government Directory | Official place names. Do not invent localities |
| Boarding school identity | The school's own website, and the CBSE or CISCE affiliation list when the school is listed there | Name, address, board, affiliation number |
| State-board schools | That state education department's recognised-school list | Name and recognition only |
| Management and engineering approval | AICTE's published approved-institution list | Approval, name, address, programme, approved intake |
| University affiliation | The affiliating university's institution list | Affiliation text |
| NAAC or NBA | The council's own result or certificate page | Grade or accreditation and validity |
| NIRF | The official NIRF year and category PDF or page | Rank or band for that year only |
| Fees | The institution's current official fee notice or brochure | Amount and academic year |
| Placements | The institution's official placement report for one graduating year | Packages and counts for that year only |
| Cutoffs | The official counselling authority for that exam and year, such as JoSAA or the named state CET | Opening and closing figures for that round |
| Photographs | The institution, with written permission, or a licence that allows this use | Never a generic campus photo labelled as the institution |

AISHE is useful as a cross-check for higher-education identity. It is not a substitute for the current AICTE approval year.

Do not use the existing Ezyschooling importer. It targets another product and does not record these sources.

## 4. Verification rules

1. Capture the source before the fact.
2. Do not treat a blank as zero, false, or "not accredited" on the public page.
3. Do not publish while `verification_status` is `UNVERIFIED`, unless the product decision later allows an explicit "source captured, not yet checked" label. The recommended default is to keep those rows out of public lists.
4. Approval, affiliation, accreditation, and rank stay in separate fields.
5. A placement figure needs the graduating year and the document. Highest, average, and median are never copied from each other.
6. Intake is the approved intake from the approval document, not a guessed seat count.
7. Fees need the academic year and what the amount includes.
8. A photo needs the institution name in the source record and a right to publish it.
9. Two people should be able to see the source URL from the admin record.

Public labels, when a later screen is allowed to show an unverified-but-sourced fact:

- Verified
- Awaiting verification
- Institution provided
- Officially published
- Not available

## 5. Duplicate detection

Before insert, stop and report a possible duplicate when any of these match an existing row:

1. Same category, same city, and the same name after trimming case, punctuation, and words such as "the".
2. Same website host.
3. Same official identifier when the source has one: AICTE permanent id, AISHE code, or board affiliation number.
4. Same `school_code` or same slug.

The importer writes a review file. It does not auto-merge. A person chooses update or skip.

Running the import again updates the same source key. It does not insert a second institution.

## 6. Image requirements

- Institution photos are stored only for that institution.
- Required with each photo: source URL or permission note, collection date, category, alt text.
- Reject files that are not JPEG, PNG, or WebP, and files whose filename does not identify the institution.
- Do not use the homepage's generic campus illustrations as a school or college cover.
- Logo and cover may be blank. The card then shows the institution's initial.

## 7. Import templates

Files are CSV, UTF-8, one record type per file. Load order:

1. `countries.csv`
2. `states.csv`
3. `cities.csv`
4. `locations.csv` when needed
5. `institutions.csv`
6. `institution_sources.csv`
7. `boarding_profiles.csv` or `college_details.csv` and `programmes.csv`
8. `fees.csv`, `accreditations.csv`, `placements.csv`, `cutoffs.csv`
9. `photos.csv`

### institutions.csv

```text
source_key,official_name,category,country_code,state_code,city_name,address,pincode,website,phone,email,established_year,source_name,source_url,collected_on
```

`category` is exactly `BOARDING_SCHOOL`, `MANAGEMENT_COLLEGE`, or `ENGINEERING_COLLEGE`.

### programmes.csv

```text
institution_source_key,degree_type,programme_name,specialization,level,duration_years,approved_intake,academic_year,annual_fee_inr,eligibility,exam,source_url,collected_on
```

`degree_type` uses the existing codes: `MBA`, `PGDM`, `BE`, `BTECH`, `ME`, `MTECH`, `DIPLOMA`, `PHD`.

### states.csv

```text
country_code,state_code,state_name,kind,source_name,source_url,collected_on
```

`kind` is `STATE` or `UNION_TERRITORY`.

## 8. Sample records

These rows show the file shape. They are not real institutions and must not be imported.

```text
source_key,official_name,category,country_code,state_code,city_name,address,pincode,website,phone,email,established_year,source_name,source_url,collected_on
SAMPLE-BOARDING,Sample Boarding School,BOARDING_SCHOOL,IN,MH,Pune,"1 Sample Road, Pune",411001,https://example.com/sample-boarding,,,1998,Sample source,https://example.com/sample-source,2026-11-24
SAMPLE-MBA,Sample Management College,MANAGEMENT_COLLEGE,IN,DL,New Delhi,"2 Sample Road, New Delhi",110001,https://example.com/sample-mba,,,2004,Sample source,https://example.com/sample-source,2026-11-24
SAMPLE-ENG,Sample Engineering College,ENGINEERING_COLLEGE,IN,KA,Bengaluru,"3 Sample Road, Bengaluru",560001,https://example.com/sample-eng,,,1986,Sample source,https://example.com/sample-source,2026-11-24
```

```text
institution_source_key,degree_type,programme_name,specialization,level,duration_years,approved_intake,academic_year,annual_fee_inr,eligibility,exam,source_url,collected_on
SAMPLE-MBA,MBA,Sample MBA,Finance,PG,2,,2026-27,,,,https://example.com/sample-source,2026-11-24
SAMPLE-ENG,BTECH,Sample B.Tech Computer Science,Computer Science,UG,4,,2026-27,,,,https://example.com/sample-source,2026-11-24
```

Intake and fees are blank in the sample because a sample must not look like a published number.

## 9. What will not be imported in the first load

- Reviews, ratings, or review counts
- Placement packages copied from blogs or coaching sites
- Stock or unrelated campus photographs
- Seat counts that are not in an approval or counselling document
- Ranks without the NIRF year and category
- The Ezyschooling BoardingEdu CSV, unless you later approve a separate rights and field-mapping review

## 10. Approval needed before any load

1. Keep `schools` as the shared institution table and add provenance in a follow-up migration.
2. Allow a later migration to add `InstitutionSource`, structured accreditation, programme specializations, and `BoardingSchoolProfile`.
3. Change the unsafe defaults (`hostel_available`, ownership, admission-open, category) so a partial save cannot imply facts.
4. Confirm the first geography source: Census of India and the Local Government Directory.
5. Confirm that public lists hide `UNVERIFIED` rows.
6. Confirm that the first import batch is geography only, or geography plus a named pilot set of institutions you supply.

No migration and no import will run until you approve those points.
