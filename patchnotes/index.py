"""Parse the change logs in data/raw/ and load them into a fresh index.  python -m patchnotes.index"""
from __future__ import annotations

import sys
import time

from . import engine
from .parse import parse_all


def main() -> int:
    info = engine.server_info()
    print(f"server: {info['version'].get('distribution', 'elasticsearch')} {info['version']['number']} at {engine.SEARCH_URL}")
    entries = parse_all()
    t0 = time.perf_counter()
    engine.create_index()
    n = engine.bulk_load(entries)
    secs = time.perf_counter() - t0
    print(f"indexed {n} entries in {secs:.1f} s; the index reports {engine.count()} documents")
    return 0 if engine.count() == len(entries) else 1


if __name__ == "__main__":
    sys.exit(main())
