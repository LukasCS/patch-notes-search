"""Re-measure every number in the README.  python tools/prove.py  (the index must be loaded)

1. How many entries, from which years.
2. Typo benchmark: 24 misspelled words. For each, does a top-10 result contain the word that was meant,
   with typos allowed and with typos not allowed?
3. Speed: 60 different searches, each run 20 times; the time inside the engine and the time of the whole request.
Writes tools/prove-result.json.
"""
from __future__ import annotations

import json
import statistics
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from patchnotes import engine  # noqa: E402
from patchnotes.parse import parse_all  # noqa: E402

# (what was typed, the word that was meant)
TYPOS = [
    ("multipalyer", "multiplayer"), ("rolercoaster", "rollercoaster"), ("screnshot", "screenshot"),
    ("pathfinidng", "pathfinding"), ("tranlsation", "translation"), ("crahs", "crash"),
    ("vehicel", "vehicle"), ("stattion", "station"), ("resoluton", "resolution"), ("keybord", "keyboard"),
    ("soundtrak", "soundtrack"), ("helicoptor", "helicopter"), ("aircarft", "aircraft"), ("signall", "signal"),
    ("tunell", "tunnel"), ("brigde", "bridge"), ("contruction", "construction"), ("scenaro", "scenario"),
    ("campagin", "campaign"), ("reserach", "research"), ("artilery", "artillery"), ("widnow", "window"),
    ("contoller", "controller"), ("timetabel", "timetable"),
]
NORMAL = ["multiplayer desync", "crash when saving", "tram", "pathfinding", "rollercoaster", "translation",
          "airport", "bridge", "tunnel", "signal", "train", "research", "artillery", "window", "sound",
          "network", "savegame", "font", "zoom", "terrain", "AI", "script", "money", "loan", "cargo", "ship",
          "aircraft", "water", "music", "campaign", "plugin", "guest", "ride", "scenario", "editor", "map",
          "fleet", "planet", "species", "station"]


def typo_benchmark() -> dict:
    rows = []
    for typed, meant in TYPOS:
        out = {"typed": typed, "meant": meant}
        for mode, fuzzy in (("exact", False), ("typos", True)):
            r = engine.search(typed, fuzzy=fuzzy, size=10)
            found = any(meant in h["text"].lower() for h in r["hits"])
            out[mode] = {"total": r["total"], "meant_in_top10": found}
        out["did_you_mean"] = engine.search(typed, fuzzy=False, size=0)["did_you_mean"]
        rows.append(out)
    return {
        "rows": rows,
        "exact_found": sum(r["exact"]["meant_in_top10"] for r in rows),
        "typos_found": sum(r["typos"]["meant_in_top10"] for r in rows),
        "suggestion_right": sum((r["did_you_mean"] or "").lower() == r["meant"] for r in rows),
        "count": len(rows),
    }


def speed(rounds: int = 20) -> dict:
    queries = [t for t, _ in TYPOS] + NORMAL
    queries = queries[:60] if len(queries) >= 60 else queries
    engine_ms, wall_ms = [], []
    for q in queries:  # warm up once
        engine.search(q)
    for _ in range(rounds):
        for q in queries:
            t0 = time.perf_counter()
            r = engine.search(q)
            wall_ms.append((time.perf_counter() - t0) * 1000)
            engine_ms.append(r["took_ms"])
    q = lambda xs, p: statistics.quantiles(xs, n=100)[p - 1]
    return {"searches": len(engine_ms), "distinct": len(queries),
            "engine_p50_ms": q(engine_ms, 50), "engine_p95_ms": q(engine_ms, 95),
            "request_p50_ms": round(q(wall_ms, 50), 1), "request_p95_ms": round(q(wall_ms, 95), 1)}


def main() -> int:
    info = engine.server_info()["version"]
    entries = parse_all()
    years = [e["year"] for e in entries if e["year"]]
    t0 = time.perf_counter()
    engine.create_index()
    engine.bulk_load(entries)
    index_s = time.perf_counter() - t0
    result = {
        "engine": f"{info.get('distribution', 'elasticsearch')} {info['number']}",
        "entries": len(entries), "indexed": engine.count(), "games": len({e['game'] for e in entries}),
        "first_year": min(years), "last_year": max(years), "undated": len(entries) - len(years),
        "index_seconds": round(index_s, 2),
        "typos": typo_benchmark(),
        "speed": speed(),
    }
    t = result["typos"]
    print(f"engine            {result['engine']}")
    print(f"entries           {result['entries']} from {result['games']} games, {result['first_year']}-{result['last_year']} "
          f"({result['undated']} without a date)")
    print(f"index from empty  {result['index_seconds']} s")
    print(f"typo benchmark    meant word in top 10: typos allowed {t['typos_found']}/{t['count']}, "
          f"typos not allowed {t['exact_found']}/{t['count']}; 'did you mean' right {t['suggestion_right']}/{t['count']}")
    for r in t["rows"]:
        print(f"   {r['typed']:13} -> {r['meant']:14} exact {r['exact']['total']:5} hits  typos {r['typos']['total']:5} hits"
              f"  top10 {'yes' if r['typos']['meant_in_top10'] else 'NO '}  suggestion {r['did_you_mean']}")
    s = result["speed"]
    print(f"speed             {s['searches']} searches ({s['distinct']} different): inside the engine p50 {s['engine_p50_ms']:.0f} ms, "
          f"p95 {s['engine_p95_ms']:.0f} ms; whole request p50 {s['request_p50_ms']} ms, p95 {s['request_p95_ms']} ms")
    (ROOT / "tools" / "prove-result.json").write_text(json.dumps(result, indent=1), encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
