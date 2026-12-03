# AdmissionTeam database audit

> **Current college-catalogue update:** The historical snapshot below predates the
> separate college catalogue. The current application uses `colleges.College` as
> the canonical college record in the same PostgreSQL database as boarding
> schools. Programs, specializations, categories, placements, cutoffs, photos,
> facilities, and source evidence relate to that record. `FeeStructure` is shared
> by schools and colleges and enforces exactly one institution foreign key.
>
> The CollegeSearch importer now writes to this catalogue rather than creating
> `schools.School` rows. CollegeDekho profile and course data map to the college
> and program tables. Placement, cutoff, scholarship, and faculty detail rows
> retain their complete source payloads in `CollegeSourceRecord` and expose the
> scraped section, record type, heading, page title, field, and value as columns.
> This preserves the source format without inventing a faculty-person schema.
> The old counts and schema notes below are historical and should not be used as
> current totals.

Audited on 24 November 2026 against the Django models, migrations, and the local PostgreSQL database named `admissionteam_db` on `localhost`. This is not the BoardingEdu production database. No rows were inserted, updated, or deleted. No migration was created or applied.

## What is already in PostgreSQL

The local database has 82 public tables. These AdmissionTeam migrations are applied:

- `geography.0001_initial`
- `schools.0001` through `schools.0029_school_institution_category_and_more`
- `colleges.0001_initial`
- `fees.0001` through `fees.0004`
- `admissions.0001` through `admissions.0009_admissionenquiry_college_program_and_more`

Row counts:

| Record | Count |
| --- | ---: |
| Countries, states, cities, locations | 0 |
| Institutions (`schools`) | 0 |
| College details, programmes, placements, cutoffs | 0 |
| Boards, grades, facilities, photos, fee structures, academic years | 0 |
| School types | 3 |

The three school types come from migration `schools.0009`: Day School, Day Boarding School, and Boarding School. They are master labels, not institutions.

The public API used by the homepage matches this: institution, state, and city lists return empty pages.

## Shared institution model

`schools.School` is the shared institution table. The table name is still `schools`. Every boarding school, management college, and engineering college is one row in this table.

Shared fields already present:

- Identity: `school_id`, `school_code`, `school_name`, `short_name`, `slug`
- Category: `institution_category` with `BOARDING_SCHOOL`, `MANAGEMENT_COLLEGE`, `ENGINEERING_COLLEGE`
- Place: required country, state, and city; optional locality
- Contact: address, pincode, phone, email, website, latitude, longitude
- Profile: logo URL, cover URL, tagline, about, established year, principal or director name, student-teacher ratio
- Publication: `status`, `verification_status` (`UNVERIFIED`, `PENDING`, `VERIFIED`), `published_at`, `is_featured`
- SEO: `seo_title`, `seo_description`
- Timestamps: `created_at`, `updated_at`

Related shared records:

- `SchoolPhoto`, `SchoolVideo`, `SchoolAdmissionResource`
- `SchoolFacility` and master `Facility`
- `SchoolVerificationEvent`, `SchoolProfileChange`, `SchoolContentChange`
- `FeaturedPromotion`
- Reviews, enquiries, counselling requests, and parent shortlists all point at `School`

`institution_category` is indexed with `status`. List filters in `apps.schools.views` already accept `institution_category`.

## Category-specific models that already exist

College data hangs off `School`. It is not a second institution table.

- `college_details`: one row per college. Approval text, NAAC grade, NBA flag, a single NIRF integer, affiliating university, ownership, campus acres, hostel flag.
- `college_programs`: degree, name, one specialization string, level, duration, intake, annual fee, total fee, eligibility text, accepted-exam text.
- `college_placements`: one row per institution per academic year. Highest, average, and median package, placement percentage, offer count, recruiter count, recruiter names in JSON.
- `college_cutoffs`: programme, year, exam, quota, reservation category, round, opening rank, closing rank, percentile.

Read-only APIs:

- `GET /api/colleges/programs/`
- `GET /api/colleges/placements/`
- `GET /api/colleges/cutoffs/`

Boarding-specific data uses the shared school tables rather than a separate boarding database:

- `SchoolType` for day, day boarding, and boarding
- `Board` and `schools_boards` for CBSE, CISCE, and other boards
- `Grade` and `school_grades` for classes
- `Facility` and `school_facilities` for hostel, meals, sports, and similar labels
- `FeeStructure` and `FeeItem` for class-wise fees, tied to `AcademicYear`

Admission enquiries can store `college_program` and `applicant_qualification` (`admissions.0008` and `0009`).

## What this schema cannot yet store cleanly

These gaps should be closed before any import. They are proposed only. They are not migrated.

1. Provenance. No source name, source URL, collection date, or verification note on an institution, fee, placement, cutoff, or photo.
2. Structured accreditation. AICTE approval, NBA, and NAAC are a text field plus two flags. Validity, programme scope, and source cannot be stored separately. Approval, recognition, accreditation, and rank are easy to mix up.
3. NIRF. One integer cannot store a rank band, category, or year. A band such as 101–150 would be a misleading single number.
4. Programmes. One specialization string cannot represent several specializations. Entrance exams are one text field, so they cannot be filtered reliably.
5. Boarding profile. Hostel type, room type, meals, and safety are not first-class fields. They would be squeezed into generic facilities.
6. Unsafe defaults if a partial row is saved:
   - `institution_category` defaults to `BOARDING_SCHOOL`
   - `admission_open` defaults to true
   - `CollegeDetail.hostel_available` defaults to true
   - `CollegeDetail.ownership_type` defaults to `PRIVATE`
   - `CollegeDetail.naac_grade` defaults to `NA`
7. Duplicate control. Uniqueness is `school_code` and `slug` only. The same institution can be inserted twice with two codes.
8. Geography. No official code, no state or union-territory kind, and no short public introduction. Counts are computed from institutions, which is correct, but there is nothing to list until places exist.
9. Images. A photo is only a URL. There is no licence, photographer, or statement that the image belongs to that institution.
10. Public placement and cutoff APIs have no verification flag. Any future row would be public immediately.

## Existing import command

`import_scraped_schools` loads Ezyschooling CSV files and its help text still says BoardingEdu. It must not be run for AdmissionTeam. It does not understand college categories, provenance, or the verification rules below.

## Recommendation

Keep one institution table and the current college extension tables. Add provenance, structured accreditation, and boarding-profile fields in a later migration after this plan is approved. Do not rename `schools` to `institutions` in the first import. That rename would break the working API, dashboards, and URLs.

Until that migration is approved, do not import institutions. Geography reference data is a separate, smaller decision and is also waiting for approval.
