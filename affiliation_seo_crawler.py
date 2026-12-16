
import re
import time
import requests
import pandas as pd

from bs4 import BeautifulSoup
from collections import deque
from urllib.parse import urljoin, urlparse, urldefrag
from urllib.robotparser import RobotFileParser

BASE_URL = "https://www.admissionteam.com/"
OUTPUT_FILE = "AdmissionTeam_Old_Affiliation_SEO_Metadata.xlsx"

MAX_PAGES = 10000
DELAY_SECONDS = 1

KEYWORDS = [
    "affiliation",
    "affiliated",
    "affiliation number",
    "affiliation details",
    "cbse affiliation",
    "icse affiliation",
    "cisce affiliation",
    "state board affiliation",
    "university affiliation",
    "aicte approval",
    "ugc recognition",
    "recognition details"
]

HEADERS = {
    "User-Agent": "AdmissionTeamSEOResearchBot/1.0"
}

session = requests.Session()
session.headers.update(HEADERS)

domain = urlparse(BASE_URL).netloc.lower()
robots = RobotFileParser()
robots_url = urljoin(BASE_URL, "/robots.txt")
robots.set_url(robots_url)

try:
    robots.read()
except Exception:
    print("Could not read robots.txt. Check crawl permissions manually.")
    raise SystemExit(1)


def normalize_url(url):
    url, _ = urldefrag(url)
    parsed = urlparse(url)

    if parsed.scheme not in ("http", "https"):
        return None

    if parsed.netloc.lower() != domain:
        return None

    if parsed.path.lower().endswith(
        (".pdf", ".jpg", ".jpeg", ".png", ".zip",
         ".doc", ".docx", ".xls", ".xlsx")
    ):
        return None

    return url.rstrip("/") or BASE_URL.rstrip("/")


def contains_affiliation(text):
    text = (text or "").lower()
    return any(keyword in text for keyword in KEYWORDS)


def get_sitemap_urls():
    discovered = set()
    sitemap_queue = deque([
        urljoin(BASE_URL, "/sitemap.xml"),
        urljoin(BASE_URL, "/sitemap_index.xml")
    ])

    visited_sitemaps = set()

    while sitemap_queue:
        sitemap_url = sitemap_queue.popleft()

        if sitemap_url in visited_sitemaps:
            continue

        visited_sitemaps.add(sitemap_url)

        try:
            response = session.get(
                sitemap_url, timeout=20
            )

            if response.status_code != 200:
                continue

            soup = BeautifulSoup(
                response.content, "xml"
            )

            for loc in soup.find_all("loc"):
                link = loc.get_text(strip=True)

                if link.lower().endswith(".xml"):
                    sitemap_queue.append(link)
                else:
                    normalized = normalize_url(link)
                    if normalized:
                        discovered.add(normalized)

        except requests.RequestException:
            continue

    return discovered


def extract_metadata(url):
    try:
        response = session.get(
            url, timeout=25, allow_redirects=True
        )

        final_url = normalize_url(response.url) or url

        soup = BeautifulSoup(
            response.text, "html.parser"
        )

        title_tag = soup.find("title")
        title = (
            title_tag.get_text(strip=True)
            if title_tag else ""
        )

        description_tag = soup.find(
            "meta",
            attrs={"name": re.compile("^description$", re.I)}
        )

        description = (
            description_tag.get("content", "").strip()
            if description_tag else ""
        )

        canonical_tag = soup.find(
            "link",
            rel=lambda value: value and "canonical" in value
        )

        canonical = (
            urljoin(final_url, canonical_tag.get("href", ""))
            if canonical_tag else ""
        )

        robots_tag = soup.find(
            "meta",
            attrs={"name": re.compile("^robots$", re.I)}
        )

        robots_content = (
            robots_tag.get("content", "").lower()
            if robots_tag else ""
        )

        x_robots = response.headers.get(
            "X-Robots-Tag", ""
        ).lower()

        noindex = (
            "noindex" in robots_content
            or "noindex" in x_robots
        )

        indexability = (
            "Non-Indexable" if noindex
            or response.status_code >= 400
            else "Indexable"
        )

        status = (
            "Success" if response.ok
            else "Failed"
        )

        page_text = soup.get_text(" ", strip=True)

        headings = " ".join(
            h.get_text(" ", strip=True)
            for h in soup.find_all(["h1", "h2", "h3"])
        )

        page_evidence = (
            url + " " + title + " " +
            headings + " " + page_text[:20000]
        )

        is_affiliation = contains_affiliation(
            page_evidence
        )

        links = []

        for anchor in soup.find_all("a", href=True):
            link = normalize_url(
                urljoin(final_url, anchor["href"])
            )

            if link:
                anchor_text = anchor.get_text(
                    " ", strip=True
                )

                # Prioritize links whose URL or anchor
                # text indicates affiliation.
                priority = contains_affiliation(
                    link + " " + anchor_text
                )

                links.append((link, priority))

        result = {
            "Address": final_url,
            "Title 1": title,
            "Title 1 Length": len(title),
            "Indexability": indexability,
            "Indexability Status": (
                robots_content or x_robots or
                ("No noindex directive found"
                 if not noindex else "Noindex")
            ),
            "Meta Description 1": description,
            "Meta Description 1 Length": len(description),
            "Status Code": response.status_code,
            "Status": status,
            "Canonical Link Element 1": canonical
        }

        return result, links, is_affiliation

    except requests.RequestException as error:
        print(f"Failed: {url} - {error}")
        return None, [], False


def main():
    print("Discovering sitemap URLs...")

    sitemap_urls = get_sitemap_urls()

    queue = deque([BASE_URL])
    seen = set()
    affiliation_records = []
    crawl_records = []
    review_records = []

    # Sitemap pages are included as crawl candidates.
    for url in sitemap_urls:
        queue.append(url)

    print(f"Sitemap URLs discovered: {len(sitemap_urls)}")

    while queue and len(seen) < MAX_PAGES:
        url = queue.popleft()
        url = normalize_url(url)

        if not url or url in seen:
            continue

        seen.add(url)

        if not robots.can_fetch(HEADERS["User-Agent"], url):
            print(f"Blocked by robots.txt: {url}")
            continue

        print(f"Crawling {len(seen)}: {url}")

        record, links, is_affiliation = extract_metadata(url)

        if record:
            crawl_records.append(record)

            if is_affiliation:
                affiliation_records.append(record)

            else:
                if record["Status Code"] >= 400:
                    review_records.append(record)

            for link, priority in links:
                if link not in seen:
                    if priority:
                        queue.appendleft(link)
                    else:
                        queue.append(link)

        time.sleep(DELAY_SECONDS)

    columns = [
        "Address",
        "Title 1",
        "Title 1 Length",
        "Indexability",
        "Indexability Status",
        "Meta Description 1",
        "Meta Description 1 Length",
        "Status Code",
        "Status",
        "Canonical Link Element 1"
    ]

    affiliation_df = pd.DataFrame(
        affiliation_records, columns=columns
    ).drop_duplicates(subset=["Address"])

    crawl_df = pd.DataFrame(
        crawl_records, columns=columns
    ).drop_duplicates(subset=["Address"])

    review_df = pd.DataFrame(
        review_records, columns=columns
    ).drop_duplicates(subset=["Address"])

    summary = pd.DataFrame([
        ["Total URLs crawled", len(crawl_df)],
        ["Affiliation-related URLs", len(affiliation_df)],
        ["Indexable affiliation pages",
         len(affiliation_df[
             affiliation_df["Indexability"] == "Indexable"
         ])],
        ["Non-indexable affiliation pages",
         len(affiliation_df[
             affiliation_df["Indexability"] == "Non-Indexable"
         ])],
        ["Missing titles",
         int((affiliation_df["Title 1"] == "").sum())],
        ["Missing descriptions",
         int((affiliation_df["Meta Description 1"] == "").sum())],
        ["URLs requiring review", len(review_df)]
    ], columns=["Metric", "Value"])

    with pd.ExcelWriter(
        OUTPUT_FILE, engine="openpyxl"
    ) as writer:
        affiliation_df.to_excel(
            writer, sheet_name="Affiliation SEO Data",
            index=False
        )

        summary.to_excel(
            writer, sheet_name="Summary",
            index=False
        )

        review_df.to_excel(
            writer, sheet_name="Needs Review",
            index=False
        )

        crawl_df.to_excel(
            writer, sheet_name="Full URL Crawl",
            index=False
        )

    print("\nCrawl completed.")
    print(f"Affiliation pages: {len(affiliation_df)}")
    print(f"Output: {OUTPUT_FILE}")


if __name__ == "__main__":
    main()
