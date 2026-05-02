#!/usr/bin/env python3
"""
Job Scraper — Unlimited depth, relevance scoring, multi-board
Boards: Greenhouse API, Lever API, Ashby API, Indeed, LinkedIn, Wellfound, Builtin

Output CSV columns (matches your Google Sheets tracker + score):
  Date, Company, Title, URL, Status, Score, Match_Tags, Source

Score 0–100 based on alignment with: LLM inference, ML systems, CUDA/HPC,
speech/ASR, computer vision, research engineering.
"""

import asyncio, csv, json, re, random, time, sys
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from urllib.parse import quote_plus
import requests
from bs4 import BeautifulSoup
from playwright.async_api import async_playwright

# ─────────────────────────────────────────────────────────────
# ❶  CONFIGURATION
# ─────────────────────────────────────────────────────────────

# All keywords are used — no slicing. Add more freely.
SEARCH_KEYWORDS = [
    "Machine Learning Engineer",
    "ML Systems Engineer",
    "Deep Learning Engineer",
    "LLM Inference Engineer",
    "AI Research Engineer",
    "GPU Kernel Engineer",
    "CUDA Engineer",
    "HPC Machine Learning",
    "ML Infrastructure Engineer",
    "Applied ML Engineer",
    "NLP Engineer",
    "Speech Recognition Engineer",
    "ASR Engineer",
    "Audio ML Engineer",
    "Computer Vision Engineer",
    "Foundation Model Engineer",
    "Inference Optimization Engineer",
    "Model Deployment Engineer",
    "Research Engineer deep learning",
]

LOCATION   = "United States"
REMOTE_OK  = False   # set True to also pull remote-tagged listings
APPLIED_CSV = "applied.csv"         # your existing tracker export
OUTPUT_CSV  = "new_jobs.csv"

# Pagination: scraper runs until no new results are found.
# This is a hard safety cap per (keyword × board) to avoid infinite loops.
MAX_PAGES_PER_KEYWORD = 20   # Indeed: 10 results/page  → up to 200 results/kw
MAX_LI_PAGES          = 16   # LinkedIn: 25 results/page → up to 400 results/kw

# Delays (seconds). Increase if you hit CAPTCHAs.
DELAYS = {
    "scroll":  (1.2, 3.5),
    "page":    (3.5, 7.0),
    "board":   (5.0, 12.0),
    "keyword": (4.0, 9.0),
}

# ─────────────────────────────────────────────────────────────
# ❷  TITLE FILTERS  (hard yes/no — applied before scoring)
# ─────────────────────────────────────────────────────────────

# At least one of these must appear in the title (case-insensitive)
TITLE_MUST_HAVE_ONE = [
    "machine learning", "ml engineer", "deep learning", "ai engineer",
    "research engineer", "llm", "inference", "nlp", "speech", "asr",
    "audio ml", "hpc", "gpu", "cuda", "kernel", "applied scientist",
    "applied ml", "computer vision", "multimodal", "generative ai",
    "foundation model", "ml systems", "ml infra", "model optim",
    "model deploy", "ml platform",
]

# Any of these → skip immediately
TITLE_HARD_EXCLUDE = [
    "director", "vp ", "vice president", "head of", "chief",
    "intern", "internship", "co-op", "coop",
    "data analyst", "business analyst", "product manager",
    "sales engineer", "solutions engineer", "marketing",
    "customer success", "recruiter", "hr ", "lawyer",
    "accounting", "finance", "legal",
]

# These are only excluded if they appear as standalone words
# (avoids blocking "tech lead" from "ML Tech Lead" etc.)
SENIORITY_SKIP = [
    r"\bstaff\b", r"\blead\b(?! scientist)", r"\bsr\.",
    r"\bsenior staff\b", r"\bprincipal\b", r"\bdistinguished\b",
]

# ─────────────────────────────────────────────────────────────
# ❸  SCORING ENGINE  (0–100)
# ─────────────────────────────────────────────────────────────
#
# Each rule is (regex_pattern, points, tag_label).
# Tags are collected and written to Match_Tags column so you can
# see exactly why a job scored the way it did.
# Rules are checked against:  title.lower() + " " + company.lower()
# ─────────────────────────────────────────────────────────────

SCORE_RULES = [
    # ── Core ML / DL ──────────────────────────────────────────
    (r"\bmachine learning\b",          8,  "ML"),
    (r"\bdeep learning\b",            10,  "DL"),
    (r"\bneural network\b",            6,  "NN"),

    # ── LLM / Inference (highest signal for you) ──────────────
    (r"\bllm\b",                      14,  "LLM"),
    (r"\binference\b",                14,  "Inference"),
    (r"\btensorrt\b",                 14,  "TensorRT"),
    (r"\bflashinfer\b",               14,  "FlashInfer"),
    (r"\bflashattention\b",           12,  "FlashAttn"),
    (r"\bquantiz",                    10,  "Quantization"),
    (r"\bmodel optim",                10,  "ModelOptim"),
    (r"\bkv.?cache\b",                10,  "KVCache"),
    (r"\bspeculative decod",          10,  "SpecDecode"),
    (r"\bmodel compression\b",         8,  "Compression"),
    (r"\bvllm\b",                     10,  "vLLM"),
    (r"\btgi\b",                       8,  "TGI"),
    (r"\btriton\b",                   10,  "Triton"),

    # ── CUDA / HPC / Kernels ──────────────────────────────────
    (r"\bcuda\b",                     16,  "CUDA"),
    (r"\bkernel\b",                   12,  "Kernel"),
    (r"\bhpc\b",                      12,  "HPC"),
    (r"\bgpu\b",                      10,  "GPU"),
    (r"\bsimd\b",                      8,  "SIMD"),
    (r"\bparallel\b",                  6,  "Parallel"),
    (r"\bnccl\b",                     10,  "NCCL"),
    (r"\bdistributed training\b",      8,  "DistTraining"),
    (r"\bml systems\b",               12,  "MLSystems"),
    (r"\bml infra",                   10,  "MLInfra"),
    (r"\bml platform\b",               8,  "MLPlatform"),
    (r"\bcompile",                     8,  "Compiler"),
    (r"\bxla\b",                       8,  "XLA"),

    # ── Speech / ASR (your research area) ─────────────────────
    (r"\bspeech\b",                   12,  "Speech"),
    (r"\basr\b",                      14,  "ASR"),
    (r"\bwhisper\b",                  10,  "Whisper"),
    (r"\bconformer\b",                10,  "Conformer"),
    (r"\bwav2vec\b",                  10,  "Wav2Vec"),
    (r"\bctc\b",                       8,  "CTC"),
    (r"\baudio\b",                     8,  "Audio"),
    (r"\btts\b",                      10,  "TTS"),
    (r"\bvoice\b",                     8,  "Voice"),
    (r"\bnlp\b",                      10,  "NLP"),
    (r"\btext.to.speech\b",           10,  "TTS"),
    (r"\bspeech.to.text\b",           10,  "STT"),
    (r"\blanguage model\b",            8,  "LM"),
    (r"\btransformer\b",               8,  "Transformer"),

    # ── Computer Vision (your background) ─────────────────────
    (r"\bcomputer vision\b",          10,  "CV"),
    (r"\bobject detect",               8,  "ObjDet"),
    (r"\bimage process",               6,  "ImgProc"),
    (r"\bmultimodal\b",               10,  "Multimodal"),
    (r"\bvision.language\b",          10,  "VLM"),

    # ── Research title keywords ────────────────────────────────
    (r"\bresearch engineer\b",        10,  "ResEng"),
    (r"\bapplied scientist\b",        10,  "AppSci"),
    (r"\bapplied ml\b",               10,  "AppML"),
    (r"\bml engineer\b",               8,  "MLE"),
    (r"\bfoundation model\b",         10,  "FoundModel"),
    (r"\bgenerat",                     6,  "GenAI"),

    # ── New-grad / entry-level signals (bonus) ─────────────────
    (r"\bnew grad\b",                  6,  "NewGrad"),
    (r"\b2026\b",                      6,  "2026"),
    (r"\bentry.?level\b",              4,  "Entry"),
    (r"\buniversity grad\b",           6,  "UniGrad"),

    # ── Top-tier companies (hard to get but worth knowing) ─────
    (r"\bnvidia\b",                   10,  "NVIDIA"),
    (r"\bgoogle\b",                    8,  "Google"),
    (r"\bopenai\b",                   10,  "OpenAI"),
    (r"\banthropics?\b",              10,  "Anthropic"),
    (r"\bmeta\b",                      6,  "Meta"),
    (r"\bapple\b",                     6,  "Apple"),
    (r"\bdeepmind\b",                 10,  "DeepMind"),
    (r"\bmistral\b",                   8,  "Mistral"),
    (r"\bgroq\b",                     10,  "Groq"),
    (r"\bcerebras\b",                 10,  "Cerebras"),
    (r"\btenstorrent\b",              10,  "Tenstorrent"),
    (r"\bcohere\b",                    8,  "Cohere"),
    (r"\bscale ai\b",                  8,  "ScaleAI"),
    (r"\bassemblyai\b",                8,  "AssemblyAI"),
    (r"\bdeeggram\b|\bdeeepgram\b|\bdeepgram\b", 8, "Deepgram"),
    (r"\belevenlabs\b",                8,  "ElevenLabs"),
    (r"\bcartesia\b",                  8,  "Cartesia"),
    (r"\bwaymo\b",                     6,  "Waymo"),
]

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


# ─────────────────────────────────────────────────────────────
# ❹  HARD FILTER
# ─────────────────────────────────────────────────────────────

def title_ok(title: str) -> bool:
    t = title.lower()
    if any(x in t for x in TITLE_HARD_EXCLUDE):
        return False
    for pat in SENIORITY_SKIP:
        if re.search(pat, t):
            return False
    return any(x in t for x in TITLE_MUST_HAVE_ONE)


# ─────────────────────────────────────────────────────────────
# ❺  DATA MODEL & DEDUP
# ─────────────────────────────────────────────────────────────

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


# ─────────────────────────────────────────────────────────────
# ❻  HELPERS
# ─────────────────────────────────────────────────────────────

HEADERS = {
    "User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
                  "(KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
    "Accept-Language": "en-US,en;q=0.9",
}

USER_AGENTS = [
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/123.0.0.0 Safari/537.36",
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:125.0) Gecko/20100101 Firefox/125.0",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 14_4) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.4 Safari/605.1.15",
]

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


# ─────────────────────────────────────────────────────────────
# ❼  GREENHOUSE API  (public — no browser)
# ─────────────────────────────────────────────────────────────

GH_SLUGS = [
    ("anthropic","Anthropic"), ("scaleai","Scale AI"), ("groq","Groq"),
    ("cohere","Cohere"), ("imbue","Imbue"), ("adept","Adept"),
    ("perplexityai","Perplexity AI"), ("cognition","Cognition"),
    ("waymo","Waymo"), ("unstructured","Unstructured"),
    ("physicalintelligence","Physical Intelligence"), ("sierra","Sierra"),
    ("coreweave","CoreWeave"), ("lambdalabs","Lambda Labs"),
    ("together","Together AI"), ("descript","Descript"),
    ("replit","Replit"), ("speak","Speak"), ("modal","Modal Labs"),
    ("glean","Glean"), ("hex","Hex"), ("neon","Neon"),
    ("anysphere","Anysphere"), ("mistral","Mistral AI"),
    ("worldcoin","Tools for Humanity"), ("verkada","Verkada"),
    ("osmo","Osmo"), ("recursion","Recursion"),
    ("clarifai","Clarifai"), ("landing-ai","Landing AI"),
    ("tractable","Tractable"), ("comma-ai","comma.ai"),
]

def scrape_greenhouse(keys, seen_urls) -> list:
    print("\n── Greenhouse API ──────────────────────────────────────")
    results = []
    s = requests.Session(); s.headers.update(HEADERS)
    for slug, name in GH_SLUGS:
        try:
            r = s.get(f"https://boards-api.greenhouse.io/v1/boards/{slug}/jobs?content=true",
                      timeout=12)
            if r.status_code != 200:
                print(f"  [{name:20s}] HTTP {r.status_code}")
                rdelay("page"); continue
            raw_jobs = r.json().get("jobs", [])
            added = 0
            for j in raw_jobs:
                job = make_job(j.get("title",""), name,
                               j.get("absolute_url",""), "Greenhouse", keys, seen_urls)
                if job:
                    results.append(job); register(job, keys, seen_urls); added += 1
                    print(f"  ✓ [{job.score:3d}] {name} | {job.title}")
            print(f"  [{name:20s}] {len(raw_jobs):3d} listings → {added} matched")
            rdelay("page")
        except Exception as e:
            print(f"  [{name}] error: {e}")
    print(f"  ▶ Greenhouse: {len(results)} jobs")
    return results


# ─────────────────────────────────────────────────────────────
# ❽  LEVER API
# ─────────────────────────────────────────────────────────────

LV_SLUGS = [
    ("assemblyai","AssemblyAI"), ("deepgram","Deepgram"),
    ("elevenlabs","ElevenLabs"), ("cartesia","Cartesia"),
    ("livekit","LiveKit"), ("voiceflow","Voiceflow"),
    ("cresta","Cresta"), ("hive","Hive"),
    ("tenstorrent","Tenstorrent"), ("cerebras","Cerebras"),
    ("sambanova","SambaNova"), ("lightmatter","Lightmatter"),
    ("d-matrix","d-Matrix"), ("exa","Exa"),
    ("weride","WeRide"), ("nuro","Nuro"),
    ("outrider","Outrider"), ("aurora","Aurora"),
    ("torc-robotics","TORC Robotics"), ("kodiak","Kodiak"),
    ("kensho","Kensho"), ("scale","Scale AI (Lever)"),
    ("huggingface","Hugging Face"), ("replicate","Replicate"),
    ("fireworks-ai","Fireworks AI"), ("together-ai","Together AI"),
]

def scrape_lever(keys, seen_urls) -> list:
    print("\n── Lever API ────────────────────────────────────────────")
    results = []
    s = requests.Session(); s.headers.update(HEADERS)
    for slug, name in LV_SLUGS:
        try:
            r = s.get(f"https://api.lever.co/v0/postings/{slug}?mode=json", timeout=12)
            if r.status_code != 200:
                print(f"  [{name:20s}] HTTP {r.status_code}")
                rdelay("page"); continue
            postings = r.json()
            if isinstance(postings, dict): postings = postings.get("postings", [])
            added = 0
            for p in postings:
                job = make_job(p.get("text",""), name,
                               p.get("hostedUrl",""), "Lever", keys, seen_urls)
                if job:
                    results.append(job); register(job, keys, seen_urls); added += 1
                    print(f"  ✓ [{job.score:3d}] {name} | {job.title}")
            print(f"  [{name:20s}] {len(postings):3d} listings → {added} matched")
            rdelay("page")
        except Exception as e:
            print(f"  [{name}] error: {e}")
    print(f"  ▶ Lever: {len(results)} jobs")
    return results


# ─────────────────────────────────────────────────────────────
# ❾  ASHBY API
# ─────────────────────────────────────────────────────────────

ASHBY_SLUGS = [
    ("openai","OpenAI"), ("xai","xAI"), ("inflection","Inflection AI"),
    ("runway","Runway ML"), ("pika","Pika Labs"), ("luma","Luma AI"),
    ("ideogram","Ideogram"), ("hedra","Hedra"),
    ("playgroundai","Playground AI"), ("prior","Prior Labs"),
    ("imbue","Imbue"), ("12labs","Twelve Labs"),
    ("coreml","Core ML"), ("wordware","Wordware"),
    ("contextual-ai","Contextual AI"), ("atlas-ai","Atlas AI"),
    ("gradient-ai","Gradient AI"), ("baseten","Baseten"),
    ("lightning-ai","Lightning AI"), ("predibase","Predibase"),
    ("berri-ai","BerriAI"), ("llamaindex","LlamaIndex"),
    ("langchain","LangChain"), ("weaviate","Weaviate"),
    ("pinecone","Pinecone"), ("qdrant","Qdrant"),
    ("marqo","Marqo"), ("trychroma","Chroma"),
]

def scrape_ashby(keys, seen_urls) -> list:
    print("\n── Ashby API ────────────────────────────────────────────")
    results = []
    s = requests.Session()
    s.headers.update({**HEADERS, "Content-Type": "application/json"})
    for slug, name in ASHBY_SLUGS:
        try:
            r = s.post("https://api.ashbyhq.com/posting-api/job-board/",
                       json={"organizationHostedJobsPageName": slug}, timeout=12)
            if r.status_code != 200:
                print(f"  [{name:20s}] HTTP {r.status_code}")
                rdelay("page"); continue
            raw_jobs = r.json().get("jobs", [])
            added = 0
            for j in raw_jobs:
                url = j.get("jobUrl", j.get("applyUrl",""))
                job = make_job(j.get("title",""), name, url, "Ashby", keys, seen_urls)
                if job:
                    results.append(job); register(job, keys, seen_urls); added += 1
                    print(f"  ✓ [{job.score:3d}] {name} | {job.title}")
            print(f"  [{name:20s}] {len(raw_jobs):3d} listings → {added} matched")
            rdelay("page")
        except Exception as e:
            print(f"  [{name}] error: {e}")
    print(f"  ▶ Ashby: {len(results)} jobs")
    return results


# ─────────────────────────────────────────────────────────────
# ❿  INDEED  (Playwright — unlimited pagination)
# ─────────────────────────────────────────────────────────────

async def scrape_indeed(ctx, keys, seen_urls) -> list:
    print("\n── Indeed ───────────────────────────────────────────────")
    results = []
    page = await ctx.new_page()

    for kw in SEARCH_KEYWORDS:
        start = 0; page_num = 0
        print(f"\n  kw: '{kw}'")

        while page_num < MAX_PAGES_PER_KEYWORD:
            try:
                url = (f"https://www.indeed.com/jobs"
                       f"?q={quote_plus(kw)}&l={quote_plus(LOCATION)}&start={start}")
                await page.goto(url, wait_until="domcontentloaded", timeout=30000)
                await rdelay_a("page")
                await human_scroll(page, random.randint(3, 6))

                # Dismiss overlays
                for sel in ["#onetrust-accept-btn-handler",
                            "button[aria-label*='lose']",
                            "button[id*='close']"]:
                    try:
                        el = page.locator(sel).first
                        if await el.is_visible(timeout=1000):
                            await el.click(); await asyncio.sleep(0.4)
                    except: pass

                soup = BeautifulSoup(await page.content(), "html.parser")
                cards = (soup.select("div.job_seen_beacon") or
                         soup.select("td.resultContent") or
                         soup.select("li.css-5lfssm"))

                if not cards:
                    print(f"    no cards at start={start} — done with keyword")
                    break

                batch = 0
                for c in cards:
                    t_el = (c.select_one("h2.jobTitle span") or
                            c.select_one("a.jcs-JobTitle span") or
                            c.select_one("[data-testid='jobTitle']"))
                    title = t_el.get_text(strip=True) if t_el else ""

                    co_el = (c.select_one("span.companyName") or
                             c.select_one("[data-testid='company-name']") or
                             c.select_one(".css-92r8pb"))
                    company = co_el.get_text(strip=True) if co_el else ""

                    a_el  = (c.select_one("a.jcs-JobTitle") or
                             c.select_one("h2.jobTitle a"))
                    href  = a_el.get("href","") if a_el else ""
                    if href and not href.startswith("http"):
                        href = "https://www.indeed.com" + href
                    href = re.sub(r"[?&](?:tk|from)=[^&]*", "", href)

                    job = make_job(title, company, href, "Indeed", keys, seen_urls)
                    if job:
                        results.append(job); register(job, keys, seen_urls)
                        batch += 1
                        print(f"    ✓ [{job.score:3d}] {company} | {title}")

                print(f"    p{page_num+1} (start={start}) +{batch} new  |  total so far: {len(results)}")

                # Stop if no pagination or empty page
                if not soup.select_one("a[data-testid='pagination-page-next']") or batch == 0:
                    break

                start    += 10
                page_num += 1
                await rdelay_a("page")

            except Exception as e:
                print(f"    error: {e}"); break

        await rdelay_a("keyword")

    await page.close()
    print(f"\n  ▶ Indeed: {len(results)} jobs")
    return results


# ─────────────────────────────────────────────────────────────
# ⓫  LINKEDIN  (Playwright — unlimited pagination)
# ─────────────────────────────────────────────────────────────

async def scrape_linkedin(ctx, keys, seen_urls) -> list:
    print("\n── LinkedIn ─────────────────────────────────────────────")
    results = []
    page = await ctx.new_page()

    for kw in SEARCH_KEYWORDS:
        start = 0; page_num = 0
        print(f"\n  kw: '{kw}'")

        while page_num < MAX_LI_PAGES:
            try:
                # f_E=1%2C2 = Entry + Associate levels
                url = (f"https://www.linkedin.com/jobs/search"
                       f"?keywords={quote_plus(kw)}"
                       f"&location={quote_plus(LOCATION)}"
                       f"&f_E=1%2C2&sortBy=DD&start={start}")
                await page.goto(url, wait_until="domcontentloaded", timeout=30000)
                await rdelay_a("page")
                await human_scroll(page, random.randint(5, 9))

                content = await page.content()
                if "captcha" in content.lower() or "verify" in page.url.lower():
                    print("    ⚠ CAPTCHA — pausing 90s then skipping keyword")
                    await asyncio.sleep(90); break

                soup = BeautifulSoup(content, "html.parser")
                cards = (soup.select("div.base-card") or
                         soup.select("li.jobs-search-results__list-item") or
                         soup.select("div.job-search-card"))

                if not cards:
                    print(f"    no cards at start={start} — done")
                    break

                batch = 0
                for c in cards:
                    t_el  = c.select_one("h3.base-search-card__title") or c.select_one("h3")
                    title = t_el.get_text(strip=True) if t_el else ""
                    co_el = c.select_one("h4.base-search-card__subtitle") or c.select_one("h4")
                    company = co_el.get_text(strip=True) if co_el else ""
                    a_el  = c.select_one("a.base-card__full-link, a.result-card__full-card-link")
                    href  = a_el.get("href","").split("?")[0] if a_el else ""

                    job = make_job(title, company, href, "LinkedIn", keys, seen_urls)
                    if job:
                        results.append(job); register(job, keys, seen_urls)
                        batch += 1
                        print(f"    ✓ [{job.score:3d}] {company} | {title}")

                print(f"    p{page_num+1} (start={start}) +{batch} new  |  total: {len(results)}")

                if batch == 0: break
                start    += 25
                page_num += 1
                await rdelay_a("page")

            except Exception as e:
                print(f"    error: {e}"); break

        await rdelay_a("keyword")

    await page.close()
    print(f"\n  ▶ LinkedIn: {len(results)} jobs")
    return results


# ─────────────────────────────────────────────────────────────
# ⓬  WELLFOUND  (Playwright)
# ─────────────────────────────────────────────────────────────

async def scrape_wellfound(ctx, keys, seen_urls) -> list:
    print("\n── Wellfound ─────────────────────────────────────────────")
    results = []
    page = await ctx.new_page()

    role_slugs = [
        "machine-learning-engineer", "deep-learning-engineer",
        "ai-engineer", "nlp-engineer", "research-engineer",
        "computer-vision-engineer", "data-scientist",
    ]

    for slug in role_slugs:
        try:
            await page.goto(f"https://wellfound.com/role/r/{slug}",
                            wait_until="domcontentloaded", timeout=30000)
            await rdelay_a("page")

            # Scroll to bottom exhaustively
            prev = 0
            for _ in range(20):
                await human_scroll(page, 4)
                curr = await page.evaluate("document.body.scrollHeight")
                if curr == prev: break
                prev = curr

            soup = BeautifulSoup(await page.content(), "html.parser")
            slug_count = 0
            for c in soup.select("div[class*='JobListing'], div[class*='styles_component']"):
                a = c.select_one("a[href*='/jobs/']")
                title   = a.get_text(strip=True) if a else ""
                href    = a["href"] if a else ""
                if href and not href.startswith("http"):
                    href = "https://wellfound.com" + href
                co_el   = c.select_one("a[class*='company'], span[class*='startup'], h2")
                company = co_el.get_text(strip=True) if co_el else ""

                job = make_job(title, company, href, "Wellfound", keys, seen_urls)
                if job:
                    results.append(job); register(job, keys, seen_urls)
                    slug_count += 1
                    print(f"  ✓ [{job.score:3d}] {company} | {title}")

            print(f"  [{slug}] → {slug_count} new")
        except Exception as e:
            print(f"  [{slug}] error: {e}")

        await rdelay_a("keyword")

    await page.close()
    print(f"\n  ▶ Wellfound: {len(results)} jobs")
    return results


# ─────────────────────────────────────────────────────────────
# ⓭  MAIN
# ─────────────────────────────────────────────────────────────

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
