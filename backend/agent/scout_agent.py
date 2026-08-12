import json
import httpx
import re
from typing import List, Dict, Any
from datetime import datetime, timezone
from bs4 import BeautifulSoup
from sqlalchemy.orm import Session

from backend.models import JobListing, JobApplication, UserProfile
from backend.agent.customizer_agent import CustomizerAgent


class JobScoutAgent:
    """
    Multi-source job scout agent that queries live public job boards and APIs.
    Sources: RemoteOK, Arbeitnow, Jobicy, LinkedIn (via LinkedInAgent).
    All results are real scraped listings - no curated/fake fallbacks.
    """

    HEADERS = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36",
        "Accept": "application/json, text/html, */*",
    }

    @classmethod
    def is_remote_job(cls, location: str, title: str, description: str) -> bool:
        text = f"{location} {title} {description}".lower()
        if any(k in text for k in ["on-site only", "hybrid only", "must relocate", "no remote", "in-office only"]):
            return False
        return any(k in text for k in [
            "remote", "work from anywhere", "anywhere", "telecommute", "wfh",
            "distributed", "global", "us remote", "fully remote", "100% remote",
            "work from home", "remote-first", "remote friendly",
        ])

    @classmethod
    async def _search_remoteok(cls, query: str, limit: int) -> List[Dict[str, Any]]:
        results = []
        try:
            clean_tag = re.sub(r'[^a-z0-9-]', '', query.lower().replace(" ", "-"))
            if not clean_tag:
                clean_tag = "devops"

            url = f"https://remoteok.com/api?tag={clean_tag}"
            async with httpx.AsyncClient(timeout=12.0, follow_redirects=True) as client:
                resp = await client.get(url, headers=cls.HEADERS)
                if resp.status_code == 200:
                    data = resp.json()
                    for item in data[1:]:
                        title = item.get("position", "")
                        company = item.get("company", "")
                        if not title or not company:
                            continue

                        desc = item.get("description", "")
                        soup = BeautifulSoup(desc, "html.parser")
                        clean_desc = soup.get_text(separator=" ").strip()[:2000]
                        loc = item.get("location") or "Remote (Global)"

                        tags = item.get("tags", [])
                        apply_url = item.get("url", f"https://remoteok.com/remote-jobs/{item.get('id', '')}")
                        salary_min = item.get("salary_min", 0)
                        salary_max = item.get("salary_max", 0)
                        salary = f"${salary_min:,} - ${salary_max:,}" if salary_min and salary_max else ""

                        results.append({
                            "title": title,
                            "company": company,
                            "location": loc if "remote" in loc.lower() else f"Remote - {loc}",
                            "job_type": "Full-Time (100% Remote)",
                            "platform": "RemoteOK",
                            "url": apply_url,
                            "salary": salary,
                            "description": clean_desc or f"{title} at {company}. Skills: {', '.join(tags)}.",
                            "tags": tags,
                        })
                        if len(results) >= limit:
                            break
        except Exception as e:
            print(f"RemoteOK query error: {e}")
        return results

    @classmethod
    async def _search_arbeitnow(cls, query: str, limit: int) -> List[Dict[str, Any]]:
        results = []
        try:
            url = f"https://www.arbeitnow.com/api/job-board-api?search={query}&remote=true"
            async with httpx.AsyncClient(timeout=12.0, follow_redirects=True) as client:
                resp = await client.get(url, headers=cls.HEADERS)
                if resp.status_code == 200:
                    data = resp.json()
                    jobs = data.get("data", [])
                    for item in jobs:
                        title = item.get("title", "")
                        company = item.get("company_name", "")
                        if not title or not company:
                            continue

                        desc = item.get("description", "")
                        soup = BeautifulSoup(desc, "html.parser")
                        clean_desc = soup.get_text(separator=" ").strip()[:2000]
                        loc = item.get("location", "Remote")
                        tags = item.get("tags", [])
                        apply_url = item.get("url", "")

                        if not cls.is_remote_job(loc, title, clean_desc) and item.get("remote", False) is False:
                            continue

                        results.append({
                            "title": title,
                            "company": company,
                            "location": loc if loc else "Remote (Worldwide)",
                            "job_type": "Full-Time (100% Remote)",
                            "platform": "Arbeitnow",
                            "url": apply_url,
                            "salary": "",
                            "description": clean_desc,
                            "tags": tags,
                        })
                        if len(results) >= limit:
                            break
        except Exception as e:
            print(f"Arbeitnow query error: {e}")
        return results

    @classmethod
    async def _search_jobicy(cls, query: str, limit: int) -> List[Dict[str, Any]]:
        results = []
        try:
            clean_tag = re.sub(r'[^a-z0-9-]', '', query.lower().replace(" ", "-"))
            url = f"https://jobicy.com/api/v2/remote-jobs?count={limit}&tag={clean_tag}"
            async with httpx.AsyncClient(timeout=12.0, follow_redirects=True) as client:
                resp = await client.get(url, headers=cls.HEADERS)
                if resp.status_code == 200:
                    data = resp.json()
                    jobs = data.get("jobs", [])
                    for item in jobs:
                        title = item.get("jobTitle", "")
                        company = item.get("companyName", "")
                        if not title or not company:
                            continue

                        desc = item.get("jobDescription", "")
                        soup = BeautifulSoup(desc, "html.parser")
                        clean_desc = soup.get_text(separator=" ").strip()[:2000]
                        loc = item.get("jobGeo", "Remote (Worldwide)")
                        apply_url = item.get("url", "")
                        salary_min = item.get("annualSalaryMin", "")
                        salary_max = item.get("annualSalaryMax", "")
                        salary = f"${salary_min} - ${salary_max}" if salary_min and salary_max else ""
                        job_type = item.get("jobType", ["Full-Time"])

                        results.append({
                            "title": title,
                            "company": company,
                            "location": loc if loc else "Remote (Worldwide)",
                            "job_type": f"{', '.join(job_type) if isinstance(job_type, list) else job_type} (Remote)",
                            "platform": "Jobicy",
                            "url": apply_url,
                            "salary": salary,
                            "description": clean_desc,
                            "tags": [],
                        })
                        if len(results) >= limit:
                            break
        except Exception as e:
            print(f"Jobicy query error: {e}")
        return results

    @classmethod
    async def _search_himalayas(cls, query: str, limit: int) -> List[Dict[str, Any]]:
        results = []
        try:
            url = f"https://himalayas.app/jobs/api?q={query}&limit={limit}"
            async with httpx.AsyncClient(timeout=12.0, follow_redirects=True) as client:
                resp = await client.get(url, headers=cls.HEADERS)
                if resp.status_code == 200:
                    data = resp.json()
                    jobs = data.get("jobs", [])
                    for item in jobs:
                        title = item.get("title", "")
                        company = item.get("companyName", "") or item.get("company_name", "")
                        if not title or not company:
                            continue

                        desc = item.get("description", "")
                        if desc:
                            soup = BeautifulSoup(desc, "html.parser")
                            desc = soup.get_text(separator=" ").strip()[:2000]

                        apply_url = item.get("applicationUrl", "") or item.get("url", "")
                        salary_min = item.get("minSalary", "")
                        salary_max = item.get("maxSalary", "")
                        salary = f"${salary_min:,} - ${salary_max:,}" if salary_min and salary_max else ""

                        results.append({
                            "title": title,
                            "company": company,
                            "location": "Remote (Worldwide)",
                            "job_type": "Full-Time (100% Remote)",
                            "platform": "Himalayas",
                            "url": apply_url,
                            "salary": salary,
                            "description": desc or f"{title} at {company}.",
                            "tags": item.get("categories", []),
                        })
                        if len(results) >= limit:
                            break
        except Exception as e:
            print(f"Himalayas query error: {e}")
        return results

    @classmethod
    async def search_live_jobs(
        cls,
        query: str = "devops",
        location: str = "remote",
        limit: int = 10,
        remote_only: bool = True
    ) -> List[Dict[str, Any]]:
        per_source = max(3, limit // 3)
        import asyncio

        remoteok_task = cls._search_remoteok(query, per_source)
        arbeitnow_task = cls._search_arbeitnow(query, per_source)
        jobicy_task = cls._search_jobicy(query, per_source)
        himalayas_task = cls._search_himalayas(query, per_source)

        all_results = await asyncio.gather(
            remoteok_task, arbeitnow_task, jobicy_task, himalayas_task,
            return_exceptions=True
        )

        combined = []
        source_counts = {}
        for result in all_results:
            if isinstance(result, list):
                for job in result:
                    platform = job.get("platform", "Unknown")
                    source_counts[platform] = source_counts.get(platform, 0) + 1
                    if remote_only and not cls.is_remote_job(
                        job.get("location", ""), job.get("title", ""), job.get("description", "")
                    ):
                        if "remote" not in job.get("location", "").lower():
                            continue
                    combined.append(job)

        seen = set()
        deduped = []
        for job in combined:
            key = f"{job['company'].lower().strip()}|{job['title'].lower().strip()}"
            if key not in seen:
                seen.add(key)
                deduped.append(job)

        print(f"Scout results: {source_counts} | Total: {len(deduped)} unique remote jobs")
        return deduped[:limit]

    @classmethod
    def ingest_scouted_job(cls, db: Session, job_data: Dict[str, Any]) -> JobListing:
        profile = db.query(UserProfile).first()
        profile_dict = profile.to_dict() if profile else {}

        existing = db.query(JobListing).filter(
            JobListing.company.ilike(f"%{job_data['company']}%"),
            JobListing.title.ilike(f"%{job_data['title']}%")
        ).first()

        if existing:
            return existing

        score, skills, reasons = CustomizerAgent.calculate_match(
            profile=profile_dict,
            job_title=job_data["title"],
            company=job_data["company"],
            jd_text=job_data["description"]
        )

        job = JobListing(
            title=job_data["title"],
            company=job_data["company"],
            location=job_data.get("location", "Remote"),
            job_type=job_data.get("job_type", "Full-Time"),
            platform=job_data.get("platform", "Greenhouse"),
            url=job_data.get("url", ""),
            salary=job_data.get("salary", ""),
            description=job_data["description"],
            required_skills_json=json.dumps(skills or job_data.get("tags", [])),
            match_score=score,
            match_reasons_json=json.dumps(reasons),
            created_at=datetime.now(timezone.utc)
        )
        db.add(job)
        db.flush()

        job_dict = job.to_dict()
        cover_letter = CustomizerAgent.generate_cover_letter(profile_dict, job_dict)
        custom_answers = CustomizerAgent.answer_screening_questions(profile_dict, job_dict, [
            f"Why are you interested in {job.company}?",
            "Relevant engineering achievements"
        ])

        status = "REVIEW_QUEUE" if score >= 75 else "WISHLIST"
        app = JobApplication(
            job_id=job.id,
            status=status,
            tailored_cover_letter=cover_letter,
            custom_answers_json=json.dumps(custom_answers),
            logs_json=json.dumps([
                {"time": datetime.now(timezone.utc).strftime("%H:%M:%S"), "text": f"Scouted via {job.platform}. Match score: {score}%."}
            ])
        )
        db.add(app)
        db.commit()
        db.refresh(job)

        return job
