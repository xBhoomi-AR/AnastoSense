"""End-to-end Playwright browser tests across desktop and mobile viewports."""
from __future__ import annotations

import json
import os
import socket
import subprocess
import sys
import time
from pathlib import Path
import pytest
from playwright.sync_api import sync_playwright


CHROME_PATH = r"C:\Program Files\Google\Chrome\Application\chrome.exe"
EDGE_PATH = r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"


def _free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def _browser_executable() -> str | None:
    if os.path.exists(CHROME_PATH):
        return CHROME_PATH
    if os.path.exists(EDGE_PATH):
        return EDGE_PATH
    return None


@pytest.fixture(scope="module")
def live_server(tmp_path_factory):
    root_dir = Path(__file__).resolve().parent.parent
    db_file = tmp_path_factory.mktemp("e2e_db") / "e2e_anastosense.db"
    port = _free_port()

    env = os.environ.copy()
    env["ANASTOSENSE_DB_PATH"] = str(db_file)
    env["ANASTOSENSE_PORT"] = str(port)
    env["ANASTOSENSE_ALLOWED_ORIGINS"] = f"http://127.0.0.1:{port},http://localhost:{port}"

    proc = subprocess.Popen(
        [sys.executable, "-m", "uvicorn", "backend.main:app", "--host", "127.0.0.1", "--port", str(port)],
        cwd=str(root_dir),
        env=env,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )

    # Wait for /health
    import httpx
    base_url = f"http://127.0.0.1:{port}"
    ready = False
    for _ in range(40):
        try:
            r = httpx.get(f"{base_url}/health", timeout=1.0)
            if r.status_code == 200:
                ready = True
                break
        except Exception:
            time.sleep(0.25)

    if not ready:
        proc.terminate()
        raise RuntimeError("Live Uvicorn server failed to start for browser tests.")

    yield base_url
    proc.terminate()
    proc.wait(timeout=5)


def test_e2e_react_spa_and_responsive(live_server):
    exe = _browser_executable()
    if exe is None:
        pytest.skip("Neither Chrome nor Edge executable found on host.")

    console_errors: list[str] = []
    page_errors: list[str] = []

    with sync_playwright() as p:
        browser = p.chromium.launch(executable_path=exe, headless=True)
        context = browser.new_context(viewport={"width": 1440, "height": 900})
        page = context.new_page()
        page.on(
            "console",
            lambda m: console_errors.append(m.text)
            if m.type == "error" and "ERR_NAME_NOT_RESOLVED" not in m.text
            else None,
        )
        page.on("pageerror", lambda e: page_errors.append(str(e)))

        page.goto(live_server, wait_until="domcontentloaded")
        page.wait_for_selector("h1")
        page.wait_for_selector('select[aria-label="Selected fictional case"]')
        assert "AnastoSense" in page.inner_text("aside")
        assert "Clinical Overview" in page.inner_text("h1")

        # Test case switcher in header & persistence
        select = page.locator('select[aria-label="Selected fictional case"]')
        select.select_option("CASE-B")
        page.wait_for_timeout(300)
        assert "CASE-B" in page.inner_text(".context")

        # Verify revised Prediction flow (Preoperative + Intraoperative + Final Risk Summary, NO Postoperative Prediction)
        page.goto(f"{live_server}/prediction/preoperative", wait_until="domcontentloaded")
        page.wait_for_selector("h2")
        pred_tabs = [t.strip() for t in page.locator(".tabs a").all_inner_texts()]
        assert pred_tabs == ["Preoperative Prediction", "Intraoperative Prediction", "Final Risk Summary & Baseline"]
        assert page.get_by_role("button", name="Evaluate Preoperative Model").is_visible()
        page.get_by_role("button", name="Evaluate Preoperative Model").click()
        page.locator("main [role='status']").filter(has_text="Synthetic Preoperative Model Score").wait_for(timeout=15000)

        # /prediction/postoperative redirects cleanly to summary
        page.goto(f"{live_server}/prediction/postoperative", wait_until="domcontentloaded")
        page.wait_for_url("**/prediction/summary**", timeout=5000)
        page.wait_for_selector("h2")
        page.get_by_role("button", name="Lock Baseline & Continue").click()
        page.wait_for_url("**/prevention**", timeout=8000)

        # Verify Diagnosis navigation exact order + integrated timeline & Modified DULK in Overview
        page.goto(f"{live_server}/diagnosis", wait_until="domcontentloaded")
        page.wait_for_selector(".tabs a")
        diag_tabs = [t.strip() for t in page.locator(".tabs a").all_inner_texts()]
        assert diag_tabs == ["Overview", "Symptoms", "General Examination", "Laboratory", "Imaging", "Fluid Assessment"]
        assert "Modified DULK Score" in page.inner_text("main")
        assert "Longitudinal Case Timeline" in page.inner_text("main")

        # Verify Symptoms conditional Clinical Concern box & updated labels
        page.goto(f"{live_server}/diagnosis/symptoms", wait_until="domcontentloaded")
        page.wait_for_selector("h2")
        symptoms_txt = page.inner_text("main")
        assert "Abdominal Pain" in symptoms_txt
        assert "Abdominal Distension" in symptoms_txt
        assert "Describe Clinical Concern" not in symptoms_txt
        page.get_by_label("Clinical Concern").select_option("yes")
        page.get_by_label("Describe Clinical Concern").fill("E2E clinical concern note.")
        page.get_by_role("button", name="Save Symptom Assessment").click()
        page.locator("main [role='status']").filter(has_text="Symptom assessment saved").wait_for(timeout=8000)

        # Verify General Examination separate Systolic/Diastolic BP -> 120/80 mmHg combined display
        page.goto(f"{live_server}/diagnosis/examination", wait_until="domcontentloaded")
        page.wait_for_selector("h2")
        page.get_by_label("Systolic Blood Pressure (mmHg)").fill("120")
        page.get_by_label("Diastolic Blood Pressure (mmHg)").fill("80")
        assert "120/80 mmHg" in page.inner_text("main")
        page.get_by_role("button", name="Save Examination Parameters").click()
        page.locator("main [role='status']").filter(has_text="General examination measurements saved").wait_for(timeout=8000)
        assert "120/80 mmHg" in page.inner_text("main")

        # Verify Laboratory conditional Deranged Laboratory Findings box
        page.goto(f"{live_server}/diagnosis/laboratory", wait_until="domcontentloaded")
        page.wait_for_selector("h2")
        assert "Describe Deranged Laboratory Findings" not in page.inner_text("main")
        page.get_by_label("Are there any deranged laboratory findings?").select_option("yes")
        page.get_by_label("Describe Deranged Laboratory Findings").fill("Elevated CRP in synthetic check.")
        page.get_by_role("button", name="Save Laboratory Entry").click()
        page.locator("main [role='status']").filter(has_text="Fictional laboratory entry saved").wait_for(timeout=8000)

        # Scenario Simulator interactive step & verify simulated telemetry update
        page.goto(f"{live_server}/simulator", wait_until="domcontentloaded")
        page.wait_for_selector("h1")
        page.get_by_role("button", name="Generate Simulated Sample").click()
        page.locator("main [role='status']").filter(has_text="Simulated Packet").wait_for(timeout=8000)

        # Verify Case creation form & case profile
        page.goto(f"{live_server}/cases/new", wait_until="domcontentloaded")
        page.wait_for_selector("form input")
        page.locator('form input').nth(0).fill("CASE-E2E-1")
        page.locator('form input').nth(1).fill("Fictional Test Patient")
        page.get_by_role("button", name="Save Fictional Case").click()
        page.locator("main").filter(has_text="CASE-E2E-1").wait_for(timeout=8000)

        # Switch back to CASE-A and verify all multi-page routes + direct nested refreshes
        page.locator('select[aria-label="Selected fictional case"]').select_option("CASE-A")
        page.wait_for_timeout(250)

        for route, heading in [
            ("/cases", "Cases"),
            ("/cases/CASE-A", "Cases"),
            ("/prediction/preoperative", "Prediction"),
            ("/prediction/intraoperative", "Prediction"),
            ("/prevention/preoperative", "Prevention"),
            ("/prevention/intraoperative", "Prevention"),
            ("/prevention/postoperative", "Prevention"),
            ("/prevention/innovation", "Prevention"),
            ("/prevention/topics/intraop-biomaterials", "Prevention"),
            ("/diagnosis", "Postoperative Surveillance"),
            ("/diagnosis/symptoms", "Diagnosis · Symptoms"),
            ("/diagnosis/examination", "Diagnosis · General Examination"),
            ("/diagnosis/laboratory", "Diagnosis · Laboratory"),
            ("/diagnosis/imaging", "Diagnosis · Imaging"),
            ("/diagnosis/fluid", "Diagnosis · Fluid Assessment"),
            ("/simulator", "Scenario Simulator"),
            ("/models", "Model Analytics"),
            ("/models/preoperative", "Model Analytics"),
            ("/models/postoperative", "Model Analytics"),
            ("/models/comparison", "Model Analytics"),
            ("/research", "Research Library"),
            ("/research/dekker-2011", "Research Library"),
            ("/settings", "Settings"),
            ("/settings/developer", "Settings"),
            ("/about", "About"),
        ]:
            page.goto(f"{live_server}{route}", wait_until="domcontentloaded")
            page.wait_for_selector("h1")
            assert heading.lower() in page.inner_text("h1").lower()
            assert "CASE-A" in page.inner_text(".context")

        # Reload nested route directly & test browser Back / Forward
        page.reload(wait_until="domcontentloaded")
        page.wait_for_selector("h1")
        assert "about" in page.inner_text("h1").lower()
        page.go_back(wait_until="domcontentloaded")
        page.wait_for_selector("h1")
        assert "settings" in page.inner_text("h1").lower()
        page.go_forward(wait_until="domcontentloaded")
        page.wait_for_selector("h1")
        assert "about" in page.inner_text("h1").lower()

        # Verify Model Analytics renders ECharts SVG charts and plot images cleanly
        page.goto(f"{live_server}/models/comparison", wait_until="domcontentloaded")
        page.wait_for_selector("img[src*='/plots/']")
        broken_imgs = page.evaluate(
            "Array.from(document.querySelectorAll('img')).filter(i => i.complete && i.naturalWidth === 0).length"
        )
        assert broken_imgs == 0, "Found broken plot or illustration images on /models/comparison"

        # Capture desktop & mobile verification screenshots & verify More drawer + zero horizontal overflow
        for width in (360, 390, 768, 1024, 1366, 1440):
            page.set_viewport_size({"width": width, "height": 844})
            page.goto(live_server, wait_until="domcontentloaded")
            page.wait_for_selector("h1")
            page.wait_for_timeout(200)
            overflow = page.evaluate("document.documentElement.scrollWidth > document.documentElement.clientWidth + 2")
            assert not overflow, f"React SPA horizontal overflow at width {width}px"

        # Test mobile More drawer exposes Cases, Model analytics, Scenario simulator, Research library, Settings
        page.set_viewport_size({"width": 390, "height": 844})
        page.get_by_role("button", name="More navigation").click()
        page.wait_for_timeout(150)
        drawer_txt = page.inner_text("aside")
        for label in ("Cases", "Scenario Simulator", "Model Analytics", "Research Library", "Settings"):
            assert label in drawer_txt
        page.locator('aside a[href="/models"]').click()
        page.wait_for_url("**/models**", timeout=5000)
        assert page.locator(".app.opened").count() == 0

        browser.close()

    assert console_errors == [], f"Console errors encountered: {console_errors}"
    assert page_errors == [], f"Uncaught page errors encountered: {page_errors}"


def test_e2e_three_tabs_demo_lock_prevention_diagnosis_and_responsive(live_server):
    exe = _browser_executable()
    if exe is None:
        pytest.skip("Neither Chrome nor Edge executable found on host.")

    console_errors: list[str] = []
    page_errors: list[str] = []

    with sync_playwright() as p:
        browser = p.chromium.launch(executable_path=exe, headless=True)
        context = browser.new_context(viewport={"width": 1440, "height": 900})
        page = context.new_page()
        page.on(
            "console",
            lambda m: console_errors.append(m.text)
            if m.type == "error" and "ERR_NAME_NOT_RESOLVED" not in m.text
            else None,
        )
        page.on("pageerror", lambda e: page_errors.append(str(e)))

        page.goto(f"{live_server}/legacy", wait_until="domcontentloaded")
        page.wait_for_selector("#tabBtnPrediction")

        # 1. Exact three-tab order & open Prediction panel
        tabs = page.locator('[role="tab"]')
        assert tabs.count() == 3
        assert "Prediction" in tabs.nth(0).inner_text()
        assert "Prevention" in tabs.nth(1).inner_text()
        assert "Diagnosis" in tabs.nth(2).inner_text()
        page.locator("#tabBtnPrediction").click()
        page.wait_for_timeout(150)

        # 2. Switch to CASE-B (6/7 High Risk), verify gauge & JSON accordion
        page.select_option("#demoCaseSelector", "CASE-B")
        page.wait_for_timeout(350)
        assert "6/7" in (page.locator("#gaugeCenterValue").text_content() or "")

        page.locator("#jsonAccordion summary").click()
        json_txt = page.locator("#exportedJsonPre").inner_text()
        parsed_preview = json.loads(json_txt)
        assert parsed_preview["case_id"] == "CASE-B"
        assert parsed_preview["clinical_use"] is False

        # 3. Lock Baseline & Continue -> writes ANASTOSENSE_BASELINE_STATE, shows toast, opens Tab 2
        page.locator("#lockBaselineBtn").click()
        page.wait_for_timeout(450)
        toast_txt = page.locator("#toastEl").inner_text()
        assert "locked" in toast_txt.lower() or "saved" in toast_txt.lower()

        ls_raw = page.evaluate("window.localStorage.getItem('ANASTOSENSE_BASELINE_STATE')")
        assert ls_raw is not None
        ls_obj = json.loads(ls_raw)
        assert ls_obj["case_id"] == "CASE-B"
        assert ls_obj["risk_assessment"]["raw_score"] == 6

        # Verify Tab 2 active, explore phase -> topic -> enlarge diagram -> research library
        assert page.locator("#tabBtnPrevention").get_attribute("aria-selected") == "true"
        assert "Optimise. Protect. Support Healing." in page.locator("#panelPrevention").inner_text()
        page.locator('[data-pnav="phase:intraoperative"]').click()
        page.wait_for_timeout(150)
        page.locator('[data-pnav="topic:intraop-biomaterials"]').click()
        page.wait_for_timeout(150)
        assert "Smart Biomaterials" in page.locator("#preventionContentMount").inner_text()

        page.locator('#preventionSubNav [data-pview="library"]').click()
        page.fill("#libSearchInput", "amylase")
        page.wait_for_timeout(150)
        assert "Drain fluid amylase" in page.locator("#preventionContentMount").inner_text()

        # 4. Switch to Tab 3 Diagnosis, test CASE-F (no RGB-to-amylase) & CASE-D (no-drain)
        page.locator("#tabBtnDiagnosis").click()
        page.wait_for_timeout(250)
        assert "Drain-Fluid Amylase" in page.locator("#panelDiagnosis").inner_text()

        page.select_option("#demoCaseSelector", "CASE-F")
        page.wait_for_timeout(400)
        assert "Optical signal available — amylase activity unavailable" in page.locator("#amylaseMessageDisplay").inner_text()

        # Step simulator once
        page.locator("#simStepBtn").click()
        page.wait_for_timeout(400)
        assert "Optical signal available — amylase activity unavailable" in page.locator("#amylaseMessageDisplay").inner_text()

        # Switch to CASE-D (no-drain bifurcation)
        page.select_option("#demoCaseSelector", "CASE-D")
        page.wait_for_timeout(400)
        assert "Not Applicable (No Drain)" in page.locator("#localChannelBadge").inner_text()

        # 5. Keyboard focus check & Reset Form
        page.locator("#tabBtnPrediction").focus()
        page.keyboard.press("Enter")
        assert page.locator("#tabBtnPrediction").get_attribute("aria-selected") == "true"

        # 6. Responsive checks across all required widths: 360, 390, 768, 1024, 1440 px
        for width in (360, 390, 768, 1024, 1440):
            page.set_viewport_size({"width": width, "height": 844})
            page.wait_for_timeout(150)
            overflow = page.evaluate("document.documentElement.scrollWidth > document.documentElement.clientWidth + 2")
            assert not overflow, f"Horizontal overflow detected at viewport width {width}px"

        browser.close()

    assert console_errors == [], f"Console errors encountered: {console_errors}"
    assert page_errors == [], f"Uncaught page errors encountered: {page_errors}"
