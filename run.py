import os
import sys
import webbrowser
import threading
import time
import uvicorn

def open_browser():
    time.sleep(1.5)
    url = "http://127.0.0.1:8000"
    print(f"\n=======================================================")
    print(f">> ApplyFlow AI -- Autonomous Agentic Job Copilot")
    print(f">> Dashboard URL: {url}")
    print(f"=======================================================\n")
    try:
        webbrowser.open(url)
    except Exception:
        pass

if __name__ == "__main__":
    # Ensure working directory is project root
    project_root = os.path.abspath(os.path.dirname(__file__))
    sys.path.insert(0, project_root)

    # Load .env credentials
    try:
        from dotenv import load_dotenv
        load_dotenv(os.path.join(project_root, ".env"))
    except ImportError:
        pass

    # Initialize DB tables & seed
    from backend.database import init_db
    init_db()

    raw_port = str(os.environ.get("PORT", "8000")).strip()
    try:
        port = int(raw_port)
    except Exception:
        port = 8000

    is_cloud = bool(os.environ.get("PORT") or os.environ.get("RAILWAY_ENVIRONMENT"))

    if not is_cloud:
        threading.Thread(target=open_browser, daemon=True).start()

    print(f">> Starting ApplyFlow AI on http://0.0.0.0:{port}...")
    uvicorn.run("backend.main:app", host="0.0.0.0", port=port, reload=False)
