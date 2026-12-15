"""Record real searches for the GitHub Pages copy.  python tools/record.py

Needs the index loaded (see_it_run.py does it). Writes site/recording.json and site/sources.html.
"""
from __future__ import annotations

import datetime as dt
import html
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from patchnotes import engine  # noqa: E402

STEPS = [
    ("A typo: multipalyer desync", dict(q="multipalyer desync")),
    ("The same typo with typos not allowed", dict(q="multipalyer desync", fuzzy=False)),
    ("Trams in OpenTTD, 2007 to 2009", dict(q="tram", game=["OpenTTD"], **{"from": 2007, "to": 2009})),
    ("Crashes when saving, fixes only", dict(q="crash when saving", category=["fix"])),
    ("A typo: rolercoaster", dict(q="rolercoaster")),
    ("Pathfinding, newest first", dict(q="pathfinding", sort="newest")),
    ("A typo: artilery range, Warzone 2100", dict(q="artilery range", game=["Warzone 2100"])),
    ("A typo: screnshot, new features only", dict(q="screnshot", category=["feature"])),
    ("Everything, newest first", dict(q="", sort="newest")),
]


def run(req: dict) -> dict:
    return engine.search(
        req.get("q", ""), games=req.get("game"), categories=req.get("category"),
        year_from=req.get("from"), year_to=req.get("to"), fuzzy=req.get("fuzzy", True),
        sort=req.get("sort", "relevance"),
    )


def main() -> int:
    info = engine.server_info()["version"]
    rec = {
        "recorded_at": dt.date.today().isoformat(),
        "engine": f"{ {'opensearch': 'OpenSearch'}.get(info.get('distribution'), 'Elasticsearch')} {info['number']}",
        "documents": engine.count(),
        "steps": [],
    }
    for label, req in STEPS:
        res = run(req)
        rec["steps"].append({"label": label, "request": req, "response": res})
        print(f"{label:45} {res['total']:6} hits  {res['took_ms']:4} ms  did you mean: {res['did_you_mean']}")
    (ROOT / "site" / "recording.json").write_text(json.dumps(rec, ensure_ascii=False, indent=1), encoding="utf-8")

    rows = []
    for s in json.loads((ROOT / "sources.json").read_text(encoding="utf-8")):
        rows.append(f"<tr><td>{html.escape(s['game'])}</td><td><a href=\"{html.escape(s['url'])}\">change log</a></td>"
                    f"<td><a href=\"{html.escape(s['license_url'])}\">{html.escape(s['license'])}</a></td></tr>")
    (ROOT / "site" / "sources.html").write_text(f"""<!doctype html><html lang="en"><head><meta charset="utf-8"><link rel="icon" href="data:,">
<title>Patch Notes Search: sources</title><link rel="stylesheet" href="style.css"></head><body><main>
<h1>Sources</h1><p>Every entry in the search is one line of the change log that each game's own developers keep in
their repository. The text is theirs, used under the license of each repository. A copy of each file as it was
indexed is in <code>data/raw/</code> of this project's repository.</p>
<table><tr><th>Game</th><th>File</th><th>License</th></tr>{''.join(rows)}</table>
<p><a href="index.html">Back to the search</a></p></main></body></html>
""", encoding="utf-8")
    print("wrote site/recording.json and site/sources.html")
    return 0


if __name__ == "__main__":
    sys.exit(main())
