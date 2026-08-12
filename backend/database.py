import os
import json
from datetime import datetime, timedelta
from dotenv import load_dotenv
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, Session
from backend.models import Base, UserProfile, JobListing, JobApplication, EmailSyncLog, SystemSettings

DB_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "data"))
os.makedirs(DB_DIR, exist_ok=True)
os.makedirs(os.path.join(DB_DIR, "resumes"), exist_ok=True)
os.makedirs(os.path.join(DB_DIR, "screenshots"), exist_ok=True)

load_dotenv(os.path.join(DB_DIR, "..", ".env"))

DB_PATH = os.path.join(DB_DIR, "applyflow.db")
DATABASE_URL = f"sqlite:///{DB_PATH}"

engine = create_engine(
    DATABASE_URL,
    connect_args={"check_same_thread": False}
)

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def init_db():
    Base.metadata.create_all(bind=engine)
    
    # Auto-migrate newly added columns for SQLite
    with engine.connect() as conn:
        from sqlalchemy import text
        try:
            result = conn.execute(text("PRAGMA table_info(system_settings)"))
            existing_cols = [row[1] for row in result.fetchall()]
            new_cols = {
                "linkedin_li_at_cookie": "TEXT DEFAULT ''",
                "linkedin_username": "VARCHAR(150) DEFAULT ''",
                "linkedin_password": "VARCHAR(200) DEFAULT ''",
                "linkedin_easy_apply_only": "BOOLEAN DEFAULT 1",
                "linkedin_date_filter": "VARCHAR(50) DEFAULT 'past_week'",
                "linkedin_remote_only": "BOOLEAN DEFAULT 1"
            }
            for col, col_def in new_cols.items():
                if col not in existing_cols:
                    conn.execute(text(f"ALTER TABLE system_settings ADD COLUMN {col} {col_def}"))
            conn.commit()
        except Exception as e:
            print(f"Migration notice: {e}")

    db = SessionLocal()
    try:
        # Check if settings exist
        settings = db.query(SystemSettings).first()
        if not settings:
            settings = SystemSettings(
                autonomous_mode=False,
                auto_apply_min_match=80,
                ai_provider="internal_llm",
                imap_server="imap.gmail.com",
                imap_port=993,
                imap_username=os.environ.get("CANDIDATE_EMAIL", "abhisheksingh22se@gmail.com"),
                imap_enabled=True,
                stealth_delay_sec=1.5,
                linkedin_li_at_cookie=os.environ.get("LINKEDIN_LI_AT_COOKIE", ""),
                linkedin_username=os.environ.get("LINKEDIN_EMAIL", ""),
                linkedin_password=os.environ.get("LINKEDIN_PASSWORD", ""),
            )
            db.add(settings)

        # Check if user profile exists
        profile = db.query(UserProfile).first()
        if not profile:
            profile = UserProfile()
            db.add(profile)
            db.flush()

        # Sync profile with environmental variables if provided
        env_name = os.environ.get("CANDIDATE_NAME")
        env_email = os.environ.get("CANDIDATE_EMAIL")
        env_phone = os.environ.get("CANDIDATE_PHONE")
        env_linkedin = os.environ.get("CANDIDATE_LINKEDIN")

        if env_name:
            profile.full_name = env_name
        if env_email:
            profile.email = env_email
        if env_phone:
            profile.phone = env_phone
        if env_linkedin:
            profile.linkedin_url = env_linkedin

        # Clean up any historical "Alex Morgan" references in job listings and applications
        if env_name and env_name != "Alex Morgan":
            listings = db.query(JobListing).all()
            for jl in listings:
                if jl.cover_letter and "Alex Morgan" in jl.cover_letter:
                    jl.cover_letter = jl.cover_letter.replace("Alex Morgan", env_name)
                if jl.custom_answers:
                    new_answers = {}
                    for k, v in jl.custom_answers.items():
                        if isinstance(v, str):
                            new_answers[k] = v.replace("Alex Morgan", env_name)
                        else:
                            new_answers[k] = v
                    jl.custom_answers = new_answers

            applications = db.query(JobApplication).all()
            for ja in applications:
                if ja.cover_letter and "Alex Morgan" in ja.cover_letter:
                    ja.cover_letter = ja.cover_letter.replace("Alex Morgan", env_name)
            db.flush()

        # Seed sample job listings if empty
        if db.query(JobListing).count() == 0:
            sample_jobs = [
                {
                    "title": "Senior AI / Full Stack Engineer",
                    "company": "Anthropic AI",
                    "location": "San Francisco, CA (Hybrid / Remote)",
                    "job_type": "Full-Time",
                    "platform": "Greenhouse",
                    "url": "https://boards.greenhouse.io/anthropic/jobs/5298102",
                    "salary": "$175,000 - $225,000",
                    "description": (
                        "We are seeking a Senior Full Stack Engineer to build reliable, high-performance web interfaces "
                        "and backend services that power next-generation AI workflows. You will work with Python, FastAPI, "
                        "TypeScript, React, and distributed infrastructure to serve millions of developers."
                    ),
                    "required_skills": ["Python", "FastAPI", "TypeScript", "React", "Distributed Systems", "LLM APIs"],
                    "match_score": 96,
                    "match_reasons": [
                        "Direct experience building FastAPI microservices handling high throughput.",
                        "Strong mastery of TypeScript, React, and LLM automation pipelines.",
                        "Proven leadership in agile software engineering."
                    ],
                    "status": "INTERVIEW",
                    "applied_days_ago": 6,
                    "cover_letter": (
                        "Dear Anthropic Hiring Team,\n\n"
                        "I am writing to enthusiastically express my interest in the Senior AI / Full Stack Engineer position. "
                        "Having engineered scalable event-driven microservices serving 15M+ daily requests and integrated LLM workflows "
                        "that slashed processing time by 90%, I bring a deep passion for building resilient, intuitive interfaces on top of frontier AI systems.\n\n"
                        "At Apex Cloud Systems, I led the development of our modern FastAPI and React infrastructure. I am deeply impressed by Anthropic's commitment "
                        "to safety and developer tooling, and I am excited to bring my distributed systems and full-stack expertise to your mission.\n\n"
                        "Best regards,\nAlex Morgan"
                    ),
                    "custom_answers": {
                        "Why Anthropic?": "Anthropic's focus on Constitutional AI and building developer-centric platforms resonates deeply with my personal engineering ethics.",
                        "Years with Python": "6+ years building production-grade FastAPI and asynchronous distributed systems."
                    }
                },
                {
                    "title": "Staff Backend Engineer (Distributed Systems)",
                    "company": "Stripe",
                    "location": "Remote (US)",
                    "job_type": "Full-Time",
                    "platform": "Greenhouse",
                    "url": "https://boards.greenhouse.io/stripe/jobs/6102844",
                    "salary": "$190,000 - $240,000",
                    "description": (
                        "Stripe builds economic infrastructure for the internet. We're looking for backend engineers "
                        "to scale our real-time payment settlement engines with 99.999% availability using Python, Go, and PostgreSQL."
                    ),
                    "required_skills": ["Python", "PostgreSQL", "System Design", "Kafka", "AWS", "High Availability"],
                    "match_score": 92,
                    "match_reasons": [
                        "6+ years distributed backend development with PostgreSQL and Kafka.",
                        "Deep experience in low-latency architecture and cloud optimization."
                    ],
                    "status": "ASSESSMENT",
                    "applied_days_ago": 3,
                    "cover_letter": (
                        "Dear Stripe Recruiting Team,\n\n"
                        "I am excited to apply for the Staff Backend Engineer role. With extensive experience architecting high-throughput "
                        "distributed pipelines handling millions of daily financial and data events, I thrive in environments where reliability and "
                        "sub-millisecond latency are mission-critical.\n\n"
                        "I look forward to contributing to Stripe's global payments infrastructure.\n\n"
                        "Sincerely,\nAlex Morgan"
                    ),
                    "custom_answers": {
                        "Availability": "Immediate / 2 weeks notice",
                        "Sponsorship": "US Citizen (No sponsorship needed)"
                    }
                },
                {
                    "title": "Lead Software Engineer - Core Platform",
                    "company": "Vercel",
                    "location": "San Francisco, CA (Remote)",
                    "job_type": "Full-Time",
                    "platform": "Lever",
                    "url": "https://jobs.lever.co/vercel/8912401-platform-lead",
                    "salary": "$180,000 - $215,000",
                    "description": (
                        "Join Vercel to help build the frontend cloud. We're looking for a Lead Engineer skilled in Next.js, "
                        "TypeScript, and serverless edge architecture to push developer experience forward."
                    ),
                    "required_skills": ["TypeScript", "Next.js", "React", "Node.js", "Edge Functions", "CI/CD"],
                    "match_score": 89,
                    "match_reasons": [
                        "Comprehensive Next.js and TypeScript full stack project portfolio.",
                        "Expertise in edge rendering and serverless deployment."
                    ],
                    "status": "APPLIED",
                    "applied_days_ago": 1,
                    "cover_letter": (
                        "Dear Vercel Hiring Team,\n\n"
                        "As a dedicated developer who builds with Next.js and React daily, I am thrilled to apply for the Lead Software Engineer position. "
                        "I have built and scaled developer-facing cloud platforms with sub-200ms TTFB and led frontend engineering initiatives.\n\n"
                        "I would love the opportunity to bring my passion for developer experience to Vercel's core platform team.\n\n"
                        "Warm regards,\nAlex Morgan"
                    ),
                    "custom_answers": {
                        "Portfolio Link": "https://alexmorgan.tech",
                        "GitHub": "https://github.com/alexmorgandev"
                    }
                },
                {
                    "title": "Senior Cloud & Automation Engineer",
                    "company": "Datadog",
                    "location": "New York, NY (Hybrid / Remote)",
                    "job_type": "Full-Time",
                    "platform": "Greenhouse",
                    "url": "https://boards.greenhouse.io/datadog/jobs/4491023",
                    "salary": "$165,000 - $200,000",
                    "description": (
                        "Help us build automated observability pipelines and real-time tracing systems. "
                        "Strong Python, Docker, Kubernetes, and cloud infrastructure experience required."
                    ),
                    "required_skills": ["Python", "Docker", "Kubernetes", "AWS", "Observability", "CI/CD"],
                    "match_score": 87,
                    "match_reasons": [
                        "Heavy production experience with Docker, Kubernetes, and automated monitoring.",
                        "Solid Python backend background."
                    ],
                    "status": "REVIEW_QUEUE",
                    "applied_days_ago": 0,
                    "cover_letter": (
                        "Dear Datadog Team,\n\n"
                        "I am writing to apply for the Senior Cloud & Automation Engineer role. Having led cloud infrastructure refactoring "
                        "that saved $120k annually while improving observability, I am passionate about building resilient monitoring tools.\n\n"
                        "Best regards,\nAlex Morgan"
                    ),
                    "custom_answers": {
                        "Notice period": "2 weeks",
                        "Location Preference": "Remote or New York"
                    }
                },
                {
                    "title": "Principal AI Workflow Architect",
                    "company": "OpenAI",
                    "location": "San Francisco, CA",
                    "job_type": "Full-Time",
                    "platform": "Greenhouse",
                    "url": "https://boards.greenhouse.io/openai/jobs/7781920",
                    "salary": "$220,000 - $280,000",
                    "description": (
                        "Design and implement autonomous agent workflows, developer SDKs, and enterprise integrations "
                        "empowering organizations to deploy state-of-the-art AI applications securely."
                    ),
                    "required_skills": ["Python", "LLM Orchestration", "AsyncIO", "API Design", "Security"],
                    "match_score": 95,
                    "match_reasons": [
                        "Proven expertise in multi-agent orchestration and asynchronous Python.",
                        "Strong track record in LLM integration and enterprise tool creation."
                    ],
                    "status": "WISHLIST",
                    "applied_days_ago": 0,
                    "cover_letter": "",
                    "custom_answers": {}
                },
                {
                    "title": "Senior Full-Stack Product Engineer",
                    "company": "Linear",
                    "location": "Remote (Global)",
                    "job_type": "Full-Time",
                    "platform": "Lever",
                    "url": "https://jobs.lever.co/linear/3389104-full-stack",
                    "salary": "$170,000 - $210,000",
                    "description": (
                        "Linear is building the next generation of product development software. We are looking for product-minded "
                        "engineers who care deeply about craft, speed, and smooth UI animations."
                    ),
                    "required_skills": ["React", "TypeScript", "Node.js", "GraphQL", "UI/UX Craft", "Performance"],
                    "match_score": 91,
                    "match_reasons": [
                        "Strong craft in React and TypeScript with focus on responsive micro-animations.",
                        "Product engineering mindset with full-stack delivery."
                    ],
                    "status": "OFFER",
                    "applied_days_ago": 14,
                    "cover_letter": (
                        "Dear Linear Team,\n\n"
                        "Linear has set the gold standard for software craft and speed. As an engineer who obsesses over UI latency and intuitive DX, "
                        "I would be thrilled to contribute to the next evolution of your issue tracking and project planning ecosystem.\n\n"
                        "Sincerely,\nAlex Morgan"
                    ),
                    "custom_answers": {
                        "Favorite Product": "Linear, because keyboard navigation and speed are unmatched."
                    }
                }
            ]

            for job_data in sample_jobs:
                created_time = datetime.utcnow() - timedelta(days=job_data.get("applied_days_ago", 0) + 1)
                job = JobListing(
                    title=job_data["title"],
                    company=job_data["company"],
                    location=job_data["location"],
                    job_type=job_data["job_type"],
                    platform=job_data["platform"],
                    url=job_data["url"],
                    salary=job_data["salary"],
                    description=job_data["description"],
                    required_skills_json=json.dumps(job_data["required_skills"]),
                    match_score=job_data["match_score"],
                    match_reasons_json=json.dumps(job_data["match_reasons"]),
                    created_at=created_time,
                )
                db.add(job)
                db.flush()

                status = job_data["status"]
                applied_time = None
                if status in ["APPLIED", "ASSESSMENT", "INTERVIEW", "OFFER", "REJECTED"]:
                    applied_time = datetime.utcnow() - timedelta(days=job_data.get("applied_days_ago", 1))

                app = JobApplication(
                    job_id=job.id,
                    status=status,
                    tailored_cover_letter=job_data.get("cover_letter", ""),
                    tailored_resume_path=os.path.join(DB_DIR, "resumes", f"Resume_{job.company.replace(' ', '_')}.pdf"),
                    custom_answers_json=json.dumps(job_data.get("custom_answers", {})),
                    applied_at=applied_time,
                    last_status_update=datetime.utcnow() - timedelta(hours=4),
                    submission_notes="Application processed seamlessly via Playwright browser agent." if applied_time else "",
                    logs_json=json.dumps([
                        {"time": (created_time).strftime("%H:%M:%S"), "text": f"Scouted job posting from {job.platform}"},
                        {"time": (created_time + timedelta(minutes=2)).strftime("%H:%M:%S"), "text": f"Calculated match score: {job.match_score}%"},
                        {"time": (created_time + timedelta(minutes=5)).strftime("%H:%M:%S"), "text": "Generated tailored cover letter & ATS highlights"}
                    ])
                )
                db.add(app)

        # Seed sample recruiter email logs if empty
        if db.query(EmailSyncLog).count() == 0:
            sample_emails = [
                {
                    "sender": "recruiting@anthropic.com",
                    "subject": "Interview Invitation: Senior AI / Full Stack Engineer at Anthropic",
                    "snippet": "Hi Alex, our engineering team was very impressed by your application and background with FastAPI and distributed AI systems. We would love to schedule a 45-minute technical conversation...",
                    "full_body": (
                        "Hi Alex,\n\n"
                        "Thank you for taking the time to apply for the Senior AI / Full Stack Engineer role at Anthropic. "
                        "Our hiring committee reviewed your profile and experience building microservices and LLM pipelines, and we were very impressed!\n\n"
                        "We would love to invite you to a 45-minute video interview with one of our Engineering Leads to discuss your past projects and technical architecture.\n\n"
                        "Please use the Calendly link below to choose a time that works best for you:\n"
                        "https://calendly.com/anthropic-eng/alex-morgan-interview\n\n"
                        "Best regards,\n"
                        "Sarah Jenkins\n"
                        "Anthropic Recruiting Team"
                    ),
                    "classification": "INTERVIEW",
                    "matched_company": "Anthropic AI",
                    "hours_ago": 8,
                },
                {
                    "sender": "no-reply@greenhouse-mail.stripe.com",
                    "subject": "Next Step: Stripe Technical Assessment - Staff Backend Engineer",
                    "snippet": "Thank you for applying to Stripe! As our next step, please complete this 90-minute online coding assessment covering distributed algorithms and data structures on HackerRank...",
                    "full_body": (
                        "Hello Alex,\n\n"
                        "Thank you for your application for the Staff Backend Engineer position at Stripe. "
                        "We are excited to move your candidacy to the next stage.\n\n"
                        "Please complete the online technical assessment via HackerRank within the next 5 days:\n"
                        "https://hackerrank.com/stripe-oa/auth?token=9a8d7c6b5a4\n\n"
                        "If you have any questions or need accommodations, please reply to this email.\n\n"
                        "Best,\n"
                        "Stripe Talent Acquisition"
                    ),
                    "classification": "ASSESSMENT",
                    "matched_company": "Stripe",
                    "hours_ago": 26,
                },
                {
                    "sender": "talent@linear.app",
                    "subject": "Formal Offer of Employment: Senior Full-Stack Product Engineer at Linear",
                    "snippet": "Alex, we are thrilled to offer you the position of Senior Full-Stack Product Engineer at Linear! Please find attached your formal offer letter and compensation package details...",
                    "full_body": (
                        "Dear Alex,\n\n"
                        "On behalf of everyone at Linear, it is our absolute pleasure to extend to you a formal offer for the role of Senior Full-Stack Product Engineer!\n\n"
                        "We were blown away by your architectural vision, craft, and culture interview rounds. Attached is your comprehensive offer packet detailing base salary, equity grants, and benefits.\n\n"
                        "Please let us know if you'd like to schedule a call to review the details together.\n\n"
                        "Welcome to Linear!\n"
                        "Karri & The Linear Team"
                    ),
                    "classification": "OFFER",
                    "matched_company": "Linear",
                    "hours_ago": 48,
                },
                {
                    "sender": "jobs-noreply@lever.co",
                    "subject": "Application Received: Lead Software Engineer - Core Platform at Vercel",
                    "snippet": "Hi Alex, we have successfully received your application for Lead Software Engineer at Vercel. Our hiring team will review your profile and follow up soon...",
                    "full_body": (
                        "Hi Alex,\n\n"
                        "Thank you for applying to Vercel! We have safely received your application and tailored resume for the Lead Software Engineer role.\n\n"
                        "Our engineering recruiters review applications continually and will reach out with next steps.\n\n"
                        "Best,\nVercel Talent Team"
                    ),
                    "classification": "CONFIRMATION",
                    "matched_company": "Vercel",
                    "hours_ago": 18,
                }
            ]

            for email_data in sample_emails:
                matched_job = db.query(JobListing).filter(JobListing.company.ilike(f"%{email_data['matched_company']}%")).first()
                log = EmailSyncLog(
                    sender=email_data["sender"],
                    subject=email_data["subject"],
                    snippet=email_data["snippet"],
                    full_body=email_data["full_body"],
                    classification=email_data["classification"],
                    matched_company=email_data["matched_company"],
                    matched_job_id=matched_job.id if matched_job else None,
                    received_at=datetime.utcnow() - timedelta(hours=email_data["hours_ago"]),
                )
                db.add(log)

        db.commit()
    except Exception as e:
        db.rollback()
        print(f"Error initializing DB seed: {e}")
    finally:
        db.close()
