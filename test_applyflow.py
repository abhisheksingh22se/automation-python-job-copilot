import os
import asyncio
import unittest
from backend.database import init_db, SessionLocal, DB_DIR
from backend.models import UserProfile, JobListing, JobApplication, EmailSyncLog
from backend.agent.customizer_agent import CustomizerAgent
from backend.agent.resume_generator import generate_tailored_pdf_resume
from backend.agent.email_tracker import EmailTrackerAgent
from backend.agent.browser_agent import BrowserAgent


class TestApplyFlowSystem(unittest.IsolatedAsyncioTestCase):

    def setUp(self):
        init_db()
        self.db = SessionLocal()

    def tearDown(self):
        self.db.close()

    def test_01_database_and_models(self):
        profile = self.db.query(UserProfile).first()
        self.assertIsNotNone(profile)
        self.assertEqual(profile.full_name, "Alex Morgan")

        jobs = self.db.query(JobListing).all()
        self.assertGreaterEqual(len(jobs), 5)
        print(f"[PASS] DB initialized with {len(jobs)} jobs and profile: {profile.full_name}")

    def test_02_customizer_and_scoring(self):
        profile = self.db.query(UserProfile).first().to_dict()
        score, skills, reasons = CustomizerAgent.calculate_match(
            profile=profile,
            job_title="Senior AI Platform Engineer",
            company="OpenAI",
            jd_text="Looking for a Python FastAPI engineer with React, AWS, Docker and LLM experience."
        )
        self.assertGreaterEqual(score, 70)
        self.assertIn("Python", skills)
        print(f"[PASS] Match Score calculated: {score}% with extracted skills: {skills}")

        cover_letter = CustomizerAgent.generate_cover_letter(profile, {"title": "Senior AI Engineer", "company": "OpenAI"})
        self.assertIn("OpenAI", cover_letter)
        self.assertIn("Alex Morgan", cover_letter)
        print("[PASS] Tailored Cover Letter generated successfully.")

    def test_03_pdf_resume_generation(self):
        profile = self.db.query(UserProfile).first().to_dict()
        job = {"title": "Staff Backend Engineer", "company": "Stripe", "required_skills": ["Python", "PostgreSQL"]}
        pdf_path = os.path.join(DB_DIR, "resumes", "test_resume.pdf")
        
        out = generate_tailored_pdf_resume(profile, job, pdf_path)
        self.assertTrue(os.path.exists(out))
        self.assertGreater(os.path.getsize(out), 1000)
        print(f"[PASS] Tailored ATS Resume PDF generated ({os.path.getsize(out)} bytes): {out}")

    def test_04_email_classifier_and_sync(self):
        subject = "Interview Invitation: Senior AI Engineer at Anthropic"
        body = "Hi Alex, we'd like to invite you to schedule a technical interview on Calendly."
        cat = EmailTrackerAgent.classify_email(subject, body)
        self.assertEqual(cat, "INTERVIEW")

        sync_res = EmailTrackerAgent.simulate_incoming_email(self.db, "anthropic_interview")
        self.assertEqual(sync_res["classification"], "INTERVIEW")
        print(f"[PASS] Email classified as {cat} and synced with DB.")

    async def test_05_browser_agent_local_mock(self):
        profile = self.db.query(UserProfile).first().to_dict()
        job = {
            "title": "Lead Software Engineer",
            "company": "Vercel",
            "platform": "Lever",
            "url": "http://127.0.0.1:8000/demo-application-portal/vercel"
        }
        cover_letter = "Excited to apply to Vercel!"
        qa = {"Why Vercel": "I love Next.js"}
        pdf_path = os.path.join(DB_DIR, "resumes", "test_resume.pdf")
        screenshots_dir = os.path.join(DB_DIR, "screenshots")

        agent = BrowserAgent()
        result = await agent.apply_to_job(
            job=job,
            profile=profile,
            cover_letter=cover_letter,
            custom_answers=qa,
            resume_pdf_path=pdf_path,
            screenshot_dir=screenshots_dir,
            dry_run=True
        )
        self.assertTrue(result.get("success"))
        print(f"[PASS] Browser Agent execution succeeded. Screenshot proof: {result.get('screenshot_path')}")

    async def test_06_live_job_scout(self):
        from backend.agent.scout_agent import JobScoutAgent
        jobs = await JobScoutAgent.search_live_jobs("python", limit=3)
        self.assertGreaterEqual(len(jobs), 1)
        ingested = JobScoutAgent.ingest_scouted_job(self.db, jobs[0])
        self.assertIsNotNone(ingested.id)
        print(f"[PASS] Live Job Scout discovered {len(jobs)} positions. Ingested: {ingested.title} at {ingested.company}")

    def test_07_resume_parser_and_remote_filter(self):
        from backend.agent.resume_parser import ResumeParser
        from backend.agent.scout_agent import JobScoutAgent

        sample_resume = """
        Jane Doe
        Lead AI & Distributed Systems Engineer
        jane.doe.remote@gmail.com | (555) 123-4567 | San Francisco, CA
        https://linkedin.com/in/janedoeremote | https://github.com/janedoeremote

        Summary:
        Senior Full Stack Engineer with 7+ years of experience building Python, FastAPI, TypeScript, React, Docker, and AWS solutions.

        Experience:
        Lead Backend Engineer at CloudScale
        - Architected Python microservices handling 20M daily events with Redis and PostgreSQL.
        """

        parsed = ResumeParser.parse_resume_text(sample_resume)
        self.assertEqual(parsed["full_name"], "Jane Doe")
        self.assertEqual(parsed["email"], "jane.doe.remote@gmail.com")
        self.assertIn("Python", parsed["skills"])
        self.assertIn("FastAPI", parsed["skills"])
        print(f"[PASS] Master Resume Parser extracted candidate: {parsed['full_name']} with skills: {parsed['skills']}")

        # Remote check
        is_remote = JobScoutAgent.is_remote_job("Remote (US)", "Senior Engineer", "100% remote asynchronous role")
        self.assertTrue(is_remote)
        is_onsite = JobScoutAgent.is_remote_job("New York, NY", "Engineer", "On-site only 5 days per week")
        self.assertFalse(is_onsite)
        print("[PASS] Strict Remote-Only job filter verified.")

    async def test_08_linkedin_agent_search_and_apply(self):
        from backend.agent.linkedin_agent import LinkedInAgent
        profile = self.db.query(UserProfile).first().to_dict()
        settings = {"linkedin_li_at_cookie": "test_cookie"}

        # 1. Test LinkedIn Remote Job Scout
        jobs = await LinkedInAgent.search_remote_jobs(
            keywords="Python AI",
            settings=settings,
            profile=profile,
            limit=3,
            easy_apply_only=True
        )
        self.assertGreaterEqual(len(jobs), 1)
        self.assertTrue(jobs[0].get("easy_apply"))
        print(f"[PASS] LinkedIn Remote Scout discovered {len(jobs)} positions: {jobs[0]['title']} at {jobs[0]['company']}")

        # 2. Test LinkedIn Easy Apply Playwright Engine
        pdf_path = os.path.join(DB_DIR, "resumes", "test_resume.pdf")
        screenshots_dir = os.path.join(DB_DIR, "screenshots")
        result = await LinkedInAgent.execute_easy_apply(
            job=jobs[0],
            profile=profile,
            resume_pdf_path=pdf_path,
            settings=settings,
            screenshot_dir=screenshots_dir,
            dry_run=True
        )
        if not result.get("success"):
            print(f"[FAIL DEBUG] Easy Apply returned: {result}")
        self.assertTrue(result.get("success"), msg=f"Easy Apply failed with: {result}")
        print(f"[PASS] LinkedIn Easy Apply workflow verified. Proof screenshot: {result.get('screenshot_path')}")


if __name__ == "__main__":
    unittest.main()
