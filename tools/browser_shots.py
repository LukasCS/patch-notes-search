"""Screenshots of the real page in Chromium, 1280x800.  python tools/browser_shots.py

Needs a running search engine with the index built (tools/see_it_run.py --keep) and Playwright with Chromium
(pip install playwright && python -m playwright install chromium). It starts the live page server and a plain
static server for the GitHub Pages copy (site/ with recording.json), and stops both at the end.
"""
from __future__ import annotations

import http.server
import os
import socket
import subprocess
import sys
import threading
import time
import urllib.request
from functools import partial
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
SHOTS = ROOT / "shots"


def free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def wait(url: str, seconds: float = 30) -> None:
    end = time.time() + seconds
    while time.time() < end:
        try:
            urllib.request.urlopen(url, timeout=2).read()
            return
        except OSError:
            time.sleep(0.3)
    raise SystemExit(f"{url} did not answer")


def main() -> int:
    live_port = free_port()
    env = dict(os.environ, PORT=str(live_port))
    srv = subprocess.Popen([sys.executable, "-m", "patchnotes.server"], cwd=ROOT, env=env,
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    static = http.server.ThreadingHTTPServer(("127.0.0.1", 0), partial(http.server.SimpleHTTPRequestHandler, directory=str(ROOT / "site")))
    threading.Thread(target=static.serve_forever, daemon=True).start()
    errors: list[str] = []
    try:
        live = f"http://127.0.0.1:{live_port}/"
        wait(live + "api/health")
        with sync_playwright() as p:
            browser = p.chromium.launch()
            page = browser.new_page(viewport={"width": 1280, "height": 800})
            page.on("pageerror", lambda e: errors.append(str(e)))
            page.on("console", lambda m: m.type == "error" and errors.append(m.text))

            page.goto(live)
            page.fill("#q", "multipalyer desync")
            page.wait_for_function("document.querySelectorAll('#hits li').length > 0", timeout=15000)
            page.wait_for_timeout(600)
            page.screenshot(path=str(SHOTS / "4-search-with-a-typo.png"))
            print("4:", page.inner_text("#summary"), "|", page.inner_text("#dym") if page.is_visible("#dym") else "")

            page.fill("#q", "rollercoaster")
            page.check("input[name=game][value='OpenRCT2']")
            page.fill("#from", "2016")
            page.fill("#to", "2020")
            page.locator("#to").dispatch_event("change")
            page.wait_for_timeout(1200)
            page.screenshot(path=str(SHOTS / "5-filters.png"))
            print("5:", page.inner_text("#summary"))

            page.goto(f"http://127.0.0.1:{static.server_address[1]}/index.html")
            page.wait_for_function("document.querySelectorAll('#hits li').length > 0", timeout=15000)
            page.wait_for_timeout(800)
            page.screenshot(path=str(SHOTS / "6-pages-replay.png"))
            print("6:", page.inner_text("#mode"))
            browser.close()
    finally:
        srv.terminate()
        static.shutdown()
    if errors:
        print("page errors:", errors)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
