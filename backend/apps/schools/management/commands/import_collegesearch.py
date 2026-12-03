# backend/apps/schools/management/commands/import_collegesearch.py
import hashlib
import json
import re
import time
from urllib.parse import urljoin

import requests
from bs4 import BeautifulSoup
from tqdm import tqdm

from django.core.management.base import BaseCommand
from django.db import transaction, IntegrityError
from django.utils.text import slugify

from apps.colleges.models import (
    College,
    CollegeCategory,
    CollegeCategoryAssignment,
    CollegeFacility,
    CollegeSourceRecord,
)
from apps.schools.models import Facility
from apps.geography.models import (
    Country as GeoCountry,
    State as GeoState,
    City as GeoCity,
)

# ----------------------------------------------------------------------
# Constants & helpers
# ----------------------------------------------------------------------
USER_AGENT = (
    "AdmissionTeamScraper/1.0 (+https://github.com/yourorg/AdmissionTeam) "
    "requests/2.31.0"
)
HEADERS = {"User-Agent": USER_AGENT}
BASE_URL = "https://www.collegesearch.in/"

REQUEST_DELAY = 0.8  # polite delay → ~75 req/min


def _request(url: str) -> requests.Response:
    """GET with retry & disabled SSL verification (site uses a self‑signed cert)."""
    for attempt in range(3):
        try:
            resp = requests.get(url, headers=HEADERS, timeout=15, verify=False)
            resp.raise_for_status()
            time.sleep(REQUEST_DELAY)
            return resp
        except requests.RequestException:
            if attempt == 2:
                raise
            time.sleep(2 ** attempt)
    raise RuntimeError("unreachable")


def _clean_text(txt: str) -> str:
    """Collapse whitespace and strip."""
    return re.sub(r"\s+", " ", txt or "").strip()


def _get_or_create_country(name: str):
    country, _ = GeoCountry.objects.get_or_create(
        country_name=name.title(),
        defaults={"country_code": "IN", "slug": slugify(name)},
    )
    return country


def _get_or_create_state(country, name: str):
    state, _ = GeoState.objects.get_or_create(
        country=country,
        state_name=name.title(),
        defaults={"state_code": name[:3].upper(), "slug": slugify(name)},
    )
    return state


def _get_or_create_city(state, name: str):
    city, _ = GeoCity.objects.get_or_create(
        state=state,
        city_name=name.title(),
        defaults={"city_code": name[:3].upper(), "slug": slugify(name)},
    )
    return city


# ----------------------------------------------------------------------
# Management command
# ----------------------------------------------------------------------
class Command(BaseCommand):
    help = (
        "Scrape engineering or management colleges from collegesearch.in "
        "and import them into AdmissionTeam."
    )

    def add_arguments(self, parser):
        parser.add_argument(
            "--dry-run",
            action="store_true",
            help="Show what would be created/updated but DO NOT write to DB.",
        )
        parser.add_argument(
            "--limit",
            type=int,
            default=0,
            help="Maximum number of colleges to import (0 = no limit).",
        )
        parser.add_argument(
            "--category",
            choices=["ENGINEERING", "MANAGEMENT"],
            default="ENGINEERING",
            help="Which category to scrape – engineering or management colleges.",
        )
        parser.add_argument(
            "--print-json",
            action="store_true",
            help="When used with --dry-run, print scraped college data as JSON to stdout.",
        )

    # --------------------------------------------------------------
    # 1️⃣  List‑page URL collector (fixed selector)
    # --------------------------------------------------------------
    def _collect_detail_urls(self, category: str, limit: int) -> list:
        """Return a list of absolute URLs for individual college pages."""
        list_url = urljoin(BASE_URL, category.lower())
        all_detail_urls = []
        page = 1

        while True:
            page_url = f"{list_url}?page={page}"
            self.stdout.write(f"Fetching list page: {page_url}")
            resp = _request(page_url)
            soup = BeautifulSoup(resp.text, "html.parser")

            # The site lists colleges inside <a href="/colleges/…">
            college_links = soup.select('a[href*="/colleges/"]')
            if not college_links:
                break

            for a in college_links:
                href = a.get("href")
                if href:
                    all_detail_urls.append(urljoin(BASE_URL, href))

            # Pagination – stop when there is no “next” button
            if not soup.select_one('li.next a'):
                break
            page += 1

        self.stdout.write(f"Found {len(all_detail_urls)} college detail URLs")
        if limit:
            all_detail_urls = all_detail_urls[:limit]
        return all_detail_urls

    # --------------------------------------------------------------
    # 2️⃣  Main entry point
    # --------------------------------------------------------------
    def handle(self, *args, **options):
        dry_run = options["dry_run"]
        limit = options["limit"]
        category = options["category"]
        print_json = options.get("print_json", False)

        created, updated, skipped = 0, 0, 0

        if dry_run:
            self.stdout.write(self.style.WARNING("DRY-RUN mode - no DB writes"))

        # ------------------- collect URLs -------------------------
        all_detail_urls = self._collect_detail_urls(category, limit)

        # ------------------- iterate over each detail page ---------
        collected = []  # holds scraped dicts for optional JSON output

        for url in tqdm(all_detail_urls, desc="Scraping colleges"):
            try:
                college = self._scrape_college_page(url)
                collected.append(college)
            except Exception as exc:
                self.stdout.write(self.style.ERROR(f"Parse error {url}: {exc}"))
                continue

            # ------------------- map to the canonical College model -------------------
            city_name = college["city"] or "Unknown"
            country_name = college["country"] or "India"

            country = _get_or_create_country(country_name)
            state = _get_or_create_state(country, college["state"] or "Unknown")
            city = _get_or_create_city(state, city_name)
            try:
                college_row, was_created, was_updated = self._save_college_profile(
                    college,
                    source_url=url,
                    category=category,
                    country=country,
                    state=state,
                    city=city,
                    dry_run=dry_run,
                )
                if was_created:
                    created += 1
                    label = (
                        f"Would create {college['name']}"
                        if dry_run
                        else f"Created {college_row.college_name}"
                    )
                    self.stdout.write(self.style.SUCCESS(label))
                elif was_updated:
                    updated += 1
                    label = (
                        f"Would update {college['name']}"
                        if dry_run
                        else f"Updated {college_row.college_name}"
                    )
                    self.stdout.write(self.style.SUCCESS(label))
                else:
                    skipped += 1
            except IntegrityError as exc:
                self.stdout.write(self.style.ERROR(f"DB error {college['name']}: {exc}"))
                continue

        # ------------------- summary -------------------------------
        self.stdout.write("=" * 40)
        self.stdout.write(self.style.SUCCESS("Scrape finished"))
        self.stdout.write(f"Created : {created}")
        self.stdout.write(f"Updated : {updated}")
        self.stdout.write(f"Skipped : {skipped}")
        self.stdout.write("=" * 40)

        if dry_run and print_json:
            # Pretty‑print the collected data
            self.stdout.write(json.dumps(collected, ensure_ascii=False, indent=2))

    def _save_college_profile(
        self,
        payload: dict,
        *,
        source_url: str,
        category: str,
        country,
        state,
        city,
        dry_run: bool,
    ):
        existing = College.objects.filter(source_url__iexact=source_url).first()
        if existing is None:
            existing = College.objects.filter(
                college_name__iexact=payload["name"],
                state=state,
                city=city,
            ).first()

        if dry_run:
            return existing, existing is None, existing is not None

        source_digest = hashlib.sha256(source_url.encode("utf-8")).hexdigest()[:24].upper()
        values = {
            "college_name": payload["name"],
            "country": country,
            "state": state,
            "city": city,
            "address": payload.get("address", ""),
            "phone": payload.get("phone", ""),
            "email": payload.get("email", ""),
            "website": payload.get("website", ""),
            "about": payload.get("description", ""),
            "source_name": "CollegeSearch",
            "source_url": source_url,
            "institution_type": category.replace("_", " ").title(),
        }
        source_types = payload.get("school_types", [])
        if source_types:
            values["ownership"] = source_types[0][1]

        with transaction.atomic():
            category_record, _ = CollegeCategory.objects.get_or_create(
                category=category
            )
            created = existing is None
            if created:
                code = f"CS-{source_digest}"
                slug_base = slugify(f"{payload['name']}-{city.city_name}")[:280]
                slug = slug_base or f"college-{source_digest.lower()}"
                if College.objects.filter(slug=slug).exists():
                    slug = f"{slug[:265]}-{source_digest[:12].lower()}"
                existing = College.objects.create(
                    college_code=code,
                    slug=slug,
                    **values,
                )
                changed = True
            else:
                changed = False
                for field, value in values.items():
                    if value and not getattr(existing, field):
                        setattr(existing, field, value)
                        changed = True
                if changed:
                    existing.save()

            _assignment, assignment_created = (
                CollegeCategoryAssignment.objects.get_or_create(
                    college=existing,
                    category=category_record,
                )
            )
            related_created = assignment_created
            for facility_code, facility_category, facility_name in payload.get(
                "facilities", []
            ):
                facility, _ = Facility.objects.get_or_create(
                    facility_code=facility_code,
                    defaults={
                        "category": facility_category,
                        "facility_name": facility_name,
                        "slug": slugify(facility_name),
                    },
                )
                _college_facility, facility_created = (
                    CollegeFacility.objects.get_or_create(
                        college=existing,
                        facility=facility,
                        defaults={"available": True},
                    )
                )
                related_created = related_created or facility_created

            source_payload = {
                **payload,
                "source_url": source_url,
                "category": category,
            }
            serialized_payload = json.dumps(
                source_payload,
                ensure_ascii=False,
                sort_keys=True,
                separators=(",", ":"),
            )
            payload_hash = hashlib.sha256(
                serialized_payload.encode("utf-8")
            ).hexdigest()
            _source_record, source_created = CollegeSourceRecord.objects.get_or_create(
                college=existing,
                dataset="collegesearch_profile",
                payload_hash=payload_hash,
                defaults={
                    "fact_scope": CollegeSourceRecord.SCOPE_INSTITUTION,
                    "fact_key": "institution_profile",
                    "source_name": "CollegeSearch",
                    "source_url": source_url,
                    "verification_notes": (
                        "Captured from CollegeSearch; requires independent "
                        "verification before publication."
                    ),
                    "payload": source_payload,
                },
            )

        return existing, created, changed or related_created or source_created

    # ------------------------------------------------------------------
    # 7️⃣ Detail‑page scraper (now correctly indented inside the class)
    # ------------------------------------------------------------------
    def _scrape_college_page(self, url: str) -> dict:
        """Scrape a single college detail page and return a dict compatible with the models."""
        resp = _request(url)
        soup = BeautifulSoup(resp.text, "html.parser")

        # ---- 1️⃣ Name -------------------------------------------------
        name_tag = soup.select_one("h2.college-name")
        name = _clean_text(name_tag.get_text()) if name_tag else "Unnamed College"

        # ---- 2️⃣ Short name (use full name) ---------------------------
        short_name = name

        # ---- 3️⃣ Address ------------------------------------------------
        address_tag = soup.select_one("p.college-address")
        address = _clean_text(address_tag.get_text()) if address_tag else ""

        # ---- 4️⃣ City / State / Country (split on commas) ------------
        city, state, country = None, None, None
        if address:
            parts = [p.strip() for p in address.split(",")]
            if len(parts) >= 3:
                city, state, country = parts[-3], parts[-2], parts[-1]
            elif len(parts) == 2:
                city, state = parts
                country = "India"
            else:
                city = parts[0]

        # ---- 5️⃣ Phone -------------------------------------------------
        phone_tag = soup.select_one("p.college-phone")
        phone = (
            _clean_text(phone_tag.get_text().replace("Phone:", "").strip())
            if phone_tag
            else ""
        )

        # ---- 6️⃣ Email -------------------------------------------------
        email_tag = soup.select_one("p.college-email")
        email = (
            _clean_text(email_tag.get_text().replace("Email:", "").strip())
            if email_tag
            else ""
        )

        # ---- 7️⃣ Website ------------------------------------------------
        website_tag = soup.select_one("p.college-website a")
        website = _clean_text(website_tag["href"]) if website_tag else ""

        # ---- 8️⃣ Description -------------------------------------------
        desc_tag = soup.select_one("p.college-description")
        description = _clean_text(desc_tag.get_text()) if desc_tag else ""

        # ---- 9️⃣ Gender & School‑type badges ---------------------------
        gender = "COED"  # default
        gender_tag = soup.select_one("span.badge.gender")
        if gender_tag:
            txt = _clean_text(gender_tag.get_text()).upper()
            if "MALE" in txt:
                gender = "MALE"
            elif "FEMALE" in txt:
                gender = "FEMALE"
            elif "COED" in txt or "CO‑ED" in txt:
                gender = "COED"

        school_types = []
        # For engineering colleges the badge shows “Private”, “Government”, etc.
        type_tag = soup.select_one("span.badge.type")
        if type_tag:
            txt = _clean_text(type_tag.get_text())
            # Map the visible label to a code you own – you can extend this list.
            if "Private" in txt:
                school_types.append(("PRIVATE", "Private"))
            elif "Government" in txt or "Govt" in txt:
                school_types.append(("GOVERNMENT", "Government"))
            elif "Autonomous" in txt:
                school_types.append(("AUTONOMOUS", "Autonomous"))

        # ---- 10️⃣ Boards – none are listed on engineering pages -----
        boards = []

        # ---- 11️⃣ Grades – engineering pages list programmes, not numeric ranges -----
        grades = []

        # ---- 12️⃣ Facilities --------------------------------------------
        facilities = []
        for li in soup.select("ul.college-facilities li"):
            txt = _clean_text(li.get_text())
            code = txt.upper().replace(" ", "_")
            facilities.append((code, "Facilities", txt))

        # ---- 13️⃣ Admission status (not present) -----------------------
        admission_open = None

        return {
            "name": name,
            "short_name": short_name,
            "address": address,
            "city": city,
            "state": state,
            "country": country,
            "phone": phone,
            "email": email,
            "website": website,
            "description": description,
            "gender": gender,
            "admission_open": admission_open,
            "school_types": school_types,   # now captures Private/Govt etc.
            "boards": boards,
            "grades": grades,
            "facilities": facilities,
        }