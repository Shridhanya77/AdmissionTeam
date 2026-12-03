import json
import re
import time
from urllib.parse import urljoin

import requests
from bs4 import BeautifulSoup
from tqdm import tqdm

from django.core.management.base import BaseCommand

# Project imports – adjust if necessary
from apps.geography.models import Country as GeoCountry, State as GeoState, City as GeoCity
from apps.schools.models import School, SchoolType, Board, Grade, Facility, Location

USER_AGENT = (
    "AdmissionTeamScraper/1.0 (+https://github.com/yourorg/AdmissionTeam) "
    "requests/2.31.0"
)
HEADERS = {"User-Agent": USER_AGENT}
BASE_URL = "https://www.collegesearch.in/"
REQUEST_DELAY = 0.8

def _request(url: str) -> requests.Response:
    for attempt in range(3):
        try:
            resp = requests.get(url, headers=HEADERS, timeout=15)
            resp.raise_for_status()
            time.sleep(REQUEST_DELAY)
            return resp
        except requests.RequestException:
            if attempt == 2:
                raise
            time.sleep(2 ** attempt)
    raise RuntimeError("unreachable")

def _clean_text(txt: str) -> str:
    return re.sub(r"\s+", " ", txt or "").strip()

def _normalize_name(name: str) -> str:
    return re.sub(r"[^\w\s]", "", name.lower()).strip()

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

def _get_or_create_location(city, address: str):
    loc, _ = Location.objects.get_or_create(
        city=city,
        location_name=address,
        defaults={"location_code": slugify(address)[:32], "slug": slugify(address)},
    )
    return loc

def _get_or_create_school_type(code: str, name: str):
    st, _ = SchoolType.objects.get_or_create(
        type_code=code,
        defaults={"type_name": name, "slug": slugify(name)},
    )
    return st

def _get_or_create_board(code: str, name: str):
    board, _ = Board.objects.get_or_create(
        board_code=code,
        defaults={"board_name": name, "slug": slugify(name)},
    )
    return board

def _get_or_create_grade(code: str, name: str, order: int):
    grade, _ = Grade.objects.get_or_create(
        grade_code=code,
        defaults={"grade_name": name, "sort_order": order},
    )
    return grade

class Command(BaseCommand):
    help = "Export scraped college data as JSON (no DB writes)."

    def add_arguments(self, parser):
        parser.add_argument(
            "--category",
            choices=["ENGINEERING", "MANAGEMENT"],
            default="ENGINEERING",
            help="Category to scrape.",
        )
        parser.add_argument(
            "--limit",
            type=int,
            default=0,
            help="Maximum number of colleges to export (0 = all).",
        )
        parser.add_argument(
            "--output",
            default="scraped_colleges.json",
            help="Filename (relative to the artifact directory).",
        )

    def handle(self, *args, **options):
        category = options["category"]
        limit = options["limit"]
        output_name = options["output"]

        list_url = urljoin(BASE_URL, category.lower())
        all_detail_urls = []
        page = 1
        while True:
            page_url = f"{list_url}?page={page}"
            resp = _request(page_url)
            soup = BeautifulSoup(resp.text, "html.parser")
            links = soup.select("table tbody tr td a")
            if not links:
                break
            for a in links:
                href = a.get("href")
                if href:
                    all_detail_urls.append(urljoin(BASE_URL, href))
            if not soup.select_one("li.next a"):
                break
            page += 1
        if limit:
            all_detail_urls = all_detail_urls[:limit]

        collected = []
        for url in tqdm(all_detail_urls, desc="Exporting colleges"):
            try:
                college = self._scrape_college_page(url)
                collected.append(college)
            except Exception as exc:
                self.stdout.write(self.style.ERROR(f"Failed {url}: {exc}"))

        # Write JSON to the artifact directory (the current working directory
        # when the command runs is the project root, so we use a relative path.)
        output_path = output_name
        with open(output_path, "w", encoding="utf-8") as f:
            json.dump(collected, f, ensure_ascii=False, indent=2)
        self.stdout.write(self.style.SUCCESS(f"Exported {len(collected)} records to {output_path}"))

    def _scrape_college_page(self, url: str) -> dict:
        resp = _request(url)
        soup = BeautifulSoup(resp.text, "html.parser")
        name_tag = soup.select_one("h1.college-name")
        name = _clean_text(name_tag.get_text()) if name_tag else "Unnamed College"
        address_tag = soup.select_one("p.address")
        address = _clean_text(address_tag.get_text()) if address_tag else ""
        city, state, country = None, None, None
        if address:
            parts = [p.strip() for p in address.split(",")]
            if len(parts) >= 3:
                city, state, country = parts[-3:]
            elif len(parts) == 2:
                city, state = parts
                country = "India"
            else:
                city = parts[0]
        phone = _clean_text(soup.select_one("span.phone").get_text()) if soup.select_one("span.phone") else ""
        email = _clean_text(soup.select_one("a.email").get_text()) if soup.select_one("a.email") else ""
        website = (
            _clean_text(soup.select_one("a.website")["href"])
            if soup.select_one("a.website")
            else ""
        )
        desc_tag = soup.select_one("div.overview")
        description = _clean_text(desc_tag.get_text()) if desc_tag else ""
        # Types
        school_types = []
        for badge in soup.select("span.badge"):
            txt = _clean_text(badge.get_text())
            if "Day Boarding" in txt:
                school_types.append(("DAY-BOARDING", "Day Boarding"))
            elif "Full Boarding" in txt:
                school_types.append(("FULL-BOARDING", "Full Boarding"))
        # Boards
        boards = []
        for li in soup.select("ul.affiliations li"):
            txt = _clean_text(li.get_text())
            code = txt.split()[0].upper()
            boards.append((code, txt))
        # Grades
        grades = []
        grade_section = soup.select_one("div.classes-offered")
        if grade_section:
            grade_text = _clean_text(grade_section.get_text())
            match = re.search(r"(\d+)\s*[-–]\s*(\d+)", grade_text)
            if match:
                start, end = int(match.group(1)), int(match.group(2))
                order = 0
                for g in range(start, end + 1):
                    code = f"G{g}"
                    name = f"Grade {g}"
                    order += 1
                    grades.append((code, name, order))
        # Facilities
        facilities = []
        for li in soup.select("ul.facilities li"):
            txt = _clean_text(li.get_text())
            code = "FAC-" + re.sub(r"\s+", "_", txt.upper())
            facilities.append((code, "GENERAL", txt))
        gender = "COED"
        if "boys only" in description.lower():
            gender = "BOYS"
        elif "girls only" in description.lower():
            gender = "GIRLS"
        admission_open = None
        if "admissions open" in description.lower():
            admission_open = True
        elif "admissions closed" in description.lower():
            admission_open = False
        return {
            "name": name,
            "short_name": name[:50],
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
            "school_types": school_types or [("DAY-BOARDING", "Day Boarding")],
            "boards": boards,
            "grades": grades,
            "facilities": facilities,
        }
