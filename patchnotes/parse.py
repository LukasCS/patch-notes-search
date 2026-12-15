"""Turn five differently written change logs into one list of patch-note entries.

Each entry is one bullet line of a change log:
    {"id", "game", "version", "date", "year", "category", "section", "text", "refs"}

The five files use four layouts. Every layout has a version header (with or without a date) and bullet lines
below it. A parser only has to recognise its header; the bullet handling is shared.
"""
from __future__ import annotations

import hashlib
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

# Version headers, one pattern per layout. Each gives the version and, where the file has one, the date.
HEADERS = {
    # ### 15.3 (2026-04-04)
    "openttd": re.compile(r"^#{2,3}\s+(?P<version>\S+)\s+\((?P<date>\d{4}-\d{2}-\d{2})\)\s*$"),
    # 0.5.8 (2026-12-06)      0.5.9 (in development)
    "openrct2": re.compile(r"^(?P<version>v?\d[\w.\-]*)\s+\((?P<date>\d{4}-\d{2}-\d{2}|in development)\)\s*$"),
    # 2026-04-06: Version 4.7.0:      0000-00-00: Version 1.02      master_20120109:
    "wz2100": re.compile(
        r"^(?:(?P<date>\d{4}-\d{2}-\d{2}):\s+Version\s+(?P<version>[^:\s]+):?"
        r"|(?P<branch>master)_(?P<compact>\d{8})[^:]*:)\s*$"
    ),
    # [v0.5.1.2] - 2026-02-26
    "freeorion": re.compile(r"^\[v?(?P<version>[^\]]+)\]\s+-\s+(?P<date>\d{4}-\d{2}-\d{2})\s*$"),
}

BULLET = re.compile(r"^(?P<indent>\s*)[-*]\s+(?P<text>.+?)\s*$")
HEADING = re.compile(r"^#{2,6}\s+(?P<text>.+?)\s*$")

# "Fix #16114:", "Fix:", "Feature:", "Add: [Script]" ... The word before the colon says what kind of change it is.
PREFIX = re.compile(
    r"^(?P<word>Fix(?:ed)?|Feature|Add(?:ed)?|Change(?:d)?|Codechange|Improved?|Remove(?:d)?|Removal|Update|Doc)"
    r"(?P<num>\s+#\d+(?:,\s*#\d+)*)?\s*:\s*",
    re.IGNORECASE,
)
CATEGORY_OF_PREFIX = {
    "fix": "fix", "fixed": "fix",
    "feature": "feature", "add": "feature", "added": "feature",
    "change": "change", "changed": "change", "codechange": "change", "improved": "change", "improve": "change",
    "update": "change", "doc": "change",
    "remove": "removal", "removed": "removal", "removal": "removal",
}
# Lines without a prefix: the first word decides.
FIRST_WORD = [
    (re.compile(r"^(fix|fixed|fixes|correct|corrected|resolve|resolved)\b", re.I), "fix"),
    (re.compile(r"^(add|added|adds|new|implement|implemented|introduce|introduced|support|allow)\b", re.I), "feature"),
    (re.compile(r"^(remove|removed|drop|dropped|delete|deleted)\b", re.I), "removal"),
]

# Warzone 2100 writes commit hashes and tickets in brackets; they are kept as refs, not as text to search.
WZ_REFS = re.compile(r"\s*\((?:[^()]*\b(?:commit|ticket)\s*:[^()]*|too many commits[^()]*)\)\s*$", re.I)
ISSUE = re.compile(r"#(\d{2,6})\b")


def category_of(text: str) -> tuple[str, str]:
    """Return (category, text without its prefix)."""
    m = PREFIX.match(text)
    if m:
        return CATEGORY_OF_PREFIX[m.group("word").lower()], text[m.end():].strip()
    for pattern, cat in FIRST_WORD:
        if pattern.match(text):
            return cat, text
    return "change", text


def header_of(fmt: str, line: str) -> tuple[str, str | None] | None:
    m = HEADERS[fmt].match(line)
    if not m:
        return None
    d = m.groupdict()
    if fmt == "wz2100" and d.get("compact"):
        c = d["compact"]
        return f"master {c}", f"{c[:4]}-{c[4:6]}-{c[6:]}"
    date = d.get("date")
    if date in (None, "in development", "0000-00-00"):
        date = None
    return d["version"], date


def parse_text(game_id: str, game: str, fmt: str, text: str) -> list[dict]:
    entries: list[dict] = []
    version = date = None
    section = None
    current: dict | None = None
    current_indent = 0

    def flush():
        nonlocal current
        if current is not None:
            raw = re.sub(r"\s+", " ", current["text"]).strip()
            refs = sorted(set(ISSUE.findall(raw)))
            if fmt == "wz2100":
                raw = WZ_REFS.sub("", raw).strip()
            cat, clean = category_of(raw)
            if len(clean) >= 3:
                key = f"{game_id}|{version}|{len(entries)}|{clean}"
                entries.append({
                    "id": hashlib.sha1(key.encode()).hexdigest()[:16],
                    "game": game,
                    "game_id": game_id,
                    "version": version,
                    "date": date,
                    "year": int(date[:4]) if date else None,
                    "category": cat,
                    "section": section,
                    "text": clean,
                    "refs": refs,
                })
        current = None

    for line in text.splitlines():
        hdr = header_of(fmt, line)
        if hdr:
            flush()
            version, date = hdr
            section = None
            continue
        if version is None:
            continue  # text before the first version (titles, introductions)
        h = HEADING.match(line)
        if h and not HEADERS[fmt].match(line):
            flush()
            section = h.group("text").strip("# ").strip() or None
            continue
        b = BULLET.match(line)
        if b:
            indent = len(b.group("indent").expandtabs(4))
            body = b.group("text")
            # A short bullet that ends in a colon is a group label ("Multiplayer:"), not a change.
            if body.endswith(":") and len(body) <= 40 and not PREFIX.match(body):
                flush()
                section = body[:-1].strip()
                continue
            # A deeper bullet under an entry that ends in a colon belongs to that entry.
            if current is not None and indent > current_indent and (
                    current.get("joins") or current["text"].rstrip().endswith(":")):
                current["text"] += " " + body
                current["joins"] = True
                continue
            flush()
            current = {"text": body}
            current_indent = indent
            continue
        if line.strip() == "" or set(line.strip()) <= set("-="):
            continue
        if current is not None and line[:1].isspace():
            current["text"] += " " + line.strip()  # wrapped continuation line
    flush()
    return entries


def load_sources() -> list[dict]:
    return json.loads((ROOT / "sources.json").read_text(encoding="utf-8"))


def parse_all(raw_dir: Path | None = None) -> list[dict]:
    raw_dir = raw_dir or ROOT / "data" / "raw"
    out: list[dict] = []
    for src in load_sources():
        text = (raw_dir / src["file"]).read_text(encoding="utf-8", errors="replace")
        out.extend(parse_text(src["id"], src["game"], src["format"], text))
    return out


def main() -> int:
    entries = parse_all()
    dest = ROOT / "data" / "entries.jsonl"
    with dest.open("w", encoding="utf-8") as f:
        for e in entries:
            f.write(json.dumps(e, ensure_ascii=False) + "\n")
    by_game: dict[str, list[int]] = {}
    for e in entries:
        by_game.setdefault(e["game"], []).append(e["year"] or 0)
    for game, years in by_game.items():
        dated = [y for y in years if y]
        print(f"{game:14} {len(years):6} entries  {min(dated)}-{max(dated)}")
    print(f"{'total':14} {len(entries):6} entries -> {dest.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
