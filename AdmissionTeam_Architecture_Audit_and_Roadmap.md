# AdmissionTeam.com – Architecture Audit & Implementation Plan

---

## 1. Executive Summary & Audit Scope

This document provides a comprehensive technical audit of the **BoardingEdu** repository (`backend` and `frontend`) and establishes the architectural foundation for **AdmissionTeam.com**.

### Purpose of AdmissionTeam.com
AdmissionTeam.com expands beyond boarding schools to become an all-in-one higher and secondary education discovery platform supporting **three primary platform categories**:
1. **Boarding Schools** (Residential & Day-Boarding K-12 Schools)
2. **Management Colleges** (MBA, PGDM, BBA, Executive Programs)
3. **Engineering Colleges** (B.Tech, B.E., M.Tech, MCA, Polytechnic/Diploma)

### Audit Strategy & Guiding Principles
- **Maximize Code Reuse**: 80%+ of BoardingEdu’s backend services, API routing, JWT auth, dashboard state machines, CRM queues, and frontend design system can be reused directly.
- **Clean Extension over Rewrite**: To support colleges without breaking existing school workflows, we propose a modular extension pattern (Unified Institution Core with College Program & Placement extensions).
- **Strict Isolation**: No modifications, migrations, or connections to the existing BoardingEdu database or production secrets during this initial phase.

---

## 2. Existing BoardingEdu Architecture Audit

```mermaid
flowchart TD
    subgraph Client ["Client Layer"]
        Browser["Desktop & Mobile Browsers"]
    end

    subgraph Frontend ["Next.js 14 App Router (Vercel)"]
        Pages["Dynamic Catch-All ([...segments]) & Static Routes"]
        Comp["Reusable UI, Search & Dashboard Components"]
        ApiClient["Central API Client (frontend/lib/api.ts)"]
        AuthProv["LocalStorage Token Provider + React Auth Reducer"]
    end

    subgraph Backend ["Django 5 + DRF (Render)"]
        Urls["Root URLconf (config/urls.py)"]
        JWT["SimpleJWT Authentication (Token Rotation + Blacklist)"]
        Apps["12 Django Apps (geography, schools, fees, admissions, users, etc.)"]
        AdminTheme["Jazzmin Admin Panel (/admin/)"]
    end

    subgraph Data ["Data & Storage Layer"]
        Postgres[("PostgreSQL 16")]
        RedisDB[("Redis (Cache, Throttles, Celery Broker)")]
        Meili[("Meilisearch (Autocomplete / Suggestions)")]
        R2["Cloudflare R2 (School Media Proxy)"]
    end

    Browser --> Frontend
    Pages --> Comp
    Comp --> ApiClient
    ApiClient -->|JWT Bearer HTTPS| Backend
    Urls --> JWT --> Apps
    Apps --> Postgres
    Apps --> RedisDB
    Apps --> Meili
    Apps --> R2
```

### 2.1 Technology Stack Matrix

| Layer | Existing BoardingEdu Implementation | AdmissionTeam.com Recommendation |
| :--- | :--- | :--- |
| **Frontend Framework** | Next.js 14 (`14.2.35`), React 18 (`18.3.1`), TypeScript 5 | **Retain Next.js 14 App Router** (Zero migration friction, optimal SEO) |
| **Frontend Styling** | Tailwind CSS 4, Lucide React icons | **Retain Tailwind CSS 4 + Lucide** (Update branding palette to AdmissionTeam) |
| **Backend Framework** | Django 5.2.18, Django REST Framework 3.18.1 | **Retain Django 5 + DRF** (Rock-solid ORM, DRF serializers, Jazzmin admin) |
| **Authentication** | SimpleJWT 5.5.1, Token rotation, Blacklist, Email OTP | **Retain SimpleJWT + OTP** (Add student applicant support) |
| **Primary Database** | PostgreSQL 16 via psycopg 3 (`3.3.6`) | **PostgreSQL 16 on Render** (New dedicated database instance) |
| **Caching & Queue** | Redis 8.1.0, Celery 5.4.0 (Beat & Worker) | **Redis + Celery** (Task queues for popularity, alerts, search sync) |
| **Search Engine** | Meilisearch 0.43.0 with database SQL fallback | **Meilisearch 0.43.0** (Synchronized via Django post-save signals) |
| **Media Delivery** | Cloudflare R2 proxy through `/media/schools/` | **Cloudflare R2** (Namespaced under `/media/institutions/`) |
| **Email Service** | Brevo / Resend / Cloudflare Email Service | **Resend / Brevo** (Transactional OTP and admission notifications) |
| **Payment Gateway** | Razorpay (Order creation, signature verification, webhooks) | **Razorpay** (Subscriptions for colleges/schools to unlock applicant leads) |
| **Bot Protection** | Cloudflare Turnstile (forms & enquiry endpoints) | **Cloudflare Turnstile** (Integrated in public lead forms) |

---

## 3. Reusable Modules & Components Inventory

### 3.1 Frontend Reusable Component Library

The frontend codebase in `frontend/components/` has high modularity. Below is the categorization of reusable assets:

```mermaid
graph TD
    UI[Core UI Primitives] --> Button[Button, Badge, Card, Modal, Field]
    UI --> Feedback[Toast, ConfirmDialog, Skeleton, EmptyState]
    
    Discovery[Search & Discovery] --> Autocomplete[SchoolSearchAutocomplete]
    Discovery --> Palette[SearchCommandPalette / GlobalSearchPalette]
    Discovery --> Filters[FeeRangeFilter, CategoryBrowse, CompareBar]
    Discovery --> Results[SchoolDiscovery / InstitutionDiscovery]
    
    Profile[Profile & Details] --> Header[Hero Header & Badges]
    Profile --> Galleries[PhotoGallery, VideoGallery]
    Profile --> Tabs[FacilitiesInteractive, FeesAndGrades, TravelPanel]
    Profile --> Actions[ShortlistButton, EnquiryDialog, CallbackModal]
    
    Dashboards[Role Dashboards] --> Shell[DashboardShell & StatCard]
    Dashboards --> ParentDash[ParentDashboard: Applications, Shortlists, Children]
    Dashboards --> SchoolDash[SchoolAdminConsole: Profile, Leads, Content Changes]
    Dashboards --> AdminDash[Admin & Staff Dashboards: Moderation Queues]
```

#### Reusable Frontend Table
| Component Path | Functionality | Reusability | Adaptations for AdmissionTeam |
| :--- | :--- | :---: | :--- |
| `components/ui/*` | Button, Badge, Card, Modal, Toast, Skeleton, EmptyState, Field | **100% Direct** | None required; strictly UI primitives |
| `components/dashboard/DashboardShell.tsx` | Universal dashboard shell, sidebar nav, breadcrumbs, stat cards, error & loading wrappers | **100% Direct** | Add College Admin role display labels |
| `components/search/SearchCommandPalette.tsx` | Modal search palette triggered by `Cmd+K` or search icons | **95% Reusable** | Add college program/degree search items |
| `components/search/ComparePage.tsx` | Multi-institution side-by-side comparison table | **90% Reusable** | Add college comparison metrics (Placements, Cutoffs, Accreditations) |
| `components/search/CompareBar.tsx` | Sticky bottom drawer tracking compared institutions | **100% Direct** | None required |
| `components/forms/CountryPhoneInput.tsx` | Standardized international phone number input with regex validation | **100% Direct** | None required |
| `components/TurnstileWidget.tsx` | Cloudflare Turnstile CAPTCHA widget for lead forms | **100% Direct** | Set new AdmissionTeam Turnstile keys |
| `components/SchoolDiscovery.tsx` | Grid/list directory explorer with filters, map view, pagination, sorting | **85% Reusable** | Generalize to `InstitutionDiscovery`; add category tabs (Boarding, Management, Engineering) |
| `components/SchoolProfile.tsx` | Full institution detail page with quick-navigation sections | **85% Reusable** | Add College sections: Programs & Fees, Placements, Cutoffs, Accreditations |
| `components/SchoolEnquiryDialog.tsx` | Modal dialogue for submitting admission enquiries | **90% Reusable** | Add student academic qualification & degree preference |
| `components/parent-dashboard/ParentDashboard.tsx` | Family/Student hub for applications, shortlist, saved searches, documents | **90% Reusable** | Rename section labels from "My Children" to "Applicants / Students" |
| `components/school-admin/SchoolAdminConsole.tsx` | Institution portal for updating facilities, media, fees, managing leads | **85% Reusable** | Extend to support course offerings, placement statistics, cutoff ranks |

### 3.2 Backend Reusable Apps & Services

```mermaid
graph LR
    subgraph Core ["Core Services"]
        geo["geography<br/>(Countries, States, Cities, Locations)"]
        usr["users<br/>(Custom User, Profiles, Shortlist, Alerts)"]
        notif["notifications<br/>(Email, In-App, OTP, Preferences)"]
        sub["subscriptions<br/>(Razorpay, Lead Monetization)"]
    end

    subgraph Operations ["Business & Operations"]
        adm["admissions<br/>(Enquiries, Documents, Messaging)"]
        rev["reviews<br/>(Ratings, Moderation Queue)"]
        dash["dashboards<br/>(Aggregates, Change Approvals)"]
        sch["search<br/>(Meilisearch Signals, SQL Fallback)"]
    end

    subgraph Content ["Content & Marketing"]
        blog["blogs<br/>(Posts, Categories, Newsletters)"]
        guide["guides<br/>(Educational Articles)"]
    end
```

#### Reusable Backend Apps Breakdown
1. **`apps.geography` (100% Reusable)**:
   - Models: `Country`, `State`, `City`, `Location`.
   - Robust slug handling, hierarchical uniqueness constraints (`country + slug`, `state + slug`).
2. **`apps.users` (95% Reusable)**:
   - Custom `User` model with 4 distinct roles: `PARENT`, `SCHOOL_ADMIN`, `STAFF_ADMIN`, `SUPER_ADMIN`.
   - Profile models: `ParentProfile`, `SchoolAdminProfile`, `StaffAdminProfile`.
   - Parent features: `ParentShortlist`, `SavedSearch`, `SavedSearchMatch`, `ShortlistAdmissionNotice`.
   - *Enhancement*: SchoolAdmin can manage colleges; Parent role can serve both Parents and direct Student applicants.
3. **`apps.admissions` (90% Reusable)**:
   - `AdmissionEnquiry`: CRM lead lifecycle (`NEW`, `ASSIGNED`, `IN_PROGRESS`, `CONVERTED`, `CLOSED_LOST`), application lifecycle (`SUBMITTED`, `UNDER_REVIEW`, `INTERACTION_SCHEDULED`, `OFFERED`, `ACCEPTED`).
   - `ApplicationStatusEvent`: Timeline tracking for audit trails.
   - `ApplicationDocument`: Encrypted/private file uploads (marksheets, identity docs).
   - `ApplicationMessage`: Real-time application dialogue between applicant and institution.
   - `CounsellingRequest`: Platform-level counselling lead generation.
4. **`apps.reviews` (100% Reusable)**:
   - Model: `Review` with ratings (1–5), review status (`PENDING`, `APPROVED`, `REJECTED`).
   - Strict moderation: Super Admin approval required before public rendering.
5. **`apps.search` (100% Reusable)**:
   - Meilisearch integration with real-time signal hooks and graceful SQL fallback.
6. **`apps.subscriptions` (100% Reusable)**:
   - Razorpay integration for monetizing school and college lead contact details (names, phone numbers, emails).
7. **`apps.notifications` (100% Reusable)**:
   - Email sending via Resend/Brevo, OTP rate limiting, notification preferences.
8. **`apps.fees` (75% Reusable)**:
   - `AcademicYear`, `FeeTerm`, `FeeStructure`, `FeeItem`.
   - Needs adaptation for colleges (linking fees to degree/course rather than K-12 grades).
9. **`apps.schools` (75% Reusable)**:
   - `School`, `Facility`, `SchoolFacility`, `SchoolPhoto`, `SchoolVideo`, `SchoolAdmissionResource`, `SchoolProfileChange`, `SchoolContentChange`, `SchoolEngagement`, `SchoolPopularity`.
   - Represents the core institution entity; needs extension for Management and Engineering colleges.

---

## 4. Existing Dashboard Workflows & Role Permissions

### 4.1 Authentication & Role Matrix

```mermaid
stateDiagram-v2
    [*] --> Visitor: Public Access
    Visitor --> ParentSignup: Signup / OTP
    Visitor --> SchoolSignup: Register School/College
    ParentSignup --> PARENT: Email Verified
    SchoolSignup --> PENDING_VERIFICATION: Submitted
    PENDING_VERIFICATION --> SCHOOL_ADMIN: Staff/Admin Verifies
    
    state PARENT {
        [*] --> ParentDash
        ParentDash --> ManageChildren
        ParentDash --> TrackApplications
        ParentDash --> SavedAlerts
    }
    
    state SCHOOL_ADMIN {
        [*] --> SchoolConsole
        SchoolConsole --> ManageLeads: Unlock Contacts via Subscription
        SchoolConsole --> ProposeProfileChanges: Submit for Approval
        SchoolConsole --> ProposeContentChanges: Facilities/Photos/Fees
    }
    
    state STAFF_ADMIN {
        [*] --> StaffDash
        StaffDash --> ReviewQueues
        StaffDash --> CRMLeadRouting
    }
    
    state SUPER_ADMIN {
        [*] --> AdminDash
        AdminDash --> ModerateReviews
        AdminDash --> VerifyInstitutions
        AdminDash --> DjangoAdmin
    }
```

### 4.2 Granular Permissions Matrix

| Platform Area | Public Visitor | Parent / Student | School / College Admin | Staff Admin | Super Admin |
| :--- | :---: | :---: | :---: | :---: | :---: |
| **Browse Institutions & Programs** | Read | Read | Read | Read | Read |
| **Shortlist & Compare** | Session only | CRUD Own | Read Only | View | View |
| **Enquiries & Applications** | Create (Guest) | CRUD Own | Own Institution Leads | Manage All | Full Access |
| **Lead Contact Details** | Hidden | Own Data | Masked (Unlocked via Plan) | Full Access | Full Access |
| **Direct Profile Editing** | No | No | Submit Changes (202 Accepted) | Approve / Direct Edit | Approve / Direct Edit |
| **Content Updates (Photos, Fees, Facilities)** | No | No | Queue for Review | Approve / Reject | Approve / Reject |
| **Review Submission** | No | Create (Pending) | View Own School Reviews | View All | Approve / Reject |
| **Institution Verification** | No | No | No | Verify / Reject | Verify / Reject |
| **Monetization & Plans** | View Plans | No | Purchase via Razorpay | Manage Orders | Manage Plans & Orders |
| **Django Admin Access** | No | No | No | Scoped Admin Staff | Unrestricted Superuser |

---

## 5. Database Schema Extensions for Colleges

### 5.1 The Challenge: Schools vs. Colleges
BoardingEdu is tailored for K-12 schools (`boards`, `grades`, `entry_age_min`, `student_teacher_ratio`).
Colleges operate under fundamentally different data models:
- **Schools**: Affiliated with Boards (CBSE/ICSE/IB), classified by Grades (1–12), age requirements.
- **Management Colleges**: Approved by AICTE/UGC, offer Degrees (MBA, PGDM, BBA), specialization streams (Marketing, Finance, HR), accept entrance exams (CAT, XAT, MAT, CMAT, GMAT), have placement records (Average CTC, Highest CTC).
- **Engineering Colleges**: Approved by AICTE/UGC, accredited by NAAC/NBA, affiliated with Universities, offer Engineering Programs (B.Tech, M.Tech) across branches (CSE, ECE, Mechanical, AI/ML), accept entrance exams (JEE Main, JEE Advanced, GATE, State CETs).

### 5.2 Recommended Architectural Strategy: **Unified Core with Specialized Extension Models**

Instead of creating completely separate models for Schools, Management Colleges, and Engineering Colleges (which would duplicate reviews, media, leads, shortlists, and subscriptions), we use an **Extension Model Pattern**:

```mermaid
erDiagram
    INSTITUTION ||--o| COLLEGE_DETAIL : "extended by"
    INSTITUTION ||--o{ COLLEGE_PROGRAM : "offers"
    INSTITUTION ||--o{ COLLEGE_PLACEMENT : "records"
    INSTITUTION ||--o{ COLLEGE_CUTOFF : "sets"
    
    INSTITUTION ||--o{ SCHOOL_GRADE : "offers (if school)"
    INSTITUTION ||--o{ INSTITUTION_FACILITY : "has"
    INSTITUTION ||--o{ INSTITUTION_PHOTO : "galleries"
    INSTITUTION ||--o{ ADMISSION_ENQUIRY : "receives"
    INSTITUTION ||--o{ REVIEWS : "reviewed by"
    
    COLLEGE_PROGRAM ||--o{ COLLEGE_CUTOFF : "requires"
    COLLEGE_PROGRAM ||--o{ FEE_ITEM : "priced in"

    INSTITUTION {
        uuid institution_id PK
        string institution_type "BOARDING_SCHOOL | MANAGEMENT_COLLEGE | ENGINEERING_COLLEGE"
        string code UK
        string name
        string slug UK
        uuid country_id FK
        uuid state_id FK
        uuid city_id FK
        boolean status
        string verification_status
        boolean is_featured
    }

    COLLEGE_DETAIL {
        uuid college_id PK, FK
        string approval_body "AICTE, UGC, DEC"
        string naac_grade "A++, A+, A, B++, B"
        string nba_accredited "YES, NO, PARTIAL"
        string nirf_ranking
        string university_affiliation
        string ownership_type "PRIVATE, GOVT, DEEMED, AUTONOMOUS"
        decimal campus_size_acres
    }

    COLLEGE_PROGRAM {
        uuid program_id PK
        uuid institution_id FK
        string degree_level "UG, PG, DIPLOMA, DOCTORATE"
        string program_name "B.Tech Computer Science, MBA Finance"
        string department "Engineering, Management"
        integer duration_years
        integer total_seats
        decimal annual_tuition_fee
        string eligibility_criteria
        string accepted_exams "JEE, CAT, GATE"
        boolean status
    }

    COLLEGE_PLACEMENT {
        uuid placement_id PK
        uuid institution_id FK
        string academic_year "2025-26"
        decimal highest_package_lpa
        decimal average_package_lpa
        decimal median_package_lpa
        integer placement_percentage
        integer total_recruiters
        json top_recruiting_companies
    }

    COLLEGE_CUTOFF {
        uuid cutoff_id PK
        uuid program_id FK
        string exam_name "JEE_MAIN, CAT, MHT_CET"
        string round "Round 1, Round 2"
        string quota "HOME_STATE, ALL_INDIA"
        string category "GENERAL, OBC, SC, ST, EWS"
        decimal opening_score_or_rank
        decimal closing_score_or_rank
    }
```

### 5.3 Detailed Extension Models Specifications

#### 1. Core Model Enhancement (`apps/schools/models.py`)
Add `institution_category` to the primary model:
```python
INSTITUTION_CATEGORY_CHOICES = [
    ("BOARDING_SCHOOL", "Boarding School"),
    ("MANAGEMENT_COLLEGE", "Management College"),
    ("ENGINEERING_COLLEGE", "Engineering College"),
]
institution_category = models.CharField(
    max_length=30,
    choices=INSTITUTION_CATEGORY_CHOICES,
    default="BOARDING_SCHOOL",
    db_index=True,
)
```

#### 2. `CollegeDetail` (OneToOne with Institution)
- Fields: `approval_body` (AICTE, UGC), `naac_rating` (A++, A+, A, B), `nba_accredited` (Boolean), `nirf_rank` (PositiveInteger), `affiliating_university` (CharField), `ownership_type` (GOVERNMENT, PRIVATE, DEEMED, AUTONOMOUS), `campus_size_acres` (DecimalField).

#### 3. `CollegeProgram` (Course / Degree Master)
- Fields: `institution` (FK), `degree_type` (BTECH, MTECH, MBA, PGDM, BBA, DIPLOMA), `program_name` (e.g., "B.Tech in Artificial Intelligence & Data Science"), `specialization` (CharField), `duration_years` (SmallInteger), `seats` (PositiveInteger), `accepted_exams` (CharField/JSON), `annual_fee` (DecimalField), `eligibility` (TextField).

#### 4. `CollegePlacement` (Annual Placement Statistics)
- Fields: `institution` (FK), `academic_year` (FK `fees.AcademicYear`), `highest_ctc_lpa` (Decimal), `average_ctc_lpa` (Decimal), `median_ctc_lpa` (Decimal), `placement_rate_pct` (Decimal), `top_recruiters` (JSONField: array of company names/logos).

#### 5. `CollegeCutoff` (Admission Cutoff Ranks/Percentiles)
- Fields: `program` (FK `CollegeProgram`), `exam_name` (CharField: JEE_MAIN, CAT, XAT, GATE, etc.), `academic_year` (FK), `category` (GENERAL, OBC, SC, ST, EWS), `closing_rank` (PositiveInteger or Decimal for percentile).

#### 6. Adaptations to Admissions (`apps/admissions/models.py`)
- In `AdmissionEnquiry`:
  - Add optional `college_program = ForeignKey('colleges.CollegeProgram', null=True, blank=True)`
  - Add optional `entrance_exam_score = CharField(max_length=100, blank=True)`
  - Add optional `highest_qualification = CharField(max_length=50, blank=True)` (e.g. 10+2 PCM, Bachelor's in B.Com)

---

## 6. SEO, Dynamic Routing & Search Architecture

### 6.1 Unified Hierarchical URL Taxonomy

AdmissionTeam requires a clean, SEO-friendly routing taxonomy that distinguishes the 3 categories while supporting geography nesting:

```text
/                                                           -> Universal Homepage (Category Selectors, Featured)
/boarding-schools/                                          -> Boarding Schools Hub
/boarding-schools/[country]/[state]/                        -> Boarding Schools by State
/boarding-schools/[country]/[state]/[city]/                 -> Boarding Schools by City
/boarding-schools/[country]/[state]/[city]/[school-slug]/   -> School Profile

/management-colleges/                                       -> Management Colleges Hub
/management-colleges/[country]/[state]/                     -> Management Colleges by State
/management-colleges/[country]/[state]/[city]/              -> Management Colleges by City
/management-colleges/[country]/[state]/[city]/[slug]/       -> Management College Profile

/engineering-colleges/                                      -> Engineering Colleges Hub
/engineering-colleges/[country]/[state]/                    -> Engineering Colleges by State
/engineering-colleges/[country]/[state]/[city]/             -> Engineering Colleges by City
/engineering-colleges/[country]/[state]/[city]/[slug]/      -> Engineering College Profile
```

### 6.2 Catch-All Dynamic Resolver Strategy
The existing catch-all in `frontend/app/[...segments]/page.tsx` will be upgraded:
1. **Segment 0**: Inspects category (`boarding-schools`, `management-colleges`, `engineering-colleges`).
2. **Segments 1..3**: Resolves Country, State, City.
3. **Segment 4**: If matched to an institution slug, renders the institution profile with category-specific sections (Placements, Degrees, Cutoffs for colleges; Grades, Boards, Hostel for schools).
4. If no institution slug is present, renders `InstitutionDiscovery` filtered by the selected category and geography.

### 6.3 Structured Data (Schema.org JSON-LD)
- **Boarding Schools**: `School` schema (`EducationalOrganization`).
- **Colleges**: `CollegeOrUniversity` schema (`EducationalOrganization`), including `hasOfferCatalog` for degree programs and courses.
- **Breadcrumbs**: Hierarchical `BreadcrumbList` for every state and city index page.
- **FAQs**: Dedicated `FAQPage` schema on all category discovery pages.

### 6.4 Meilisearch Autocomplete Strategy
- Index schema will include: `name`, `slug`, `city`, `state`, `category` (`BOARDING_SCHOOL`, `MANAGEMENT_COLLEGE`, `ENGINEERING_COLLEGE`), `programs` (e.g., "MBA", "B.Tech CSE"), and `exams` (e.g., "CAT", "JEE").
- Autocomplete palette will render category-specific badges next to results (e.g., `Engineering College • Bengaluru`, `Boarding School • Dehradun`).

---

## 7. Proposed AdmissionTeam Folder Structure

The AdmissionTeam repository will maintain a clean monorepo architecture:

```text
AdmissionTeam/
├── backend/                                # Django 5 + DRF API
│   ├── apps/
│   │   ├── admissions/                     # Leads, enquiries, counselling, document verification
│   │   ├── blogs/                          # SEO blogs & education articles
│   │   ├── colleges/                       # NEW: Programs, degrees, cutoffs, placements
│   │   ├── dashboards/                     # Role dashboards & change-request workflows
│   │   ├── fees/                           # Academic years, fee terms, fee items (schools & colleges)
│   │   ├── geography/                      # Country, State, City, Location masters
│   │   ├── guides/                         # Admission guides & career counselling
│   │   ├── institutions/                   # Core institution model (replaces/extends schools)
│   │   ├── notifications/                  # Emails, in-app notifications, OTP records
│   │   ├── reviews/                        # Moderated reviews & rating aggregations
│   │   ├── search/                         # Meilisearch sync signals & search endpoints
│   │   ├── subscriptions/                  # Razorpay lead access subscription plans
│   │   └── users/                          # Custom User (4 roles), Profiles, Shortlist, Alerts
│   ├── config/
│   │   ├── settings.py                     # App settings, CORS, DB config, Turnstile
│   │   ├── urls.py                         # Root URLconf
│   │   ├── celery.py                       # Celery worker & beat schedules
│   │   └── pagination.py                   # Cursor & offset pagination
│   ├── manage.py
│   ├── requirements.txt
│   ├── build.sh                            # Render build script (collectstatic, migrate)
│   ├── start.sh                            # Render start script (gunicorn)
│   └── .env.example
├── frontend/                               # Next.js 14 App Router
│   ├── app/
│   │   ├── (auth)/                         # Login, signup, verify-otp, reset-password
│   │   ├── (public)/                       # Static pages: about, contact, privacy, terms
│   │   ├── boarding-schools/               # Boarding school hub & listings
│   │   ├── management-colleges/            # Management college hub & listings
│   │   ├── engineering-colleges/           # Engineering college hub & listings
│   │   ├── compare/                        # Comparison engine
│   │   ├── counselling/                    # Direct free counselling form
│   │   ├── dashboard/                      # Role dashboards
│   │   │   ├── parent/                     # Parent & Student applicant portal
│   │   │   ├── school/                     # Institution admin portal (schools & colleges)
│   │   │   ├── staff-admin/                # Operations & moderation queue
│   │   │   └── admin/                      # Super admin overview
│   │   ├── [...segments]/                  # Unified dynamic SEO route resolver
│   │   ├── globals.css                     # Tailwind CSS & theme tokens
│   │   ├── layout.tsx                      # Root layout with NavBar & Footer
│   │   └── page.tsx                        # AdmissionTeam universal homepage
│   ├── components/
│   │   ├── ui/                             # Buttons, cards, modals, badges, skeletons
│   │   ├── search/                         # Search palette, compare bar, filters
│   │   ├── home/                           # Category browse cards, hero finder, promos
│   │   ├── institution/                    # Institution profile, cards, galleries, tabs
│   │   ├── college/                        # NEW: Programs table, placement charts, cutoffs
│   │   ├── dashboard/                      # Shared dashboard shell & stat cards
│   │   ├── parent-dashboard/               # Applicant journey, applications, shortlists
│   │   └── school-admin/                   # Institution console & lead CRM
│   ├── lib/
│   │   ├── api.ts                          # Type-safe DRF API client
│   │   ├── auth.ts                         # Token management & React auth context
│   │   ├── seo-slugs.ts                    # SEO slug generators & category paths
│   │   ├── structured-data.ts              # JSON-LD builders
│   │   └── college-constants.ts            # Degrees, exams, accreditations lookup
│   ├── package.json
│   ├── tailwind.config.ts
│   ├── tsconfig.json
│   └── .env.example
├── docs/                                   # Architecture, API & deployment documentation
├── compose.yaml                            # Local Docker development environment
├── render.yaml                             # Render backend blueprint
└── vercel.json                             # Vercel frontend deployment configuration
```

---

## 8. Deployment & Environment Configuration

### 8.1 Hosting Architecture
- **Frontend**: Deployed to **Vercel** via GitHub integration. Uses Next.js App Router with automatic Edge/Node runtime optimization.
- **Backend**: Deployed to **Render** as a Web Service running `gunicorn` with Python 3.12.
- **Database**: Dedicated managed **PostgreSQL 16** on Render.
- **Cache/Broker**: Managed **Redis** instance for DRF throttling, session cache, OTP storage, and Celery task queue.

### 8.2 Environment Variables Inventory

#### Backend (`backend/.env`)
```bash
# Django Core
SECRET_KEY=generate-a-secure-random-secret-key
DEBUG=False
ALLOWED_HOSTS=api.admissionteam.com,admissionteam-backend.onrender.com,localhost,127.0.0.1

# Database (PostgreSQL 16)
DATABASE_URL=postgres://user:password@hostname:5432/admissionteam_db
DATABASE_SSL_REQUIRE=True

# Redis & Celery
REDIS_URL=redis://hostname:6379/0

# Meilisearch
MEILI_URL=https://meili.admissionteam.com
MEILI_MASTER_KEY=your-meilisearch-master-key
MEILI_INDEX_UID=institutions

# CORS & CSRF
CORS_ALLOWED_ORIGINS=https://www.admissionteam.com,https://admissionteam.vercel.app
CSRF_TRUSTED_ORIGINS=https://www.admissionteam.com,https://admissionteam.vercel.app

# Transactional Emails & OTP
EMAIL_PROVIDER=resend
RESEND_API_KEY=re_your_api_key
DEFAULT_FROM_EMAIL=AdmissionTeam <no-reply@admissionteam.com>
OTP_BACKEND=redis
OTP_EXPIRY_SECONDS=300

# Cloudflare Turnstile
TURNSTILE_SITE_KEY=your-turnstile-site-key
TURNSTILE_SECRET_KEY=your-turnstile-secret-key

# Razorpay Subscriptions
RAZORPAY_KEY_ID=rzp_live_your_key_id
RAZORPAY_KEY_SECRET=your_razorpay_secret
RAZORPAY_WEBHOOK_SECRET=your_webhook_secret

# Media Storage (Cloudflare R2)
CLOUDFLARE_R2_ACCOUNT_ID=your-cf-account-id
CLOUDFLARE_R2_ACCESS_KEY_ID=your-r2-access-key
CLOUDFLARE_R2_SECRET_ACCESS_KEY=your-r2-secret-key
CLOUDFLARE_R2_BUCKET=admissionteam-media
CLOUDFLARE_R2_PUBLIC_BASE=https://media.admissionteam.com/institutions
```

#### Frontend (`frontend/.env.local`)
```bash
NEXT_PUBLIC_API_BASE=https://admissionteam-backend.onrender.com/api
NEXT_PUBLIC_TURNSTILE_SITE_KEY=your-turnstile-site-key
NEXT_PUBLIC_MEDIA_BASE=https://media.admissionteam.com/institutions
```

---

## 9. Technical Risks & Mitigation Plan

| Risk | Impact | Likelihood | Mitigation Strategy |
| :--- | :---: | :---: | :--- |
| **Data Schema Divergence** (Schools vs. Colleges) | High | Medium | Use the **Extension Model pattern**. Keep `Institution` as the unified anchor so all existing review, enquiry, shortlist, and media logic remains untouched. |
| **SEO Canonical Collision** (Colleges vs. Schools in same city) | High | Medium | Prefix listing hubs by category (`/boarding-schools/...`, `/management-colleges/...`, `/engineering-colleges/...`) to ensure non-overlapping canonical URLs. |
| **Applicant Identity Confusion** (Parent vs. Adult Student) | Medium | Medium | Generalize `ParentProfile` to `ApplicantProfile` or support dual profile metadata while retaining the underlying `User(role=PARENT)` authentication contract. |
| **Search Indexing Performance** | Medium | Low | Meilisearch handles 100k+ records easily. Index fields conditionally based on institution category (`programs` and `exams` for colleges; `grades` and `boards` for schools). |
| **Lead Monopolization / Privacy** | High | Low | Enforce contact masking at the DRF serializer level (`contacts_locked=True` unless `has_active_subscription=True`). Never expose phone/email in raw listing payloads. |

---

## 10. Phased 15-Working-Day Implementation Plan

```mermaid
gantt
    title AdmissionTeam.com – 15-Day Implementation Roadmap
    dateFormat  YYYY-MM-DD
    section Phase 1: Foundation
    Repository Setup & Branding Tokens       :2026-11-24, 2d
    section Phase 2: Schema & Models
    College & Program Models Extension       :2026-11-26, 3d
    section Phase 3: APIs & Search
    DRF Endpoints, Serializers & Meilisearch :2026-11-29, 3d
    section Phase 4: Frontend Discovery
    Category Hubs, Listings & Details        :2026-12-02, 3d
    section Phase 5: Workflows & Dashboards
    Applications, Comparison & Consoles      :2026-12-05, 2d
    section Phase 6: QA & Launch
    SEO Audit, E2E Testing & Staging Deploy  :2026-12-07, 2d
```

### Day-by-Day Breakdown

#### Phase 1: Base Setup, Branding & Project Scaffold (Days 1–2)
- **Day 1**:
  - Clone clean architecture into `AdmissionTeam` workspace.
  - Setup `backend` environment and `frontend` Next.js configurations.
  - Rebrand assets (AdmissionTeam name, logos, typography, metadata).
  - Verify local Docker/Postgres connectivity (clean local database).
- **Day 2**:
  - Configure root environment templates (`.env.example`).
  - Configure Vercel and Render deployment blueprints.
  - Set up CORS, allowed hosts, and security middleware for AdmissionTeam domains.

#### Phase 2: Database Schema & College Extensions (Days 3–5)
- **Day 3**:
  - Refactor `apps.schools` to `apps.institutions` (with backward compatibility aliases).
  - Add `institution_category` (`BOARDING_SCHOOL`, `MANAGEMENT_COLLEGE`, `ENGINEERING_COLLEGE`).
  - Create `apps.colleges` for college-specific domain models (`CollegeDetail`, `CollegeProgram`).
- **Day 4**:
  - Implement `CollegePlacement` (packages, recruiters) and `CollegeCutoff` (exams, closing ranks).
  - Adapt `apps.fees` to support program-level fees alongside grade-level fees.
  - Extend `apps.admissions.AdmissionEnquiry` with program preferences and qualifications.
- **Day 5**:
  - Generate clean initial Django migrations for all models.
  - Create seed fixtures for common engineering degrees (B.Tech, M.Tech) and management degrees (MBA, PGDM, BBA).
  - Register all new models in Django Admin / Jazzmin with clean inlines and filters.

#### Phase 3: Backend APIs, Serializers & Search (Days 6–8)
- **Day 6**:
  - Build DRF serializers for `CollegeDetail`, `CollegeProgram`, `CollegePlacement`, `CollegeCutoff`.
  - Update `InstitutionSerializer` to dynamically embed college details when `institution_category != BOARDING_SCHOOL`.
- **Day 7**:
  - Build filter backends for college search: filter by degree, entrance exam, NAAC grade, tuition range, state, city.
  - Adapt `apps.search` Meilisearch indexer to index college programs, degrees, and entrance exams.
- **Day 8**:
  - Update role dashboard views in `apps.dashboards`: ensure college leads and content changes appear in School/College Admin and Staff Admin queues.
  - Implement unit and integration tests for new college endpoints.

#### Phase 4: Frontend Discovery & Institution Profiles (Days 9–11)
- **Day 9**:
  - Implement universal homepage (`/`): category selection hero (Boarding Schools, Management Colleges, Engineering Colleges), featured institutions carousel, top locations.
  - Update navigation bar with 3 category explore dropdowns.
- **Day 10**:
  - Refactor `SchoolDiscovery.tsx` into `InstitutionDiscovery.tsx`: support category tabs, dynamic filter pills (Accreditations, Degree levels, Entrance Exams vs Boards, Grades).
  - Implement category hubs: `/boarding-schools`, `/management-colleges`, `/engineering-colleges`.
- **Day 11**:
  - Refactor `SchoolProfile.tsx` to conditionally render:
    - College sections: Programs & Fee Table, Placement Statistics, Entrance Cutoffs, Approvals/Accreditations.
    - School sections: Grades offered, Boarding facilities, Student-teacher ratio.

#### Phase 5: Dashboards, Comparison & Enquiry Workflows (Days 12–13)
- **Day 12**:
  - Upgrade `ComparePage.tsx`: support side-by-side comparison of colleges (highest package, average package, NIRF rank, fees).
  - Upgrade `SchoolEnquiryDialog.tsx`: enable student applicant profile inputs (qualifying exam, score, preferred course).
- **Day 13**:
  - Update `ParentDashboard.tsx`: allow managing applicant profiles (students as well as children).
  - Update `SchoolAdminConsole.tsx`: allow college admins to edit college details, add/update courses, upload placement reports, and manage college leads.

#### Phase 6: SEO, E2E Testing & Staging Deployments (Days 14–15)
- **Day 14**:
  - Generate dynamic sitemaps covering all 3 categories across countries, states, and cities.
  - Verify JSON-LD schemas (`CollegeOrUniversity` and `School`).
  - Run Playwright and Vitest test suites.
- **Day 15**:
  - Deploy backend to Render staging web service and PostgreSQL.
  - Deploy frontend to Vercel staging.
  - Run end-to-end smoke tests (User registration, enquiry submission, lead notification, admin approval, search autocomplete).
  - Deliver final deployment audit report for user sign-off.
