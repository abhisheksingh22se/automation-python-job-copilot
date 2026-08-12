import os
import re
import asyncio
import random
import urllib.parse
import httpx
from datetime import datetime, timezone
from typing import Dict, Any, List, Optional, Callable
from bs4 import BeautifulSoup
from playwright.async_api import async_playwright

from backend.agent.customizer_agent import CustomizerAgent


class LinkedInAgent:
    """
    LinkedIn Copilot:
    - Job search via LinkedIn's public guest API (no auth needed, avoids bot detection)
    - Easy Apply automation via Playwright with session cookie auth
    """

    STEALTH_ARGS = [
        "--disable-blink-features=AutomationControlled",
        "--no-sandbox",
        "--disable-setuid-sandbox",
        "--disable-infobars",
        "--disable-dev-shm-usage",
        "--no-first-run",
        "--no-zygote",
        "--disable-gpu",
    ]

    @classmethod
    async def _create_warmed_browser(cls, settings: Dict[str, Any], force_headed: bool = False):
        p = await async_playwright().start()
        is_cloud = bool(os.environ.get("RAILWAY_ENVIRONMENT") or os.environ.get("RENDER") or os.environ.get("FLY_APP_NAME"))
        use_headless = is_cloud and not force_headed
        
        project_root = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
        user_data_dir = os.path.join(project_root, "data", "chrome_profile")
        os.makedirs(user_data_dir, exist_ok=True)
        
        launch_args = dict(
            headless=use_headless, 
            args=cls.STEALTH_ARGS,
            ignore_default_args=["--enable-automation"]
        )
        
        try:
            context = await p.chromium.launch_persistent_context(
                user_data_dir=user_data_dir,
                channel="chrome" if not is_cloud else None,
                viewport={"width": 1366, "height": 900},
                locale="en-US",
                timezone_id="America/New_York",
                ignore_https_errors=True,
                user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36",
                **launch_args
            )
        except Exception:
            context = await p.chromium.launch_persistent_context(
                user_data_dir=user_data_dir,
                viewport={"width": 1366, "height": 900},
                locale="en-US",
                timezone_id="America/New_York",
                ignore_https_errors=True,
                user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36",
                **launch_args
            )
            
        page = context.pages[0] if context.pages else await context.new_page()

        await page.add_init_script("""
            Object.defineProperty(navigator, 'webdriver', {get: () => undefined});
            Object.defineProperty(navigator, 'plugins', {get: () => [1, 2, 3, 4, 5]});
            Object.defineProperty(navigator, 'languages', {get: () => ['en-US', 'en']});
            window.chrome = {runtime: {}, loadTimes: function(){}, csi: function(){}};
            Object.defineProperty(navigator, 'maxTouchPoints', {get: () => 0});
        """)

        # Check if already logged in via persistent session cookies
        logged_in = False
        try:
            await page.goto("https://www.linkedin.com/feed/", timeout=20000, wait_until="commit")
            await asyncio.sleep(2.0)
            if "login" not in page.url and "authwall" not in page.url and "checkpoint" not in page.url:
                logged_in = True
        except Exception:
            pass

        # Fallback to cookie injection if not logged in
        if not logged_in:
            li_at = settings.get("linkedin_li_at_cookie", "").strip()
            if li_at and li_at != "***":
                try:
                    await page.goto("https://www.linkedin.com/login", timeout=15000, wait_until="domcontentloaded")
                    await asyncio.sleep(1.5)
                except Exception:
                    pass

                await context.add_cookies([{
                    "name": "li_at",
                    "value": li_at,
                    "domain": ".linkedin.com",
                    "path": "/",
                }])

                try:
                    await page.goto("https://www.linkedin.com/feed/", timeout=20000, wait_until="commit")
                    await asyncio.sleep(2.5)
                    if "login" not in page.url and "authwall" not in page.url and "checkpoint" not in page.url:
                        logged_in = True
                except Exception:
                    pass

        # Browser object wrapper for compat
        class BrowserContextWrapper:
            def __init__(self, ctx):
                self.ctx = ctx
            async def close(self):
                await self.ctx.close()

        return p, BrowserContextWrapper(context), context, page

    @classmethod
    async def verify_connection(cls, settings: Dict[str, Any]) -> Dict[str, Any]:
        try:
            p, browser, context, page = await cls._create_warmed_browser(settings)

            current_url = page.url
            is_logged_in = (
                any(path in current_url for path in ["/feed", "/mynetwork", "/in/", "/jobs"])
                and "login" not in current_url
                and "authwall" not in current_url
                and "checkpoint" not in current_url
            )

            profile_name = "LinkedIn User"
            if is_logged_in:
                for selector in [
                    ".feed-identity-module__actor-meta a",
                    ".feed-identity-module__actor-meta",
                    ".profile-rail-card__actor-link",
                ]:
                    try:
                        el = await page.query_selector(selector)
                        if el:
                            text = (await el.inner_text()).strip()
                            if text and len(text) > 1:
                                profile_name = text.split("\n")[0]
                                break
                    except Exception:
                        continue

            await browser.close()
            await p.stop()

            if is_logged_in:
                return {
                    "connected": True,
                    "profile_name": profile_name,
                    "message": f"Successfully authenticated with LinkedIn as {profile_name}."
                }
            else:
                li_at = settings.get("linkedin_li_at_cookie", "").strip()
                if not li_at:
                    msg = "No active session in Chrome profile and no li_at cookie provided. Please log in manually using 'python3 login.py'."
                else:
                    msg = "LinkedIn session cookie expired or invalid. Please refresh your li_at cookie or log in manually using the login helper."

                return {
                    "connected": False,
                    "message": msg
                }
        except Exception as e:
            return {
                "connected": False,
                "error": str(e),
                "message": f"LinkedIn connection error: {str(e)}"
            }

    @classmethod
    async def search_remote_jobs(
        cls,
        keywords: str,
        settings: Dict[str, Any],
        profile: Dict[str, Any],
        limit: int = 10,
        easy_apply_only: bool = True,
        date_filter: str = "past_week",
        log_callback: Optional[Callable[[str, str], Any]] = None
    ) -> List[Dict[str, Any]]:
        async def emit(step: str, msg: str):
            if log_callback:
                if asyncio.iscoroutinefunction(log_callback):
                    await log_callback(step, msg)
                else:
                    log_callback(step, msg)

        date_map = {
            "past_24h": "r86400",
            "past_week": "r604800",
            "past_month": "r2592000",
            "any": ""
        }
        tpr = date_map.get(date_filter, "r604800")

        await emit("LINKEDIN_SEARCH", f"Searching LinkedIn for '{keywords}' (Remote, Easy Apply: {easy_apply_only})...")

        params = {
            "keywords": keywords,
            "location": "Worldwide",
            "f_WT": "2",
            "sortBy": "DD",
            "start": "0",
        }
        if tpr:
            params["f_TPR"] = tpr

        results = []
        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36",
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            "Accept-Language": "en-US,en;q=0.9",
            "Referer": "https://www.linkedin.com/jobs/search/",
        }

        try:
            async with httpx.AsyncClient(timeout=15.0, follow_redirects=True) as client:
                for page_start in range(0, min(limit, 25), 25):
                    params["start"] = str(page_start)
                    url = f"https://www.linkedin.com/jobs-guest/jobs/api/seeMoreJobPostings/search?{urllib.parse.urlencode(params)}"
                    resp = await client.get(url, headers=headers)

                    if resp.status_code == 429:
                        await emit("LINKEDIN_RATE_LIMIT", "LinkedIn rate limited. Waiting before retry...")
                        await asyncio.sleep(10)
                        resp = await client.get(url, headers=headers)

                    if resp.status_code != 200:
                        await emit("LINKEDIN_WARN", f"LinkedIn returned status {resp.status_code}. Trying alternate approach...")
                        break

                    soup = BeautifulSoup(resp.text, "html.parser")
                    cards = soup.find_all("li")

                    await emit("LINKEDIN_PARSING", f"Found {len(cards)} listings on LinkedIn page.")

                    for card in cards:
                        try:
                            title_el = card.find("h3", class_="base-search-card__title")
                            company_el = card.find("h4", class_="base-search-card__subtitle")
                            loc_el = card.find("span", class_="job-search-card__location")
                            link_el = card.find("a", class_="base-card__full-link")

                            title = title_el.get_text(strip=True) if title_el else ""
                            company = company_el.get_text(strip=True) if company_el else ""
                            if not title or not company:
                                continue

                            location = loc_el.get_text(strip=True) if loc_el else "Remote"
                            href = link_el.get("href", "") if link_el else ""

                            job_id = ""
                            card_div = card.find("div", {"data-entity-urn": True})
                            if card_div:
                                urn = card_div.get("data-entity-urn", "")
                                job_id = urn.split(":")[-1] if ":" in urn else ""

                            if href:
                                href = href.split("?")[0]

                            if not href and job_id:
                                href = f"https://www.linkedin.com/jobs/view/{job_id}/"

                            desc_text = f"Remote position at {company}: {title}."
                            snippet_el = card.find("p", class_="job-search-card__snippet")
                            if snippet_el:
                                desc_text = snippet_el.get_text(strip=True)

                            score, skills, reasons = CustomizerAgent.calculate_match(
                                profile=profile,
                                job_title=title,
                                company=company,
                                jd_text=desc_text
                            )

                            results.append({
                                "title": title,
                                "company": company,
                                "location": location,
                                "job_type": "Full-Time (100% Remote)",
                                "platform": "LinkedIn",
                                "url": href or f"https://www.linkedin.com/jobs/search/?keywords={urllib.parse.quote(title)}",
                                "salary": "",
                                "description": desc_text,
                                "required_skills": skills,
                                "match_score": score,
                                "match_reasons": reasons,
                                "easy_apply": easy_apply_only,
                            })

                            if len(results) >= limit:
                                break
                        except Exception:
                            continue

                    if len(results) >= limit:
                        break
                    await asyncio.sleep(2.0)

        except Exception as e:
            await emit("LINKEDIN_ERROR", f"LinkedIn search error: {e}")

        await emit("LINKEDIN_DONE", f"LinkedIn search complete. Found {len(results)} positions.")
        return results[:limit]

    @classmethod
    async def execute_easy_apply(
        cls,
        job: Dict[str, Any],
        profile: Dict[str, Any],
        resume_pdf_path: str,
        settings: Dict[str, Any],
        screenshot_dir: str,
        log_callback: Optional[Callable[[str, str, Optional[str]], Any]] = None,
        dry_run: bool = False
    ) -> Dict[str, Any]:
        async def emit(step: str, msg: str, screenshot: Optional[str] = None):
            if log_callback:
                if asyncio.iscoroutinefunction(log_callback):
                    await log_callback(step, msg, screenshot)
                else:
                    log_callback(step, msg, screenshot)

        company = job.get("company", "Employer")
        title = job.get("title", "Remote Engineer")
        url = job.get("url", "")


        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        sanitized_company = "".join(c for c in company if c.isalnum() or c in ('_', '-'))
        screenshot_filename = f"linkedin_apply_{sanitized_company}_{timestamp}.png"
        screenshot_full_path = os.path.join(screenshot_dir, screenshot_filename)
        relative_screenshot = f"/data/screenshots/{screenshot_filename}"

        await emit("LINKEDIN_INIT", f"Starting LinkedIn Easy Apply for {title} at {company}...")

        try:
            p, browser, context, page = await cls._create_warmed_browser(settings, force_headed=True)

            if "login" in page.url or "authwall" in page.url:
                await emit("ERROR", "LinkedIn session expired. Update li_at cookie.")
                await browser.close()
                await p.stop()
                return {
                    "success": False,
                    "error": "Session expired",
                    "applied_at": datetime.now(timezone.utc).isoformat(),
                    "screenshot_path": "",
                    "notes": "Session cookie expired"
                }

            job_id_match = re.search(r'(\d{8,})', url)
            job_id = job_id_match.group(1) if job_id_match else ""

            clean_title = re.sub(r'[^a-zA-Z0-9\s]', ' ', title).strip()
            clean_title = ' '.join(clean_title.split()[:6])
            search_kw = urllib.parse.quote(clean_title)
            search_url = f"https://www.linkedin.com/jobs/search/?keywords={search_kw}&f_WT=2&f_AL=true&sortBy=DD&geoId=92000000&location=Worldwide"
            if job_id:
                search_url += f"&currentJobId={job_id}"

            await emit("LINKEDIN_NAV", f"Searching LinkedIn Jobs: '{clean_title}' (Worldwide, Easy Apply)...")

            nav_success = False
            for attempt in range(3):
                try:
                    await page.goto(search_url, timeout=30000, wait_until="commit")
                    await asyncio.sleep(4.0)
                    try:
                        await page.wait_for_load_state("domcontentloaded", timeout=15000)
                    except Exception:
                        pass
                    current = page.url
                    if "login" not in current and "authwall" not in current and "checkpoint" not in current:
                        nav_success = True
                        break
                except Exception:
                    if attempt < 2:
                        await asyncio.sleep(3.0)

            if not nav_success:
                await emit("WARN", f"Could not load search. Trying direct job URL...")
                if job_id:
                    direct_url = f"https://www.linkedin.com/jobs/view/{job_id}/"
                    try:
                        await page.goto(direct_url, timeout=25000, wait_until="commit")
                        await asyncio.sleep(4.0)
                        if "login" not in page.url and "authwall" not in page.url:
                            nav_success = True
                    except Exception:
                        pass

            if not nav_success:
                await emit("WARN", f"Could not reach any job page for {company}. Skipping.")
                await browser.close()
                await p.stop()
                return {
                    "success": False,
                    "error": "Job page did not load",
                    "applied_at": datetime.now(timezone.utc).isoformat(),
                    "screenshot_path": "",
                    "notes": f"Could not load LinkedIn jobs search"
                }

            await asyncio.sleep(2.0)

            # Check if redirected to login or verification wall
            current_url = page.url
            if "login" in current_url or "authwall" in current_url or "checkpoint" in current_url:
                await emit("ERROR", "Redirected to login/verification screen. Session may be expired.")
                await page.screenshot(path=screenshot_full_path, full_page=True)
                await browser.close()
                await p.stop()
                return {
                    "success": False,
                    "error": "Session redirect",
                    "applied_at": datetime.now(timezone.utc).isoformat(),
                    "screenshot_path": relative_screenshot,
                    "notes": "Redirected to LinkedIn login/verification wall. Session cookie may have expired."
                }

            # Check if page content contains rate limit indicators (e.g. HTTP 429)
            try:
                page_title = await page.title()
                page_content = await page.content()
                if "429" in page_title or "HTTP ERROR 429" in page_content or "too many requests" in page_content.lower():
                    await emit("ERROR", "LinkedIn rate limit (HTTP 429) page detected.")
                    await page.screenshot(path=screenshot_full_path, full_page=True)
                    await browser.close()
                    await p.stop()
                    return {
                        "success": False,
                        "error": "Rate limit block",
                        "applied_at": datetime.now(timezone.utc).isoformat(),
                        "screenshot_path": relative_screenshot,
                        "notes": "LinkedIn returned HTTP 429: Too Many Requests. Rate limit block detected."
                    }
            except Exception:
                pass

            company_lower = company.lower().strip()
            try:
                job_cards = await page.query_selector_all(
                    ".job-card-container, .jobs-search-results__list-item, "
                    ".scaffold-layout__list-item, li.ember-view.occludable-update"
                )
            except Exception as e:
                # Catch destroyed context or mid-query navigation crash
                current_url = page.url
                if "login" in current_url or "authwall" in current_url or "checkpoint" in current_url:
                    await emit("ERROR", "Redirected to login wall during card query.")
                    error_msg = "Session redirect"
                    notes = "Redirected to login wall."
                elif "429" in current_url:
                    await emit("ERROR", "Rate limited during card query.")
                    error_msg = "Rate limit block"
                    notes = "LinkedIn rate limit page detected."
                else:
                    await emit("ERROR", f"Navigation error during card query: {e}")
                    error_msg = "Navigation crash"
                    notes = f"Navigation error: {e}"

                await page.screenshot(path=screenshot_full_path, full_page=True)
                await browser.close()
                await p.stop()
                return {
                    "success": False,
                    "error": error_msg,
                    "applied_at": datetime.now(timezone.utc).isoformat(),
                    "screenshot_path": relative_screenshot,
                    "notes": notes
                }

            clicked_right_card = False
            for card in job_cards[:15]:
                try:
                    card_text = (await card.inner_text()).lower()
                    if company_lower in card_text and "easy apply" in card_text:
                        await card.click()
                        clicked_right_card = True
                        await emit("JOB_CARD_CLICK", f"Found and clicked {company} listing.")
                        await asyncio.sleep(random.uniform(3.0, 5.5))
                        break
                except Exception:
                    continue

            if not clicked_right_card:
                for card in job_cards[:15]:
                    try:
                        card_text = (await card.inner_text()).lower()
                        if company_lower in card_text:
                            await card.click()
                            clicked_right_card = True
                            await emit("JOB_CARD_CLICK", f"Clicked {company} listing (no Easy Apply label).")
                            await asyncio.sleep(random.uniform(3.0, 5.5))
                            break
                    except Exception:
                        continue

            if not clicked_right_card:
                for card in job_cards[:8]:
                    try:
                        card_text = (await card.inner_text()).lower()
                        if "easy apply" in card_text and "remote" in card_text:
                            await card.click()
                            clicked_right_card = True
                            await emit("JOB_CARD_CLICK", f"Clicked best-match Remote Easy Apply listing.")
                            await asyncio.sleep(random.uniform(3.0, 5.5))
                            break
                    except Exception:
                        continue

            if not clicked_right_card and job_cards:
                await emit("WARN", f"No exact match for {company}. Skipping to avoid wrong application.")
                await page.screenshot(path=screenshot_full_path, full_page=True)
                await browser.close()
                await p.stop()
                return {
                    "success": False,
                    "error": f"No matching job card for {company}",
                    "applied_at": datetime.now(timezone.utc).isoformat(),
                    "screenshot_path": relative_screenshot,
                    "notes": "Company not found in search results"
                }

            await asyncio.sleep(1.5)

            easy_apply_clicked = False
            for btn_sel in [
                "button.jobs-apply-button",
                "button:has-text('Easy Apply')",
                ".jobs-apply-button--top-card button",
                "button[aria-label*='Easy Apply']",
                ".jobs-s-apply button",
                ".jobs-apply-button",
            ]:
                try:
                    btn = await page.query_selector(btn_sel)
                    if btn and await btn.is_visible():
                        await btn.click()
                        easy_apply_clicked = True
                        await emit("EASY_APPLY_CLICK", "Clicked Easy Apply. Processing application form...")
                        await asyncio.sleep(random.uniform(3.0, 6.0))
                        break
                except Exception:
                    continue

            if not easy_apply_clicked:
                await page.screenshot(path=screenshot_full_path, full_page=True)
                await emit("WARN", "Easy Apply button not visible.", relative_screenshot)
                await browser.close()
                await p.stop()
                return {
                    "success": False,
                    "error": "Easy Apply button not found",
                    "applied_at": datetime.now(timezone.utc).isoformat(),
                    "screenshot_path": relative_screenshot,
                    "notes": "No Easy Apply button visible on this listing"
                }

            candidate_email = profile.get("email", "")
            candidate_phone = profile.get("phone", "")
            qa_bank = profile.get("qa_bank", {})

            error_el = await page.query_selector("text='We experienced an error'")
            if error_el:
                await emit("WARN", "LinkedIn showed 'error loading application'. Retrying...")
                await page.reload()
                await asyncio.sleep(random.uniform(4.0, 6.0))
                for btn_sel in ["button.jobs-apply-button", "button:has-text('Easy Apply')"]:
                    try:
                        btn = await page.query_selector(btn_sel)
                        if btn and await btn.is_visible():
                            await btn.click()
                            await asyncio.sleep(random.uniform(3.0, 5.0))
                            break
                    except Exception:
                        continue

            modal = await page.query_selector(".jobs-easy-apply-modal, .artdeco-modal, [role='dialog']")
            if not modal:
                await asyncio.sleep(random.uniform(2.0, 3.5))
                modal = await page.query_selector(".jobs-easy-apply-modal, .artdeco-modal, [role='dialog']")

            for step_num in range(1, 12):
                await emit("MODAL_STEP", f"Processing Easy Apply step {step_num}...")
                await asyncio.sleep(random.uniform(1.8, 3.5))

                try:
                    for phone_input in await page.query_selector_all("input[id*='phone'], input[name*='phone'], input[id*='phoneNumber']"):
                        try:
                            val = await phone_input.input_value()
                            if not val or len(val) < 5:
                                await phone_input.fill(candidate_phone)
                        except Exception:
                            pass

                    for email_input in await page.query_selector_all("input[type='email'], input[id*='email'], input[name*='email']"):
                        try:
                            val = await email_input.input_value()
                            if not val:
                                await email_input.fill(candidate_email)
                        except Exception:
                            pass

                    if resume_pdf_path and os.path.exists(resume_pdf_path):
                        for file_input in await page.query_selector_all("input[type='file']"):
                            try:
                                await file_input.set_input_files(resume_pdf_path)
                                await asyncio.sleep(random.uniform(1.5, 3.0))
                            except Exception:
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
                                await inp.fill("5")
                            elif "city" in combined or "location" in combined:
                                await inp.fill("Remote")
                            elif "salary" in combined or "compensation" in combined or "pay" in combined:
                                await inp.fill("155000")
                            elif "gpa" in combined or "grade" in combined:
                                await inp.fill("3.8")
                            elif "linkedin" in combined:
                                await inp.fill(profile.get("linkedin_url", ""))
                            elif "github" in combined:
                                await inp.fill(profile.get("github_url", ""))
                            elif "website" in combined or "portfolio" in combined:
                                await inp.fill(profile.get("portfolio_url", ""))
                            else:
                                await inp.fill("5")
                        except Exception:
                            pass

                    for ta in await page.query_selector_all("textarea"):
                        try:
                            val = await ta.input_value()
                            if not val:
                                answer = f"With 5+ years of DevSecOps and cloud infrastructure experience including Kubernetes, AWS, Terraform, and Python, I am confident in delivering high-impact results for {company}."
                                label_text = ""
                                ta_id = await ta.get_attribute("id") or ""
                                if ta_id:
                                    label_el = await page.query_selector(f"label[for='{ta_id}']")
                                    if label_el:
                                        label_text = (await label_el.inner_text()).strip().lower()
                                for q_key, q_ans in qa_bank.items():
                                    if any(word in label_text for word in q_key.lower().split()[:3]):
                                        answer = q_ans
                                        break
                                await ta.fill(answer)
                        except Exception:
                            pass

                    for r in await page.query_selector_all("input[type='radio'][value='Yes'], input[type='radio'][value='true']"):
                        try:
                            await r.check()
                        except Exception:
                            pass

                    for sel in await page.query_selector_all("select"):
                        try:
                            options = await sel.query_selector_all("option")
                            if len(options) > 1:
                                last_option = options[-1]
                                val = await last_option.get_attribute("value")
                                if val:
                                    await sel.select_option(val)
                        except Exception:
                            pass

                    submit_btn = None
                    for s_sel in [
                        "button[aria-label*='Submit application']",
                        "button:has-text('Submit application')",
                        "button:has-text('Submit')",
                    ]:
                        submit_btn = await page.query_selector(s_sel)
                        if submit_btn:
                            break

                    if submit_btn:
                        await page.screenshot(path=screenshot_full_path, full_page=True)
                        await emit("SCREENSHOT_CAPTURED", "Captured pre-submission screenshot.", relative_screenshot)

                        if dry_run:
                            await emit("DRY_RUN", f"Dry-run: Would submit for {title} at {company}.")
                        else:
                            await emit("SUBMITTING", f"Submitting Easy Apply for {title} at {company}...")
                            try:
                                await submit_btn.click()
                                await asyncio.sleep(random.uniform(4.5, 7.5))
                            except Exception:
                                pass
                            await emit("SUCCESS", f"Submitted LinkedIn Easy Apply for {title} at {company}!")

                        await browser.close()
                        await p.stop()
                        return {
                            "success": True,
                            "screenshot_path": relative_screenshot,
                            "applied_at": datetime.now(timezone.utc).isoformat(),
                            "notes": "Submitted via LinkedIn Easy Apply",
                        }

                    for nav_sel in [
                        "button[aria-label*='Review']",
                        "button:has-text('Review')",
                        "button[aria-label*='Continue to next']",
                        "button[aria-label*='Continue']",
                        "button:has-text('Next')",
                        "button:has-text('Continue')",
                        "footer button[data-easy-apply-next-button]",
                        ".jobs-easy-apply-footer button.artdeco-button--primary",
                    ]:
                        try:
                            nav_btn = await page.query_selector(nav_sel)
                            if nav_btn and await nav_btn.is_visible():
                                await nav_btn.click()
                                await emit("MODAL_NAV", f"Clicked navigation: {nav_sel.split(':')[-1][:30]}")
                                await asyncio.sleep(random.uniform(2.5, 4.8))
                                break
                        except Exception:
                            continue
                    else:
                        await page.screenshot(path=screenshot_full_path, full_page=True)
                        await emit("MODAL_STUCK", "No navigation button found. Capturing state.")
                        break

                except Exception as step_err:
                    err_msg = str(step_err)
                    if "destroyed" in err_msg or "navigation" in err_msg or "context" in err_msg:
                        await emit("MODAL_NAV_WAIT", "Page navigation or reload detected. Waiting for frame to settle...")
                        await asyncio.sleep(random.uniform(3.0, 5.0))
                        continue
                    else:
                        raise step_err

            await browser.close()
            await p.stop()

            return {
                "success": False,
                "screenshot_path": relative_screenshot,
                "applied_at": datetime.now(timezone.utc).isoformat(),
                "notes": "Easy Apply modal did not reach submission. May need manual review.",
            }

        except Exception as e:
            error_msg = f"LinkedIn Easy Apply error: {str(e)}"
            await emit("ERROR", error_msg)
            return {
                "success": False,
                "error": error_msg,
                "applied_at": datetime.now(timezone.utc).isoformat(),
                "screenshot_path": "",
                "notes": f"Failed: {error_msg}"
            }
