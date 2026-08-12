import imaplib
import email
from email.header import decode_header
import re
from datetime import datetime, timezone, timedelta
from typing import List, Dict, Any, Optional, Tuple
from sqlalchemy.orm import Session
from backend.models import EmailSyncLog, JobListing, JobApplication, UserProfile, SystemSettings


class EmailTrackerAgent:
    """
    Agent responsible for monitoring applicant email inboxes, classifying incoming recruiter
    messages (Confirmations, Assessments, Interviews, Rejections, Offers), and synchronizing
    statuses directly with the application tracker database.
    """

    CLASSIFICATION_RULES = {
        "OFFER": [
            r"\boffer letter\b", r"\boffer of employment\b", r"\bformal offer\b",
            r"\bpleased to offer you\b", r"\bwelcome to the team\b", r"\bcompensation package\b"
        ],
        "INTERVIEW": [
            r"\binterview invitation\b", r"\bwould like to invite you\b", r"\bschedule a (call|chat|interview|conversation)\b",
            r"\bcalendly\.com\b", r"\btechnical interview\b", r"\bhiring manager screen\b", r"\bvideo call\b",
            r"\binvite you to explore\b"
        ],
        "ASSESSMENT": [
            r"\bonline assessment\b", r"\bhackerrank\b", r"\bcodility\b", r"\bcoding challenge\b",
            r"\btake-home\b", r"\btechnical test\b", r"\bcomplete the assessment\b"
        ],
        "CONFIRMATION": [
            r"\bapplication received\b", r"\bthank(s)? you for applying\b", r"\bsuccessfully submitted\b",
            r"\bwe have received your application\b", r"\bapplication confirmation\b",
            r"\bthank(s)? you for your application\b", r"\bthanks for applying\b",
            r"\byour application was sent\b"
        ],
        "REJECTION": [
            r"\bunfortunately\b", r"\bdecided to move forward with other\b", r"\bnot moving forward\b",
            r"\bimpressive background, but\b", r"\bpursuing other candidates\b", r"\bposition has been filled\b"
        ]
    }

    @classmethod
    def classify_email(cls, subject: str, body: str) -> str:
        """Determines the application stage category for an incoming email."""
        text = f"{subject} {body}".lower()

        # Check in order of specificity
        for category in ["OFFER", "INTERVIEW", "ASSESSMENT", "REJECTION", "CONFIRMATION"]:
            patterns = cls.CLASSIFICATION_RULES[category]
            for pat in patterns:
                if re.search(pat, text):
                    return category

        return "GENERAL"

    @classmethod
    def match_company_to_job(cls, db: Session, sender: str, subject: str, body: str) -> Optional[JobListing]:
        """Finds corresponding active job listing in the database."""
        text = f"{sender} {subject} {body}".lower()
        jobs = db.query(JobListing).all()
        for job in jobs:
            company_clean = re.sub(r'\b(inc|ltd|corp|llc|co|technologies|ai)\b', '', job.company.lower()).strip()
            if len(company_clean) > 2 and re.search(r'\b' + re.escape(company_clean) + r'\b', text):
                return job
        return None

    @classmethod
    def process_and_sync_email(
        cls,
        db: Session,
        sender: str,
        subject: str,
        snippet: str,
        full_body: str,
        received_at: Optional[datetime] = None
    ) -> Dict[str, Any]:
        """
        Classifies the email, matches to an applied job, updates application status in DB,
        and saves an EmailSyncLog entry.
        """
        classification = cls.classify_email(subject, full_body or snippet)
        matched_job = cls.match_company_to_job(db, sender, subject, full_body or snippet)
        
        company_name = matched_job.company if matched_job else ""
        if not company_name:
            # Fallback extraction from subject
            subj_match = re.search(r'at ([A-Z][A-Za-z0-9\s]+)', subject)
            if subj_match:
                company_name = subj_match.group(1).strip()

        # Check if email already logged
        existing = db.query(EmailSyncLog).filter(
            EmailSyncLog.sender == sender,
            EmailSyncLog.subject == subject
        ).first()

        logged = False
        if not existing:
            # ONLY save to DB if it matches a job application or has a recruiter classification
            if classification != "GENERAL" or matched_job is not None:
                profile = db.query(UserProfile).first()
                recipient_email = profile.email if profile else "candidate@email.com"
                
                log_entry = EmailSyncLog(
                    sender=sender,
                    recipient=recipient_email,
                    subject=subject,
                    snippet=snippet,
                    full_body=full_body,
                    classification=classification,
                    matched_job_id=matched_job.id if matched_job else None,
                    matched_company=company_name,
                    received_at=received_at or datetime.now(timezone.utc),
                )
                db.add(log_entry)
                logged = True

        # Update application status if high confidence transition
        status_updated = False
        new_status = None
        if matched_job and matched_job.application:
            app = matched_job.application
            stage_mapping = {
                "CONFIRMATION": "APPLIED",
                "ASSESSMENT": "ASSESSMENT",
                "INTERVIEW": "INTERVIEW",
                "OFFER": "OFFER",
                "REJECTION": "REJECTED",
            }
            mapped_status = stage_mapping.get(classification)
            if mapped_status and mapped_status != app.status:
                # Don't downgrade offer or interview to confirmation
                priority = {"WISHLIST": 0, "REVIEW_QUEUE": 1, "APPLYING": 2, "APPLIED": 3, "ASSESSMENT": 4, "INTERVIEW": 5, "OFFER": 6, "REJECTED": 7}
                current_p = priority.get(app.status, 0)
                new_p = priority.get(mapped_status, 0)

                if new_p > current_p or mapped_status == "REJECTED":
                    app.status = mapped_status
                    app.last_status_update = datetime.now(timezone.utc)
                    status_updated = True
                    new_status = mapped_status

        db.commit()

        return {
            "classification": classification,
            "matched_company": company_name,
            "matched_job_id": matched_job.id if matched_job else None,
            "status_updated": status_updated,
            "new_status": new_status,
            "subject": subject,
            "logged": logged,
        }

    @classmethod
    def sync_live_imap(cls, db: Session) -> Dict[str, Any]:
        """
        Connects to the configured IMAP server and syncs recent emails.
        """
        settings = db.query(SystemSettings).first()
        if not settings or not settings.imap_enabled or not settings.imap_username or not settings.imap_password:
            return {
                "success": False,
                "message": "IMAP credentials not configured. Using intelligent inbox simulator.",
                "synced_count": 0
            }

        try:
            mail = imaplib.IMAP4_SSL(settings.imap_server, settings.imap_port)
            mail.login(settings.imap_username, settings.imap_password)
            mail.select("inbox")

            # Search for emails from the last 5 days to optimize network fetch time
            since_date = (datetime.utcnow() - timedelta(days=5)).strftime("%d-%b-%Y")
            status, messages = mail.search(None, f'(SINCE "{since_date}")')
            mail_ids = messages[0].split()
            
            processed = 0
            mail_ids_to_fetch = mail_ids[-1000:]
            if mail_ids_to_fetch:
                # Bulk fetch all requested emails in a single network round-trip!
                fetch_ids = b','.join(mail_ids_to_fetch)
                res, msg_data = mail.fetch(fetch_ids, "(RFC822)")
                
                for response_part in msg_data:
                    if isinstance(response_part, tuple):
                        msg = email.message_from_bytes(response_part[1])
                        
                        # Decode subject
                        subject, encoding = decode_header(msg.get("Subject", ""))[0]
                        if isinstance(subject, bytes):
                            subject = subject.decode(encoding or "utf-8", errors="ignore")

                        sender = msg.get("From", "")
                        
                        body = ""
                        html_body = ""
                        if msg.is_multipart():
                            for part in msg.walk():
                                ctype = part.get_content_type()
                                if ctype == "text/plain":
                                    body = part.get_payload(decode=True).decode(errors="ignore")
                                    break
                                elif ctype == "text/html":
                                    html_body = part.get_payload(decode=True).decode(errors="ignore")
                        else:
                            ctype = msg.get_content_type()
                            if ctype == "text/plain":
                                body = msg.get_payload(decode=True).decode(errors="ignore")
                            elif ctype == "text/html":
                                html_body = msg.get_payload(decode=True).decode(errors="ignore")
                        if not body and html_body:
                            # Strip CSS styles and HTML tags as fallback
                            html_body = re.sub(r'<style.*?>.*?</style>', ' ', html_body, flags=re.DOTALL | re.IGNORECASE)
                            body = re.sub(r'<[^>]+>', ' ', html_body)

                        snippet = body[:250].replace("\n", " ").strip() if body else subject
                        res_dict = cls.process_and_sync_email(db, sender, subject, snippet, body)
                        if res_dict.get("logged") or res_dict.get("status_updated"):
                            processed += 1

            mail.close()
            mail.logout()
            return {"success": True, "synced_count": processed, "message": f"Successfully synced {processed} job-related emails from {settings.imap_username}"}

        except Exception as e:
            return {"success": False, "error": str(e), "message": f"IMAP sync failed: {str(e)}"}

    @classmethod
    def simulate_incoming_email(cls, db: Session, scenario: str) -> Dict[str, Any]:
        """
        Simulates an incoming recruiter email for immediate real-time demonstration.
        """
        now = datetime.now(timezone.utc)
        scenarios = {
            "anthropic_interview": {
                "sender": "recruiting@anthropic.com",
                "subject": "Interview Invitation: Senior AI / Full Stack Engineer at Anthropic",
                "snippet": "Hi Alex, we would love to invite you to our next round technical architecture interview...",
                "body": "Hi Alex, our engineering team loved your profile! We'd like to schedule a 45-minute technical deep dive. Please select a time on Calendly: https://calendly.com/anthropic/alex",
            },
            "stripe_assessment": {
                "sender": "no-reply@stripe.com",
                "subject": "Next Step: Stripe Technical Assessment - Staff Backend Engineer",
                "snippet": "Thank you for applying to Stripe! Please complete this online coding challenge on HackerRank...",
                "body": "Hello Alex, please complete the Stripe HackerRank assessment within 5 days: https://hackerrank.com/stripe/test-9912",
            },
            "vercel_confirmation": {
                "sender": "jobs-noreply@lever.co",
                "subject": "Application Received: Lead Software Engineer - Core Platform at Vercel",
                "snippet": "Hi Alex, we have safely received your application and tailored resume for Vercel...",
                "body": "Hi Alex, thanks for applying to Vercel! Our engineering recruiters will review your application soon.",
            },
            "linear_offer": {
                "sender": "talent@linear.app",
                "subject": "Formal Offer of Employment: Senior Full-Stack Product Engineer at Linear",
                "snippet": "Alex, we are thrilled to offer you the position of Senior Full-Stack Product Engineer at Linear...",
                "body": "Dear Alex, we are thrilled to offer you the Senior Full-Stack Product Engineer role! Your formal offer packet is enclosed.",
            },
            "datadog_rejection": {
                "sender": "talent@datadoghq.com",
                "subject": "Update on your application for Senior Cloud & Automation Engineer at Datadog",
                "snippet": "Thank you for your interest in Datadog. Although your background is impressive, we have decided to move forward with other candidates...",
                "body": "Hi Alex, thank you for applying. While we were impressed with your background, we have decided to pursue other applicants whose experience more closely matches our immediate needs.",
            }
        }

        data = scenarios.get(scenario, scenarios["anthropic_interview"])
        result = cls.process_and_sync_email(
            db=db,
            sender=data["sender"],
            subject=data["subject"],
            snippet=data["snippet"],
            full_body=data["body"],
            received_at=now
        )
        return result
