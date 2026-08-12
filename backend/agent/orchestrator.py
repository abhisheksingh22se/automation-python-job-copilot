import os
import json
import asyncio
from datetime import datetime
from typing import List, Dict, Any, Optional
from fastapi import WebSocket
from backend.database import SessionLocal, DB_DIR
from backend.models import JobListing, JobApplication, UserProfile
from backend.agent.customizer_agent import CustomizerAgent
from backend.agent.browser_agent import BrowserAgent
from backend.agent.resume_generator import generate_tailored_pdf_resume
from backend.agent.email_tracker import EmailTrackerAgent


class AgentOrchestrator:
    """
    Central orchestrator managing multi-agent workflows, WebSocket live event streaming,
    batch autonomous applications, and background inbox monitoring.
    """

    def __init__(self):
        self.active_websockets: List[WebSocket] = []
        self.is_running_batch: bool = False
        self.browser_agent = BrowserAgent(stealth_delay=1.2)
        self.screenshots_dir = os.path.join(DB_DIR, "screenshots")
        self.resumes_dir = os.path.join(DB_DIR, "resumes")
        os.makedirs(self.screenshots_dir, exist_ok=True)
        os.makedirs(self.resumes_dir, exist_ok=True)

    async def connect_ws(self, websocket: WebSocket):
        await websocket.accept()
        self.active_websockets.append(websocket)
        await self.broadcast_event({
            "type": "SYSTEM_INFO",
            "message": "ApplyFlow Agent Core connected. Live monitoring active.",
            "timestamp": datetime.utcnow().isoformat()
        })

    def disconnect_ws(self, websocket: WebSocket):
        if websocket in self.active_websockets:
            self.active_websockets.remove(websocket)

    async def broadcast_event(self, event_data: Dict[str, Any]):
        """Broadcasts structured event to all active WebSocket clients."""
        disconnected = []
        for ws in self.active_websockets:
            try:
                await ws.send_text(json.dumps(event_data))
            except Exception:
                disconnected.append(ws)
        for dead_ws in disconnected:
            if dead_ws in self.active_websockets:
                self.active_websockets.remove(dead_ws)

    async def run_single_application_pipeline(self, job_id: int, dry_run: bool = False) -> Dict[str, Any]:
        """
        Runs the full end-to-end agentic application pipeline for a single job:
        1. Parse & Match Analysis
        2. Generate Tailored Resume PDF
        3. Generate Tailored Cover Letter & Screening Q&A
        4. Playwright Stealth Browser Execution
        5. Proof Screenshot Capture & Database Sync
        """
        db = SessionLocal()
        try:
            job = db.query(JobListing).filter(JobListing.id == job_id).first()
            if not job:
                return {"success": False, "error": f"Job ID {job_id} not found."}

            profile = db.query(UserProfile).first()
            profile_dict = profile.to_dict() if profile else {}

            app = db.query(JobApplication).filter(JobApplication.job_id == job_id).first()
            if not app:
                app = JobApplication(job_id=job.id, status="REVIEW_QUEUE")
                db.add(app)
                db.commit()
                db.refresh(app)

            # Update status to APPLYING
            app.status = "APPLYING"
            app.last_status_update = datetime.utcnow()
            db.commit()

            await self.broadcast_event({
                "type": "AGENT_STEP",
                "job_id": job.id,
                "step": "PIPELINE_START",
                "company": job.company,
                "title": job.title,
                "message": f"Starting autonomous application pipeline for {job.title} at {job.company}...",
                "timestamp": datetime.utcnow().isoformat()
            })

            # 1. Customization Phase
            job_dict = job.to_dict()
            if not app.tailored_cover_letter:
                app.tailored_cover_letter = CustomizerAgent.generate_cover_letter(profile_dict, job_dict)
                await self.broadcast_event({
                    "type": "AGENT_STEP",
                    "job_id": job.id,
                    "step": "CUSTOMIZE_LETTER",
                    "company": job.company,
                    "message": "Generated tailored role-specific cover letter.",
                    "timestamp": datetime.utcnow().isoformat()
                })

            # 2. Screening Q&A
            custom_answers = json.loads(app.custom_answers_json or "{}")
            if not custom_answers:
                questions = [
                    f"Why are you interested in joining {job.company}?",
                    "How many years of relevant experience do you have?",
                    "Do you require work authorization sponsorship?",
                    "What is your expected compensation range?",
                    "What is your earliest available start date?"
                ]
                custom_answers = CustomizerAgent.answer_screening_questions(profile_dict, job_dict, questions)
                app.custom_answers_json = json.dumps(custom_answers)

            # 3. Dynamic Tailored PDF Resume Generation
            safe_company = "".join(c for c in job.company if c.isalnum() or c in ('_', '-'))
            safe_name = "".join(c for c in profile_dict.get("full_name", "Candidate").replace(" ", "_") if c.isalnum() or c in ('_', '-'))
            pdf_filename = f"{safe_name}_Resume_{safe_company}.pdf"
            pdf_path = os.path.join(self.resumes_dir, pdf_filename)
            generate_tailored_pdf_resume(profile_dict, job_dict, pdf_path)
            app.tailored_resume_path = pdf_path

            await self.broadcast_event({
                "type": "AGENT_STEP",
                "job_id": job.id,
                "step": "GENERATE_PDF",
                "company": job.company,
                "message": f"Compiled ATS-optimized PDF resume: {pdf_filename}",
                "timestamp": datetime.utcnow().isoformat()
            })

            db.commit()

            # 4. Browser Automation Execution
            async def browser_log_callback(step: str, msg: str, screenshot_url: Optional[str] = None):
                logs = json.loads(app.logs_json or "[]")
                logs.append({"time": datetime.utcnow().strftime("%H:%M:%S"), "step": step, "text": msg})
                app.logs_json = json.dumps(logs)
                db.commit()

                await self.broadcast_event({
                    "type": "AGENT_STEP",
                    "job_id": job.id,
                    "step": step,
                    "company": job.company,
                    "title": job.title,
                    "message": msg,
                    "screenshot_path": screenshot_url,
                    "timestamp": datetime.utcnow().isoformat()
                })

            result = await self.browser_agent.apply_to_job(
                job=job_dict,
                profile=profile_dict,
                cover_letter=app.tailored_cover_letter,
                custom_answers=custom_answers,
                resume_pdf_path=pdf_path,
                screenshot_dir=self.screenshots_dir,
                log_callback=browser_log_callback,
                dry_run=dry_run
            )

            # 5. Finalize Application Record
            if result.get("success"):
                app.status = "APPLIED"
                app.applied_at = datetime.utcnow()
                app.last_status_update = datetime.utcnow()
                app.submission_screenshot = result.get("screenshot_path", "")
                app.submission_notes = result.get("notes", "Submitted via ApplyFlow Agent.")
            else:
                app.status = "REVIEW_QUEUE"
                app.submission_notes = f"Submission error: {result.get('error')}"

            db.commit()

            await self.broadcast_event({
                "type": "PIPELINE_COMPLETE",
                "job_id": job.id,
                "status": app.status,
                "company": job.company,
                "title": job.title,
                "screenshot_path": app.submission_screenshot,
                "message": f"Pipeline finished. Application status: {app.status}",
                "timestamp": datetime.utcnow().isoformat()
            })

            return result

        finally:
            db.close()

    async def run_batch_autonomous_apply(self, min_match_score: int = 80, dry_run: bool = False):
        """
        Iterates over eligible jobs in REVIEW_QUEUE / WISHLIST with match_score >= min_match_score
        and submits applications autonomously.
        """
        if self.is_running_batch:
            return {"status": "already_running"}

        self.is_running_batch = True
        db = SessionLocal()
        try:
            eligible_jobs = db.query(JobListing).join(JobApplication).filter(
                JobApplication.status.in_(["REVIEW_QUEUE", "WISHLIST"]),
                JobListing.match_score >= min_match_score
            ).all()

            await self.broadcast_event({
                "type": "BATCH_START",
                "count": len(eligible_jobs),
                "min_match_score": min_match_score,
                "message": f"Autonomous batch runner initiated. {len(eligible_jobs)} jobs queued for application."
            })

            for job in eligible_jobs:
                await self.run_single_application_pipeline(job.id, dry_run=dry_run)
                # Stealth human delay between submissions
                await asyncio.sleep(3.0)

            await self.broadcast_event({
                "type": "BATCH_COMPLETE",
                "message": f"Autonomous batch apply complete. Processed {len(eligible_jobs)} jobs."
            })

        finally:
            self.is_running_batch = False
            db.close()

    async def sync_emails_and_notify(self) -> Dict[str, Any]:
        """Runs email sync and broadcasts real-time updates if any status changed."""
        db = SessionLocal()
        try:
            result = EmailTrackerAgent.sync_live_imap(db)
            await self.broadcast_event({
                "type": "EMAIL_SYNC_COMPLETE",
                "data": result,
                "message": result.get("message", "Email sync finished.")
            })
            return result
        finally:
            db.close()


# Global singleton instance
orchestrator = AgentOrchestrator()
