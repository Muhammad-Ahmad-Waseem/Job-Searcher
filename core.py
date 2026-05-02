import asyncio
import csv
import random
import re
import time
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from config import (
    TITLE_HARD_EXCLUDE, SENIORITY_SKIP, TITLE_MUST_HAVE_ONE,
    SCORE_RULES, DELAYS
)

def score_job(title: str, company: str) -> tuple[int, list[str]]:
    """Return (score_capped_100, [matched_tag, ...])."""
    text  = title.lower() + " " + company.lower()
    total = 0
    tags  = []
    for pattern, pts, tag in SCORE_RULES:
        if re.search(pattern, text):
            total += pts
            tags.append(tag)
    return min(total, 100), tags

def title_ok(title: str) -> bool:
    t = title.lower()
    if any(x in t for x in TITLE_HARD_EXCLUDE):
        return False
    for pat in SENIORITY_SKIP:
        if re.search(pat, t):
            return False
    return any(x in t for x in TITLE_MUST_HAVE_ONE)

@dataclass
class Job:
    date:     str = ""
    company:  str = ""
    title:    str = ""
    url:      str = ""
    status:   str = "To Apply"
    score:    int = 0
    tags:     str = ""
    source:   str = ""

    def dedup_key(self) -> str:
        t = re.sub(r"\b(senior|sr\.?|junior|jr\.?|staff|lead|i{1,3}|[123])\b",
                   "", self.title.lower())
        return f"{self.company.lower().strip()}|{t.strip()}"

def load_existing(path: str) -> tuple[set, set]:
    """Returns (dedup_keys, url_set)."""
    keys: set = set()
    seen_urls: set = set()
    if not Path(path).exists():
        print(f"  [dedup] {path} not found — starting fresh")
        return keys, seen_urls
    with open(path, newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            j = Job(company=row.get("Company",""), title=row.get("Title",""))
            keys.add(j.dedup_key())
            u = row.get("URL","").strip()
            if u: seen_urls.add(u)
    print(f"  [dedup] {len(keys)} keys + {len(seen_urls)} URLs from existing tracker")
    return keys, seen_urls

def is_dupe(job: Job, keys: set, seen_urls: set) -> bool:
    return job.url in seen_urls or job.dedup_key() in keys

def register(job: Job, keys: set, seen_urls: set):
    keys.add(job.dedup_key())
    if job.url:
        seen_urls.add(job.url)

def save_csv(jobs: list, path: str):
    is_new = not Path(path).exists()
    jobs_sorted = sorted(jobs, key=lambda j: j.score, reverse=True)
    with open(path, "a", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=[
            "Date","Company","Title","URL","Status","Score","Match_Tags","Source"
        ])
        if is_new: w.writeheader()
        for j in jobs_sorted:
            w.writerow({
                "Date": j.date, "Company": j.company, "Title": j.title,
                "URL": j.url, "Status": j.status, "Score": j.score,
                "Match_Tags": j.tags, "Source": j.source,
            })
    print(f"  [csv] {len(jobs)} jobs saved → {path}  (sorted by score desc)")

def rdelay(k: str):
    lo, hi = DELAYS[k]
    t = random.uniform(lo, hi)
    if random.random() < 0.12:
        t += random.uniform(2.0, 5.0)
    time.sleep(t)

async def rdelay_a(k: str):
    lo, hi = DELAYS[k]
    t = random.uniform(lo, hi)
    if random.random() < 0.12:
        t += random.uniform(2.0, 5.0)
    await asyncio.sleep(t)

async def human_scroll(page, n: int = 5):
    for _ in range(n):
        await page.mouse.wheel(0, random.randint(350, 800))
        await rdelay_a("scroll")
        if random.random() < 0.18:
            await page.mouse.wheel(0, -random.randint(80, 220))
            await asyncio.sleep(random.uniform(0.3, 0.9))

def make_job(title, company, url, source, keys, seen_urls) -> "Job | None":
    """Filter, score, deduplicate. Returns Job or None."""
    title   = title.strip()
    company = company.strip() or "Unknown"
    url     = url.strip()

    if not title or not title_ok(title):
        return None

    s, tags = score_job(title, company)

    # Minimum score threshold — skip truly irrelevant matches
    if s < 8:
        return None

    job = Job(
        date=datetime.now().strftime("%m/%d/%Y"),
        company=company, title=title, url=url,
        score=s, tags=", ".join(tags), source=source,
    )
    if is_dupe(job, keys, seen_urls):
        return None

    return job