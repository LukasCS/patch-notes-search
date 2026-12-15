"""Search tests against a real OpenSearch (or Elasticsearch). Skipped when none answers at SEARCH_URL."""
import pytest
import requests

from patchnotes import engine
from patchnotes.parse import parse_all


def _up():
    try:
        return requests.get(engine.SEARCH_URL, timeout=2).ok
    except requests.RequestException:
        return False


pytestmark = pytest.mark.skipif(not _up(), reason="no search server at SEARCH_URL")


@pytest.fixture(scope="module", autouse=True)
def loaded():
    engine.INDEX = "patchnotes_test"
    entries = parse_all()
    engine.create_index("patchnotes_test")
    engine.bulk_load(entries, "patchnotes_test")
    yield entries
    engine.http("DELETE", "/patchnotes_test")


def test_count(loaded):
    assert engine.count("patchnotes_test") == len(loaded)


@pytest.mark.parametrize("typed,meant", [("multipalyer", "multiplayer"), ("brigde", "bridge"), ("campagin", "campaign")])
def test_typo_finds_meant_word(typed, meant):
    assert engine.search(typed, fuzzy=False)["total"] == 0
    hits = engine.search(typed)["hits"]
    assert any(meant in h["text"].lower() for h in hits)
    assert engine.search(typed, fuzzy=False)["did_you_mean"] == meant


def test_filters_combine():
    r = engine.search("crash", games=["OpenTTD"], categories=["fix"], year_from=2010, year_to=2012, size=50)
    assert r["total"] > 0
    for h in r["hits"]:
        assert h["game"] == "OpenTTD" and h["category"] == "fix" and 2010 <= int(h["date"][:4]) <= 2012


def test_facets_add_up():
    r = engine.search("")
    assert sum(r["facets"]["games"].values()) == r["total"]


def test_highlight_is_marked():
    r = engine.search("desync")
    assert "<mark>" in r["hits"][0]["html"]
