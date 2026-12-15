# BoardingEdu backend operations

## Local development on Windows

Start the backend from PowerShell in the `backend` directory:

```powershell
.\start-local.ps1
```

The script uses the backend virtual environment when available. It uses a
localhost database configured by `DATABASE_URL` in `.env`; otherwise it falls
back to the ignored local `db.sqlite3`. It ignores non-local database URLs so
local development cannot accidentally connect to Railway. The script applies
migrations and starts Django at `http://127.0.0.1:8000/`. Keep the server
running while using the frontend; its local API base should be
`http://127.0.0.1:8000/api`.

Redis and Meilisearch are optional locally. Leave `REDIS_URL` and `MEILI_URL`
blank when those services are not running; the app uses its in-memory cache,
database-backed OTP storage, and database search fallback. Set
`OTP_BACKEND=database` for local OTP delivery without Redis.

## School verification

Apply the school verification audit migration before using the verification
endpoints:

```powershell
python manage.py migrate
```

Staff Admin and Super Admin roles can use:

- `GET /api/schools/schools/verification-queue/`
- `POST /api/schools/schools/{school_id}/verification/` with `status` and a
  required `note`
- `GET /api/schools/schools/{school_id}/verification-history/`

Each status change is recorded with its actor, previous and new status, note,
and timestamp. Generic school edits cannot change the verification status.
The Django admin has a paginated pending-verification queue linked from the
school list, and exposes the audit history as read-only.
Public school listings and profiles include every active school; verification
status remains available for administrative review and audit.

## Bulk verification and publication

Super Admins can use the separate **Select all unverified** controls in the
Schools verification queue and Colleges admin list. Each control covers every
record whose status is exactly `UNVERIFIED`, across all pages; pending and
already verified records are not changed. Before submitting, the administrator
must confirm that they independently reviewed the records. The action records
the review in the admin/audit history and publishes the verified records.

Use these bulk actions only after reviewing the imported data and its images.
The confirmation records the administrator's attestation; it does not
automatically validate source data or image URLs.

## School content approval

School-admin edits to the public profile, facilities, grades, fee items and
publication status, photographs, brochures, and admission documents are stored
as pending submissions. The current approved version remains public until a
Super Admin approves a submission in **Review school changes** from the Django
admin overview. Rejecting a submission leaves the public content unchanged.
School admins can continue managing leads and account/subscription settings
without putting those private operational changes through public-content
review.

## Directory FAQs and institution counts

Staff manage public FAQs from **Content → Institution FAQs** in Django admin.
Each FAQ can target the home page, school or college listings, or institution
profiles; college FAQs can be restricted to Engineering or Management. The
public API accepts matching `page_scope`, `institution_type`, and
`college_category` filters at `/api/schools/faqs/`.

Admin totals deduplicate School and College rows by their shared institution
UUID. Boarding, Engineering, and Management counts are separate category
memberships and may overlap; duplicate IDs, unclassified records, and
multi-category records are shown as separate data-quality metrics.

## College subscriptions, receipts, and refunds

College administrators use the institution dashboard to purchase the same
lead-access plans as school administrators. Payment verification activates an
entitlement for the owning College, and lead contact visibility is checked
against that College's active plan and quota.

Staff can record a receipt or a full refund from **Billing → Payments and
refunds**. Enter the receipt number or refund reference and notes on the
payment record, save, then use the corresponding admin action. A recorded
refund marks the payment refunded and cancels its linked subscription; it does
not submit a refund request to Razorpay. These are payment receipts, not tax
invoices. Coupons and tax invoices are not supported.

## Transactional email notifications

Set `RESEND_API_KEY`, `DEFAULT_FROM_EMAIL`, and `FRONTEND_URL` in the backend
environment. `EMAIL_PROVIDER=resend` selects the Resend HTTP API; keep the API
key on the backend only. `DEFAULT_FROM_EMAIL` must use a sender/domain verified
in Resend, and `FRONTEND_URL` should be the deployed frontend origin. Gmail
SMTP is also supported by setting `EMAIL_PROVIDER=gmail` and
`OTP_EMAIL_PROVIDER=gmail`, with `EMAIL_HOST=smtp.gmail.com`, port `587`, TLS
enabled, the Gmail account in `EMAIL_HOST_USER`, and a Google App Password in
`EMAIL_HOST_PASSWORD`. Set `DEFAULT_FROM_EMAIL` to that account or a verified
Gmail send-as alias; `EMAIL_REPLY_TO` can route recipient replies to a support
inbox. Do not commit credentials. Managed email templates are edited in Django
Admin under CMS → Email templates; rendered HTML includes the AdmissionTeam
logo and sends both HTML and plain-text alternatives. Gmail SMTP delivers outbound notifications to recipients and routes replies to
the configured Gmail `EMAIL_REPLY_TO` inbox. It does not import incoming
messages into the application. Managed templates cover the enabled OTP,
password-reset, claim, enquiry, and notification workflows. Apply migrations with
`python manage.py migrate`.

Delivery records distinguish pending, provider-accepted, delivered, failed,
and bounced states. Check the `EmailDelivery` record status and `error_code`,
plus backend logs, when diagnosing notification delivery; provider-accepted
emails can still bounce.

When Redis is configured, notifications use Celery. Run a worker
alongside the web process with:

```powershell
celery -A config worker --loglevel=info
```

Delivery records distinguish pending, provider-accepted, delivered, failed,
and bounced states. For Resend delivery/bounce callbacks, set
`RESEND_WEBHOOK_SECRET` and configure Resend to POST its signed webhook events
to `/api/notifications/resend-webhook/`. A provider-accepted email is not
reported as delivered until a valid webhook event arrives.

## Meilisearch school autocomplete

The public school autocomplete uses Meilisearch when `MEILI_URL` is configured.
Location suggestions continue to use the database, and school suggestions fall
back to the database if Meilisearch is unreachable or its index is unavailable.
School saves, deletes, and board/school-type changes update the index after the
database transaction commits.

Start the local search service from the repository root with:

```powershell
docker compose up -d meilisearch
```

Set `MEILI_URL` to `http://localhost:7700` when the backend runs on the host, or
`http://meilisearch:7700` when it runs in the Compose network. Set
`MEILI_MASTER_KEY` to the Meilisearch master key when authentication is enabled.
After the backend environment is configured, build or refresh the index from
the `backend` directory:

```powershell
python manage.py rebuild_school_search_index
```

Run this command after first deployment, after changing the index configuration,
or if the index needs to be rebuilt. `MEILI_INDEX_UID` defaults to `schools`.

## School images

School logo, campus image, and gallery image fields in the Django admin accept
image URLs. The API rewrites school media URLs to `/media/schools/<filename>`
and serves those images from Cloudflare R2; it does not accept file uploads or
store media on the application filesystem. Configure the `CLOUDFLARE_R2_*`
variables listed in `.env.example` and upload each image to the bucket at
`schools/<filename>`, matching the filename in the school record. Railway's
local filesystem is ephemeral and should not be used for persistent images.

To manage school images, run this command from the `backend` directory:

```powershell
python manage.py manage_school_photos
```

Choose **Add image** to enter a public HTTPS URL for a cover, logo, or gallery
photo. Gallery photos are assigned a category (Campus, Classroom, Sports,
Library, Hostel, or Other), with optional caption and alt text. The command
downloads and validates the image, converts it to WebP (maximum 1600 px,
quality 80), applies the BoardingEdu watermark to gallery photos only, uploads
it to the `schools/` prefix in Cloudflare R2, and updates the school's image
record. Cover and logo images are optimized without a watermark.
Every upload is confirmed before it is sent to R2. The watermark image is
included at `backend/static/admin/img/boardingedu-watermark-transparent.png`.

You can pass `--school "school name"`, a school code, or a slug to search
directly. You can also add one image without the add-image prompts:

```powershell
python manage.py manage_school_photos --school "School Name" --cover-url "https://example.com/cover.jpg"
python manage.py manage_school_photos --school "School Name" --logo-url "https://example.com/logo.png"
python manage.py manage_school_photos --school "School Name" --gallery-url "https://example.com/library.jpg" --category LIBRARY --caption "Library"
```

Configure the `CLOUDFLARE_R2_*` values in `backend/.env` before uploading.
Hiding a gallery photo marks its database record inactive; it does not delete
the image from R2. Replacing a cover or logo uploads a new uniquely named object
and leaves the previous R2 object untouched.

## CollegeDekho engineering and management data

Use `apps.colleges.management.commands.import_collegedekho_colleges` to import
the scraper output into the standalone Colleges catalogue. The importer merges
Engineering and Management profiles by canonical source URL, validates the
category and aggregate JSONL files against the CSV exports, and retains profile,
course, placement, cutoff, scholarship, and faculty source rows as provenance.
Detail rows preserve the complete source payload and expose their scraped
section, type, heading, page title, field, and value on `CollegeSourceRecord`.
A College present in both category exports is created once and assigned both
categories. New College codes use the sequential `CLG0001` format; existing
College codes are normalized by the Colleges migration.

The public College detail API also returns linked facilities, placements,
accreditations, source detail rows, and selected nested profile data. Local
image-file paths and scraper enrichment errors are excluded from that public
response. Course fee strings are retained with their source URL in
`CollegeProgram.fee_source_text` when the export does not identify a fee period
or category; they are not misrepresented as annual or total tuition.
Re-running the import backfills missing course facts and fee/source URLs without
overwriting existing values. Apply the new Colleges migration before importing
with this version.

Run a preview first. `--data-dir` contains the CSV/JSONL exports and the
downloaded `images` directory referenced by the CSVs:

```powershell
$export = "C:\path\to\AdmissionTeam_Reusable_Scraper\AdmissionTeam_Reusable_Scraper\output"
python manage.py import_collegedekho_colleges --data-dir $export
```

After reviewing the preview and confirming the configured database and
Cloudflare R2 destination, apply migrations and commit the import:

```powershell
python manage.py migrate
python manage.py import_collegedekho_colleges --data-dir $export --commit
```

`--commit` writes College rows to the configured database and images to the
`colleges/` R2 prefix; it never creates School rows. Images are converted to
WebP (maximum 1600 px, quality 80). Logos are unwatermarked, centered
AdmissionTeam watermarks are applied at 20% opacity to cover images and 30% to
other College images. Referenced images without local files are reported rather
than substituted with unoptimized remote URLs. By default, imported Colleges
remain unverified. For automatic publication, add `--publish-after-verify`:
after each College and its image URLs are read back from the database, that
College is marked `VERIFIED` and active for the public Colleges API. This
confirms persistence only, not the accuracy of the scraped facts.

New cities are created exactly as reported by CollegeDekho and linked to the
matched state; no district is inferred. Course titles whose degree family is
not in the structured taxonomy remain intact as `Other / unclassified degree`.
Source facts remain unverified until staff review. The optional
`--publish-after-verify` mode applies only to the College visibility status;
source-fact verification remains unchanged.
