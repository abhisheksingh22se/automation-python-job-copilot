"""
ApplyFlow AI - Autonomous Remote Job Campaign Runner
Searches multiple job boards + LinkedIn for 100% remote positions
matching Abhishek's DevSecOps/SRE/Cloud profile, then auto-applies.

Usage:
    python run_campaign.py                    # Full campaign: scout + apply
    python run_campaign.py --scout-only       # Only scout, don't apply
    python run_campaign.py --dry-run          # Scout + fill forms but don't submit
    python run_campaign.py --linkedin-only    # Only search LinkedIn
"""

import os
import sys
import asyncio
import argparse
from datetime import datetime

project_root = os.path.abspath(os.path.dirname(__file__))
sys.path.insert(0, project_root)

try:
    from dotenv import load_dotenv
    load_dotenv(os.path.join(project_root, ".env"))
except ImportError:
    pass

from backend.database import init_db, SessionLocal
from backend.models import UserProfile, JobListing, JobApplication, SystemSettings
from backend.agent.scout_agent import JobScoutAgent
from backend.agent.linkedin_agent import LinkedInAgent
from backend.agent.customizer_agent import CustomizerAgent
from backend.agent.resume_generator import generate_tailored_pdf_resume

DATA_DIR = os.path.join(project_root, "data")
RESUMES_DIR = os.path.join(DATA_DIR, "resumes")
SCREENSHOTS_DIR = os.path.join(DATA_DIR, "screenshots")

SEARCH_QUERIES = [
    "DevSecOps Engineer remote",
    "Site Reliability Engineer",
    "Cloud Security Engineer",
    "Platform Engineer Kubernetes",
    "DevOps Engineer remote",
    "Infrastructure Engineer AWS",
    "SRE remote",
    "Cloud Engineer Terraform",
    "Security Engineer remote",
    "Kubernetes Platform Engineer",
]


def print_banner():
    print("\n" + "=" * 65)
    print("  ApplyFlow AI - Autonomous Remote Job Campaign")
    print("  Target: 100% Remote positions worldwide")
    print(f"  Started: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print("=" * 65 + "\n")


def ensure_settings(db):
    settings = db.query(SystemSettings).first()
    if not settings:
        settings = SystemSettings()
        db.add(settings)
        db.commit()
        db.refresh(settings)

    li_at_env = os.environ.get("LINKEDIN_LI_AT_COOKIE", "").strip()
    li_user_env = os.environ.get("LINKEDIN_EMAIL", "").strip()
    li_pass_env = os.environ.get("LINKEDIN_PASSWORD", "").strip()

    changed = False
    if li_at_env and not settings.linkedin_li_at_cookie:
        settings.linkedin_li_at_cookie = li_at_env
        changed = True
    if li_user_env and not settings.linkedin_username:
        settings.linkedin_username = li_user_env
        changed = True
    if li_pass_env and not settings.linkedin_password:
        settings.linkedin_password = li_pass_env
        changed = True

    if changed:
        db.commit()
        db.refresh(settings)

    return settings


def get_settings_dict(settings):
    d = settings.to_dict()
    d["linkedin_li_at_cookie"] = settings.linkedin_li_at_cookie
    d["linkedin_password"] = settings.linkedin_password
    return d


async def scout_job_boards(queries, limit_per_query=5):
    print("\n--- Phase 1: Scouting Remote Job Boards ---")
    print(f"Sources: RemoteOK, Arbeitnow, Jobicy, Himalayas")
    print(f"Queries: {', '.join(queries)}\n")

    all_jobs = []
    seen_keys = set()

    for query in queries:
        print(f"  Searching: '{query}'...")
        try:
            results = await JobScoutAgent.search_live_jobs(
                query=query,
                location="remote",
                limit=limit_per_query,
                remote_only=True
            )
            for job in results:
                key = f"{job['company'].lower()}|{job['title'].lower()}"
                if key not in seen_keys:
                    seen_keys.add(key)
                    all_jobs.append(job)
            print(f"    Found {len(results)} positions")
        except Exception as e:
            print(f"    Error: {e}")

    print(f"\n  Total unique remote positions found: {len(all_jobs)}")
    return all_jobs


async def scout_linkedin(queries, settings_dict, profile_dict, limit_per_query=5):
    print("\n--- Phase 2: Scouting LinkedIn Remote Jobs ---")

    li_at = settings_dict.get("linkedin_li_at_cookie", "")
    if not li_at:
        print("  SKIPPED: No LinkedIn session cookie configured.")
        print("  To enable: add LINKEDIN_LI_AT_COOKIE to .env file")
        return []

    print("  Verifying LinkedIn connection...")
    conn = await LinkedInAgent.verify_connection(settings_dict)
    if not conn.get("connected"):
        print(f"  FAILED: {conn.get('message')}")
        return []
    print(f"  Connected as: {conn.get('profile_name', 'Unknown')}")

    all_jobs = []
    seen_keys = set()

    for query in queries[:5]:
        print(f"  Searching LinkedIn: '{query}'...")
        try:
            results = await LinkedInAgent.search_remote_jobs(
                keywords=query,
                settings=settings_dict,
                profile=profile_dict,
                limit=limit_per_query,
                easy_apply_only=True,
                date_filter="past_week",
            )
            for job in results:
                key = f"{job['company'].lower()}|{job['title'].lower()}"
                if key not in seen_keys:
                    seen_keys.add(key)
                    all_jobs.append(job)
            print(f"    Found {len(results)} Easy Apply positions")
        except Exception as e:
            print(f"    Error: {e}")
        await asyncio.sleep(3.0)

    print(f"\n  Total unique LinkedIn positions found: {len(all_jobs)}")
    return all_jobs


def ingest_jobs(db, jobs):
    print(f"\n--- Phase 3: Ingesting & Scoring {len(jobs)} Jobs ---")
    ingested = []
    for job_data in jobs:
        try:
            job = JobScoutAgent.ingest_scouted_job(db, job_data)
            app = db.query(JobApplication).filter(JobApplication.job_id == job.id).first()
            status = app.status if app else "?"
            print(f"  [{job.match_score}%] {job.title} at {job.company} ({job.platform}) -> {status}")
            ingested.append(job)
        except Exception as e:
            print(f"  Error ingesting {job_data.get('title', '?')}: {e}")
    return ingested


async def auto_apply_linkedin(db, settings_dict, profile_dict, min_score=75, dry_run=False):
    print(f"\n--- Phase 4: LinkedIn Easy Apply (min score: {min_score}%) ---")
    if dry_run:
        print("  MODE: Dry-run (will fill forms but NOT submit)")

    eligible = db.query(JobListing).join(JobApplication).filter(
        JobApplication.status.in_(["REVIEW_QUEUE", "WISHLIST"]),
        JobListing.match_score >= min_score,
        JobListing.platform == "LinkedIn",
    ).all()

    if not eligible:
        print("  No eligible LinkedIn Easy Apply jobs found.")
        return

    print(f"  {len(eligible)} jobs eligible for LinkedIn Easy Apply\n")

    for job in eligible:
        app = db.query(JobApplication).filter(JobApplication.job_id == job.id).first()
        if not app:
            continue

        print(f"  Applying: {job.title} at {job.company} (Score: {job.match_score}%)...")

        safe_company = "".join(c for c in job.company if c.isalnum() or c in ('_', '-'))
        safe_name = "".join(c for c in profile_dict.get("full_name", "Candidate").replace(" ", "_") if c.isalnum() or c in ('_', '-'))
        pdf_path = os.path.join(RESUMES_DIR, f"{safe_name}_Resume_{safe_company}.pdf")

        try:
            generate_tailored_pdf_resume(profile_dict, job.to_dict(), pdf_path)
        except Exception as e:
            print(f"    Resume generation error: {e}")

        master_resume = os.path.join(project_root, "CV 2026.pdf")
        resume_to_use = pdf_path if os.path.exists(pdf_path) else master_resume

        async def log_cb(step, msg, screenshot=None):
            print(f"    [{step}] {msg}")

        try:
            result = await LinkedInAgent.execute_easy_apply(
                job=job.to_dict(),
                profile=profile_dict,
                resume_pdf_path=resume_to_use,
                settings=settings_dict,
                screenshot_dir=SCREENSHOTS_DIR,
                log_callback=log_cb,
                dry_run=dry_run,
            )

            if result.get("success"):
                app.status = "APPLIED"
                app.applied_at = datetime.utcnow()
                app.submission_screenshot = result.get("screenshot_path", "")
                app.submission_notes = "Submitted via LinkedIn Easy Apply campaign"
                db.commit()
                print(f"    SUCCESS: Applied to {job.company}!")
            else:
                print(f"    SKIPPED: {result.get('error', result.get('notes', 'Unknown'))}")

        except Exception as e:
            print(f"    ERROR: {e}")

        await asyncio.sleep(5.0)


async def auto_apply_external(db, profile_dict, min_score=75, dry_run=False):
    print(f"\n--- Phase 5: External Job Board Applications (min score: {min_score}%) ---")
    if dry_run:
        print("  MODE: Dry-run (will fill forms but NOT submit)")

    from backend.agent.browser_agent import BrowserAgent

    eligible = db.query(JobListing).join(JobApplication).filter(
        JobApplication.status.in_(["REVIEW_QUEUE", "WISHLIST"]),
        JobListing.match_score >= min_score,
        JobListing.platform != "LinkedIn",
    ).all()

    if not eligible:
        print("  No eligible external job board applications found.")
        return

    print(f"  {len(eligible)} jobs eligible for browser-based application\n")

    browser_agent = BrowserAgent(stealth_delay=1.2)

    for job in eligible:
        app = db.query(JobApplication).filter(JobApplication.job_id == job.id).first()
        if not app:
            continue

        if not job.url or not job.url.startswith("http"):
            print(f"  SKIP: {job.title} at {job.company} - no valid application URL")
            continue

        print(f"  Applying: {job.title} at {job.company} ({job.platform})...")

        safe_company = "".join(c for c in job.company if c.isalnum() or c in ('_', '-'))
        safe_name = "".join(c for c in profile_dict.get("full_name", "Candidate").replace(" ", "_") if c.isalnum() or c in ('_', '-'))
        pdf_path = os.path.join(RESUMES_DIR, f"{safe_name}_Resume_{safe_company}.pdf")

        try:
            generate_tailored_pdf_resume(profile_dict, job.to_dict(), pdf_path)
        except Exception:
            pass

        master_resume = os.path.join(project_root, "CV 2026.pdf")
        resume_to_use = pdf_path if os.path.exists(pdf_path) else master_resume

        cover_letter = app.tailored_cover_letter or CustomizerAgent.generate_cover_letter(
            profile_dict, job.to_dict()
        )
        import json
        custom_answers = json.loads(app.custom_answers_json or "{}")

        async def log_cb(step, msg, screenshot=None):
            print(f"    [{step}] {msg}")

        try:
            result = await browser_agent.apply_to_job(
                job=job.to_dict(),
                profile=profile_dict,
                cover_letter=cover_letter,
                custom_answers=custom_answers,
                resume_pdf_path=resume_to_use,
                screenshot_dir=SCREENSHOTS_DIR,
                log_callback=log_cb,
                dry_run=dry_run,
            )

            if result.get("success"):
                app.status = "APPLIED"
                app.applied_at = datetime.utcnow()
                app.submission_screenshot = result.get("screenshot_path", "")
                app.submission_notes = f"Submitted via browser agent ({job.platform})"
                db.commit()
                print(f"    SUCCESS: Applied to {job.company}!")
            else:
                print(f"    RESULT: {result.get('error', result.get('notes', 'See screenshot'))}")

        except Exception as e:
            print(f"    ERROR: {e}")

        await asyncio.sleep(4.0)


def print_summary(db):
    print("\n" + "=" * 65)
    print("  Campaign Summary")
    print("=" * 65)

    total = db.query(JobListing).count()
    apps = db.query(JobApplication).all()

    counts = {}
    for a in apps:
        counts[a.status] = counts.get(a.status, 0) + 1

    print(f"  Total jobs tracked: {total}")
    for status in ["APPLIED", "REVIEW_QUEUE", "WISHLIST", "INTERVIEW", "ASSESSMENT", "OFFER", "REJECTED"]:
        if counts.get(status, 0) > 0:
            print(f"    {status}: {counts[status]}")

    print(f"\n  Screenshots: {SCREENSHOTS_DIR}")
    print(f"  Resumes: {RESUMES_DIR}")
    print(f"  Database: {os.path.join(DATA_DIR, 'applyflow.db')}")
    print("=" * 65 + "\n")


async def main():
    parser = argparse.ArgumentParser(description="ApplyFlow AI Campaign Runner")
    parser.add_argument("--scout-only", action="store_true", help="Only scout jobs, don't apply")
    parser.add_argument("--dry-run", action="store_true", help="Fill forms but don't submit")
    parser.add_argument("--linkedin-only", action="store_true", help="Only search LinkedIn")
    parser.add_argument("--min-score", type=int, default=75, help="Minimum match score to auto-apply (default: 75)")
    parser.add_argument("--limit", type=int, default=5, help="Jobs per query per source (default: 5)")
    args = parser.parse_args()

    print_banner()
    init_db()

    os.makedirs(RESUMES_DIR, exist_ok=True)
    os.makedirs(SCREENSHOTS_DIR, exist_ok=True)

    db = SessionLocal()
    try:
        settings = ensure_settings(db)
        settings_dict = get_settings_dict(settings)

        profile = db.query(UserProfile).first()
        if not profile:
            print("ERROR: No user profile found. Run the web app first and set up your profile.")
            return
        profile_dict = profile.to_dict()
        print(f"  Candidate: {profile.full_name}")
        print(f"  Email: {profile.email}")
        print(f"  Focus: {profile.headline}")
        print(f"  LinkedIn cookie: {'Configured' if settings.linkedin_li_at_cookie else 'NOT SET'}")

        all_scouted = []

        if not args.linkedin_only:
            board_jobs = await scout_job_boards(SEARCH_QUERIES, limit_per_query=args.limit)
            all_scouted.extend(board_jobs)

        linkedin_jobs = await scout_linkedin(
            SEARCH_QUERIES, settings_dict, profile_dict, limit_per_query=args.limit
        )
        all_scouted.extend(linkedin_jobs)

        if all_scouted:
            ingested = ingest_jobs(db, all_scouted)
            print(f"\n  Ingested {len(ingested)} jobs into database.")
        else:
            print("\n  No new jobs found this run. Try different queries or check API availability.")

        if not args.scout_only:
            await auto_apply_linkedin(db, settings_dict, profile_dict, min_score=args.min_score, dry_run=args.dry_run)
            if not args.linkedin_only:
                await auto_apply_external(db, profile_dict, min_score=args.min_score, dry_run=args.dry_run)

        print_summary(db)

    finally:
        db.close()


if __name__ == "__main__":
    asyncio.run(main())
