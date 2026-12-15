# Patch Notes Search

Twenty-two years of patch notes from five open-source games in one search box. A typo still finds what was
meant, and the results can be narrowed by game, by kind of change and by year.

> It runs on **Elasticsearch 9.5.7** and on **OpenSearch 2.19.1**, both in Docker, with the same code: it only
> uses the REST endpoints both share (`PUT /index`, `_bulk`, `_search`, `_count`, `_refresh`), so `SEARCH_URL`
> is the only thing that changes. All checks and tests pass on both; the GitHub Pages copy replays a recording
> made on Elasticsearch.

**See it:** https://lukascs.github.io/patch-notes-search/ plays a recording of real searches
(`site/recording.json`); started with the command below, the same page searches live.

![The live page on Elasticsearch: the typo "multipalyer desync" finds twelve entries and offers "multiplayer desync"](shots/4-search-with-a-typo.png)

## What it does

- **16,691 entries** from the change logs of OpenTTD, Warzone 2100, FreeOrion, OpenRCT2 and OpenLoco, dated
  2004 to 2026 (148 entries have no date in their change log). One entry is one line of a change log.
- **Typos are allowed.** Every word may be one or two letters off (`fuzziness: AUTO`). Exact and phrase matches
  still rank first. Below the results the engine offers "did you mean".
- **Words are stemmed.** "crashing" finds "crash", "trains" finds "train".
- **Filters:** game, kind of change (fix, feature, change, removal) and a range of years, with counts per game,
  per kind and per year for the current search.
- **Two orders:** best match first or newest first.
- **The matched words are marked** in each result.

The five change logs are written four different ways. `patchnotes/parse.py` reads all four: version headers with
or without dates, group labels ("Multiplayer:"), sub-bullets that belong to the line above, lines that wrap, and
Warzone 2100's commit hashes, which become references instead of searchable text. The kind of change comes from
the word in front ("Fix:", "Add:", "Feature:", "Removed:") or, without one, from the first word.

## Measured

`python tools/prove.py`, 2026-12-15, one shard, Docker. The last run is saved in `tools/prove-result.json` and
`shots/prove.txt`.

| | OpenSearch 2.19.1, Linux build machine (4 cores) | OpenSearch 2.19.1, Windows laptop | Elasticsearch 9.5.7, Windows laptop |
|---|---:|---:|---:|
| Entries indexed | 16,691 | 16,691 | 16,691 |
| Time to build the index from empty (parse not included) | 1.02 s | 1.35 s | 1.01 s |
| Typo benchmark: the meant word in the top 10, typos allowed | 23 of 24 | 23 of 24 | 23 of 24 |
| Typo benchmark: the meant word in the top 10, typos not allowed | 1 of 24 | 1 of 24 | 1 of 24 |
| "Did you mean" gives the meant word | 21 of 24 | 21 of 24 | 21 of 24 |
| Time inside the engine, 1,200 searches (60 different), median / 95th percentile | 6 / 10 ms | 8 / 21 ms | 15 / 40 ms |
| Time of the whole request from Python, median / 95th percentile | 10.7 / 16.5 ms | 22.5 / 45.8 ms | 25.9 / 57.8 ms |

The laptop is an Intel Core Ultra 9 275HX (24 cores) with Windows 11 and Docker Desktop 29.9.2; both engines ran
with a 1 GB Java heap. Its timings moved between runs (an earlier Elasticsearch run measured 12 / 27 ms inside
the engine), so they show the order of magnitude, not a contest between the engines. Relevance was identical on
all three: the same 24 typos, the same hits, the same suggestions.

The typo benchmark is 24 misspelled words, each with the word that was meant (`tools/prove.py`, `TYPOS`). The
one miss: "contoller" finds entries about "controlled" before "controller". The one exact hit without typos is
"signall", which the English stemmer already cuts to "signal". Three suggestions are a different form of the
word ("signals", "tunnels", "controlled").

## Run it

Needs Docker and Python 3.12.

```
pip install -r requirements.txt
python tools/see_it_run.py --keep       # starts OpenSearch, builds the index, runs 18 checks
python -m patchnotes.server             # then open http://127.0.0.1:8042
docker compose down                     # when done
```

For Elasticsearch instead of OpenSearch:

```
docker run -d --name pn-es -p 127.0.0.1:9201:9200 -e discovery.type=single-node -e xpack.security.enabled=false elasticsearch:9.5.7
SEARCH_URL=http://127.0.0.1:9201 python tools/see_it_run.py
```

`tools/see_it_run.py` exits with 0 only if all checks pass. On 2026-12-15 on the laptop it printed
`18 of 18 checks passed` with OpenSearch (it starts it with Docker Compose) and `17 of 17` with Elasticsearch at
`SEARCH_URL` (the Compose check is skipped then; full output: `shots/see_it_run.txt`).

`python tools/browser_shots.py` opens the live page and the Pages copy in Chromium and takes the pictures below.

| | |
|---|---|
| ![Filters: OpenRCT2 only, 2016 to 2020](shots/5-filters.png) | ![The GitHub Pages copy replaying the recording](shots/6-pages-replay.png) |

## How it is built

| Part | File |
|---|---|
| The four change-log layouts into one list of entries | `patchnotes/parse.py` |
| Index settings (two analyzers), bulk load, the search query | `patchnotes/engine.py` |
| Build the index | `patchnotes/index.py` |
| The live page server: `site/` plus `/api/search` | `patchnotes/server.py` |
| The page, live or replaying a recording | `site/index.html`, `site/app.js` |
| Record real searches for the Pages copy | `tools/record.py` |
| Start, check, measure, draw the pictures | `tools/see_it_run.py`, `tools/prove.py`, `tools/shots.py` |
| Parser tests (no server) and search tests (real server) | `tests/` |

Two analyzers read the text. `notes` lowercases, removes English stop words and stems, so that "crashes" meets
"crash". `plain` only lowercases; the fuzzy part of the query uses it, so that a typo is measured against the real
word and not against a stem. The query is a `bool` with three `should` parts: all words stemmed (boost 3), the
phrase in order with two words of slack (boost 4), and all words with typos allowed (no boost). Filters go in the
`filter` part, so they do not change the score and can be cached.

## Tests

- `tests/test_parse.py`: 5 tests of the four layouts and of the kind-of-change rule, with small samples written
  into the test, and 1 over the whole snapshot (more than 15,000 entries, unique ids, five games).
- `tests/test_search.py`: 7 tests against a real Elasticsearch or OpenSearch in its own index: the count, three typos, three
  filters combined, facet counts that add up, marked words. Skipped when no server answers at `SEARCH_URL`.
- GitHub Actions (`.github/workflows/ci.yml`) runs both and `tools/see_it_run.py` twice, with OpenSearch 2.19.1 and with Elasticsearch 9.5.7 as a service
  container.

On 2026-12-15 on the laptop: `python -m pytest -q` gave `13 passed` against Elasticsearch 9.5.7 and against
OpenSearch 2.19.1.

## Data and licenses

`data/raw/` holds a copy of each change log as it was indexed on 2026-12-15; `python -m patchnotes.fetch`
downloads the current versions. The text belongs to each game's developers and is used under the license of its
repository, listed in `sources.json` and on the page `site/sources.html`:

| Game | License |
|---|---|
| OpenTTD | GPL-2.0 |
| Warzone 2100 | GPL (the repository's COPYING file is version 3) |
| FreeOrion | GPL-2.0 (the license of the repository's source files; the change log has no notice of its own) |
| OpenRCT2 | GPL-3.0 |
| OpenLoco | MIT |

The code of this project is MIT (`LICENSE`).

## Tested with

- Linux build machine: Python 3.12.3, requests 2.34.2, pytest 9.2.0, matplotlib 3.11.2 (pictures only),
  OpenSearch 2.19.1 (`opensearchproject/opensearch:2.19.1`), Docker 29.10.1, Docker Compose 5.8.1.
- Windows 11 laptop: Python 3.13.15, the same packages, Elasticsearch 9.5.7 (`elasticsearch:9.5.7`) and
  OpenSearch 2.19.1 in Docker Desktop 29.9.2, Playwright 1.66.0 with Chromium for the pictures. Running here
  found that files were read and written without an encoding, which fails on Windows (cp1252); every file is
  now read and written as UTF-8.

## Not run yet

- A hosted Elasticsearch or OpenSearch service (everything ran in local Docker containers).
