"""The live page: serves site/ and answers /api/search from the index.  python -m patchnotes.server

Open http://127.0.0.1:8042 . Without this server, site/ plays the recording in site/recording.json instead.
"""
from __future__ import annotations

import json
import os
import sys
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from . import engine

SITE = Path(__file__).resolve().parent.parent / "site"
PORT = int(os.environ.get("PORT", "8042"))


def _int(v):
    try:
        return int(v) if v not in (None, "") else None
    except ValueError:
        return None


class Handler(SimpleHTTPRequestHandler):
    def __init__(self, *a, **kw):
        super().__init__(*a, directory=str(SITE), **kw)

    def log_message(self, fmt, *args):  # quiet
        pass

    def _json(self, code: int, obj) -> None:
        data = json.dumps(obj, ensure_ascii=False).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        url = urlparse(self.path)
        if url.path == "/api/health":
            try:
                info = engine.server_info()["version"]
                return self._json(200, {"live": True, "engine": f"{info.get('distribution', 'elasticsearch')} {info['number']}",
                                        "documents": engine.count()})
            except Exception as exc:  # the index is not there
                return self._json(503, {"live": False, "error": str(exc)[:200]})
        if url.path == "/api/search":
            p = {k: v[0] for k, v in parse_qs(url.query).items()}
            split = lambda key: [x for x in p.get(key, "").split(",") if x]
            q = p.get("q", "")[:200]
            try:
                res = engine.search(
                    q,
                    games=[g for g in split("game") if g in engine.GAMES] or None,
                    categories=[c for c in split("category") if c in engine.CATEGORIES] or None,
                    year_from=_int(p.get("from")), year_to=_int(p.get("to")),
                    fuzzy=p.get("fuzzy", "1") != "0",
                    sort="newest" if p.get("sort") == "newest" else "relevance",
                    size=min(_int(p.get("size")) or 10, 50),
                    offset=min(_int(p.get("offset")) or 0, 1000),
                )
            except Exception as exc:
                return self._json(502, {"error": str(exc)[:300]})
            return self._json(200, res)
        return super().do_GET()


def main() -> int:
    srv = ThreadingHTTPServer(("127.0.0.1", PORT), Handler)
    print(f"Patch Notes Search: http://127.0.0.1:{PORT}  (index at {engine.SEARCH_URL})")
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
    return 0


if __name__ == "__main__":
    sys.exit(main())
