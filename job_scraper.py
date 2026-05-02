#!/usr/bin/env python3
"""
Job Scraper — Unlimited depth, relevance scoring, multi-board
Boards: Greenhouse API, Lever API, Ashby API, Indeed, LinkedIn, Wellfound, Builtin

Output CSV columns (matches your Google Sheets tracker + score):
  Date, Company, Title, URL, Status, Score, Match_Tags, Source

Score 0–100 based on alignment with: LLM inference, ML systems, CUDA/HPC,
speech/ASR, computer vision, research engineering.
"""

import asyncio
import random
from datetime import datetime
from playwright.async_api import async_playwright

from config import (
    SEARCH_KEYWORDS, MAX_LI_PAGES, MAX_PAGES_PER_KEYWORD,
    APPLIED_CSV, OUTPUT_CSV, USER_AGENTS
)
from core import Job, load_existing, save_csv, rdelay
from api_scrapers import scrape_greenhouse, scrape_lever, scrape_ashby
from browser_scrapers import scrape_indeed, scrape_linkedin, scrape_wellfound

async def main():
    print("=" * 65)
    print(f"  JOB SCRAPER — {datetime.now().strftime('%Y-%m-%d %H:%M')}")
    print(f"  Keywords: {len(SEARCH_KEYWORDS)}  |  Boards: 6")
    print(f"  LinkedIn pages/kw: up to {MAX_LI_PAGES} × 25 = {MAX_LI_PAGES*25} results")
    print(f"  Indeed   pages/kw: up to {MAX_PAGES_PER_KEYWORD} × 10 = {MAX_PAGES_PER_KEYWORD*10} results")
    print("=" * 65)

    keys, seen_urls = load_existing(APPLIED_CSV)
    all_jobs: list[Job] = []

    # ── Phase 1: REST APIs (fast, no browser) ──────────────────
    all_jobs += scrape_greenhouse(keys, seen_urls); rdelay("board")
    all_jobs += scrape_lever(keys, seen_urls);      rdelay("board")
    all_jobs += scrape_ashby(keys, seen_urls);      rdelay("board")

    api_count = len(all_jobs)
    print(f"\n  ✔ API phase done: {api_count} jobs")

    # ── Phase 2: Browser scrapers ──────────────────────────────
    async with async_playwright() as pw:
        browser = await pw.chromium.launch(
            headless=False,           # ← False = visible, less detectable
            slow_mo=60,
            args=[
                "--disable-blink-features=AutomationControlled",
                "--no-sandbox",
                "--disable-dev-shm-usage",
            ],
        )
        ctx = await browser.new_context(
            user_agent=random.choice(USER_AGENTS),
            viewport={"width": 1280 + random.randint(-30,30),
                      "height": 800 + random.randint(-20,20)},
            locale="en-US",
            timezone_id="America/New_York",
            extra_http_headers={"Accept-Language": "en-US,en;q=0.9"},
        )
        await ctx.add_init_script("""
            Object.defineProperty(navigator,'webdriver',{get:()=>undefined});
            Object.defineProperty(navigator,'plugins',{get:()=>[1,2,3,4]});
            Object.defineProperty(navigator,'languages',{get:()=>['en-US','en']});
            window.chrome = {runtime:{}};
        """)

        browser_jobs: list[Job] = []
        browser_jobs += await scrape_indeed(ctx, keys, seen_urls);    rdelay("board")
        browser_jobs += await scrape_linkedin(ctx, keys, seen_urls);  rdelay("board")
        browser_jobs += await scrape_wellfound(ctx, keys, seen_urls)

        all_jobs += browser_jobs
        await browser.close()

    # ── Save ───────────────────────────────────────────────────
    if all_jobs:
        save_csv(all_jobs, OUTPUT_CSV)

    # ── Summary ────────────────────────────────────────────────
    by_source = {}
    for j in all_jobs:
        by_source[j.source] = by_source.get(j.source, 0) + 1

    top10 = sorted(all_jobs, key=lambda j: j.score, reverse=True)[:10]

    print("\n" + "=" * 65)
    print(f"  DONE — {len(all_jobs)} total new jobs written to {OUTPUT_CSV}")
    print(f"  Breakdown: {by_source}")
    print("\n  ── Top 10 by score ──────────────────────────────────")
    for j in top10:
        print(f"  [{j.score:3d}] {j.company:25s} {j.title[:45]}")
    print("=" * 65)


if __name__ == "__main__":
    asyncio.run(main())