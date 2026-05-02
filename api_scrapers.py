import requests
from config import GH_SLUGS, LV_SLUGS, ASHBY_SLUGS, HEADERS
from core import make_job, register, rdelay

def scrape_greenhouse(keys, seen_urls) -> list:
    print("\n── Greenhouse API ──────────────────────────────────────")
    results = []
    s = requests.Session(); s.headers.update(HEADERS)
    for slug, name in GH_SLUGS:
        try:
            r = s.get(f"https://boards-api.greenhouse.io/v1/boards/{slug}/jobs?content=true", timeout=12)
            if r.status_code != 200:
                print(f"  [{name:20s}] HTTP {r.status_code}")
                rdelay("page"); continue
            raw_jobs = r.json().get("jobs", [])
            added = 0
            for j in raw_jobs:
                job = make_job(j.get("title",""), name, j.get("absolute_url",""), "Greenhouse", keys, seen_urls)
                if job:
                    results.append(job); register(job, keys, seen_urls); added += 1
                    print(f"  ✓ [{job.score:3d}] {name} | {job.title}")
            print(f"  [{name:20s}] {len(raw_jobs):3d} listings → {added} matched")
            rdelay("page")
        except Exception as e:
            print(f"  [{name}] error: {e}")
    print(f"  ▶ Greenhouse: {len(results)} jobs")
    return results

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
                job = make_job(p.get("text",""), name, p.get("hostedUrl",""), "Lever", keys, seen_urls)
                if job:
                    results.append(job); register(job, keys, seen_urls); added += 1
                    print(f"  ✓ [{job.score:3d}] {name} | {job.title}")
            print(f"  [{name:20s}] {len(postings):3d} listings → {added} matched")
            rdelay("page")
        except Exception as e:
            print(f"  [{name}] error: {e}")
    print(f"  ▶ Lever: {len(results)} jobs")
    return results

def scrape_ashby(keys, seen_urls) -> list:
    print("\n── Ashby API ────────────────────────────────────────────")
    results = []
    s = requests.Session()
    s.headers.update({**HEADERS, "Content-Type": "application/json"})
    for slug, name in ASHBY_SLUGS:
        try:
            r = s.post("https://api.ashbyhq.com/posting-api/job-board/", json={"organizationHostedJobsPageName": slug}, timeout=12)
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