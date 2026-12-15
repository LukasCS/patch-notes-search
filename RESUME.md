Patch Notes Search - typo-tolerant search over 22 years of open-source game patch notes | Elasticsearch 9, OpenSearch 2, Python, Docker, Playwright, GitHub Actions

- Indexed 16,691 patch-note entries from five open-source games (2004 to 2026), parsed from four different change-log layouts, in about 1 s from an empty index on both Elasticsearch 9.5.7 and OpenSearch 2.19.1 with one code base.
- Built a fuzzy, stemmed, phrase-boosted query with game, kind and year filters: the meant word reached the top 10 for 23 of 24 misspelled searches, against 1 of 24 without typo tolerance, and "did you mean" was right for 21 of 24.
- Measured 6 ms median and 10 ms 95th-percentile search time inside the engine over 1,200 searches; 18 end-to-end checks, 13 tests and the page in Chromium pass on Linux and Windows.

Skills: Elasticsearch and OpenSearch (mappings, analyzers, fuzzy and phrase queries, aggregations, highlighting, suggesters, bulk API), search relevance, text parsing, Python, Docker Compose, Playwright, CI.
