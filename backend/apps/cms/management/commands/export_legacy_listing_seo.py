import csv
import json
import re
import time
import xml.etree.ElementTree as ET
from collections import deque
from pathlib import Path
from urllib.parse import unquote, urljoin, urlsplit
from urllib.robotparser import RobotFileParser

import requests
from bs4 import BeautifulSoup
from django.core.management.base import BaseCommand, CommandError
from django.utils.text import slugify

from apps.geography.models import City, Country, State
from apps.schools.models import Board


DEFAULT_SITEMAP_URL = "https://www.admissionteam.com/sitemap.xml"
ALLOWED_HOSTS = {"admissionteam.com", "www.admissionteam.com"}
LISTING_PATH = re.compile(
    r"(?:boarding|day|residential)-school|(?:^|/)schools?(?:/|-|$)|"
    r"colleges?|universit|search/search_result_list",
    re.IGNORECASE,
)
CSV_FIELDS = (
    "source_url",
    "source_path",
    "target_path",
    "mapping_status",
    "listing_type",
    "filters_json",
    "title",
    "description",
    "keywords_json",
    "heading",
    "intro",
    "read_more",
    "robots",
    "academic_year_code",
)


def local_name(tag):
    return tag.rsplit("}", 1)[-1]


def legacy_listing_path(path):
    return bool(LISTING_PATH.search(path)) and not path.startswith("/vendor-details/")


def collect_sitemap_urls(session, sitemap_url, max_pages, include_all_pages=False):
    queue = deque([sitemap_url])
    visited = set()
    urls = []

    while queue and len(urls) < max_pages:
        current = queue.popleft()
        if current in visited:
            continue
        visited.add(current)
        response = session.get(current, timeout=30)
        response.raise_for_status()
        try:
            root = ET.fromstring(response.content)
        except ET.ParseError as error:
            raise CommandError(f"Invalid sitemap XML at {current}: {error}") from error

        root_name = local_name(root.tag)
        for node in root:
            value = next(
                (child.text.strip() for child in node if local_name(child.tag) == "loc" and child.text),
                "",
            )
            if not value:
                continue
            if root_name == "sitemapindex":
                queue.append(value)
                continue
            parsed = urlsplit(value)
            if parsed.hostname and parsed.hostname.lower() in ALLOWED_HOSTS:
                if include_all_pages or legacy_listing_path(parsed.path):
                    urls.append(value)
                    if len(urls) >= max_pages:
                        break
    return list(dict.fromkeys(urls))


def meta_content(soup, *names):
    expected = {name.casefold() for name in names}
    for tag in soup.find_all("meta"):
        if (tag.get("name") or "").casefold() in expected:
            return (tag.get("content") or "").strip()
    return ""


def extract_heading(soup):
    for tag in soup.find_all(["h1", "h2"]):
        if any(
            "modal" in " ".join(parent.get("class", [])).casefold()
            for parent in tag.parents
            if getattr(parent, "get", None)
        ):
            continue
        text = " ".join(tag.get_text(" ", strip=True).split())
        if text:
            return text
    return ""


def extract_read_more(soup):
    blocks = []
    for container in soup.select(".eduatcion_p"):
        text = "\n".join(
            line.strip()
            for line in container.get_text("\n", strip=True).splitlines()
            if line.strip()
        )
        if text and text not in blocks:
            blocks.append(text)
    return "\n\n".join(blocks)


def infer_listing_type(path, title):
    path = path.casefold()
    if "engineering-college" in path:
        return "ENGINEERING_COLLEGE"
    if "management-college" in path:
        return "MANAGEMENT_COLLEGE"
    if "boarding-school" in path or path.startswith("/affilated/"):
        return "BOARDING_SCHOOL"

    content = title.casefold()
    if "engineering" in content:
        return "ENGINEERING_COLLEGE"
    if any(term in content for term in ("management", "mba", "business school")):
        return "MANAGEMENT_COLLEGE"
    if "school" in content:
        return "BOARDING_SCHOOL"
    return ""


def resolve_legacy_listing_target(path):
    path = unquote(path)
    country = Country.objects.filter(status=True, slug="india").first()
    if country is None:
        return "", {}, "unresolved"

    parts = [part for part in path.split("/") if part]
    board = None
    if len(parts) == 3 and parts[0].casefold() == "affilated" and parts[2].casefold() in {"state", "city"}:
        board = Board.objects.filter(status=True, slug=slugify(parts[1])).first()
        if board is None:
            return "", {}, "unresolved"
        return (
            f"/board/{board.slug}/boarding/",
            {"board_slug": board.slug},
            "mapped",
        )
    if len(parts) == 2:
        board = Board.objects.filter(status=True, slug=slugify(parts[0])).first()
        if board is not None:
            path = f"/{parts[1]}"

    state_match = re.fullmatch(
        r"/(?:boarding-school|engineering-college)-available-in-([^/]+)/?",
        path,
        re.IGNORECASE,
    )
    if state_match:
        state_slug = slugify(state_match.group(1))
        states = list(
            State.objects.filter(
                status=True,
                country=country,
                slug=state_slug,
            )
        )
        if len(states) != 1:
            return "", {}, "ambiguous" if states else "unresolved"
        state = states[0]
        filters = {"country_slug": country.slug, "state_slug": state.slug}
        if path.lower().startswith("/engineering-college-"):
            return (
                f"/{country.slug}/{state.slug}/colleges/engineering/",
                filters,
                "mapped",
            )
        if board is not None:
            filters["board_slug"] = board.slug
            return (
                f"/{country.slug}/{state.slug}/board/{board.slug}/boarding/",
                filters,
                "mapped",
            )
        return f"/{country.slug}/{state.slug}/boarding/", filters, "mapped"

    city_match = re.fullmatch(
        r"/(?:boarding-school|management-college|engineering-college)-in-(.+?)/?",
        path,
        re.IGNORECASE,
    )
    if not city_match:
        return "", {}, "unsupported"

    place_value = city_match.group(1)
    city_value, separator, state_value = place_value.rpartition(",")
    state_slug = slugify(state_value.lstrip("-")) if separator else ""
    city_slug = slugify(city_value if separator else place_value)
    cities_query = City.objects.filter(
        status=True,
        state__status=True,
        state__country=country,
        slug=city_slug,
    ).select_related("state")
    if state_slug:
        cities_query = cities_query.filter(state__slug=state_slug)
    cities = list(cities_query)
    if len(cities) != 1:
        return "", {}, "ambiguous" if len(cities) > 1 else "unresolved"

    city = cities[0]
    filters = {
        "country_slug": country.slug,
        "state_slug": city.state.slug,
        "city_slug": city.slug,
    }
    if board is not None:
        filters["board_slug"] = board.slug
        return (
            f"/{country.slug}/{city.state.slug}/{city.slug}/"
            f"board/{board.slug}/boarding/",
            filters,
            "mapped",
        )
    if path.lower().startswith("/engineering-college-"):
        target = (
            f"/{country.slug}/{city.state.slug}/{city.slug}/"
            "colleges/engineering/"
        )
        return target, filters, "mapped"
    if path.lower().startswith("/management-college-"):
        target = (
            f"/{country.slug}/{city.state.slug}/{city.slug}/"
            "colleges/management/"
        )
    else:
        target = f"/{country.slug}/{city.state.slug}/{city.slug}/boarding/"
    return target, filters, "mapped"


class Command(BaseCommand):
    help = "Export old AdmissionTeam listing SEO and read-more content to a reviewable CSV."

    def add_arguments(self, parser):
        parser.add_argument("--sitemap-url", default=DEFAULT_SITEMAP_URL)
        parser.add_argument("--output", default="legacy_listing_seo.csv")
        parser.add_argument("--max-pages", type=int, default=10000)
        parser.add_argument("--delay", type=float, default=1.0)
        parser.add_argument(
            "--all-pages",
            action="store_true",
            help="Include every same-domain sitemap URL as a redirect mapping candidate.",
        )

    def handle(self, *args, **options):
        if options["max_pages"] < 1:
            raise CommandError("--max-pages must be greater than zero.")
        if options["delay"] < 0:
            raise CommandError("--delay cannot be negative.")

        session = requests.Session()
        session.headers.update({"User-Agent": "AdmissionTeamLegacyListingMigration/1.0"})
        sitemap_url = options["sitemap_url"]
        robots = RobotFileParser()
        robots.set_url(urljoin(sitemap_url, "/robots.txt"))
        try:
            robots.read()
        except OSError as error:
            raise CommandError(f"Could not read the legacy site's robots.txt: {error}") from error

        try:
            urls = collect_sitemap_urls(
                session,
                sitemap_url,
                options["max_pages"],
                include_all_pages=options["all_pages"],
            )
        except requests.RequestException as error:
            raise CommandError(f"Could not read the legacy sitemap: {error}") from error
        if not urls:
            raise CommandError("No legacy listing URLs were found in the sitemap.")

        rows = []
        for index, source_url in enumerate(urls):
            if not robots.can_fetch(session.headers["User-Agent"], source_url):
                self.stderr.write(f"Skipped disallowed URL: {source_url}")
                continue
            parsed = urlsplit(source_url)
            source_path = parsed.path or "/"
            row = {
                "source_url": source_url,
                "source_path": source_path,
                "target_path": "",
                "mapping_status": "unsupported",
                "listing_type": "",
                "filters_json": "{}",
                "title": "",
                "description": "",
                "keywords_json": "[]",
                "heading": "",
                "intro": "",
                "read_more": "",
                "robots": "",
                "academic_year_code": "",
            }
            target_path, filters, mapping_status = resolve_legacy_listing_target(source_path)
            row["target_path"] = target_path
            row["filters_json"] = json.dumps(filters, ensure_ascii=False)
            row["mapping_status"] = mapping_status
            try:
                response = session.get(source_url, timeout=30)
                response.raise_for_status()
                soup = BeautifulSoup(response.text, "html.parser")
                row["title"] = soup.title.get_text(" ", strip=True) if soup.title else ""
                row["description"] = meta_content(soup, "description")
                row["keywords_json"] = json.dumps(
                    [word.strip() for word in meta_content(soup, "keywords", "keyword").split(",") if word.strip()],
                    ensure_ascii=False,
                )
                row["heading"] = extract_heading(soup)
                row["intro"] = row["description"]
                row["read_more"] = extract_read_more(soup)
                row["robots"] = meta_content(soup, "robots")
                if legacy_listing_path(parsed.path):
                    row["listing_type"] = infer_listing_type(parsed.path, row["title"])
            except requests.RequestException as error:
                self.stderr.write(f"Could not extract {source_url}: {error}")
                row["target_path"] = ""
                row["filters_json"] = "{}"
                row["mapping_status"] = "extraction_failed"
            rows.append(row)
            if options["delay"] and index + 1 < len(urls):
                time.sleep(options["delay"])

        target_counts = {}
        for row in rows:
            if row["target_path"]:
                target_counts[row["target_path"]] = target_counts.get(row["target_path"], 0) + 1
        for row in rows:
            if row["target_path"] and target_counts[row["target_path"]] > 1:
                row["target_path"] = ""
                row["filters_json"] = "{}"
                row["mapping_status"] = "target_collision"

        output = Path(options["output"])
        output.parent.mkdir(parents=True, exist_ok=True)
        with output.open("w", encoding="utf-8-sig", newline="") as stream:
            writer = csv.DictWriter(stream, fieldnames=CSV_FIELDS)
            writer.writeheader()
            writer.writerows(rows)

        scope = "sitemap pages" if options["all_pages"] else "listing pages"
        status_counts = {}
        for row in rows:
            status_counts[row["mapping_status"]] = status_counts.get(row["mapping_status"], 0) + 1
        status_summary = ", ".join(
            f"{status}: {count}"
            for status, count in sorted(status_counts.items())
        )
        self.stdout.write(
            self.style.SUCCESS(
                f"Exported {len(rows)} {scope} to {output}. "
                f"Mapping status: {status_summary}. Review mappings before importing."
            )
        )
