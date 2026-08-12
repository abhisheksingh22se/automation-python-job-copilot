import json
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional
from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
)
from sqlalchemy.orm import declarative_base, relationship

def utc_now():
    return datetime.now(timezone.utc)

Base = declarative_base()


class UserProfile(Base):
    __tablename__ = "user_profiles"

    id = Column(Integer, primary_key=True, index=True)
    full_name = Column(String(120), default="Abhishek Kumar Singh")
    email = Column(String(120), default="abhisheksingh22se@gmail.com")
    phone = Column(String(50), default="+1 (334) 807-6582")
    location = Column(String(120), default="Remote (Worldwide / US / APAC)")
    headline = Column(String(255), default="DevSecOps Engineer & SRE | Cloud, Kubernetes & Web3 Security")
    linkedin_url = Column(String(255), default="https://linkedin.com/in/abhisheksingh22sep")
    github_url = Column(String(255), default="https://github.com/abhisheksingh22se")
    portfolio_url = Column(String(255), default="https://abhishek-ops.vercel.app")
    summary = Column(
        Text,
        default=(
            "Cloud & DevSecOps Engineer specializing in autonomous self-healing infrastructure, Web3 security, and SRE. "
            "Proven expertise in architecting zero-trust multi-AZ cloud environments using Terraform, GitOps (ArgoCD, GitHub Actions), "
            "shift-left security (Trivy, Snyk), and event-driven observability across AWS and Kubernetes ecosystems."
        ),
    )
    skills_json = Column(
        Text,
        default=json.dumps(
            [
                "DevSecOps",
                "Kubernetes",
                "Docker",
                "AWS (EKS, EC2, VPC, IAM, S3)",
                "Terraform (IaC)",
                "ArgoCD (GitOps)",
                "CI/CD (GitHub Actions)",
                "Python (Boto3, FastAPI)",
                "Prometheus & Grafana",
                "Snyk & Trivy",
                "SonarQube",
                "Zero-Trust Networking",
                "Linux Architecture",
                "SRE & Observability",
                "Web3 Security",
            ]
        ),
    )
    experience_json = Column(
        Text,
        default=json.dumps(
            [
                {
                    "title": "Cloud & DevSecOps Engineer",
                    "company": "Professional Engineering Portfolio",
                    "period": "Jul 2025 - Present",
                    "location": "Remote",
                    "highlights": [
                        "Architected zero-trust, multi-AZ cloud infrastructure on AWS utilizing modular Terraform and IRSA identity management.",
                        "Engineered GitOps CI/CD pipelines with GitHub Actions and ArgoCD with embedded shift-left security (Trivy, Snyk), achieving 100% CVE block rate.",
                        "Reduced infrastructure MTTR by 97% by developing event-driven AIOps remediation engines (AWS Lambda, Python Boto3) for self-healing Kubernetes clusters.",
                        "Instrumented EKS environments with Prometheus/Grafana stack and CloudWatch Anomaly Detection, reducing false-positive alerts by 40%.",
                    ],
                },
                {
                    "title": "Graduate Administrative Assistant",
                    "company": "Troy University",
                    "period": "May 2024 - Jun 2025",
                    "location": "Alabama, USA",
                    "highlights": [
                        "Administered WC Online Portal database to streamline scheduling and payroll workflows with 100% data integrity.",
                        "Co-facilitated technical workshops on Generative AI and modern software engineering alongside university faculty.",
                        "Mentored Computer Science undergraduates in code reviews and cloud computing architectures.",
                    ],
                },
            ]
        ),
    )
    education_json = Column(
        Text,
        default=json.dumps(
            [
                {
                    "degree": "M.S. in Computer Science (Cybersecurity Specialization)",
                    "school": "Troy University, Alabama, USA",
                    "year": "2025",
                    "gpa": "3.8 / 4.0",
                },
                {
                    "degree": "Advanced Certification in Data Science & Machine Learning",
                    "school": "IIIT Bangalore, India",
                    "year": "2023",
                    "gpa": "3.7 / 4.0",
                },
                {
                    "degree": "B.S. in Electronics",
                    "school": "Guru Ghasidas Central University, India",
                    "year": "2021",
                    "gpa": "3.6 / 4.0",
                },
            ]
        ),
    )
    work_authorization = Column(String(100), default="Authorized to work in USA & Remotely Worldwide")
    salary_expectation = Column(String(100), default="$155,000 - $195,000 / year")
    notice_period = Column(String(100), default="Immediate")
    qa_bank_json = Column(
        Text,
        default=json.dumps(
            {
                "Tell me about yourself": "I am a DevSecOps Engineer and SRE with deep experience architecting zero-trust cloud infrastructure on AWS, building declarative GitOps CI/CD pipelines with ArgoCD and GitHub Actions, and designing self-healing Kubernetes clusters.",
                "Why are you interested in this role?": "I am passionate about building resilient, secure cloud infrastructure and automating away operational toil. Your team's tech stack and mission directly match my background in Kubernetes, Terraform, and DevSecOps.",
                "What are your compensation expectations?": "$155,000 - $195,000 base salary for full-time remote engineering roles.",
                "Are you legally authorized to work remotely?": "Yes, fully authorized.",
                "How many years of experience with Python / DevOps?": "5+ years of hands-on experience in cloud infrastructure, Python automation, and DevOps.",
            }
        ),
    )
    updated_at = Column(DateTime, default=utc_now, onupdate=utc_now)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "full_name": self.full_name,
            "email": self.email,
            "phone": self.phone,
            "location": self.location,
            "headline": self.headline,
            "linkedin_url": self.linkedin_url,
            "github_url": self.github_url,
            "portfolio_url": self.portfolio_url,
            "summary": self.summary,
            "skills": json.loads(self.skills_json or "[]"),
            "experience": json.loads(self.experience_json or "[]"),
            "education": json.loads(self.education_json or "[]"),
            "work_authorization": self.work_authorization,
            "salary_expectation": self.salary_expectation,
            "notice_period": self.notice_period,
            "qa_bank": json.loads(self.qa_bank_json or "{}"),
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }


class JobListing(Base):
    __tablename__ = "job_listings"

    id = Column(Integer, primary_key=True, index=True)
    title = Column(String(200), nullable=False)
    company = Column(String(150), nullable=False)
    location = Column(String(150), default="Remote")
    job_type = Column(String(50), default="Full-Time")
    platform = Column(String(50), default="Greenhouse")  # Greenhouse, Lever, LinkedIn, Indeed, Generic
    url = Column(String(500), nullable=False)
    salary = Column(String(100), default="$140k - $180k")
    description = Column(Text, nullable=False)
    required_skills_json = Column(Text, default="[]")
    match_score = Column(Integer, default=85)
    match_reasons_json = Column(Text, default="[]")
    created_at = Column(DateTime, default=utc_now)

    application = relationship("JobApplication", back_populates="job", uselist=False, cascade="all, delete-orphan")

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "title": self.title,
            "company": self.company,
            "location": self.location,
            "job_type": self.job_type,
            "platform": self.platform,
            "url": self.url,
            "salary": self.salary,
            "description": self.description,
            "required_skills": json.loads(self.required_skills_json or "[]"),
            "match_score": self.match_score,
            "match_reasons": json.loads(self.match_reasons_json or "[]"),
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "application": self.application.to_dict() if self.application else None,
        }


class JobApplication(Base):
    __tablename__ = "job_applications"

    id = Column(Integer, primary_key=True, index=True)
    job_id = Column(Integer, ForeignKey("job_listings.id"), nullable=False, unique=True)
    status = Column(String(50), default="REVIEW_QUEUE")  # WISHLIST, REVIEW_QUEUE, APPLYING, APPLIED, ASSESSMENT, INTERVIEW, OFFER, REJECTED
    tailored_cover_letter = Column(Text, default="")
    tailored_resume_path = Column(String(300), default="")
    custom_answers_json = Column(Text, default="{}")
    applied_at = Column(DateTime, nullable=True)
    last_status_update = Column(DateTime, default=utc_now, onupdate=utc_now)
    submission_screenshot = Column(String(300), default="")
    submission_notes = Column(Text, default="")
    logs_json = Column(Text, default="[]")

    job = relationship("JobListing", back_populates="application")

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "job_id": self.job_id,
            "status": self.status,
            "tailored_cover_letter": self.tailored_cover_letter,
            "tailored_resume_path": self.tailored_resume_path,
            "custom_answers": json.loads(self.custom_answers_json or "{}"),
            "applied_at": self.applied_at.isoformat() if self.applied_at else None,
            "last_status_update": self.last_status_update.isoformat() if self.last_status_update else None,
            "submission_screenshot": self.submission_screenshot,
            "submission_notes": self.submission_notes,
            "logs": json.loads(self.logs_json or "[]"),
        }


class EmailSyncLog(Base):
    __tablename__ = "email_sync_logs"

    id = Column(Integer, primary_key=True, index=True)
    sender = Column(String(200), nullable=False)
    recipient = Column(String(200), default="abhisheksingh22se@gmail.com")
    subject = Column(String(300), nullable=False)
    snippet = Column(Text, nullable=False)
    full_body = Column(Text, default="")
    classification = Column(String(50), default="GENERAL")  # CONFIRMATION, ASSESSMENT, INTERVIEW, REJECTION, OFFER, GENERAL
    matched_job_id = Column(Integer, ForeignKey("job_listings.id"), nullable=True)
    matched_company = Column(String(150), default="")
    received_at = Column(DateTime, default=utc_now)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "sender": self.sender,
            "recipient": self.recipient,
            "subject": self.subject,
            "snippet": self.snippet,
            "full_body": self.full_body,
            "classification": self.classification,
            "matched_job_id": self.matched_job_id,
            "matched_company": self.matched_company,
            "received_at": self.received_at.isoformat() if self.received_at else None,
        }


class SystemSettings(Base):
    __tablename__ = "system_settings"

    id = Column(Integer, primary_key=True, index=True)
    autonomous_mode = Column(Boolean, default=False)
    auto_apply_min_match = Column(Integer, default=80)
    ai_provider = Column(String(50), default="internal_llm")  # internal_llm, openai, gemini, anthropic
    api_key = Column(String(255), default="")
    model_name = Column(String(100), default="claude-3-7-sonnet / gemini-2.0-flash / gpt-4o")
    imap_server = Column(String(150), default="imap.gmail.com")
    imap_port = Column(Integer, default=993)
    imap_username = Column(String(150), default="alex.morgan.dev@gmail.com")
    imap_password = Column(String(200), default="")
    imap_enabled = Column(Boolean, default=True)
    stealth_delay_sec = Column(Float, default=1.5)

    # LinkedIn Direct Copilot Configuration
    linkedin_li_at_cookie = Column(Text, default="")
    linkedin_username = Column(String(150), default="")
    linkedin_password = Column(String(200), default="")
    linkedin_easy_apply_only = Column(Boolean, default=True)
    linkedin_date_filter = Column(String(50), default="past_week")  # past_24h, past_week, past_month, any
    linkedin_remote_only = Column(Boolean, default=True)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "autonomous_mode": self.autonomous_mode,
            "auto_apply_min_match": self.auto_apply_min_match,
            "ai_provider": self.ai_provider,
            "api_key": "***" if self.api_key else "",
            "has_api_key": bool(self.api_key),
            "model_name": self.model_name,
            "imap_server": self.imap_server,
            "imap_port": self.imap_port,
            "imap_username": self.imap_username,
            "imap_password": "***" if self.imap_password else "",
            "has_imap_password": bool(self.imap_password),
            "imap_enabled": self.imap_enabled,
            "stealth_delay_sec": self.stealth_delay_sec,
            # LinkedIn
            "linkedin_li_at_cookie": "***" if self.linkedin_li_at_cookie else "",
            "has_linkedin_cookie": bool(self.linkedin_li_at_cookie),
            "linkedin_username": self.linkedin_username,
            "has_linkedin_password": bool(self.linkedin_password),
            "linkedin_easy_apply_only": self.linkedin_easy_apply_only,
            "linkedin_date_filter": self.linkedin_date_filter,
            "linkedin_remote_only": self.linkedin_remote_only,
            "linkedin_connected": bool(self.linkedin_li_at_cookie or (self.linkedin_username and self.linkedin_password)),
        }
