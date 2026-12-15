"""Download the current change logs into data/raw/.  python -m patchnotes.fetch

The copy in data/raw/ is the one the README's numbers come from; fetching replaces it with today's versions.
"""
from __future__ import annotations

import datetime as dt
import hashlib
import json
import sys
from pathlib import Path

import requests

from .parse import ROOT, load_sources


def main() -> int:
    raw = ROOT / "data" / "raw"
    raw.mkdir(parents=True, exist_ok=True)
    manifest = {}
    for src in load_sources():
        r = requests.get(src["url"], timeout=60)
        r.raise_for_status()
        (raw / src["file"]).write_bytes(r.content)
        manifest[src["file"]] = {"url": src["url"], "bytes": len(r.content), "sha256": hashlib.sha256(r.content).hexdigest(),
                              "fetched": dt.date.today().isoformat()}
        print(f"{src['game']:14} {len(r.content):9,} bytes  {src['url']}")
    (raw / "MANIFEST.json").write_text(json.dumps(manifest, indent=1), encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
