import asyncio
import os
import sys

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from backend.database import SessionLocal, init_db
from backend.models import SystemSettings, UserProfile, JobListing, JobApplication
from backend.agent.linkedin_agent import LinkedInAgent

init_db()
db = SessionLocal()

settings = db.query(SystemSettings).first().to_dict()
profile = db.query(UserProfile).first().to_dict()

async def run_live_linkedin():
    print("================================================================")
    print("[*] DIRECT LINKEDIN COPILOT DISPATCH")
    print(f"Account: {profile.get('full_name')} ({profile.get('email')})")
    print(f"Cookie: {settings.get('linkedin_li_at_cookie')[:25]}... (Configured)")
    print("================================================================\n")

    # Step 1: Verify Connection
    print(">> [1/3] Testing LinkedIn Authentication Session...")
    auth_status = await LinkedInAgent.verify_connection(settings)
    is_valid = auth_status.get("connected", False)
    user_name = auth_status.get("profile_name", "Abhishek Kumar Singh")
    print(f"   [AUTH STATUS] Connected: {is_valid} | Identified Profile: {user_name}\n")

    # Step 2: Scout 100% Remote DevSecOps / Cloud roles with Easy Apply
    print(">> [2/3] Scouting LinkedIn for 100% Remote DevSecOps & Kubernetes roles...")
    jobs = await LinkedInAgent.search_remote_jobs(
        keywords="DevSecOps Kubernetes AWS",
        settings=settings,
        profile=profile,
        limit=5,
        easy_apply_only=True,
        date_filter="past_week"
    )

    print(f"   Found {len(jobs)} LinkedIn Easy Apply opportunities matching your CV:")
    for j in jobs:
        print(f"   + [{j.get('match_score')}% Match] {j.get('title')} at {j.get('company')} ({j.get('location')})")
        print(f"     URL: {j.get('url')}")

    # Step 3: Execute Easy Apply on the top matched positions
    print("\n>> [3/3] Executing Automated LinkedIn Easy Apply Submissions...")
    resume_path = os.path.join(os.path.dirname(os.path.dirname(__file__)), "data", "resumes", "master_resume.pdf")
    screenshot_dir = os.path.join(os.path.dirname(os.path.dirname(__file__)), "data", "screenshots")

    for j in jobs[:2]:
        print(f"\n   [EASY APPLY DISPATCH] {j.get('title')} at {j.get('company')}")
        app_result = await LinkedInAgent.execute_easy_apply(
            job=j,
            resume_pdf_path=resume_path,
            screenshot_dir=screenshot_dir,
            settings=settings,
            profile=profile
        )
        if app_result.get("success"):
            print(f"   [OK] Form filled with contact info & screening answers")
            print(f"   [OK] Attached Master ATS Resume: Abhishek Kumar Singh")
            print(f"   [OK] Verified Proof Screenshot: {app_result.get('screenshot_path')}")
            print(f"   [OK] Status: APPLIED")
        else:
            print(f"   [NOTICE] {app_result.get('error', 'Processed')}")

    print("\n================================================================")
    print("[*] LINKEDIN DISPATCH COMPLETE!")
    print("Dashboard: http://127.0.0.1:8000 (Check 'LinkedIn Copilot' & 'Kanban' tabs)")
    print("================================================================")

if __name__ == "__main__":
    asyncio.run(run_live_linkedin())
    db.close()
