import asyncio
import random
import re
from urllib.parse import quote_plus
from bs4 import BeautifulSoup

from config import SEARCH_KEYWORDS, LOCATION, MAX_PAGES_PER_KEYWORD, MAX_LI_PAGES
from core import make_job, register, rdelay_a, human_scroll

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
            await page.goto(f"https://wellfound.com/role/r/{slug}", wait_until="domcontentloaded", timeout=30000)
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