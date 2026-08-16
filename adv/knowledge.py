"""Knowledge store: FTS5-indexed memory that accumulates across workflow runs.

Every adjudicated result, dead end, and learned pattern persists here.
Run N benefits from runs 1..N-1. This is the compounding layer.
"""
from __future__ import annotations
import json, os, re, sqlite3, time
from dataclasses import dataclass, asdict
from typing import Optional


def _slug(s: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")


class KnowledgeStore:
    """SQLite + FTS5. One file, zero services. Port anywhere.

    Usage:
        ks = KnowledgeStore("./knowledge.db")
        ks.add_finding("acme", "SQLi in /api/orders", "high", proven=True)
        ks.add_dead_end("webflow TLS-alert fingerprint mismatch")
        hits = ks.search("sqli orders")          # BM25
        ks.related("sql-injection")              # same-tag neighbors
    """

    SCHEMA = """
    CREATE VIRTUAL TABLE IF NOT EXISTS docs USING fts5(
      kind, ref, title, body, tags, ts, tokenize='porter unicode61'
    );
    """

    def __init__(self, path: str = "./knowledge.db"):
        self.path = path
        new = not os.path.exists(path)
        self.db = sqlite3.connect(path)
        self.db.executescript(self.SCHEMA)
        if new:
            self._seed()

    def _seed(self):
        pass  # harness ships empty; templates come from packs

    def add(self, kind: str, ref: str, title: str, body: str = "",
            tags: str = "") -> None:
        self.db.execute(
            "INSERT INTO docs(kind, ref, title, body, tags, ts) VALUES(?,?,?,?,?,?)",
            (kind, ref, title, body, tags, time.time()),
        )
        self.db.commit()

    # ── typed helpers ──────────────────────────────────────────────
    def add_finding(self, project: str, title: str, value: str,
                    proven: bool, body: str = "") -> None:
        self.add("finding", _slug(project), title, body,
                 tags=f"{value} {'proven' if proven else 'unproven'}")

    def add_dead_end(self, title: str, body: str = "") -> None:
        self.add("dead-end", "global", title, body, tags="never-retest")

    def add_pattern(self, title: str, body: str, tags: str = "") -> None:
        self.add("pattern", "global", title, body, tags)

    # ── queries ────────────────────────────────────────────────────
    @staticmethod
    def _fts_safe(query: str) -> str:
        """Quote the query as FTS5 phrase(s) so ' " -- : AND OR NOT etc.
        can't be parsed as operators. Falls back to bare token scan."""
        tokens = [t for t in re.split(r"\s+", (query or "").strip()) if t]
        if not tokens:
            return '""'
        return " ".join('"%s"' % t.replace('"', "") for t in tokens)

    def search(self, query: str, limit: int = 10) -> list[dict]:
        cur = self.db.execute(
            "SELECT kind, ref, title, snippet(docs, 3, '[', ']', '…', 16), tags "
            "FROM docs WHERE docs MATCH ? ORDER BY rank LIMIT ?",
            (self._fts_safe(query), limit),
        )
        return [dict(zip(("kind", "ref", "title", "snippet", "tags"), r)) for r in cur]

    def related(self, tag_or_title: str, limit: int = 10) -> list[dict]:
        return self.search(tag_or_title, limit)

    def prior(self, ref: str) -> list[dict]:
        """Everything known about a given project/subject ref."""
        cur = self.db.execute(
            "SELECT kind, title, tags FROM docs WHERE ref = ? ORDER BY ts DESC", (ref,)
        )
        return [dict(zip(("kind", "title", "tags"), r)) for r in cur]

    def count(self) -> int:
        return self.db.execute("SELECT count(*) FROM docs").fetchone()[0]
