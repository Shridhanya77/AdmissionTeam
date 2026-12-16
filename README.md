# AdmissionTeam.com

Comprehensive education discovery platform covering:
1. **Boarding Schools** (Day, Day-Boarding, and Residential K-12 Schools)
2. **Management Colleges** (MBA, PGDM, BBA, Executive Programs)
3. **Engineering Colleges** (B.Tech, B.E., M.Tech, MCA, Polytechnic/Diploma)

---

## Technical Architecture

- **Frontend**: Next.js 14 (App Router), React 18, TypeScript 5, Tailwind CSS 4, Lucide Icons, Leaflet Maps
- **Backend**: Django 5, Django REST Framework, SimpleJWT (Token Rotation & Blacklist)
- **Database**: PostgreSQL 16
- **Cache & Task Queue**: Redis + Celery (Popularity Recalculations & Alerts)
- **Search Engine**: Meilisearch (Full-Text Autocomplete) with Database Fallback
- **Cloud & Media**: Cloudflare R2 proxy, Cloudflare Turnstile, Resend / Brevo Transactional Email
- **Payments**: Razorpay Subscriptions (School/College CRM Contact Unlocking)
- **Hosting**: Vercel (Frontend), Railway (Backend & managed services)

---

## Directory Structure

```text
AdmissionTeam/
├── backend/              # Django 5 + DRF REST API
│   ├── apps/             # Modular Django apps
│   │   ├── admissions/   # Leads, enquiries, counselling, documents
│   │   ├── blogs/        # SEO blogs & education articles
│   │   ├── colleges/     # Programs, degrees, cutoffs, placements (Phase 2)
│   │   ├── dashboards/   # Role dashboards & operational queues
│   │   ├── fees/         # Academic years & fee line items
│   │   ├── geography/    # Country, State, City, Location masters
│   │   ├── guides/       # Educational guides & career advice
│   │   ├── notifications/# Transactional email & OTP delivery
│   │   ├── reviews/      # Moderated reviews & rating aggregations
│   │   ├── schools/      # Core institutions & schools catalogue
│   │   ├── search/       # Meilisearch sync & search suggestions
│   │   ├── subscriptions/# Razorpay lead access subscription plans
│   │   └── users/        # Custom User (4 roles) & profiles
│   ├── config/           # Root Django configuration (settings, urls, celery)
│   ├── requirements.txt  # Python package dependencies
│   ├── build.sh          # Backend deployment build script
│   └── start.sh          # Backend web service start script
├── frontend/             # Next.js 14 App Router
│   ├── app/              # Routes & layouts
│   ├── components/       # Reusable UI & domain components
│   ├── lib/              # API client, auth context, SEO helpers
│   └── package.json      # Frontend npm dependencies
├── docs/                 # Architecture, API & deployment documentation
├── compose.yaml          # Local Docker development environment (Postgres, Redis, Meilisearch)
├── render.yaml           # Render deployment blueprint
└── vercel.json           # Vercel deployment configuration
```

---

## Local Development Quickstart

### 1. Start Infrastructure via Docker Compose
```bash
docker compose up -d
```
Starts:
- PostgreSQL on `localhost:5432` (db: `admissionteam`, user: `postgres`, pass: `postgres123`)
- Redis on `localhost:6379`
- Meilisearch on `localhost:7700`

### 2. Backend Setup
```bash
cd backend
python -m venv .venv
# Windows: .venv\Scripts\activate | Unix: source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
python manage.py migrate
python manage.py createsuperuser
python manage.py runserver
```
Backend API will be running at `http://127.0.0.1:8000/api/`.
Admin panel will be running at `http://127.0.0.1:8000/admin/`.

### 3. Frontend Setup

The frontend requires Node.js 24.x, as declared in `frontend/package.json`.
Check `node --version` before installing dependencies or starting Next.js.

```bash
cd frontend
npm install
cp .env.example .env.local
npm run dev
```
Frontend web application will be running at `http://localhost:3000`.

---

## Deployment Configuration

- **Frontend on Vercel**: Set the root directory to `frontend` and configure `NEXT_PUBLIC_API_BASE` to the healthy Django API base (including `/api`), `NEXT_PUBLIC_TURNSTILE_SITE_KEY`, and the production canonical `NEXT_PUBLIC_SITE_URL`/`NEXT_PUBLIC_SITE_HOST`. The current migration target is `https://admission-team.vercel.app`.
- **Backend on Render or Railway**: Use `render.yaml` or `backend/railway.toml`, verify `/healthz` before connecting the frontend, and configure `TURNSTILE_SECRET_KEY` as a backend-only variable. Never add the secret key to Vercel.

### Legacy listing SEO migration

The Website admin's **Listing pages** tab edits exact-path SEO records for meta title, description, keywords, heading, intro, read-more copy, canonical URL, and robots settings. Category-level listing copy remains the fallback for routes without an exact-path record.

From `backend`, export a reviewable CSV from the old site's listing URLs:

```powershell
python manage.py export_legacy_listing_seo --output legacy_listing_seo.csv
```

The exporter proposes current canonical listing paths for uniquely matched city/state pages and marks ambiguous, unsupported, failed, or colliding rows in `mapping_status`. Location filters are stored as slugs and resolved against the database used for import, so the CSV does not depend on local database IDs. Review `target_path`, `listing_type`, and `filters_json`; rows with a blank `target_path` are skipped. The importer validates without writing first, then explicitly applies:

```powershell
python manage.py import_legacy_listing_seo legacy_listing_seo.csv
python manage.py import_legacy_listing_seo legacy_listing_seo.csv --apply
```

For a full old-site URL crawl workbook, generate redirect candidates for supported listing, affiliation, static, and uniquely matched public institution profile URLs:

```powershell
python manage.py export_legacy_redirects "AdmissionTeam_Old_Affiliation_SEO_Metadata.xlsx" --listing-copy-csv legacy_listing_seo.csv --output legacy_redirects.csv
python manage.py import_legacy_listing_seo legacy_redirects.csv
python manage.py import_legacy_listing_seo legacy_redirects.csv --apply
```

Review the CSV before applying it. Ambiguous locations, unmatched/ambiguous profiles, failed or unsupported routes, and legacy search-result URLs remain unmapped; the importer never sends them to a generic homepage. Run the importer against the database that serves the deployed backend to publish redirects there. Old-domain traffic must reach the Vercel deployment for host and path redirects to take effect; add `www.admissionteam.com` and `admissionteam.com` to the Vercel project/domain routing before cutover.
