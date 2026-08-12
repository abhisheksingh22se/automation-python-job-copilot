import json
import re
from typing import Dict, Any, List, Tuple


class CustomizerAgent:
    """
    Agent responsible for analyzing Job Descriptions, calculating match scores,
    generating tailored cover letters, and answering custom recruiter screening questions.
    """

    @staticmethod
    def calculate_match(profile: Dict[str, Any], job_title: str, company: str, jd_text: str) -> Tuple[int, List[str], List[str]]:
        """
        Analyzes the Job Description against the User Profile skills and experiences.
        Returns: (match_score: int, required_skills: List[str], match_reasons: List[str])
        """
        user_skills = [s.lower() for s in profile.get("skills", [])]
        user_headline = profile.get("headline", "").lower()
        user_summary = profile.get("summary", "").lower()
        
        # Extract common tech keywords from JD
        common_tech_corpus = [
            "Python", "FastAPI", "Django", "Flask", "TypeScript", "JavaScript", "React", "Next.js",
            "Node.js", "GraphQL", "REST", "PostgreSQL", "MySQL", "MongoDB", "Redis", "Docker",
            "Kubernetes", "AWS", "GCP", "Azure", "CI/CD", "Kafka", "Microservices", "System Design",
            "Distributed Systems", "Machine Learning", "LLM", "AI", "Playwright", "Selenium",
            "Git", "Agile", "Tailwind", "Rust", "Go", "Java", "C++", "Security",
            "DevOps", "DevSecOps", "SRE", "Terraform", "ArgoCD", "Helm", "Prometheus", "Grafana",
            "Linux", "Ansible", "Jenkins", "GitOps", "EKS", "ECS", "EC2", "IAM", "S3", "VPC",
            "CloudFormation", "Snyk", "Trivy", "SonarQube", "Vault", "Istio", "Envoy",
            "Observability", "Monitoring", "Incident Response", "Infrastructure as Code",
            "Zero Trust", "Web3", "Blockchain", "Solidity", "Smart Contracts",
            "Boto3", "Lambda", "CloudWatch", "DataDog", "New Relic", "PagerDuty",
            "GitHub Actions", "GitLab CI", "CircleCI", "Pulumi", "Crossplane",
        ]

        extracted_skills = []
        for tech in common_tech_corpus:
            if re.search(r'\b' + re.escape(tech.lower()) + r'\b', jd_text.lower()) or re.search(r'\b' + re.escape(tech.lower()) + r'\b', job_title.lower()):
                extracted_skills.append(tech)

        if not extracted_skills:
            extracted_skills = ["Software Engineering", "Problem Solving", "System Architecture", "API Design"]

        # Calculate matching skill score
        matched_skills = []
        missing_skills = []
        for tech in extracted_skills:
            if any(tech.lower() in us or us in tech.lower() for us in user_skills):
                matched_skills.append(tech)
            else:
                missing_skills.append(tech)

        base_score = 65
        if extracted_skills:
            skill_ratio = len(matched_skills) / len(extracted_skills)
            score = int(base_score + (skill_ratio * 30))
        else:
            score = 80

        # Title bonus
        if any(w in job_title.lower() for w in [
            "software", "engineer", "developer", "full stack", "backend", "lead", "ai",
            "devops", "devsecops", "sre", "cloud", "platform", "infrastructure",
            "security", "reliability", "kubernetes", "site reliability",
        ]):
            score += 5

        match_score = min(99, max(50, score))

        # Generate actionable match reasons
        match_reasons = []
        if matched_skills:
            match_reasons.append(f"Strong overlap in core technologies: {', '.join(matched_skills[:4])}.")
        if "lead" in job_title.lower() or "senior" in job_title.lower() or "staff" in job_title.lower():
            match_reasons.append("Years of experience and engineering leadership directly align with role seniority.")
        if "remote" in jd_text.lower() or "remote" in profile.get("location", "").lower():
            match_reasons.append("Location and remote work preferences are fully compatible.")
        if len(match_reasons) < 2:
            match_reasons.append("Strong technical foundation and proven track record in distributed software delivery.")

        return match_score, extracted_skills, match_reasons

    @staticmethod
    def generate_cover_letter(profile: Dict[str, Any], job: Dict[str, Any], custom_tone: str = "Confident & Impactful") -> str:
        """
        Generates a tailored, persuasive cover letter matching the target role and company.
        """
        candidate_name = profile.get("full_name", "Candidate")
        title = job.get("title", "Software Engineer")
        company = job.get("company", "the team")
        skills = profile.get("skills", [])
        top_skills = ", ".join(skills[:4]) if skills else "Python, TypeScript, and modern cloud infrastructure"
        
        experiences = profile.get("experience", [])
        recent_exp = experiences[0] if experiences else {}
        recent_company = recent_exp.get("company", "my current company")
        recent_highlights = recent_exp.get("highlights", [])
        achievement = recent_highlights[0] if recent_highlights else "architected high-throughput microservices handling millions of daily events with 99.99% uptime"

        letter = f"""Dear {company} Hiring Team,

I am writing to express my strong enthusiasm for the {title} position at {company}. With a proven track record of architecting scalable distributed systems and delivering intuitive developer-facing applications, I am excited about the prospect of bringing my engineering experience to your high-caliber team.

At {recent_company}, I led core engineering initiatives where I {achievement.lower().rstrip('.')}. Over the course of my career, I have specialized in {top_skills}, focusing on clean architecture, sub-millisecond API response times, and automated CI/CD workflows.

What excites me most about {company} is your commitment to technical excellence and user impact. The challenges outlined for the {title} role align directly with my background in scaling reliable services and turning complex requirements into elegant, maintainable code.

Thank you for your time and consideration. I would welcome the opportunity to discuss how my technical expertise and problem-solving mindset can contribute to {company}'s ongoing success.

Sincerely,
{candidate_name}
{profile.get('email', '')} | {profile.get('phone', '')}
{profile.get('linkedin_url', '')}"""
        return letter

    @staticmethod
    def answer_screening_questions(profile: Dict[str, Any], job: Dict[str, Any], questions: List[str]) -> Dict[str, str]:
        """
        Generates contextual answers for open-ended screening questions on application forms.
        """
        qa_bank = profile.get("qa_bank", {})
        candidate_name = profile.get("full_name", "Candidate")
        company = job.get("company", "the company")
        title = job.get("title", "Software Engineer")
        skills = profile.get("skills", [])

        answers = {}
        for q in questions:
            q_lower = q.lower()
            if "sponsorship" in q_lower or "visa" in q_lower or "authorized" in q_lower:
                answers[q] = qa_bank.get("sponsorship", "No, I am fully authorized to work without sponsorship.")
            elif "salary" in q_lower or "compensation" in q_lower or "desired pay" in q_lower:
                answers[q] = profile.get("salary_expectation", "$155,000 - $185,000 / year")
            elif "notice" in q_lower or "start date" in q_lower or "when can you start" in q_lower:
                answers[q] = profile.get("notice_period", "2 weeks notice")
            elif "why" in q_lower and ("company" in q_lower or "role" in q_lower or company.lower() in q_lower):
                answers[q] = (
                    f"I admire {company}'s focus on innovation and technical craft. The {title} role presents "
                    f"an ideal opportunity for me to apply my expertise in scalable software architecture and contribute to your team's mission."
                )
            elif "years of experience" in q_lower or "how many years" in q_lower:
                answers[q] = "6+ years of production software engineering experience."
            elif "linkedin" in q_lower:
                answers[q] = profile.get("linkedin_url", "")
            elif "github" in q_lower:
                answers[q] = profile.get("github_url", "")
            elif "portfolio" in q_lower or "website" in q_lower:
                answers[q] = profile.get("portfolio_url", "")
            elif "relocate" in q_lower:
                answers[q] = "Open to remote work or relocation."
            elif "describe" in q_lower or "tell us" in q_lower or "experience with" in q_lower:
                answers[q] = (
                    f"I have extensive experience developing production systems with {', '.join(skills[:5])}. "
                    f"In my previous roles, I have led architectural migrations, improved latency by 40%, and mentored engineering team members."
                )
            else:
                answers[q] = (
                    f"With 6+ years of full-stack and backend engineering experience, I am confident in my ability "
                    f"to deliver reliable, high-impact results for {company} in the {title} role."
                )

        return answers
