"""
Remote Job Scraper - Forward Deployed Engineer (Worldwide Remote)

Scrapes multiple remote job boards for "Forward Deployed Engineer" positions
that are open to candidates anywhere in the world.

Sources:
  - Remotive.io      (public API)
  - Jobicy.com       (public API)
  - We Work Remotely (HTML scraping)
  - RemoteRocket     (HTML scraping)
  - Remote.co        (HTML scraping)
"""

import csv
import json
import os
import sys
import time
from datetime import datetime
from urllib.parse import urljoin, urlencode

import requests
from bs4 import BeautifulSoup

from config import HEADERS, OUTPUT_DIR, PRIMARY_KEYWORD, REQUEST_TIMEOUT, SEARCH_KEYWORDS


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _get(url: str, params: dict | None = None, retries: int = 3) -> requests.Response | None:
    """GET request with simple retry logic."""
    for attempt in range(1, retries + 1):
        try:
            resp = requests.get(url, headers=HEADERS, params=params, timeout=REQUEST_TIMEOUT)
            resp.raise_for_status()
            return resp
        except requests.RequestException as exc:
            print(f"  [warn] attempt {attempt}/{retries} failed for {url}: {exc}")
            if attempt < retries:
                time.sleep(2 ** attempt)
    return None


def _matches_keyword(text: str) -> bool:
    """Return True if text contains any of the configured search keywords."""
    lower = text.lower()
    return any(kw in lower for kw in SEARCH_KEYWORDS)


def _make_job(title: str, company: str, location: str, url: str, source: str, posted: str = "") -> dict:
    return {
        "title": title.strip(),
        "company": company.strip(),
        "location": location.strip() or "Worldwide / Remote",
        "url": url.strip(),
        "source": source,
        "posted": posted.strip(),
        "scraped_at": datetime.utcnow().strftime("%Y-%m-%d %H:%M UTC"),
    }


# ---------------------------------------------------------------------------
# Source 1 – Remotive.io (public JSON API)
# ---------------------------------------------------------------------------

def scrape_remotive() -> list[dict]:
    """Fetch jobs from the Remotive public API."""
    source = "Remotive.io"
    print(f"[*] Scraping {source} ...")
    jobs = []

    for kw in SEARCH_KEYWORDS:
        url = "https://remotive.com/api/remote-jobs"
        resp = _get(url, params={"search": kw, "limit": 100})
        if not resp:
            continue
        try:
            data = resp.json()
        except ValueError:
            continue

        for job in data.get("jobs", []):
            title = job.get("title", "")
            if not _matches_keyword(title):
                continue
            jobs.append(_make_job(
                title=title,
                company=job.get("company_name", ""),
                location=job.get("candidate_required_location", "Worldwide"),
                url=job.get("url", ""),
                source=source,
                posted=job.get("publication_date", "")[:10],
            ))

    print(f"  -> {len(jobs)} jobs found")
    return jobs


# ---------------------------------------------------------------------------
# Source 2 – Jobicy.com (public JSON API)
# ---------------------------------------------------------------------------

def scrape_jobicy() -> list[dict]:
    """Fetch jobs from the Jobicy public API."""
    source = "Jobicy.com"
    print(f"[*] Scraping {source} ...")
    jobs = []

    for kw in SEARCH_KEYWORDS:
        url = "https://jobicy.com/api/v2/remote-jobs"
        resp = _get(url, params={"tag": kw, "count": 50})
        if not resp:
            continue
        try:
            data = resp.json()
        except ValueError:
            continue

        for job in data.get("jobs", []):
            title = job.get("jobTitle", "")
            if not _matches_keyword(title):
                continue
            jobs.append(_make_job(
                title=title,
                company=job.get("companyName", ""),
                location=job.get("jobGeo", "Worldwide"),
                url=job.get("url", ""),
                source=source,
                posted=job.get("pubDate", "")[:10],
            ))

    print(f"  -> {len(jobs)} jobs found")
    return jobs


# ---------------------------------------------------------------------------
# Source 3 – We Work Remotely (HTML scraping)
# ---------------------------------------------------------------------------

def scrape_weworkremotely() -> list[dict]:
    """Scrape We Work Remotely search results."""
    source = "WeWorkRemotely"
    print(f"[*] Scraping {source} ...")
    jobs = []

    base = "https://weworkremotely.com"
    for kw in SEARCH_KEYWORDS:
        url = f"{base}/remote-jobs/search"
        resp = _get(url, params={"term": kw})
        if not resp:
            continue
        soup = BeautifulSoup(resp.text, "html.parser")

        for li in soup.select("ul.jobs li"):
            # Skip section headers
            if li.get("class") and "view-all" in li.get("class", []):
                continue
            anchor = li.select_one("a[href*='/remote-jobs/']")
            if not anchor:
                continue

            title_tag = li.select_one("span.title")
            company_tag = li.select_one("span.company")

            title = title_tag.get_text(strip=True) if title_tag else ""
            if not title or not _matches_keyword(title):
                continue

            company = company_tag.get_text(strip=True) if company_tag else ""
            href = anchor.get("href", "")
            job_url = urljoin(base, href)

            jobs.append(_make_job(
                title=title,
                company=company,
                location="Worldwide / Remote",
                url=job_url,
                source=source,
            ))

    print(f"  -> {len(jobs)} jobs found")
    return jobs


# ---------------------------------------------------------------------------
# Source 4 – RemoteRocket (HTML scraping)
# ---------------------------------------------------------------------------

def scrape_remoterocket() -> list[dict]:
    """Scrape RemoteRocket for forward deployed engineer jobs."""
    source = "RemoteRocket"
    print(f"[*] Scraping {source} ...")
    jobs = []

    base = "https://remoterocket.io"
    for kw in SEARCH_KEYWORDS:
        # RemoteRocket uses query param 'q' for keyword search
        url = f"{base}/jobs"
        resp = _get(url, params={"q": kw})
        if not resp:
            continue
        soup = BeautifulSoup(resp.text, "html.parser")

        # Job cards are inside elements with class containing 'job'
        for card in soup.select("div[class*='job'], article[class*='job'], li[class*='job']"):
            title_tag = card.select_one("h2, h3, [class*='title'], [class*='position']")
            company_tag = card.select_one("[class*='company'], [class*='employer']")
            link_tag = card.select_one("a[href]")

            if not title_tag:
                continue

            title = title_tag.get_text(strip=True)
            if not _matches_keyword(title):
                continue

            company = company_tag.get_text(strip=True) if company_tag else ""
            href = link_tag.get("href", "") if link_tag else ""
            job_url = urljoin(base, href) if href else base

            jobs.append(_make_job(
                title=title,
                company=company,
                location="Worldwide / Remote",
                url=job_url,
                source=source,
            ))

    print(f"  -> {len(jobs)} jobs found")
    return jobs


# ---------------------------------------------------------------------------
# Source 5 – Remote.co (HTML scraping)
# ---------------------------------------------------------------------------

def scrape_remoteco() -> list[dict]:
    """Scrape Remote.co for forward deployed engineer jobs."""
    source = "Remote.co"
    print(f"[*] Scraping {source} ...")
    jobs = []

    base = "https://remote.co"
    for kw in SEARCH_KEYWORDS:
        slug = kw.replace(" ", "+")
        url = f"{base}/remote-jobs/search/?search_keywords={slug}"
        resp = _get(url)
        if not resp:
            continue
        soup = BeautifulSoup(resp.text, "html.parser")

        for card in soup.select(".job_listing, .card, article"):
            title_tag = card.select_one("h2, h3, .position, .job-title")
            company_tag = card.select_one(".company, .employer, h3")
            link_tag = card.select_one("a[href*='/remote-jobs/']")

            if not title_tag:
                continue

            title = title_tag.get_text(strip=True)
            if not _matches_keyword(title):
                continue

            company = company_tag.get_text(strip=True) if company_tag else ""
            href = link_tag.get("href", "") if link_tag else ""
            job_url = urljoin(base, href) if href else base

            jobs.append(_make_job(
                title=title,
                company=company,
                location="Worldwide / Remote",
                url=job_url,
                source=source,
            ))

    print(f"  -> {len(jobs)} jobs found")
    return jobs


# ---------------------------------------------------------------------------
# Source 6 – Himalayas.app (public API)
# ---------------------------------------------------------------------------

def scrape_himalayas() -> list[dict]:
    """Fetch jobs from the Himalayas public API."""
    source = "Himalayas.app"
    print(f"[*] Scraping {source} ...")
    jobs = []

    for kw in SEARCH_KEYWORDS:
        url = "https://himalayas.app/jobs/api"
        resp = _get(url, params={"q": kw, "limit": 100})
        if not resp:
            continue
        try:
            data = resp.json()
        except ValueError:
            continue

        for job in data.get("jobs", []):
            title = job.get("title", "")
            if not _matches_keyword(title):
                continue
            location = job.get("locationRestrictions", [])
            location_str = ", ".join(location) if location else "Worldwide"
            jobs.append(_make_job(
                title=title,
                company=job.get("companyName", ""),
                location=location_str,
                url=job.get("applicationLink", job.get("url", "")),
                source=source,
                posted=job.get("createdAt", "")[:10],
            ))

    print(f"  -> {len(jobs)} jobs found")
    return jobs


# ---------------------------------------------------------------------------
# Deduplication
# ---------------------------------------------------------------------------

def deduplicate(jobs: list[dict]) -> list[dict]:
    """Remove duplicate jobs based on (title, company) pair."""
    seen = set()
    unique = []
    for job in jobs:
        key = (job["title"].lower(), job["company"].lower())
        if key not in seen:
            seen.add(key)
            unique.append(job)
    return unique


# ---------------------------------------------------------------------------
# Output helpers
# ---------------------------------------------------------------------------

def save_json(jobs: list[dict], path: str) -> None:
    with open(path, "w", encoding="utf-8") as f:
        json.dump(jobs, f, indent=2, ensure_ascii=False)
    print(f"[+] JSON saved  -> {path}")


def save_csv(jobs: list[dict], path: str) -> None:
    if not jobs:
        return
    fieldnames = list(jobs[0].keys())
    with open(path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(jobs)
    print(f"[+] CSV saved   -> {path}")


def print_summary(jobs: list[dict]) -> None:
    print("\n" + "=" * 60)
    print(f"  TOTAL UNIQUE JOBS FOUND: {len(jobs)}")
    print("=" * 60)
    if not jobs:
        print("  No jobs found. Try again later or broaden search terms.")
        return
    by_source: dict[str, int] = {}
    for job in jobs:
        by_source[job["source"]] = by_source.get(job["source"], 0) + 1
    for src, count in sorted(by_source.items(), key=lambda x: -x[1]):
        print(f"  {src:<25} {count} job(s)")
    print()
    print("  SAMPLE LISTINGS:")
    print("-" * 60)
    for job in jobs[:10]:
        print(f"  [{job['source']}]")
        print(f"  Title   : {job['title']}")
        print(f"  Company : {job['company']}")
        print(f"  Location: {job['location']}")
        print(f"  URL     : {job['url']}")
        if job["posted"]:
            print(f"  Posted  : {job['posted']}")
        print()


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main() -> None:
    print("\n" + "=" * 60)
    print("  Remote Job Scraper – Forward Deployed Engineer")
    print(f"  Keywords : {', '.join(SEARCH_KEYWORDS)}")
    print(f"  Scope    : Worldwide / 100% Remote")
    print(f"  Date     : {datetime.utcnow().strftime('%Y-%m-%d %H:%M UTC')}")
    print("=" * 60 + "\n")

    all_jobs: list[dict] = []

    scrapers = [
        scrape_remotive,
        scrape_jobicy,
        scrape_himalayas,
        scrape_weworkremotely,
        scrape_remoterocket,
        scrape_remoteco,
    ]

    for fn in scrapers:
        try:
            results = fn()
            all_jobs.extend(results)
        except Exception as exc:
            print(f"  [error] {fn.__name__} crashed: {exc}")
        time.sleep(1)  # polite delay between sources

    unique_jobs = deduplicate(all_jobs)

    # Save results
    os.makedirs(OUTPUT_DIR, exist_ok=True)
    timestamp = datetime.utcnow().strftime("%Y%m%d_%H%M%S")
    save_json(unique_jobs, os.path.join(OUTPUT_DIR, f"jobs_{timestamp}.json"))
    save_csv(unique_jobs, os.path.join(OUTPUT_DIR, f"jobs_{timestamp}.csv"))

    # Always overwrite a 'latest' file for convenience
    save_json(unique_jobs, os.path.join(OUTPUT_DIR, "jobs_latest.json"))
    save_csv(unique_jobs, os.path.join(OUTPUT_DIR, "jobs_latest.csv"))

    print_summary(unique_jobs)


if __name__ == "__main__":
    main()
