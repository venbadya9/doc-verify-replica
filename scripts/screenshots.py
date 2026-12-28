"""Capture README screenshots of the running app.

Usage: streamlit run app.py --server.port 8599 &   then   python scripts/screenshots.py http://localhost:8599 docs
Used by .github/workflows/ci.yml so the screenshots in docs/ always match the code.
"""
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

URL = sys.argv[1] if len(sys.argv) > 1 else "http://localhost:8501"
OUT = Path(sys.argv[2] if len(sys.argv) > 2 else "docs")
OUT.mkdir(parents=True, exist_ok=True)


def pick(pg, app_id):
    pg.get_by_role("combobox").first.click()
    pg.get_by_role("option", name=app_id).click()
    pg.get_by_role("button", name="Run verification").click()
    pg.wait_for_selector("text=Agent trace", timeout=30000)
    pg.wait_for_timeout(1500)


with sync_playwright() as p:
    b = p.chromium.launch()
    pg = b.new_page(viewport={"width": 1400, "height": 1000})
    pg.goto(URL)
    pg.wait_for_selector("text=Run verification", timeout=60000)
    pick(pg, "APP-012")
    pg.screenshot(path=str(OUT / "process_012.png"))
    pick(pg, "APP-006")
    pg.screenshot(path=str(OUT / "process_006.png"))
    pg.get_by_role("tab", name="Review queue").click(); pg.wait_for_timeout(1500)
    pg.screenshot(path=str(OUT / "queue.png"))
    pg.get_by_role("tab", name="Evaluation").click(); pg.wait_for_timeout(800)
    pg.get_by_role("button", name="Run evaluation").click(); pg.wait_for_timeout(5000)
    pg.screenshot(path=str(OUT / "eval.png"))
    pg.get_by_role("tab", name="Ask the service rules").click(); pg.wait_for_timeout(800)
    pg.get_by_role("button", name="Ask").click(); pg.wait_for_timeout(2000)
    pg.screenshot(path=str(OUT / "rules.png"))
    pg.get_by_role("tab", name="Audit log").click(); pg.wait_for_timeout(1500)
    pg.screenshot(path=str(OUT / "audit.png"))
    b.close()
print("screenshots saved to", OUT)
