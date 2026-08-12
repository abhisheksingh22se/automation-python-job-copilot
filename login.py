import os
import asyncio
from playwright.async_api import async_playwright

async def main():
    project_root = os.path.dirname(os.path.abspath(__file__))
    user_data_dir = os.path.join(project_root, "data", "chrome_profile")
    os.makedirs(user_data_dir, exist_ok=True)
    
    print("\n=======================================================")
    print("  ApplyFlow AI -- LinkedIn Manual Login Helper")
    print("  Opening Chrome with your persistent profile...")
    print("  Please log in manually if needed, solve CAPTCHAs, etc.")
    print("  CLOSE the browser window when you are done.")
    print("=======================================================\n")
    
    async with async_playwright() as p:
        context = await p.chromium.launch_persistent_context(
            user_data_dir=user_data_dir,
            headless=False,
            viewport={"width": 1366, "height": 900},
            ignore_https_errors=True,
        )
        page = context.pages[0] if context.pages else await context.new_page()
        await page.goto("https://www.linkedin.com/feed/")
        
        # Keep running until the browser window is closed by the user
        while True:
            try:
                # If page is closed, this will raise an exception
                await page.title()
                await asyncio.sleep(1.0)
            except Exception:
                # Browser window was closed
                break
                
    print("\nSession saved successfully! You can now run campaigns.")

if __name__ == "__main__":
    asyncio.run(main())
