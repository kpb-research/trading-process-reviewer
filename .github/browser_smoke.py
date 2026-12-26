"""CI-only browser smoke for the approved public synthetic reviewer."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
from urllib.parse import urlsplit
from playwright.sync_api import sync_playwright

root = Path(__file__).resolve().parents[1]
server = subprocess.Popen([sys.executable, "-I", "-B", "review.py", "serve"],
                          cwd=root, stdout=subprocess.PIPE, text=True)
try:
    address = server.stdout.readline().strip()
    assert urlsplit(address).hostname == "127.0.0.1"
    with sync_playwright() as p:
        options = {"headless": True}
        if os.environ.get("CHROMIUM_PATH"):
            options["executable_path"] = os.environ["CHROMIUM_PATH"]
        browser = p.chromium.launch(**options)
        for case, cap, expected, breached, width in (
            ("Rill", 5, 210, True, 1280),
            ("Rill", 7, 210, False, 390),
            ("Slate", 6, -80, False, 1280),
            ("Cinder", 11, None, False, 390),
        ):
            context = browser.new_context(viewport={"width": width, "height": 900},
                                          accept_downloads=True)
            page = context.new_page()
            outside = []
            page.on("request", lambda request: outside.append(request.url)
                    if urlsplit(request.url).hostname != "127.0.0.1" else None)
            page.goto(address)
            page.locator(f'button[name="case"][value="{case}"]').click()
            page.locator('input[name="cap"]').fill(str(cap))
            assert "Payoff still hidden" not in page.locator("body").inner_text()
            def choices(action, reading, confidence, basis, reason):
                page.locator(f'input[name="action"][value="{action}"]').check()
                for key, val in (("reading", reading), ("confidence", confidence), ("basis", basis)):
                    page.locator(f'select[name="{key}"]').select_option(val)
                page.locator('input[name="reason"]').fill(reason)
            choices("wait", "insufficient", "low", "C2", "Wait for the next context observation.")
            page.get_by_role("button", name="Lock intent").click()
            choices("act", "candidate", "medium", "C3", "All three series rise at both intervals.")
            page.locator('input[name="risk_call"][value="within"]').check()
            page.get_by_role("button", name="Lock decision & risk").click()
            assert page.get_by_role("heading", name="Payoff still hidden").is_visible()
            assert page.get_by_role("heading", name="Simulated net").count() == 0
            assert ("Cap breach" in page.locator("body").inner_text()) == breached
            page.get_by_role("button", name="Reveal outcome").click()
            assert page.get_by_role("heading", name="Simulated net").is_visible()
            with tempfile.TemporaryDirectory() as temp:
                with page.expect_download() as event:
                    page.get_by_role("button", name="Save replay file").click()
                path = Path(temp) / "review.json"
                event.value.save_as(path)
                raw = path.read_bytes()
                record = json.loads(raw)
                assert record["final"]["result"]["net"] == expected
                assert ("CAP_BREACH" in record["pre"]["entry"]["flags"]) == breached
                assert subprocess.check_output([sys.executable, "-I", "-B", "review.py", "replay", str(path)], cwd=root) == raw
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth + 1")
            assert not outside, outside
            print(f"{case}, cap {cap}, {width}px: net={expected}, breach={breached}, exact replay PASS")
            context.close()
        browser.close()
finally:
    server.terminate()
    server.wait(timeout=10)
