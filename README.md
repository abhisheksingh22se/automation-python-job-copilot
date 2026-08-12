# ApplyFlow AI - Autonomous Agentic Job Copilot

ApplyFlow AI is a fully automated job application agent and tracking dashboard. It intelligently applies to LinkedIn Easy Apply jobs matching your exact criteria, tracks your applications locally, and continuously monitors your email inbox for recruiter responses.

Built with Python, FastAPI, Playwright, and SQLAlchemy.

## ✨ Key Features

- **Web Dashboard:** A clean, modern local web UI to monitor live application statistics, review job histories, and configure the agent.
- **Smart LinkedIn Automation:** Authenticates using local Chrome sessions and aggressively filters for Global Remote roles while dynamically skipping Senior, Lead, or generic "Software Engineer" roles to focus on Cloud & DevOps.
- **Automated Form Filling:** Intelligently answers complex screening questions (e.g., US work authorization, salary expectations, years of experience) using your specific profile data.
- **Recruiter Email Sync (IMAP):** Actively connects to your email inbox to scan for application confirmations, interview invitations, and recruiter responses, automatically classifying them in the dashboard.
- **Privacy-First:** Your local database (`app.db`), `.env` secrets, and persistent Chrome sessions are all strictly `.gitignore`'d. Placeholder defaults are used in the codebase to prevent accidental data leaks.

## 🚀 Quick Start

### 1. Prerequisites
Ensure you have Python 3.10+ installed.

### 2. Install Dependencies
```bash
pip install fastapi uvicorn playwright sqlalchemy python-dotenv
playwright install chromium
```

### 3. Setup Configuration
Copy the environment file and set up your base credentials:
```bash
cp .env.example .env
```
Add your LinkedIn and IMAP email credentials to the `.env` file. Do not hardcode your personal information into the source code; the application strictly reads from `.env` or the UI dashboard!

### 4. Authenticate LinkedIn (One-time Setup)
Run the manual login helper to securely cache your session:
```bash
python3 login.py
```
A Chromium window will open. Log into LinkedIn manually (solving any CAPTCHAs). Once logged in, close the browser. The session is now saved securely in your local `data/chrome_profile` directory.

### 5. Launch the Dashboard
Start the local FastAPI server:
```bash
python3 run.py
```
Open your browser and navigate to **`http://127.0.0.1:8000`**.

### 6. Sync Emails & Apply
From the dashboard, navigate to the **Settings** tab to verify your connections, and use the **Recruiter Email Sync** tab to fetch the latest application updates from your inbox.

You can launch a headless or headed application campaign directly from the dashboard or by running `python3 apply_linkedin_now.py`.

## ⚙️ Configuration & Customization
- **Negative Job Filters:** The agent natively skips roles containing terms like "software engineer", "frontend", "backend", "senior", and "lead". Modify these in `apply_linkedin_now.py`.
- **Target Role Setup:** By default, it searches for `DevOps`, `Cloud`, `Platform`, and `Site Reliability Engineer`. 
- **Salary & Sponsorship:** The agent automatically declines US sponsorship and sets competitive global remote salary expectations. Modify `_safe_fill()` logic to tune this.

## 🔒 Security Notice
Do not commit your `app.db`, `chrome_profile`, or `.env` files. The repository uses generic placeholders (e.g., `candidate@example.com`) in the source code to ensure your personal data is never pushed publicly.
