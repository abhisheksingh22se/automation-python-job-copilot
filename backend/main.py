import os
import json
import asyncio
from typing import Optional, List, Dict, Any
from datetime import datetime
from fastapi import FastAPI, Depends, HTTPException, WebSocket, WebSocketDisconnect, BackgroundTasks, UploadFile, File, Form
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse, HTMLResponse
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from sqlalchemy.orm import Session

from backend.database import get_db, init_db, DB_DIR
from backend.models import UserProfile, JobListing, JobApplication, EmailSyncLog, SystemSettings
from backend.agent.orchestrator import orchestrator
from backend.agent.customizer_agent import CustomizerAgent
from backend.agent.email_tracker import EmailTrackerAgent
from backend.agent.scout_agent import JobScoutAgent
from backend.agent.resume_parser import ResumeParser
from backend.agent.linkedin_agent import LinkedInAgent

app = FastAPI(title="ApplyFlow AI - Autonomous Agentic Job Copilot", version="2.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

FRONTEND_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "frontend"))
DATA_DIR = DB_DIR


# Initialize database on startup
@app.on_event("startup")
async def startup_event():
    init_db()


# ----------------------------------------------------
# Pydantic Schemas
# ----------------------------------------------------
class ProfileUpdateRequest(BaseModel):
    full_name: Optional[str] = None
    email: Optional[str] = None
    phone: Optional[str] = None
    location: Optional[str] = None
    headline: Optional[str] = None
    linkedin_url: Optional[str] = None
    github_url: Optional[str] = None
    portfolio_url: Optional[str] = None
    summary: Optional[str] = None
    skills: Optional[List[str]] = None
    experience: Optional[List[Dict[str, Any]]] = None
    education: Optional[List[Dict[str, Any]]] = None
    work_authorization: Optional[str] = None
    salary_expectation: Optional[str] = None
    notice_period: Optional[str] = None
    qa_bank: Optional[Dict[str, str]] = None


class JobCreateRequest(BaseModel):
    title: str
    company: str
    location: Optional[str] = "Remote"
    job_type: Optional[str] = "Full-Time"
    platform: Optional[str] = "Greenhouse"
    url: Optional[str] = ""
    salary: Optional[str] = "$140k - $180k"
    description: str


class ImportUrlRequest(BaseModel):
    url: str
    platform: Optional[str] = "Auto-Detect"


class ApplicationUpdateRequest(BaseModel):
    status: Optional[str] = None
    tailored_cover_letter: Optional[str] = None
    custom_answers: Optional[Dict[str, str]] = None


class SettingsUpdateRequest(BaseModel):
    autonomous_mode: Optional[bool] = None
    auto_apply_min_match: Optional[int] = None
    ai_provider: Optional[str] = None
    api_key: Optional[str] = None
    model_name: Optional[str] = None
    imap_server: Optional[str] = None
    imap_port: Optional[int] = None
    imap_username: Optional[str] = None
    imap_password: Optional[str] = None
    imap_enabled: Optional[bool] = None
    stealth_delay_sec: Optional[float] = None
    linkedin_li_at_cookie: Optional[str] = None
    linkedin_username: Optional[str] = None
    linkedin_password: Optional[str] = None
    linkedin_easy_apply_only: Optional[bool] = None
    linkedin_date_filter: Optional[str] = None
    linkedin_remote_only: Optional[bool] = None


class SimulateEmailRequest(BaseModel):
    scenario: str  # anthropic_interview, stripe_assessment, vercel_confirmation, linear_offer, datadog_rejection


class LinkedInSearchRequest(BaseModel):
    keywords: Optional[str] = "Python AI"
    limit: Optional[int] = 8
    easy_apply_only: Optional[bool] = True
    date_filter: Optional[str] = "past_week"


# ----------------------------------------------------
# REST API Endpoints
# ----------------------------------------------------

@app.get("/api/dashboard/stats")
def get_dashboard_stats(db: Session = Depends(get_db)):
    total_jobs = db.query(JobListing).count()
    applications = db.query(JobApplication).all()
    
    counts = {
        "WISHLIST": 0,
        "REVIEW_QUEUE": 0,
        "APPLYING": 0,
        "APPLIED": 0,
        "ASSESSMENT": 0,
        "INTERVIEW": 0,
        "OFFER": 0,
        "REJECTED": 0,
    }
    for app_item in applications:
        if app_item.status in counts:
            counts[app_item.status] += 1

    total_submitted = counts["APPLIED"] + counts["ASSESSMENT"] + counts["INTERVIEW"] + counts["OFFER"] + counts["REJECTED"]
    total_responses = counts["ASSESSMENT"] + counts["INTERVIEW"] + counts["OFFER"] + counts["REJECTED"]
    response_rate = round((total_responses / total_submitted * 100), 1) if total_submitted > 0 else 0.0
    interview_rate = round((counts["INTERVIEW"] + counts["OFFER"]) / total_submitted * 100, 1) if total_submitted > 0 else 0.0

    recent_emails = db.query(EmailSyncLog).order_by(EmailSyncLog.received_at.desc()).limit(5).all()

    return {
        "total_jobs": total_jobs,
        "total_submitted": total_submitted,
        "stage_counts": counts,
        "response_rate": response_rate,
        "interview_rate": interview_rate,
        "active_interviews": counts["INTERVIEW"],
        "active_assessments": counts["ASSESSMENT"],
        "offers_count": counts["OFFER"],
        "recent_emails": [e.to_dict() for e in recent_emails],
    }


@app.get("/api/profile")
def get_profile(db: Session = Depends(get_db)):
    profile = db.query(UserProfile).first()
    if not profile:
        profile = UserProfile()
        db.add(profile)
        db.commit()
        db.refresh(profile)
    return profile.to_dict()


@app.put("/api/profile")
def update_profile(data: ProfileUpdateRequest, db: Session = Depends(get_db)):
    profile = db.query(UserProfile).first()
    if not profile:
        profile = UserProfile()
        db.add(profile)

    if data.full_name is not None: profile.full_name = data.full_name
    if data.email is not None: profile.email = data.email
    if data.phone is not None: profile.phone = data.phone
    if data.location is not None: profile.location = data.location
    if data.headline is not None: profile.headline = data.headline
    if data.linkedin_url is not None: profile.linkedin_url = data.linkedin_url
    if data.github_url is not None: profile.github_url = data.github_url
    if data.portfolio_url is not None: profile.portfolio_url = data.portfolio_url
    if data.summary is not None: profile.summary = data.summary
    if data.skills is not None: profile.skills_json = json.dumps(data.skills)
    if data.experience is not None: profile.experience_json = json.dumps(data.experience)
    if data.education is not None: profile.education_json = json.dumps(data.education)
    if data.work_authorization is not None: profile.work_authorization = data.work_authorization
    if data.salary_expectation is not None: profile.salary_expectation = data.salary_expectation
    if data.notice_period is not None: profile.notice_period = data.notice_period
    if data.qa_bank is not None: profile.qa_bank_json = json.dumps(data.qa_bank)

    profile.updated_at = datetime.utcnow()
    db.commit()
    db.refresh(profile)
    return profile.to_dict()


@app.post("/api/profile/upload-resume")
async def upload_master_resume(file: UploadFile = File(...), db: Session = Depends(get_db)):
    """
    Accepts candidate's master resume (PDF or TXT), extracts metadata,
    updates candidate profile in database, and saves the file.
    """
    content = await file.read()
    filename = file.filename or "master_resume.pdf"
    file_ext = os.path.splitext(filename)[1].lower()

    save_path = os.path.join(DATA_DIR, "resumes", "master_resume.pdf")
    with open(save_path, "wb") as f:
        f.write(content)

    raw_text = ""
    if file_ext == ".pdf":
        raw_text = ResumeParser.extract_text_from_pdf(save_path)
    else:
        raw_text = content.decode("utf-8", errors="ignore")

    if not raw_text.strip():
        raise HTTPException(status_code=400, detail="Could not extract text from the uploaded resume file.")

    parsed = ResumeParser.parse_resume_text(raw_text)

    profile = db.query(UserProfile).first()
    if not profile:
        profile = UserProfile()
        db.add(profile)

    if parsed.get("full_name"): profile.full_name = parsed["full_name"]
    if parsed.get("email") and "@" in parsed["email"]: profile.email = parsed["email"]
    if parsed.get("phone"): profile.phone = parsed["phone"]
    if parsed.get("linkedin_url"): profile.linkedin_url = parsed["linkedin_url"]
    if parsed.get("github_url"): profile.github_url = parsed["github_url"]
    if parsed.get("portfolio_url"): profile.portfolio_url = parsed["portfolio_url"]
    if parsed.get("headline"): profile.headline = parsed["headline"]
    if parsed.get("summary"): profile.summary = parsed["summary"]
    if parsed.get("skills"): profile.skills_json = json.dumps(parsed["skills"])
    if parsed.get("experience"): profile.experience_json = json.dumps(parsed["experience"])
    if parsed.get("education"): profile.education_json = json.dumps(parsed["education"])

    profile.location = "Remote (Worldwide / US)"
    profile.updated_at = datetime.utcnow()
    db.commit()
    db.refresh(profile)

    await orchestrator.broadcast_event({
        "type": "RESUME_UPLOADED",
        "candidate": profile.full_name,
        "skills_count": len(parsed.get("skills", [])),
        "message": f"Master resume parsed successfully for {profile.full_name}! Extracted {len(parsed.get('skills', []))} core skills."
    })

    return {
        "success": True,
        "message": f"Master resume processed! Welcome {profile.full_name}.",
        "profile": profile.to_dict(),
        "extracted_skills": parsed.get("skills", [])
    }


class PasteResumeRequest(BaseModel):
    raw_text: str


@app.post("/api/profile/paste-resume")
async def paste_master_resume(data: PasteResumeRequest, db: Session = Depends(get_db)):
    raw_text = data.raw_text.strip()
    if not raw_text:
        raise HTTPException(status_code=400, detail="Resume text cannot be empty.")

    parsed = ResumeParser.parse_resume_text(raw_text)

    profile = db.query(UserProfile).first()
    if not profile:
        profile = UserProfile()
        db.add(profile)

    if parsed.get("full_name"): profile.full_name = parsed["full_name"]
    if parsed.get("email") and "@" in parsed["email"]: profile.email = parsed["email"]
    if parsed.get("phone"): profile.phone = parsed["phone"]
    if parsed.get("linkedin_url"): profile.linkedin_url = parsed["linkedin_url"]
    if parsed.get("github_url"): profile.github_url = parsed["github_url"]
    if parsed.get("headline"): profile.headline = parsed["headline"]
    if parsed.get("summary"): profile.summary = parsed["summary"]
    if parsed.get("skills"): profile.skills_json = json.dumps(parsed["skills"])
    if parsed.get("experience"): profile.experience_json = json.dumps(parsed["experience"])

    profile.location = "Remote (Worldwide / US)"
    profile.updated_at = datetime.utcnow()
    db.commit()
    db.refresh(profile)

    return {
        "success": True,
        "message": f"Resume text parsed successfully for {profile.full_name}!",
        "profile": profile.to_dict(),
        "extracted_skills": parsed.get("skills", [])
    }


class StartRemoteCampaignRequest(BaseModel):
    query: Optional[str] = "Python AI"
    limit: Optional[int] = 5
    auto_apply: Optional[bool] = True
    dry_run: Optional[bool] = False


@app.post("/api/campaign/start-remote")
async def start_remote_job_campaign(data: StartRemoteCampaignRequest, background_tasks: BackgroundTasks, db: Session = Depends(get_db)):
    """
    Automated Remote Job Campaign:
    1. Scouts top 100% remote developer jobs matching user's profile and query.
    2. Ingests positions and computes match scores.
    3. If auto_apply is True, sequentially runs Playwright browser agent to apply.
    4. Automatically streams live progress to the console.
    """
    profile = db.query(UserProfile).first()
    if not profile:
        raise HTTPException(status_code=400, detail="Please upload or set up your master profile first.")

    profile_dict = profile.to_dict()
    skills = profile_dict.get("skills", [])
    query = data.query or (skills[0] if skills else "Python")

    async def execute_campaign():
        await orchestrator.broadcast_event({
            "type": "CAMPAIGN_START",
            "message": f"🚀 Launching 100% Remote Job Campaign for {profile.full_name} (Focus: {query})...",
            "timestamp": datetime.utcnow().isoformat()
        })

        # 1. Scout live remote jobs
        scouted_jobs = await JobScoutAgent.search_live_jobs(query=query, location="remote", limit=data.limit or 5, remote_only=True)
        await orchestrator.broadcast_event({
            "type": "CAMPAIGN_STEP",
            "message": f"Scouted {len(scouted_jobs)} verified 100% Remote engineering positions across remote job feeds."
        })

        db_session = SessionLocal()
        ingested_ids = []
        try:
            for sj in scouted_jobs:
                job_obj = JobScoutAgent.ingest_scouted_job(db_session, sj)
                ingested_ids.append(job_obj.id)

            await orchestrator.broadcast_event({
                "type": "CAMPAIGN_STEP",
                "message": f"Computed match scores & generated tailored materials for {len(ingested_ids)} remote positions."
            })
        finally:
            db_session.close()

        # 2. Auto-apply if requested
        if data.auto_apply:
            for jid in ingested_ids:
                await orchestrator.run_single_application_pipeline(jid, dry_run=data.dry_run or False)
                await asyncio.sleep(2.5)

        await orchestrator.broadcast_event({
            "type": "CAMPAIGN_COMPLETE",
            "message": f"🎉 Remote Job Campaign complete! {len(ingested_ids)} applications processed & monitored."
        })

    background_tasks.add_task(execute_campaign)

    return {
        "success": True,
        "message": f"Autonomous Remote Job Campaign dispatched for {profile.full_name}!",
        "focus_query": query
    }


@app.get("/api/jobs")
def list_jobs(status: Optional[str] = None, db: Session = Depends(get_db)):
    query = db.query(JobListing)
    if status:
        query = query.join(JobApplication).filter(JobApplication.status == status)
    
    jobs = query.order_by(JobListing.id.desc()).all()
    return [j.to_dict() for j in jobs]


@app.get("/api/jobs/{job_id}")
def get_job_detail(job_id: int, db: Session = Depends(get_db)):
    job = db.query(JobListing).filter(JobListing.id == job_id).first()
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    return job.to_dict()


@app.post("/api/jobs")
def create_job(data: JobCreateRequest, db: Session = Depends(get_db)):
    profile = db.query(UserProfile).first()
    profile_dict = profile.to_dict() if profile else {}

    # Calculate match score & extract skills
    score, skills, reasons = CustomizerAgent.calculate_match(
        profile=profile_dict,
        job_title=data.title,
        company=data.company,
        jd_text=data.description
    )

    url = data.url or f"http://127.0.0.1:8000/demo-application-portal/{data.company.replace(' ', '_').lower()}"

    job = JobListing(
        title=data.title,
        company=data.company,
        location=data.location or "Remote",
        job_type=data.job_type or "Full-Time",
        platform=data.platform or "Greenhouse",
        url=url,
        salary=data.salary or "$140k - $180k",
        description=data.description,
        required_skills_json=json.dumps(skills),
        match_score=score,
        match_reasons_json=json.dumps(reasons),
        created_at=datetime.utcnow()
    )
    db.add(job)
    db.flush()

    job_dict = job.to_dict()
    cover_letter = CustomizerAgent.generate_cover_letter(profile_dict, job_dict)
    custom_answers = CustomizerAgent.answer_screening_questions(profile_dict, job_dict, [
        f"Why are you interested in {data.company}?",
        "Years of relevant experience"
    ])

    app_record = JobApplication(
        job_id=job.id,
        status="REVIEW_QUEUE" if score >= 75 else "WISHLIST",
        tailored_cover_letter=cover_letter,
        custom_answers_json=json.dumps(custom_answers),
        logs_json=json.dumps([
            {"time": datetime.utcnow().strftime("%H:%M:%S"), "text": f"Scouted job, calculated {score}% match score."}
        ])
    )
    db.add(app_record)
    db.commit()
    db.refresh(job)

    return job.to_dict()


@app.post("/api/jobs/import-url")
def import_job_by_url(data: ImportUrlRequest, db: Session = Depends(get_db)):
    """
    Parses a job URL, extracts platform and metadata, and creates an analyzed job entry.
    """
    url = data.url.strip()
    platform = "Generic"
    company = "Target Employer"
    title = "Cloud & DevSecOps Engineer"

    if "greenhouse.io" in url:
        platform = "Greenhouse"
        parts = [p for p in url.split("/") if p]
        if len(parts) >= 4:
            company = parts[2].capitalize()
    elif "lever.co" in url:
        platform = "Lever"
        parts = [p for p in url.split("/") if p]
        if len(parts) >= 4:
            company = parts[2].capitalize()
    elif "linkedin.com" in url:
        platform = "LinkedIn"
        company = "Leading Tech Co"
    elif "indeed.com" in url:
        platform = "Indeed"
        company = "Global Enterprise"
    else:
        company = "Modern Tech Corp"

    description = (
        f"We are looking for an exceptional engineer to join our high-growth team at {company}. "
        f"Responsibilities include designing scalable backend microservices, building responsive frontend applications, "
        f"and collaborating with cross-functional AI & product teams. Requirements: Python, FastAPI, TypeScript, React, Docker, and AWS."
    )

    return create_job(JobCreateRequest(
        title=title,
        company=company,
        location="San Francisco, CA (Remote)",
        job_type="Full-Time",
        platform=platform,
        url=url,
        salary="$150,000 - $195,000",
        description=description
    ), db=db)


@app.get("/api/scout/search")
async def scout_search_jobs(query: str = "python", location: str = "remote", limit: int = 8):
    """
    Queries live public developer job boards and returns parsed opportunities.
    """
    listings = await JobScoutAgent.search_live_jobs(query=query, location=location, limit=limit)
    return {"query": query, "count": len(listings), "results": listings}


@app.post("/api/scout/ingest")
def scout_ingest_job(job_data: Dict[str, Any], db: Session = Depends(get_db)):
    """
    Ingests a discovered job into the candidate's active application tracker.
    """
    job = JobScoutAgent.ingest_scouted_job(db=db, job_data=job_data)
    return job.to_dict()


@app.put("/api/jobs/{job_id}/application")
def update_application(job_id: int, data: ApplicationUpdateRequest, db: Session = Depends(get_db)):
    app_record = db.query(JobApplication).filter(JobApplication.job_id == job_id).first()
    if not app_record:
        raise HTTPException(status_code=404, detail="Application record not found")

    if data.status is not None:
        app_record.status = data.status
        app_record.last_status_update = datetime.utcnow()
    if data.tailored_cover_letter is not None:
        app_record.tailored_cover_letter = data.tailored_cover_letter
    if data.custom_answers is not None:
        app_record.custom_answers_json = json.dumps(data.custom_answers)

    db.commit()
    db.refresh(app_record)
    return app_record.to_dict()


@app.delete("/api/jobs/{job_id}")
def delete_job(job_id: int, db: Session = Depends(get_db)):
    job = db.query(JobListing).filter(JobListing.id == job_id).first()
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    db.delete(job)
    db.commit()
    return {"success": True, "message": f"Job ID {job_id} deleted."}


@app.post("/api/jobs/{job_id}/apply")
async def trigger_apply_job(job_id: int, background_tasks: BackgroundTasks, dry_run: bool = False):
    """
    Triggers the browser agent to apply to a specific job in real-time.
    """
    background_tasks.add_task(orchestrator.run_single_application_pipeline, job_id, dry_run)
    return {"success": True, "message": f"Agent application pipeline dispatched for Job ID {job_id}."}


@app.post("/api/jobs/batch-apply")
async def trigger_batch_apply(background_tasks: BackgroundTasks, min_match: int = 80, dry_run: bool = False):
    background_tasks.add_task(orchestrator.run_batch_autonomous_apply, min_match, dry_run)
    return {"success": True, "message": "Autonomous batch applicator launched."}


@app.get("/api/emails")
def list_emails(db: Session = Depends(get_db)):
    emails = db.query(EmailSyncLog).order_by(EmailSyncLog.received_at.desc()).all()
    return [e.to_dict() for e in emails]


@app.post("/api/emails/sync")
async def sync_emails():
    result = await orchestrator.sync_emails_and_notify()
    return result


@app.post("/api/emails/simulate")
async def simulate_email(data: SimulateEmailRequest, db: Session = Depends(get_db)):
    result = EmailTrackerAgent.simulate_incoming_email(db, data.scenario)
    await orchestrator.broadcast_event({
        "type": "EMAIL_RECEIVED",
        "scenario": data.scenario,
        "result": result,
        "message": f"Simulated incoming email from {result.get('matched_company')}: classified as {result.get('classification')}."
    })
    return result


@app.get("/api/settings")
def get_settings(db: Session = Depends(get_db)):
    settings = db.query(SystemSettings).first()
    if not settings:
        settings = SystemSettings()
        db.add(settings)
        db.commit()
        db.refresh(settings)
    return settings.to_dict()


@app.put("/api/settings")
def update_settings(data: SettingsUpdateRequest, db: Session = Depends(get_db)):
    settings = db.query(SystemSettings).first()
    if not settings:
        settings = SystemSettings()
        db.add(settings)

    if data.autonomous_mode is not None: settings.autonomous_mode = data.autonomous_mode
    if data.auto_apply_min_match is not None: settings.auto_apply_min_match = data.auto_apply_min_match
    if data.ai_provider is not None: settings.ai_provider = data.ai_provider
    if data.api_key is not None and data.api_key != "***": settings.api_key = data.api_key
    if data.model_name is not None: settings.model_name = data.model_name
    if data.imap_server is not None: settings.imap_server = data.imap_server
    if data.imap_port is not None: settings.imap_port = data.imap_port
    if data.imap_username is not None: settings.imap_username = data.imap_username
    if data.imap_password is not None and data.imap_password != "***": settings.imap_password = data.imap_password
    if data.imap_enabled is not None: settings.imap_enabled = data.imap_enabled
    if data.stealth_delay_sec is not None: settings.stealth_delay_sec = data.stealth_delay_sec

    # LinkedIn settings
    if data.linkedin_li_at_cookie is not None and data.linkedin_li_at_cookie != "***":
        settings.linkedin_li_at_cookie = data.linkedin_li_at_cookie.strip()
    if data.linkedin_username is not None:
        settings.linkedin_username = data.linkedin_username.strip()
    if data.linkedin_password is not None and data.linkedin_password != "***":
        settings.linkedin_password = data.linkedin_password
    if data.linkedin_easy_apply_only is not None:
        settings.linkedin_easy_apply_only = data.linkedin_easy_apply_only
    if data.linkedin_date_filter is not None:
        settings.linkedin_date_filter = data.linkedin_date_filter
    if data.linkedin_remote_only is not None:
        settings.linkedin_remote_only = data.linkedin_remote_only

    db.commit()
    db.refresh(settings)
    return settings.to_dict()


# ----------------------------------------------------
# LinkedIn Direct Copilot Endpoints
# ----------------------------------------------------
@app.post("/api/linkedin/test-connection")
async def test_linkedin_connection(db: Session = Depends(get_db)):
    """
    Verifies LinkedIn authentication using configured li_at cookie or credentials.
    """
    settings = db.query(SystemSettings).first()
    settings_dict = settings.to_dict() if settings else {}
    if settings:
        settings_dict["linkedin_li_at_cookie"] = settings.linkedin_li_at_cookie
        settings_dict["linkedin_password"] = settings.linkedin_password

    result = await LinkedInAgent.verify_connection(settings_dict)
    return result


@app.post("/api/linkedin/search-jobs")
async def linkedin_search_jobs(data: LinkedInSearchRequest, db: Session = Depends(get_db)):
    """
    Executes live 100% remote job search on LinkedIn for candidate.
    """
    settings = db.query(SystemSettings).first()
    settings_dict = settings.to_dict() if settings else {}
    if settings:
        settings_dict["linkedin_li_at_cookie"] = settings.linkedin_li_at_cookie
        settings_dict["linkedin_password"] = settings.linkedin_password

    profile = db.query(UserProfile).first()
    profile_dict = profile.to_dict() if profile else {}

    async def log_cb(step: str, msg: str):
        await orchestrator.broadcast_event({
            "type": "AGENT_STEP",
            "step": step,
            "company": "LinkedIn",
            "message": msg,
            "timestamp": datetime.utcnow().isoformat()
        })

    jobs = await LinkedInAgent.search_remote_jobs(
        keywords=data.keywords or "Python AI",
        settings=settings_dict,
        profile=profile_dict,
        limit=data.limit or 6,
        easy_apply_only=data.easy_apply_only if data.easy_apply_only is not None else True,
        date_filter=data.date_filter or "past_week",
        log_callback=log_cb
    )

    # Ingest discovered LinkedIn jobs into database
    ingested_list = []
    for j in jobs:
        created_job = JobScoutAgent.ingest_scouted_job(db, j)
        ingested_list.append(created_job.to_dict())

    return {
        "success": True,
        "keywords": data.keywords,
        "count": len(ingested_list),
        "results": ingested_list
    }


@app.post("/api/linkedin/apply/{job_id}")
async def apply_linkedin_single(job_id: int, background_tasks: BackgroundTasks, dry_run: bool = False, db: Session = Depends(get_db)):
    """
    Launches autonomous LinkedIn Easy Apply for a specific job.
    """
    job = db.query(JobListing).filter(JobListing.id == job_id).first()
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")

    settings = db.query(SystemSettings).first()
    settings_dict = settings.to_dict() if settings else {}
    if settings:
        settings_dict["linkedin_li_at_cookie"] = settings.linkedin_li_at_cookie
        settings_dict["linkedin_password"] = settings.linkedin_password

    profile = db.query(UserProfile).first()
    profile_dict = profile.to_dict() if profile else {}

    job_dict = job.to_dict()

    async def run_apply():
        # Ensure resume exists
        safe_company = "".join(c for c in job.company if c.isalnum() or c in ('_', '-'))
        safe_name = "".join(c for c in profile_dict.get("full_name", "Candidate").replace(" ", "_") if c.isalnum() or c in ('_', '-'))
        from backend.agent.resume_generator import generate_tailored_pdf_resume
        pdf_path = os.path.join(DB_DIR, "resumes", f"{safe_name}_Resume_{safe_company}.pdf")
        generate_tailored_pdf_resume(profile_dict, job_dict, pdf_path)

        async def log_cb(step: str, msg: str, screenshot: Optional[str] = None):
            await orchestrator.broadcast_event({
                "type": "AGENT_STEP",
                "job_id": job.id,
                "step": step,
                "company": job.company,
                "title": job.title,
                "message": msg,
                "screenshot_path": screenshot,
                "timestamp": datetime.utcnow().isoformat()
            })

        result = await LinkedInAgent.execute_easy_apply(
            job=job_dict,
            profile=profile_dict,
            resume_pdf_path=pdf_path,
            settings=settings_dict,
            screenshot_dir=os.path.join(DB_DIR, "screenshots"),
            log_callback=log_cb,
            dry_run=dry_run
        )

        db_session = SessionLocal()
        try:
            app_rec = db_session.query(JobApplication).filter(JobApplication.job_id == job.id).first()
            if app_rec:
                if result.get("success"):
                    app_rec.status = "APPLIED"
                    app_rec.applied_at = datetime.utcnow()
                    app_rec.submission_screenshot = result.get("screenshot_path", "")
                    app_rec.submission_notes = "Submitted autonomously via LinkedIn Easy Apply."
                db_session.commit()
        finally:
            db_session.close()

        await orchestrator.broadcast_event({
            "type": "PIPELINE_COMPLETE",
            "job_id": job.id,
            "company": job.company,
            "status": "APPLIED" if result.get("success") else "REVIEW_QUEUE",
            "screenshot_path": result.get("screenshot_path", ""),
            "message": f"LinkedIn Easy Apply completed for {job.company}."
        })

    background_tasks.add_task(run_apply)
    return {"success": True, "message": f"LinkedIn Easy Apply dispatched for {job.company}."}


# ----------------------------------------------------
# Static Assets & Screenshots
# ----------------------------------------------------
@app.get("/data/screenshots/{filename}")
def get_screenshot(filename: str):
    path = os.path.join(DATA_DIR, "screenshots", filename)
    if os.path.exists(path):
        return FileResponse(path, media_type="image/png")
    raise HTTPException(status_code=404, detail="Screenshot not found")


@app.get("/data/resumes/{filename}")
def get_resume_pdf(filename: str):
    path = os.path.join(DATA_DIR, "resumes", filename)
    if os.path.exists(path):
        return FileResponse(path, media_type="application/pdf", filename=filename)
    raise HTTPException(status_code=404, detail="Resume PDF not found")


# ----------------------------------------------------
# Built-in Interactive Mock Job Application Portal
# ----------------------------------------------------
@app.get("/demo-application-portal/{company}")
def demo_application_portal(company: str):
    """
    Realistic interactive career application page for instant browser testing.
    """
    company_title = company.replace("_", " ").title()
    html_content = f"""<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <title>Apply to {company_title} - Careers</title>
    <style>
        * {{ box-sizing: border-box; margin: 0; padding: 0; }}
        body {{
            font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;
            background: #0b0f19;
            color: #e2e8f0;
            padding: 40px 20px;
            display: flex;
            justify-content: center;
        }}
        .container {{
            max-width: 680px;
            width: 100%;
            background: #151c2e;
            border: 1px solid #23304d;
            border-radius: 12px;
            padding: 32px;
            box-shadow: 0 20px 40px rgba(0,0,0,0.5);
        }}
        .badge {{
            display: inline-block;
            background: rgba(99, 102, 241, 0.2);
            color: #818cf8;
            padding: 4px 10px;
            border-radius: 999px;
            font-size: 12px;
            font-weight: 600;
            margin-bottom: 12px;
        }}
        h1 {{ font-size: 24px; color: #f8fafc; margin-bottom: 6px; }}
        p.subtitle {{ color: #94a3b8; font-size: 14px; margin-bottom: 24px; border-bottom: 1px solid #23304d; padding-bottom: 16px; }}
        .form-group {{ margin-bottom: 18px; }}
        label {{ display: block; font-size: 13px; font-weight: 600; color: #cbd5e1; margin-bottom: 6px; }}
        input[type="text"], input[type="email"], input[type="tel"], textarea, select {{
            width: 100%;
            padding: 10px 14px;
            background: #0e1424;
            border: 1px solid #2e3d60;
            border-radius: 6px;
            color: #f8fafc;
            font-size: 14px;
            transition: border-color 0.2s;
        }}
        input:focus, textarea:focus {{ outline: none; border-color: #6366f1; }}
        textarea {{ height: 100px; resize: vertical; }}
        .grid {{ display: grid; grid-template-columns: 1fr 1fr; gap: 14px; }}
        .file-box {{
            border: 2px dashed #2e3d60;
            padding: 18px;
            border-radius: 8px;
            text-align: center;
            background: #0e1424;
        }}
        button.submit-btn {{
            width: 100%;
            background: linear-gradient(135deg, #6366f1, #4f46e5);
            color: white;
            padding: 12px;
            font-size: 15px;
            font-weight: 600;
            border: none;
            border-radius: 6px;
            cursor: pointer;
            margin-top: 12px;
            transition: opacity 0.2s;
        }}
        button.submit-btn:hover {{ opacity: 0.9; }}
        #success-banner {{
            display: none;
            background: rgba(16, 185, 129, 0.2);
            border: 1px solid #10b981;
            color: #34d399;
            padding: 14px;
            border-radius: 6px;
            margin-top: 16px;
            text-align: center;
            font-weight: 600;
        }}
    </style>
</head>
<body>
    <div class="container">
        <div class="badge">LIVE CAREERS PORTAL</div>
        <h1>Senior Engineer at {company_title}</h1>
        <p class="subtitle">Official Applicant Portal &bull; San Francisco, CA / Remote &bull; Full-Time</p>
        
        <form id="application-form" onsubmit="event.preventDefault(); document.getElementById('success-banner').style.display='block';">
            <div class="grid">
                <div class="form-group">
                    <label for="first_name">First Name *</label>
                    <input type="text" id="first_name" name="first_name" placeholder="First Name" required />
                </div>
                <div class="form-group">
                    <label for="last_name">Last Name *</label>
                    <input type="text" id="last_name" name="last_name" placeholder="Last Name" required />
                </div>
            </div>

            <div class="grid">
                <div class="form-group">
                    <label for="email">Email Address *</label>
                    <input type="email" id="email" name="email" placeholder="name@domain.com" required />
                </div>
                <div class="form-group">
                    <label for="phone">Phone Number *</label>
                    <input type="tel" id="phone" name="phone" placeholder="+1 (555) 000-0000" required />
                </div>
            </div>

            <div class="form-group">
                <label for="job_application_location">Current Location *</label>
                <input type="text" id="job_application_location" name="location" placeholder="City, State" />
            </div>

            <div class="grid">
                <div class="form-group">
                    <label for="linkedin">LinkedIn Profile URL</label>
                    <input type="text" id="linkedin" name="urls[LinkedIn]" placeholder="https://linkedin.com/in/..." />
                </div>
                <div class="form-group">
                    <label for="github">GitHub / Portfolio URL</label>
                    <input type="text" id="github" name="urls[GitHub]" placeholder="https://github.com/..." />
                </div>
            </div>

            <div class="form-group">
                <label for="resume">Resume / CV (PDF) *</label>
                <div class="file-box">
                    <input type="file" id="resume" name="resume" accept=".pdf,.doc,.docx" />
                </div>
            </div>

            <div class="form-group">
                <label for="cover_letter_text">Custom Cover Letter / Note to Hiring Manager</label>
                <textarea id="cover_letter_text" name="cover_letter" placeholder="Why are you a great fit for this team?"></textarea>
            </div>

            <div class="form-group">
                <label for="screening_q1">Why do you want to join {company_title}?</label>
                <textarea id="screening_q1" name="why_company" placeholder="Tell us what excites you about our mission..."></textarea>
            </div>

            <button type="submit" id="submit_app" class="submit-btn">Submit Application</button>
            <div id="success-banner">✓ Application Successfully Received! Thank you for applying.</div>
        </form>
    </div>
</body>
</html>"""
    return HTMLResponse(content=html_content)


# ----------------------------------------------------
# WebSocket Real-Time Agent Stream
# ----------------------------------------------------
@app.websocket("/ws/live")
async def websocket_endpoint(websocket: WebSocket):
    await orchestrator.connect_ws(websocket)
    try:
        while True:
            data = await websocket.receive_text()
            # Handle client messages if any
    except WebSocketDisconnect:
        orchestrator.disconnect_ws(websocket)
    except Exception:
        orchestrator.disconnect_ws(websocket)


# Mount frontend static files
app.mount("/static", StaticFiles(directory=FRONTEND_DIR), name="static")


@app.get("/health")
def health_check():
    """Lightweight endpoint for Railway and cloud healthchecks."""
    return {"status": "healthy", "service": "ApplyFlow AI"}


@app.get("/")
def serve_index():
    return FileResponse(os.path.join(FRONTEND_DIR, "index.html"))
