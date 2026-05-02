import asyncio
import csv
import random
import re
import sys
from pathlib import Path
from bs4 import BeautifulSoup
from playwright.async_api import async_playwright

from config import SCORE_RULES, USER_AGENTS

INPUT_CSV = "new_jobs.csv"
OUTPUT_CSV = "scored_jobs.csv"

def score_text(title: str, description: str) -> tuple[int, list[str]]:
    """Score based on title and job description using the config rules."""
    text = (title.lower() + " " + description.lower())
    total = 0
    tags = []
    for pattern, pts, tag in SCORE_RULES:
        if re.search(pattern, text):
            total += pts
            tags.append(tag)
    return min(total, 100), tags

async def fetch_description(page, url: str) -> str:
    """Fetch the job URL and extract visible text."""
    try:
        await page.goto(url, wait_until="domcontentloaded", timeout=20000)
        await asyncio.sleep(random.uniform(1.5, 3.5)) # Let JS render content
        
        content = await page.content()
        soup = BeautifulSoup(content, "html.parser")
        
        # Strip out non-content elements to keep text relevant
        for el in soup(["script", "style", "noscript", "header", "footer", "nav"]):
            el.extract()
            
        return soup.get_text(separator=" ", strip=True)
    except Exception as e:
        print(f"\n  [!] Error fetching {url}: {e}", end="")
        return ""

async def main():
    if not Path(INPUT_CSV).exists():
        print(f"Input CSV '{INPUT_CSV}' not found. Please run the scraper first.")
        return

    # Load existing jobs
    rows = []
    with open(INPUT_CSV, "r", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        fieldnames = list(reader.fieldnames or [])
        for row in reader:
            rows.append(row)

    if not rows:
        print("No jobs found in the CSV.")
        return

    # Add new columns to the CSV fieldnames if they don't exist
    if "Match Score" not in fieldnames:
        fieldnames.append("Match Score")
    if "Match_Tags" not in fieldnames:
        fieldnames.append("Match_Tags")

    print(f"Loaded {len(rows)} jobs from {INPUT_CSV}")
    print("Starting browser to fetch descriptions and score...\n")

    async with async_playwright() as pw:
        # Using headful mode to avoid basic bot-detection from sites like Indeed/LinkedIn
        browser = await pw.chromium.launch(
            headless=False,
            args=["--disable-blink-features=AutomationControlled"]
        )
        ctx = await browser.new_context(
            user_agent=random.choice(USER_AGENTS),
            viewport={"width": 1280, "height": 800}
        )
        # Hide webdriver signals
        await ctx.add_init_script("""
            Object.defineProperty(navigator, 'webdriver', {get: () => undefined});
        """)
        page = await ctx.new_page()

        for i, row in enumerate(rows, 1):
            url = row.get("URL", "").strip()
            title = row.get("Title", "").strip()

            if not url:
                row["Match Score"] = 0
                row["Match_Tags"] = ""
                continue

            print(f"[{i:03d}/{len(rows)}] Scoring: {title[:30]:<30} ... ", end="")
            sys.stdout.flush()

            desc = await fetch_description(page, url)
            score, tags = score_text(title, desc)

            row["Match Score"] = score
            row["Match_Tags"] = ", ".join(tags)
            print(f"Score: {score:3d} | Tags: {row['Match_Tags']}")

        await browser.close()

    # Sort jobs by Match Score descending so the best jobs are at the top
    rows.sort(key=lambda x: int(x.get("Match Score", 0)), reverse=True)

    # Write output to new CSV
    with open(OUTPUT_CSV, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)

    print(f"\nDone! Fully scored jobs have been saved to {OUTPUT_CSV}")

if __name__ == "__main__":
    asyncio.run(main())