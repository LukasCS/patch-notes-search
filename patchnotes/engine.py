"""Index and search patch notes over the plain REST API.

Only the HTTP endpoints that Elasticsearch and OpenSearch share are used (`PUT /index`, `_bulk`, `_search`,
`_count`, `_refresh`), with the standard library and `requests`. Pointing SEARCH_URL at an Elasticsearch
server is the only change needed to run against one.
"""
from __future__ import annotations

import json
import os
import time
from typing import Iterable

import requests

SEARCH_URL = os.environ.get("SEARCH_URL", "http://127.0.0.1:9200").rstrip("/")
INDEX = os.environ.get("SEARCH_INDEX", "patchnotes")
GAMES = ["OpenTTD", "Warzone 2100", "FreeOrion", "OpenRCT2", "OpenLoco"]
CATEGORIES = ["fix", "feature", "change", "removal"]

SETTINGS = {
    "settings": {
        "number_of_shards": 1,
        "number_of_replicas": 0,
        "analysis": {
            "filter": {
                "english_stop": {"type": "stop", "stopwords": "_english_"},
                "english_stemmer": {"type": "stemmer", "language": "english"},
                "english_possessive": {"type": "stemmer", "language": "possessive_english"},
            },
            "analyzer": {
                # Stemmed: "crashes", "crashed" and "crashing" all find "crash".
                "notes": {
                    "tokenizer": "standard",
                    "filter": ["english_possessive", "lowercase", "asciifolding", "english_stop", "english_stemmer"],
                },
                # Not stemmed: used for fuzzy matching, so that a typo is measured against the real word.
                "plain": {"tokenizer": "standard", "filter": ["lowercase", "asciifolding"]},
            },
        },
    },
    "mappings": {
        "properties": {
            "game": {"type": "keyword"},
            "game_id": {"type": "keyword"},
            "version": {"type": "keyword"},
            "date": {"type": "date", "format": "yyyy-MM-dd"},
            "year": {"type": "integer"},
            "category": {"type": "keyword"},
            "section": {"type": "keyword"},
            "refs": {"type": "keyword"},
            "text": {
                "type": "text",
                "analyzer": "notes",
                "fields": {"plain": {"type": "text", "analyzer": "plain"}},
            },
        }
    },
}


def http(method: str, path: str, body=None, ndjson: str | None = None, timeout: float = 60) -> dict:
    url = f"{SEARCH_URL}/{path.lstrip('/')}"
    if ndjson is not None:
        r = requests.request(method, url, data=ndjson.encode(), timeout=timeout,
                             headers={"Content-Type": "application/x-ndjson"})
    else:
        r = requests.request(method, url, json=body, timeout=timeout)
    if r.status_code >= 400 and not (method == "DELETE" and r.status_code == 404):
        raise RuntimeError(f"{method} {path} -> {r.status_code}: {r.text[:500]}")
    return r.json() if r.content else {}


def server_info() -> dict:
    return http("GET", "/")


def create_index(index: str = INDEX) -> None:
    http("DELETE", f"/{index}")
    http("PUT", f"/{index}", SETTINGS)


def bulk_load(entries: Iterable[dict], index: str = INDEX, batch: int = 2000) -> int:
    count = 0
    lines: list[str] = []

    def send():
        if not lines:
            return
        res = http("POST", "/_bulk", ndjson="\n".join(lines) + "\n", timeout=120)
        if res.get("errors"):
            bad = [i for i in res["items"] if i["index"].get("error")]
            raise RuntimeError(f"bulk errors: {bad[:2]}")
        lines.clear()

    for e in entries:
        lines.append(json.dumps({"index": {"_index": index, "_id": e["id"]}}))
        lines.append(json.dumps({k: v for k, v in e.items() if k != "id"}, ensure_ascii=False))
        count += 1
        if count % batch == 0:
            send()
    send()
    http("POST", f"/{index}/_refresh")
    return count


def count(index: str = INDEX) -> int:
    return http("GET", f"/{index}/_count")["count"]


def build_query(q: str = "", games: list[str] | None = None, categories: list[str] | None = None,
                year_from: int | None = None, year_to: int | None = None, fuzzy: bool = True,
                sort: str = "relevance", size: int = 10, offset: int = 0) -> dict:
    filters: list[dict] = []
    if games:
        filters.append({"terms": {"game": games}})
    if categories:
        filters.append({"terms": {"category": categories}})
    if year_from or year_to:
        rng = {}
        if year_from:
            rng["gte"] = int(year_from)
        if year_to:
            rng["lte"] = int(year_to)
        filters.append({"range": {"year": rng}})

    q = (q or "").strip()
    if q:
        should = [
            # Exact words, stemmed, weigh most.
            {"match": {"text": {"query": q, "operator": "and", "boost": 3}}},
            # The whole phrase in order weighs even more.
            {"match_phrase": {"text": {"query": q, "slop": 2, "boost": 4}}},
        ]
        if fuzzy:
            # Every word may be one or two letters off (AUTO: 0 edits up to 2 letters, 1 up to 5, else 2).
            should.append({"match": {"text.plain": {"query": q, "operator": "and", "fuzziness": "AUTO",
                                                    "prefix_length": 1, "max_expansions": 50}}})
        must = [{"bool": {"should": should, "minimum_should_match": 1}}]
    else:
        must = [{"match_all": {}}]

    body: dict = {
        "size": size,
        "from": offset,
        "track_total_hits": True,
        "query": {"bool": {"must": must, "filter": filters}},
        "highlight": {
            "pre_tags": ["<mark>"], "post_tags": ["</mark>"],
            "fields": {"text": {"number_of_fragments": 0}, "text.plain": {"number_of_fragments": 0}},
        },
        "aggs": {
            "games": {"terms": {"field": "game", "size": 10}},
            "categories": {"terms": {"field": "category", "size": 10}},
            "years": {"histogram": {"field": "year", "interval": 1, "min_doc_count": 0,
                                    "extended_bounds": {"min": 2004, "max": 2026}}},
        },
    }
    if q:
        body["suggest"] = {"text": q, "fix": {"term": {"field": "text.plain", "suggest_mode": "missing",
                                                         "min_word_length": 4}}}
    if sort == "newest" or not q:
        body["sort"] = [{"date": {"order": "desc", "missing": "_last"}}, "_score"]
    return body


def did_you_mean(q: str, suggest: dict | None) -> str | None:
    if not suggest:
        return None
    words = q.split()
    changed = False
    for part in suggest.get("fix", []):
        if part["options"]:
            best = part["options"][0]["text"]
            for i, w in enumerate(words):
                if w.lower() == part["text"].lower():
                    words[i] = best
                    changed = True
    return " ".join(words) if changed else None


def best_highlight(hl: dict) -> str | None:
    """The stemmed field marks exact words, the plain field marks typo matches; show whichever marks more."""
    options = [frag[0] for frag in (hl.get("text"), hl.get("text.plain")) if frag]
    return max(options, key=lambda s: s.count("<mark>")) if options else None


def search(q: str = "", **kw) -> dict:
    body = build_query(q, **kw)
    t0 = time.perf_counter()
    res = http("POST", f"/{INDEX}/_search", body)
    wall_ms = (time.perf_counter() - t0) * 1000
    hits = []
    for h in res["hits"]["hits"]:
        src = h["_source"]
        hl = h.get("highlight", {})
        hits.append({
            "game": src["game"], "version": src["version"], "date": src["date"],
            "category": src["category"], "section": src.get("section"), "text": src["text"],
            "html": best_highlight(hl),
            "score": h.get("_score"),
        })
    aggs = res.get("aggregations", {})
    return {
        "query": q,
        "params": {k: v for k, v in kw.items() if v not in (None, [], "")},
        "total": res["hits"]["total"]["value"],
        "took_ms": res["took"],
        "wall_ms": round(wall_ms, 1),
        "hits": hits,
        "facets": {
            "games": {b["key"]: b["doc_count"] for b in aggs.get("games", {}).get("buckets", [])},
            "categories": {b["key"]: b["doc_count"] for b in aggs.get("categories", {}).get("buckets", [])},
            "years": {int(b["key"]): b["doc_count"] for b in aggs.get("years", {}).get("buckets", [])},
        },
        "did_you_mean": did_you_mean(q, res.get("suggest")),
    }
