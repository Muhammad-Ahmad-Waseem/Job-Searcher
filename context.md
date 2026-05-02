# Context: AI/ML Job Scraper

## Purpose
Automated job scraper targeting ML/AI engineering roles. Scrapes 6 job boards, filters by title, scores 0–100 by relevance, deduplicates against existing tracker, outputs ranked CSV.

## Architecture
```
job_scraper.py  (entry point, orchestrator)
  ├── config.py           (all constants: keywords, filters, scoring rules, company slugs, delays)
  ├── core.py             (Job dataclass, score_job(), title_ok(), make_job(), dedup, CSV I/O, delay helpers)
  ├── api_scrapers.py     (scrape_greenhouse, scrape_lever, scrape_ashby — REST API, uses requests)
  └── browser_scrapers.py (scrape_indeed, scrape_linkedin, scrape_wellfound — Playwright async browser)

job_scorer.py   (standalone re-scorer: reads new_jobs.csv, visits each URL, extracts description, re-scores, outputs scored_jobs.csv)
job_scraper_old.py  (legacy monolith — same logic, single file, kept for reference)
```

## Data Flow
1. `load_existing(applied.csv)` → builds dedup key set + URL set from prior applications
2. Phase 1: API scrapers hit Greenhouse (30 companies), Lever (26), Ashby (28) REST endpoints → filter+score+dedup via `make_job()`
3. Phase 2: Playwright browser scrapes Indeed, LinkedIn, Wellfound with keyword search → same `make_job()` pipeline
4. All matched jobs saved to `new_jobs.csv` sorted by score desc

## Key Functions
- `make_job(title, company, url, source, keys, seen_urls)` → central pipeline: validates title → scores → dedup → returns Job or None
- `title_ok(title)` → must match ≥1 `TITLE_MUST_HAVE_ONE`, must not match any `TITLE_HARD_EXCLUDE` or `SENIORITY_SKIP`
- `score_job(title, company)` → regex scan of `title+company` against ~80 `SCORE_RULES`, sums points, caps at 100, returns (score, tags[])
- `is_dupe(job, keys, seen_urls)` → checks URL set + normalized company|title dedup key
- `rdelay(k)` / `rdelay_a(k)` → randomized sleep with 12% chance of extra jitter to mimic human behavior
- `human_scroll(page, n)` → random scroll with occasional scroll-back

## Job Data Model
```python
@dataclass
class Job:
    date, company, title, url, status("To Apply"), score(int), tags(str), source(str)
    dedup_key() → normalized "company|title" (strips seniority/level tokens)
```

## CSV Schema
Output: `Date, Company, Title, URL, Status, Score, Match_Tags, Source`
Tracker input: `Date, Company, Title, URL, Status, Additional Notes`

## Config Highlights
- 18 search keywords (ML, DL, LLM, CUDA, ASR, CV, …)
- Location: United States
- Score rules organized by: Core ML/DL, LLM/Inference (highest: 14–16 pts), CUDA/HPC/Kernels, Speech/ASR, CV, Research titles, New-grad signals, Top companies
- Minimum score threshold: 8 (in make_job)
- Pagination caps: Indeed 20 pages/kw, LinkedIn 16 pages/kw
- Anti-detection: random user agents, randomized viewport, webdriver property hiding, slow_mo, human-like scroll

## Dependencies
playwright>=1.40.0, requests>=2.31.0, beautifulsoup4>=4.12.0, lxml>=5.1.0

## Notes for Modification
- To add a company: add (slug, display_name) tuple to GH_SLUGS, LV_SLUGS, or ASHBY_SLUGS in config.py
- To change role focus: edit SEARCH_KEYWORDS, TITLE_MUST_HAVE_ONE, and SCORE_RULES in config.py
- To adjust sensitivity: change min score threshold (core.py line ~125), or tune point values in SCORE_RULES
- Browser scrapers are fragile to HTML changes — CSS selectors in browser_scrapers.py may need updating
- job_scraper_old.py is the pre-refactor monolith — same logic, not used at runtime
