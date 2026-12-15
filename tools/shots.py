"""Make the 1280x800 pictures in shots/ from real runs.  python tools/shots.py

Needs the outputs of a real run: run tools/see_it_run.py, tools/prove.py and tools/record.py first, with their
output saved as shots/see_it_run.txt and shots/prove.txt (see the README). No picture is drawn by hand.
"""
from __future__ import annotations

import collections
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tools"))

import matplotlib  # noqa: E402

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

from patchnotes.parse import parse_all  # noqa: E402
from textshot import text_png  # noqa: E402

SHOTS = ROOT / "shots"
COLORS = ["#4e79a7", "#f28e2b", "#59a14f", "#b07aa1", "#76b7b2"]


def chart_per_year() -> None:
    entries = parse_all()
    games = ["OpenTTD", "Warzone 2100", "FreeOrion", "OpenRCT2", "OpenLoco"]
    years = list(range(2004, 2027))
    counts = {g: collections.Counter(e["year"] for e in entries if e["game"] == g) for g in games}
    fig, ax = plt.subplots(figsize=(12.8, 8.0), dpi=100)
    bottom = [0] * len(years)
    for g, c in zip(games, COLORS):
        vals = [counts[g].get(y, 0) for y in years]
        ax.bar(years, vals, bottom=bottom, color=c, label=g, edgecolor="white", linewidth=0.6)
        bottom = [b + v for b, v in zip(bottom, vals)]
    ax.set_title(f"Patch-note entries per year in the index ({len(entries):,} entries, five games)", fontsize=15, loc="left")
    ax.set_ylabel("entries")
    ax.spines[["top", "right"]].set_visible(False)
    ax.set_ylim(0, max(bottom) * 1.15)
    ax.legend(frameon=False, ncols=5, loc="upper center")
    ax.set_xticks(years[::2])
    fig.text(0.01, 0.01, "Drawn from data/raw/ by tools/shots.py (the same parser that feeds the index).", fontsize=9, color="#555")
    fig.tight_layout(rect=(0, 0.03, 1, 1))
    fig.savefig(SHOTS / "3-entries-per-year.png")
    plt.close(fig)


def recorded_search(step_no: int, dest: str) -> None:
    rec = json.loads((ROOT / "site" / "recording.json").read_text(encoding="utf-8"))
    step = rec["steps"][step_no]
    res = step["response"]
    lines = [f"GET /api/search  {json.dumps(step['request'])}",
             f"{res['total']} entries, {res['took_ms']} ms inside {rec['engine']}   did you mean: {res['did_you_mean']}",
             "games: " + ", ".join(f"{k} {v}" for k, v in res["facets"]["games"].items()), ""]
    for h in res["hits"][:8]:
        text = re.sub(r"</?mark>", "*", h["html"] or h["text"])
        lines.append(f"{h['category'].upper():8} {h['game']} {h['version']} ({h['date']})")
        lines.append(f"         {text}")
    lines.append("")
    lines.append(f"Words between * are the ones the engine marked. Recorded {rec['recorded_at']}, site/recording.json.")
    text_png("\n".join(lines), str(SHOTS / dest), f"Recorded search: {step['label']}")


def main() -> int:
    SHOTS.mkdir(exist_ok=True)
    text_png((SHOTS / "see_it_run.txt").read_text(encoding="utf-8"), str(SHOTS / "1-see-it-run.png"), "python tools/see_it_run.py")
    text_png((SHOTS / "prove.txt").read_text(encoding="utf-8"), str(SHOTS / "2-typo-benchmark.png"), "python tools/prove.py")
    chart_per_year()
    recorded_search(0, "4-search-with-a-typo.png")
    recorded_search(2, "5-filters.png")
    print("wrote", ", ".join(sorted(p.name for p in SHOTS.glob("*.png"))))
    return 0


if __name__ == "__main__":
    sys.exit(main())
