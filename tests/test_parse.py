"""Parser tests: no server needed."""
from patchnotes.parse import category_of, parse_all, parse_text

OPENTTD = """## 15.x

### 15.3 (2026-04-04)

- Fix #16114: Inconsistent rail station coverage area (#16117)
- Add: [Script] API for managing depots (#16080)
- Change: Use full language isocode
  when searching fonts

### 0.1.1 (2004-03-14)

- Feature: Preliminary presignal support
"""

WZ = """2026-04-06: Version 4.7.0:
 * Campaign:
   * Change: Additional balance updates (commit:4b30f8c4637101eebfbea4d102c90cdb0ba0c461, #4888)
 * Other:
   * Fix: Various compilation issues (too many commits, #4887)

master_20120109:
 * General:
   * Fix: Homing projectiles (commit:e72787358112170b090efd341617ffe3743c973d)

0000-00-00: Version 1.01
 * New:
   * Support for add-on packs.
"""

FREEORION = """Changelog
=========

[v0.5.1] - 2025-02-22
---------------

### Key Changes

- Species opinions of empires, depending on:
    - Empire policies
    - Being the capital species
- Fix ship movements
"""

RCT = """0.5.9 (in development)
------------------------------------------------------------------------
- Feature: [#27496] [Plugin] Add `customerHistory` to ride API.

0.5.8 (2026-12-06)
------------------------------------------------------------------------
- Fix: [#26845] Terrain surface styles.
- Removed: [#1] Old thing.
"""


def test_openttd_versions_dates_categories():
    e = parse_text("openttd", "OpenTTD", "openttd", OPENTTD)
    assert [x["version"] for x in e] == ["15.3", "15.3", "15.3", "0.1.1"]
    assert [x["category"] for x in e] == ["fix", "feature", "change", "feature"]
    assert e[0]["text"].startswith("Inconsistent rail station")
    assert e[0]["refs"] == ["16114", "16117"]
    assert e[2]["text"] == "Use full language isocode when searching fonts"  # wrapped line joined
    assert e[3]["year"] == 2004


def test_wz_sections_refs_and_old_headers():
    e = parse_text("warzone2100", "Warzone 2100", "wz2100", WZ)
    assert [(x["version"], x["section"]) for x in e] == [
        ("4.7.0", "Campaign"), ("4.7.0", "Other"), ("master 20120109", "General"), ("1.01", "New")]
    assert e[0]["text"] == "Additional balance updates"  # commit hash moved out of the text
    assert e[0]["refs"] == ["4888"]
    assert e[2]["date"] == "2012-01-09"
    assert e[3]["date"] is None and e[3]["year"] is None


def test_freeorion_sub_bullets_join_parent():
    e = parse_text("freeorion", "FreeOrion", "freeorion", FREEORION)
    assert len(e) == 2
    assert e[0]["text"] == "Species opinions of empires, depending on: Empire policies Being the capital species"
    assert e[0]["section"] == "Key Changes"
    assert e[1]["category"] == "fix"


def test_openrct2_layout_and_undated_development_version():
    e = parse_text("openrct2", "OpenRCT2", "openrct2", RCT)
    assert e[0]["date"] is None
    assert [x["category"] for x in e] == ["feature", "fix", "removal"]
    assert e[1]["date"] == "2026-12-06"


def test_category_without_prefix_uses_first_word():
    assert category_of("Fixed crash on load")[0] == "fix"
    assert category_of("Added a map")[0] == "feature"
    assert category_of("Removed old code")[0] == "removal"
    assert category_of("Faster rendering")[0] == "change"


def test_full_snapshot():
    e = parse_all()
    assert len(e) > 15000
    assert len({x["id"] for x in e}) == len(e)  # ids are unique
    assert {x["game"] for x in e} == {"OpenTTD", "Warzone 2100", "FreeOrion", "OpenRCT2", "OpenLoco"}
