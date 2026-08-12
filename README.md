# ApplyFlow AI - LinkedIn Easy Apply Automation

Fully automated LinkedIn Easy Apply bot that searches for **100% remote jobs worldwide** and applies using your resume. Built with Python + Playwright.

## What It Does

- Opens a real Chrome browser (not headless - LinkedIn blocks bots)
- Authenticates with your LinkedIn session cookie
- Searches 12 job categories: DevOps, DevSecOps, Cloud, SRE, Platform, Kubernetes, Infrastructure, Security, AWS, Terraform
- Filters for **Remote only + Easy Apply only + Worldwide**
- Fills all form fields automatically (experience, phone, email, resume upload, radio buttons, dropdowns, cover text)
- Answers screening questions based on your real CV (not generic answers)
- Takes a screenshot before each submission as proof
- Handles multi-step forms, Review pages, and modal scrolling

## Quick Start

### 1. Install Python 3.10+

Download from [python.org](https://www.python.org/downloads/) if you don't have it.

### 2. Install Dependencies

```bash
pip install playwright python-dotenv
playwright install chromium
```

### 3. Set Up Your Credentials

Copy the example env file and fill in your details:

```bash
cp .env.example .env
```

Edit `.env` with your info:

```
LINKEDIN_EMAIL=your_email@gmail.com
LINKEDIN_PASSWORD=your_password
LINKEDIN_LI_AT_COOKIE=paste_cookie_here
CANDIDATE_NAME=Your Name
CANDIDATE_EMAIL=your_email@gmail.com
CANDIDATE_PHONE=+1 (000) 000-0000
CANDIDATE_LINKEDIN=https://linkedin.com/in/your-profile
```

### 4. Get Your LinkedIn li_at Cookie

1. Open Chrome and go to [linkedin.com](https://www.linkedin.com) - make sure you're logged in
2. Press **F12** to open Developer Tools
3. Go to **Application** tab (or **Storage** in Firefox)
4. Click **Cookies** > **https://www.linkedin.com**
5. Find the cookie named **`li_at`**
6. Copy its **Value** and paste it in your `.env` file

> The cookie expires every few days. When the script says "Redirected to login", grab a fresh one.

### 5. Add Your Resume

Place your resume PDF in the project root and update the path in `apply_linkedin_now.py` line 29:

```python
RESUME_PATH = os.path.join(project_root, "Your Resume.pdf")
```

### 6. Customize Experience Answers

Edit the `_get_experience_years()` function (line 50) to match YOUR real experience:

```python
def _get_experience_years(field_text):
    t = field_text.lower()
    if any(k in t for k in ["python", "programming"]):
        return 3  # <-- your years of Python experience
    if any(k in t for k in ["aws", "cloud"]):
        return 1  # <-- your years of AWS experience
    # ... add more as needed
    return 1  # default fallback
```

### 7. Run It

```bash
python apply_linkedin_now.py
```

A Chrome window will open. The script handles everything automatically. If LinkedIn shows a CAPTCHA or phone verification, just complete it in the browser - the script waits up to 60 seconds.

## Configuration

### Change Job Search Queries

Edit `SEARCH_QUERIES` at line 32 in `apply_linkedin_now.py`:

```python
SEARCH_QUERIES = [
    "DevOps Engineer",
    "Frontend Developer",
    "Data Scientist",
    # Add whatever roles you want
]
```

### Change Applications Per Query

Edit line 621:

```python
results = await apply_from_search(page, query, max_applies=5)  # change 5 to whatever
```

### Change Default Answers

In `_fill_form_fields()` (line 99), customize:
- **Salary expectation**: line 147 (default: "120000")
- **GPA**: line 149 (default: "3.7")
- **GitHub**: line 153
- **Website/Portfolio**: line 155
- **Cover letter text**: line 171

## Files

```
apply_linkedin_now.py    # Main automation script (run this)
.env                     # Your credentials (DO NOT SHARE)
.env.example             # Template for .env
CV 2026.pdf              # Your resume PDF
requirements_local.txt   # Minimal pip dependencies
data/screenshots/        # Proof screenshots (auto-created)
data/chrome_profile/     # Browser session data (auto-created)
```

## Troubleshooting

| Problem | Fix |
|---------|-----|
| "Redirected to login" | Your li_at cookie expired. Get a fresh one from browser DevTools |
| "No matching jobs found" | Try broader search queries, or LinkedIn may be rate-limiting |
| Blank browser window | Make sure `headless=False` is set (line 545) |
| Form gets stuck | Some jobs have custom questions the bot can't answer. It auto-skips these |
| CAPTCHA appears | Complete it manually in the browser window. Script waits for you |

## Important Notes

- **Run in headed mode only** - LinkedIn detects and blocks headless browsers
- **Don't run 24/7** - LinkedIn may flag your account for suspicious activity
- **Review screenshots** in `data/screenshots/` to verify applications went through correctly
- **Your `.env` file contains secrets** - never commit or share it

## License

MIT - Use at your own risk. This tool is for educational purposes. LinkedIn may restrict accounts that use automation.
