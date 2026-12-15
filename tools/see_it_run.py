"""Start everything and check that it really works.  python tools/see_it_run.py [--keep]

Starts OpenSearch in Docker, parses the five change logs, loads the index, asks it the questions below,
starts the live page server and asks it too. Prints each check. Exit code 0 means every check passed.
--keep leaves OpenSearch running afterwards (then: python -m patchnotes.server, open http://127.0.0.1:8042).
"""
from __future__ import annotations

import json
import os
import socket
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
os.chdir(ROOT)

results: list[tuple[bool, str]] = []


def check(ok: bool, what: str) -> bool:
    results.append((bool(ok), what))
    print(f"[{'PASS' if ok else 'FAIL'}] {what}", flush=True)
    return bool(ok)


def wait_for(url: str, seconds: int) -> bool:
    end = time.time() + seconds
    while time.time() < end:
        try:
            with urllib.request.urlopen(url, timeout=3) as r:
                if r.status == 200:
                    return True
        except Exception:
            time.sleep(2)
    return False


def free_port() -> int:
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]
    s.close()
    return port


def main() -> int:
    keep = "--keep" in sys.argv
    external = bool(os.environ.get("SEARCH_URL"))  # CI gives its own OpenSearch service
    if not external:
        up = subprocess.run(["docker", "compose", "up", "-d"], capture_output=True, text=True)
        check(up.returncode == 0, "docker compose up -d starts OpenSearch")
        if up.returncode != 0:
            print(up.stderr)
            return 1
    from patchnotes import engine
    from patchnotes.parse import parse_all

    if not check(wait_for(engine.SEARCH_URL, 240), f"OpenSearch answers at {engine.SEARCH_URL}"):
        return 1
    info = engine.server_info()["version"]
    print(f"       engine: {info.get('distribution', 'elasticsearch')} {info['number']}")

    entries = parse_all()
    games = {e["game"] for e in entries}
    years = [e["year"] for e in entries if e["year"]]
    check(len(entries) > 15000, f"the five change logs give {len(entries)} entries (more than 15,000)")
    check(len(games) == 5, f"all five games are there: {', '.join(sorted(games))}")
    check(min(years) <= 2004 and max(years) >= 2026, f"the dated entries cover {min(years)} to {max(years)}")

    engine.create_index()
    n = engine.bulk_load(entries)
    check(engine.count() == n == len(entries), f"the index holds all {n} entries")

    r = engine.search("multiplayer desync")
    check(r["total"] > 0 and "<mark>" in (r["hits"][0]["html"] or ""), f"'multiplayer desync' finds {r['total']} entries, words marked")
    typo = engine.search("multipalyer desync")
    exact = engine.search("multipalyer desync", fuzzy=False)
    check(typo["total"] > 0 and exact["total"] == 0,
          f"the typo 'multipalyer desync' finds {typo['total']} entries with typos allowed, {exact['total']} without")
    check(exact["did_you_mean"] == "multiplayer desync", f"it offers 'did you mean': {exact['did_you_mean']}")
    g = engine.search("crash", games=["OpenLoco"], size=50)
    check(g["total"] > 0 and all(h["game"] == "OpenLoco" for h in g["hits"]), f"the game filter keeps only OpenLoco ({g['total']} entries)")
    y = engine.search("tram", year_from=2007, year_to=2009, size=50)
    check(y["total"] > 0 and all(h["date"] and 2007 <= int(h["date"][:4]) <= 2009 for h in y["hits"]),
          f"the year filter keeps 2007 to 2009 ({y['total']} entries)")
    c = engine.search("save", categories=["removal"], size=50)
    check(c["total"] > 0 and all(h["category"] == "removal" for h in c["hits"]), f"the kind filter keeps only removals ({c['total']} entries)")
    stem = engine.search("crashing")
    check(any("crash" in h["text"].lower() for h in stem["hits"]), "stemming: 'crashing' also finds 'crash'")
    newest = engine.search("", sort="newest", size=5)
    dates = [h["date"] for h in newest["hits"]]
    check(dates == sorted(dates, reverse=True), f"'newest first' sorts by date (top: {dates[0]})")

    port = free_port()
    env = dict(os.environ, PORT=str(port))
    srv = subprocess.Popen([sys.executable, "-m", "patchnotes.server"], env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        base = f"http://127.0.0.1:{port}"
        check(wait_for(f"{base}/api/health", 20), f"the live page server answers at {base}")
        with urllib.request.urlopen(f"{base}/api/search?q=rolercoaster&game=OpenRCT2") as resp:
            data = json.load(resp)
        check(data["total"] > 0 and data["did_you_mean"] == "rollercoaster",
              f"/api/search?q=rolercoaster gives {data['total']} entries and 'did you mean rollercoaster'")
        with urllib.request.urlopen(f"{base}/") as resp:
            page = resp.read().decode()
        check("Patch Notes Search" in page and "app.js" in page, "the page itself is served")
    finally:
        srv.terminate()
        srv.wait(10)

    rec = json.loads((ROOT / "site" / "recording.json").read_text(encoding="utf-8"))
    check(len(rec["steps"]) >= 5 and all(s["response"]["hits"] or s["response"]["total"] == 0 for s in rec["steps"]),
          f"site/recording.json holds {len(rec['steps'])} recorded searches for the GitHub Pages copy")

    if not external and not keep:
        subprocess.run(["docker", "compose", "down"], capture_output=True)
        print("       OpenSearch stopped (use --keep to leave it running)")
    passed = sum(ok for ok, _ in results)
    print(f"{passed} of {len(results)} checks passed")
    return 0 if passed == len(results) else 1


if __name__ == "__main__":
    sys.exit(main())
