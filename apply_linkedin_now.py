"""
LinkedIn Easy Apply - Single Persistent Session
Opens ONE Chrome window, authenticates, then applies to jobs sequentially.
This mimics real user behavior and avoids bot detection.
"""
import os
os.environ["PYTHONUNBUFFERED"] = "1"
import sys
sys.stdout.reconfigure(line_buffering=True)
import re
import asyncio
import random
from datetime import datetime

project_root = os.path.abspath(os.path.dirname(__file__))
sys.path.insert(0, project_root)

try:
    from dotenv import load_dotenv
    load_dotenv(os.path.join(project_root, ".env"))
except ImportError:
    pass

from playwright.async_api import async_playwright

LI_AT = os.environ.get("LINKEDIN_LI_AT_COOKIE", "").strip()
CANDIDATE_EMAIL = os.environ.get("CANDIDATE_EMAIL", "abhisheksingh22se@gmail.com")
CANDIDATE_PHONE = os.environ.get("CANDIDATE_PHONE", "+1 (334) 807-6582")
CANDIDATE_LINKEDIN = os.environ.get("CANDIDATE_LINKEDIN", "https://linkedin.com/in/abhisheksingh22sep")
RESUME_PATH = os.path.join(project_root, "CV 2026.pdf")
SCREENSHOT_DIR = os.path.join(project_root, "data", "screenshots")

SEARCH_QUERIES = [
    "DevOps Engineer",
    "DevSecOps Engineer",
    "Cloud Engineer",
    "Platform Engineer",
    "Site Reliability Engineer",
    "Kubernetes Engineer",
    "Infrastructure Engineer",
    "Cloud Security Engineer",
    "SRE Engineer",
    "AWS Engineer",
    "Terraform Engineer",
    "Security Engineer DevOps",
]

os.makedirs(SCREENSHOT_DIR, exist_ok=True)


def _get_experience_years(field_text):
    """Return realistic years of experience based on CV for Abhishek Kumar Singh."""
    t = field_text.lower()
    if any(k in t for k in ["python", "scripting", "programming", "software development", "software engineer"]):
        return 3
    if any(k in t for k in ["kubernetes", "k8s", "docker", "container"]):
        return 1
    if any(k in t for k in ["aws", "cloud", "ec2", "s3", "lambda"]):
        return 1
    if any(k in t for k in ["terraform", "infrastructure as code", "iac"]):
        return 1
    if any(k in t for k in ["devops", "devsecops", "ci/cd", "cicd", "ci cd"]):
        return 1
    if any(k in t for k in ["security", "cybersecurity", "devsecops"]):
        return 2
    if any(k in t for k in ["linux", "unix", "bash", "shell"]):
        return 2
    if any(k in t for k in ["git", "github", "version control"]):
        return 3
    if any(k in t for k in ["jenkins", "argocd", "helm"]):
        return 1
    if any(k in t for k in ["prometheus", "grafana", "monitoring", "observability"]):
        return 1
    if any(k in t for k in ["data science", "machine learning", "ml", "analytics"]):
        return 1
    if any(k in t for k in ["hadoop", "spark", "big data"]):
        return 0
    if any(k in t for k in ["java", "c++", "c#", "ruby", "go ", "golang", "rust"]):
        return 0
    if any(k in t for k in ["site reliability", "sre"]):
        return 1
    if any(k in t for k in ["platform engineer"]):
        return 1
    if any(k in t for k in ["web3", "blockchain", "smart contract", "solidity"]):
        return 1
    if any(k in t for k in ["mongodb", "sql", "database", "postgres"]):
        return 1
    if any(k in t for k in ["fastapi", "flask", "django", "rest api"]):
        return 1
    return 1


async def _safe_fill(el, value, timeout_ms=3000):
    try:
        await asyncio.wait_for(el.fill(value), timeout=timeout_ms/1000)
    except (asyncio.TimeoutError, Exception):
        pass


async def _fill_form_fields(page, company):
    for phone_input in await page.query_selector_all("input[id*='phone'], input[name*='phone'], input[id*='phoneNumber']"):
        try:
            val = await phone_input.input_value()
            if not val or len(val) < 5:
                await _safe_fill(phone_input, CANDIDATE_PHONE)
        except Exception:
            pass

    for email_input in await page.query_selector_all("input[type='email'], input[id*='email'], input[name*='email']"):
        try:
            val = await email_input.input_value()
            if not val:
                await _safe_fill(email_input, CANDIDATE_EMAIL)
        except Exception:
            pass

    if os.path.exists(RESUME_PATH):
        for file_input in await page.query_selector_all("input[type='file']"):
            try:
                await asyncio.wait_for(
                    file_input.set_input_files(RESUME_PATH), timeout=5
                )
                await asyncio.sleep(0.5)
            except (asyncio.TimeoutError, Exception):
                pass

    for inp in await page.query_selector_all("input[type='text'], input[type='number']"):
        try:
            val = await inp.input_value()
            if val:
                continue
            label_text = ""
            inp_id = await inp.get_attribute("id") or ""
            if inp_id:
                label_el = await page.query_selector(f"label[for='{inp_id}']")
                if label_el:
                    label_text = (await label_el.inner_text()).strip().lower()

            aria_label = (await inp.get_attribute("aria-label") or "").lower()
            combined = f"{label_text} {aria_label} {inp_id.lower()}"

            if any(k in combined for k in ["year", "experience", "how many"]):
                yrs = _get_experience_years(combined)
                await _safe_fill(inp, str(yrs))
            elif "city" in combined or "location" in combined:
                await _safe_fill(inp, "Remote")
            elif "salary" in combined or "compensation" in combined or "pay" in combined:
                await _safe_fill(inp, "65000")
            elif "gpa" in combined or "grade" in combined:
                await _safe_fill(inp, "3.7")
            elif "linkedin" in combined:
                await _safe_fill(inp, CANDIDATE_LINKEDIN)
            elif "github" in combined:
                await _safe_fill(inp, "https://github.com/abhisheksingh22se")
            elif "website" in combined or "portfolio" in combined:
                await _safe_fill(inp, "https://abhishek-ops.vercel.app")
            elif "notice" in combined or "start" in combined:
                await _safe_fill(inp, "Immediately")
            elif "visa" in combined or "sponsor" in combined:
                await _safe_fill(inp, "No")
            else:
                await _safe_fill(inp, "1")
        except Exception:
            pass

    for ta in await page.query_selector_all("textarea"):
        try:
            val = await ta.input_value()
            if not val:
                await _safe_fill(
                    ta,
                    f"As a Cloud & DevSecOps Engineer with a Master's in Computer Science "
                    f"(Cybersecurity), I bring hands-on experience architecting zero-trust "
                    f"infrastructure on AWS using Terraform, Kubernetes, and GitOps pipelines "
                    f"with ArgoCD. I have built event-driven AIOps remediation engines and "
                    f"shift-left security gates (Trivy, Snyk) in CI/CD. I am excited about "
                    f"contributing to {company}'s engineering goals.",
                )
        except Exception:
            pass

    for fieldset in await page.query_selector_all("fieldset, .fb-dash-form-element"):
        try:
            fieldset_text = (await fieldset.inner_text()).lower()

            is_cert_question = any(k in fieldset_text for k in [
                "certification", "certified", "license", "pmp", "cka", "ckad",
                "cissp", "cism", "comptia",
            ])
            is_auth_question = any(k in fieldset_text for k in [
                "authorized", "legally", "work authorization", "right to work",
                "eligible to work", "sponsorship",
            ])
            is_willing_question = any(k in fieldset_text for k in [
                "willing to", "relocate", "travel", "commute", "background check",
                "drug test", "remote",
            ])

            if is_cert_question:
                no_radio = await fieldset.query_selector(
                    "input[type='radio'][value='No'], input[type='radio'][value='no']"
                )
                if no_radio:
                    await no_radio.check()
                    continue

            is_sponsor_question = any(k in fieldset_text for k in ["sponsorship", "sponsor", "visa"])
            is_us_auth = any(k in fieldset_text for k in ["united states", " u.s.", " us ", "in the us"])

            if is_sponsor_question:
                no_radio = await fieldset.query_selector("input[type='radio'][value='No'], input[type='radio'][value='no']")
                if no_radio:
                    await no_radio.check()
                    continue

            if is_auth_question:
                if is_us_auth:
                    no_radio = await fieldset.query_selector("input[type='radio'][value='No'], input[type='radio'][value='no']")
                    if no_radio:
                        await no_radio.check()
                else:
                    yes_radio = await fieldset.query_selector("input[type='radio'][value='Yes'], input[type='radio'][value='yes']")
                    if yes_radio:
                        await yes_radio.check()
                continue

            if is_willing_question:
                yes_radio = await fieldset.query_selector(
                    "input[type='radio'][value='Yes'], input[type='radio'][value='yes']"
                )
                if yes_radio:
                    await yes_radio.check()
                    continue

            yes_radio = await fieldset.query_selector(
                "input[type='radio'][value='Yes'], input[type='radio'][value='yes'], "
                "input[type='radio'][value='true'], input[type='radio'][value='True']"
            )
            if yes_radio:
                await yes_radio.check()
                continue

            radios = await fieldset.query_selector_all("input[type='radio']")
            if radios:
                await radios[0].check()
        except Exception:
            pass

    for sel in await page.query_selector_all("select"):
        try:
            val = await sel.input_value()
            if val and val != "Select an option":
                continue

            sel_id = await sel.get_attribute("id") or ""
            label_text = ""
            if sel_id:
                label_el = await page.query_selector(f"label[for='{sel_id}']")
                if label_el:
                    label_text = (await label_el.inner_text()).strip().lower()

            options = await sel.query_selector_all("option")
            option_texts = []
            for opt in options:
                opt_text = (await opt.inner_text()).strip().lower()
                opt_val = await opt.get_attribute("value") or ""
                option_texts.append((opt_text, opt_val))

            chosen = None
            for opt_text, opt_val in option_texts:
                if opt_text == "yes" or opt_val == "Yes":
                    chosen = opt_val or opt_text
                    break

            if not chosen:
                for opt_text, opt_val in option_texts:
                    if opt_val and opt_text not in ["", "select an option", "-- select --"]:
                        chosen = opt_val
                        break

            if chosen:
                await sel.select_option(chosen)
        except Exception:
            pass


async def fill_easy_apply_form(page, company):
    on_review = False
    for step_num in range(1, 12):
        print(f"    Step {step_num}: {'Review page' if on_review else 'Filling fields'}...", flush=True)
        await asyncio.sleep(1.0)

        modal = await page.query_selector(
            ".jobs-easy-apply-modal, .artdeco-modal, [role='dialog']"
        )
        if modal:
            try:
                await modal.evaluate("el => el.scrollTop = el.scrollHeight")
            except Exception:
                pass
            await asyncio.sleep(0.5)

        submit_btn = None
        for s_sel in [
            "button[aria-label*='Submit application']",
            "button:has-text('Submit application')",
            "footer button:has-text('Submit')",
        ]:
            try:
                btn = await page.query_selector(s_sel)
                if btn:
                    try:
                        vis = await btn.is_visible()
                    except Exception:
                        vis = True
                    if vis:
                        submit_btn = btn
                        break
            except Exception:
                pass

        if submit_btn:
            return "submit", submit_btn

        if not on_review:
            try:
                await asyncio.wait_for(_fill_form_fields(page, company), timeout=30)
            except asyncio.TimeoutError:
                print(f"    Form fill timed out at step {step_num}", flush=True)

        if on_review:
            for s_sel in [
                "button[aria-label*='Submit application']",
                "button:has-text('Submit application')",
                "footer button:has-text('Submit')",
            ]:
                try:
                    btn = await page.query_selector(s_sel)
                    if btn:
                        return "submit", btn
                except Exception:
                    pass
            if step_num >= 6:
                return "stuck", None
            await asyncio.sleep(1.5)
            continue

        for nav_sel in [
            "button[aria-label*='Review']",
            "button:has-text('Review')",
            "button[aria-label*='Continue to next']",
            "button:has-text('Next')",
            "button:has-text('Continue')",
            "footer button.artdeco-button--primary",
        ]:
            try:
                nav_btn = await page.query_selector(nav_sel)
                if nav_btn and await nav_btn.is_visible():
                    is_review = "review" in nav_sel.lower()
                    await nav_btn.click()
                    print(f"    Clicked: {nav_sel.split(':')[-1][:30]}", flush=True)
                    await asyncio.sleep(2.0)
                    if is_review:
                        on_review = True
                    break
            except Exception:
                continue
        else:
            return "stuck", None

    return "stuck", None


async def apply_from_search(page, query, max_applies=3):
    applied = []
    clean_q = re.sub(r'[^a-zA-Z0-9\s]', ' ', query).strip()
    search_url = (
        f"https://www.linkedin.com/jobs/search/?"
        f"keywords={clean_q.replace(' ', '%20')}"
        f"&f_WT=2&f_AL=true&sortBy=DD&geoId=92000000&location=Worldwide"
    )

    print(f"\n  Searching: '{clean_q}' (Remote, Easy Apply, Worldwide)", flush=True)

    try:
        await page.goto(search_url, timeout=30000, wait_until="commit")
    except Exception as e:
        print(f"  SKIP: Could not load search page: {e}")
        return applied

    for wait_i in range(12):
        await asyncio.sleep(2.0)
        cards_check = await page.query_selector_all(
            ".job-card-container, .scaffold-layout__list-item, "
            ".jobs-search-results__list-item"
        )
        if cards_check:
            break
        no_results = await page.query_selector("text='No matching jobs found'")
        if no_results:
            break

    if "login" in page.url or "authwall" in page.url:
        print("  SKIP: Redirected to login. Session may be expired.")
        return applied

    no_results = await page.query_selector("text='No matching jobs found'")
    if no_results:
        print("  No matching jobs found for this query.")
        return applied

    job_cards = await page.query_selector_all(
        ".job-card-container, .scaffold-layout__list-item, "
        ".jobs-search-results__list-item, li.ember-view"
    )
    print(f"  Found {len(job_cards)} job cards")

    for i, card in enumerate(job_cards[:max_applies * 2]):
        if len(applied) >= max_applies:
            break

        try:
            card_text = (await card.inner_text()).strip()
        except Exception:
            continue

        if "easy apply" not in card_text.lower():
            continue

        lines = [l.strip() for l in card_text.split('\n') if l.strip()]
        card_title = lines[0] if lines else "Unknown"
        card_company = lines[1] if len(lines) > 1 else "Unknown"

        if any(skip in card_text.lower() for skip in ["on-site", "hybrid", "in-office"]):
            continue

        card_title_lower = card_title.lower()
        if any(skip in card_title_lower for skip in ["senior", "sr", "sr.", "lead", "principal", "manager", "director", "head"]):
            print(f"\n  [{i+1}] SKIP: {card_title} (Senior/Lead role)")
            continue

        if any(skip in card_title_lower for skip in ["software", "frontend", "front-end", "backend", "back-end", "full stack", "full-stack", "web developer"]):
            print(f"\n  [{i+1}] SKIP: {card_title} (Software/Web dev role)")
            continue

        print(f"\n  [{i+1}] {card_title} at {card_company}")

        try:
            await card.click()
            await asyncio.sleep(2.5)
        except Exception:
            continue

        error_el = await page.query_selector("text='We experienced an error'")
        if error_el:
            print(f"    SKIP: LinkedIn error on this listing")
            continue

        easy_apply_btn = None
        for btn_sel in [
            "button.jobs-apply-button",
            "button:has-text('Easy Apply')",
            "button[aria-label*='Easy Apply']",
        ]:
            try:
                btn = await page.query_selector(btn_sel)
                if btn and await btn.is_visible():
                    easy_apply_btn = btn
                    break
            except Exception:
                continue

        if not easy_apply_btn:
            print(f"    SKIP: No Easy Apply button")
            continue

        try:
            await easy_apply_btn.click()
            await asyncio.sleep(random.uniform(3.0, 6.0))
        except Exception as e:
            print(f"    SKIP: Could not click Easy Apply: {e}")
            continue

        already_applied = await page.query_selector("text='You already applied'")
        if already_applied:
            print(f"    SKIP: Already applied")
            dismiss = await page.query_selector("button[aria-label*='Dismiss'], button:has-text('Done')")
            if dismiss:
                try:
                    await dismiss.click()
                except Exception:
                    pass
            await asyncio.sleep(1.0)
            continue

        status, submit_btn = await fill_easy_apply_form(page, card_company)

        ts = datetime.now().strftime("%Y%m%d_%H%M%S")
        safe_co = re.sub(r'[^a-zA-Z0-9_-]', '', card_company.replace(' ', '_'))
        ss_path = os.path.join(SCREENSHOT_DIR, f"linkedin_apply_{safe_co}_{ts}.png")

        if status == "submit" and submit_btn:
            try:
                await page.screenshot(path=ss_path, full_page=False)
            except Exception:
                pass

            print(f"    SUBMITTING application to {card_company}...")
            try:
                await submit_btn.click()
                await asyncio.sleep(random.uniform(4.0, 7.0))
            except Exception:
                pass

            success_el = await page.query_selector(
                "text='Your application was sent', text='Application submitted'"
            )
            if success_el:
                print(f"    SUCCESS: Applied to {card_title} at {card_company}!")
            else:
                print(f"    SUBMITTED: Application sent to {card_company}")

            applied.append({"title": card_title, "company": card_company, "screenshot": ss_path})

            dismiss = await page.query_selector(
                "button[aria-label*='Dismiss'], button:has-text('Done'), button:has-text('Not now')"
            )
            if dismiss:
                try:
                    await dismiss.click()
                except Exception:
                    pass
            await asyncio.sleep(random.uniform(6.0, 12.0))
        else:
            try:
                await page.screenshot(path=ss_path, full_page=False)
            except Exception:
                pass
            print(f"    STUCK: Could not complete form for {card_company}")
            dismiss = await page.query_selector(
                "button[aria-label*='Dismiss'], button:has-text('Discard'), "
                "button[aria-label*='close'], .artdeco-modal__dismiss"
            )
            if dismiss:
                try:
                    await dismiss.click()
                    await asyncio.sleep(1.0)
                    discard_btn = await page.query_selector("button:has-text('Discard')")
                    if discard_btn:
                        await discard_btn.click()
                        await asyncio.sleep(1.0)
                except Exception:
                    pass

    return applied


async def main():
    if not LI_AT:
        print("ERROR: No LINKEDIN_LI_AT_COOKIE set in .env")
        return

    print("=" * 65)
    print("  LinkedIn Easy Apply - Automated Campaign")
    print(f"  Started: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print("  Mode: Single persistent Chrome session")
    print("=" * 65)

    p = await async_playwright().start()

    user_data_dir = os.path.join(project_root, "data", "chrome_profile")
    os.makedirs(user_data_dir, exist_ok=True)

    context = await p.chromium.launch_persistent_context(
        user_data_dir=user_data_dir,
        headless=False,
        viewport={"width": 1366, "height": 900},
        ignore_https_errors=True,
    )

    browser = None
    page = context.pages[0] if context.pages else await context.new_page()

    logged_in = False
    # Check if we are already logged in via persistent Chrome session cookies
    print("\n  Checking active session...", flush=True)
    try:
        await page.goto("https://www.linkedin.com/feed/", timeout=20000, wait_until="commit")
        await asyncio.sleep(4.0)
        if "login" not in page.url and "authwall" not in page.url and "checkpoint" not in page.url:
            logged_in = True
            print("  Active session restored from Chrome profile storage.", flush=True)
    except Exception as e:
        print(f"  Initial session check warning: {e}", flush=True)

    if not logged_in:
        print("  Session not active. Injecting cookie from .env...", flush=True)
        try:
            await page.goto("https://www.linkedin.com", timeout=15000, wait_until="commit")
            await asyncio.sleep(2.0)
        except Exception:
            pass

        await context.add_cookies([{
            "name": "li_at",
            "value": LI_AT,
            "domain": ".linkedin.com",
            "path": "/",
        }])

        try:
            await page.goto("https://www.linkedin.com/feed/", timeout=20000, wait_until="commit")
            await asyncio.sleep(4.0)
            if "login" not in page.url and "authwall" not in page.url and "checkpoint" not in page.url:
                logged_in = True
                print("  Successfully logged in via .env cookie.", flush=True)
        except Exception as e:
            print(f"  Post-cookie feed navigation error: {e}", flush=True)

    if not logged_in:
        li_email = os.environ.get("LINKEDIN_EMAIL", "")
        li_pass = os.environ.get("LINKEDIN_PASSWORD", "")
        if li_email and li_pass:
            print("  Cookie failed. Trying email/password login...", flush=True)
            try:
                await page.goto("https://www.linkedin.com/login", timeout=15000, wait_until="domcontentloaded")
                await asyncio.sleep(2.0)
                email_field = await page.query_selector("#username")
                pass_field = await page.query_selector("#password")
                if email_field and pass_field:
                    await email_field.fill(li_email)
                    await asyncio.sleep(0.5)
                    await pass_field.fill(li_pass)
                    await asyncio.sleep(0.5)
                    login_btn = await page.query_selector("button[type='submit']")
                    if login_btn:
                        await login_btn.click()
                        await asyncio.sleep(5.0)
                        if "feed" in page.url or "jobs" in page.url:
                            logged_in = True
                            print("  Logged in with email/password!", flush=True)
                        elif "checkpoint" in page.url:
                            print("  LinkedIn needs verification — complete it in the browser window...", flush=True)
                            for _ in range(30):
                                await asyncio.sleep(2.0)
                                if "feed" in page.url or "jobs" in page.url:
                                    logged_in = True
                                    print("  Verification complete!", flush=True)
                                    break
            except Exception as e:
                print(f"  Login error: {e}", flush=True)

    if not logged_in:
        print("  FAILED: Could not authenticate.", flush=True)
        await context.close()
        await p.stop()
        return

    print(f"  Authenticated! URL: {page.url}", flush=True)
    await asyncio.sleep(2.0)

    all_applied = []
    for query in SEARCH_QUERIES:
        results = await apply_from_search(page, query, max_applies=100)
        all_applied.extend(results)
        if results:
            print(f"\n  Applied to {len(results)} jobs for '{query}'")
        delay = random.randint(20, 45)
        print(f"  Waiting {delay} seconds before searching next query...", flush=True)
        await asyncio.sleep(delay)

    print("\n" + "=" * 65)
    print(f"  Campaign Complete!")
    print(f"  Total applications submitted: {len(all_applied)}")
    for app in all_applied:
        print(f"    - {app['title']} at {app['company']}")
    print("=" * 65)

    await context.close()
    await p.stop()


if __name__ == "__main__":
    asyncio.run(main())
