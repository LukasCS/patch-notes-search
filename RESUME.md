Patch Notes Search - typo-tolerant search over 22 years of open-source game patch notes | OpenSearch (Elasticsearch API), Python, Docker, GitHub Actions

- Indexed 16,691 patch-note entries from five open-source games (2004 to 2026), parsed from four different change-log layouts, in 1.02 s from an empty index.
- Built a fuzzy, stemmed, phrase-boosted query with game, kind and year filters: the meant word reached the top 10 for 23 of 24 misspelled searches, against 1 of 24 without typo tolerance.
- Measured 6 ms median and 10 ms 95th-percentile search time inside the engine over 1,200 searches; 18 end-to-end checks and 13 tests pass.

Skills: Elasticsearch / OpenSearch (mappings, analyzers, fuzzy and phrase queries, aggregations, highlighting, bulk API), search relevance, text parsing, Python, Docker Compose, CI.
