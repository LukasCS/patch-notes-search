  {
    slug: 'patch-notes-search',
    row: 42,
    skill: 'Elasticsearch',
    name: 'Patch Notes Search',
    tagline: 'Twenty-two years of game patch notes, found even when you misspell them.',
    summary: [
      'The change logs of five open-source games (OpenTTD, Warzone 2100, FreeOrion, OpenRCT2, OpenLoco), written four different ways, become 16,691 searchable entries from 2004 to 2026. Every word of a search may be one or two letters off; exact words and whole phrases still rank first, and the engine offers "did you mean".',
      'Results narrow by game, kind of change and year, with counts for each. It runs on OpenSearch through the REST API that Elasticsearch shares; the published page plays a recording of real searches.',
    ],
    kinds: ['tool', 'backend'],
    stack: ['OpenSearch 2.19 (Elasticsearch API)', 'Python', 'Docker Compose', 'GitHub Actions'],
    live: { url: 'https://lukascs.github.io/patch-notes-search/', label: 'Watch the recorded searches', embed: true },
    checks: ['18 of 18 checks: OpenSearch starts in Docker, all 16,691 entries are indexed, typos, filters, sorting and the live page server are asked.', 'Typo benchmark: the meant word in the top 10 for 23 of 24 misspellings, 1 of 24 without typo tolerance.', '13 tests, 7 of them against a real OpenSearch.'],
    shots: [
      { file: 'patch-notes-search-1', alt: 'A search with the typo "multipalyer desync": twelve fixes found and "did you mean multiplayer desync".' },
    ],
  },
