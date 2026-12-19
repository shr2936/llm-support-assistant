"""Review queue persistence. One table: a draft and, once reviewed, the decision on it."""
import difflib
import json
import sqlite3
from collections import Counter
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path

_SCHEMA = """
CREATE TABLE IF NOT EXISTS drafts (
    id INTEGER PRIMARY KEY,
    created_at TEXT NOT NULL,
    subject TEXT NOT NULL,
    body TEXT NOT NULL,
    provider TEXT NOT NULL,
    abstained INTEGER NOT NULL,
    draft TEXT NOT NULL,
    sources TEXT NOT NULL,
    cited TEXT NOT NULL,
    invalid_citations TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'pending' CHECK (status IN ('pending','approved','edited','rejected')),
    final_text TEXT,
    reason TEXT,
    reviewed_at TEXT
)"""


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


class Store:
    def __init__(self, path: Path):
        path.parent.mkdir(parents=True, exist_ok=True)
        self.path = path
        with closing(self._connect()) as db, db:
            db.execute(_SCHEMA)

    def _connect(self) -> sqlite3.Connection:
        # A connection per call keeps the store safe under FastAPI's thread pool.
        db = sqlite3.connect(self.path)
        db.row_factory = sqlite3.Row
        return db

    def add_draft(self, *, subject, body, provider, abstained, draft, sources, cited, invalid_citations) -> int:
        with closing(self._connect()) as db, db:
            cursor = db.execute(
                "INSERT INTO drafts (created_at, subject, body, provider, abstained, draft, sources, cited,"
                " invalid_citations) VALUES (?,?,?,?,?,?,?,?,?)",
                (_now(), subject, body, provider, int(abstained), draft,
                 json.dumps(sources), json.dumps(cited), json.dumps(invalid_citations)),
            )
            return cursor.lastrowid

    @staticmethod
    def _to_dict(row: sqlite3.Row) -> dict:
        item = dict(row)
        for key in ("sources", "cited", "invalid_citations"):
            item[key] = json.loads(item[key])
        item["abstained"] = bool(item["abstained"])
        return item

    def list_drafts(self, status: str) -> list[dict]:
        with closing(self._connect()) as db:
            rows = db.execute("SELECT * FROM drafts WHERE status = ? ORDER BY id", (status,)).fetchall()
        return [self._to_dict(r) for r in rows]

    def get(self, draft_id: int) -> dict | None:
        with closing(self._connect()) as db:
            row = db.execute("SELECT * FROM drafts WHERE id = ?", (draft_id,)).fetchone()
        return self._to_dict(row) if row else None

    def review(self, draft_id: int, status: str, final_text: str | None, reason: str | None) -> bool:
        """False if the draft was already reviewed, so two reviewers cannot overwrite each other."""
        with closing(self._connect()) as db, db:
            cursor = db.execute(
                "UPDATE drafts SET status = ?, final_text = ?, reason = ?, reviewed_at = ?"
                " WHERE id = ? AND status = 'pending'",
                (status, final_text, reason, _now(), draft_id),
            )
            return cursor.rowcount == 1

    def metrics(self) -> dict:
        with closing(self._connect()) as db:
            items = [self._to_dict(r) for r in db.execute("SELECT * FROM drafts")]
        drafted = [i for i in items if not i["abstained"]]
        reviewed = [i for i in drafted if i["status"] != "pending"]
        abstained_reviewed = [i for i in items if i["abstained"] and i["status"] != "pending"]
        edits = [i for i in reviewed if i["status"] == "edited"]
        cited_articles = Counter(
            article
            for i in drafted
            for article in {i["sources"][n - 1]["article"] for n in i["cited"]}
        )
        return {
            "total": len(items),
            "pending": sum(i["status"] == "pending" for i in items),
            "abstained": len(items) - len(drafted),
            # Approve on an abstention means "right not to answer"; an edit means a reply was possible.
            "abstentions_confirmed": sum(i["status"] == "approved" for i in abstained_reviewed),
            "abstentions_reviewed": len(abstained_reviewed),
            "reviewed_drafts": len(reviewed),
            "outcomes": {s: sum(i["status"] == s for i in reviewed) for s in ("approved", "edited", "rejected")},
            "mean_edit_change": (
                sum(1 - difflib.SequenceMatcher(None, i["draft"], i["final_text"]).ratio() for i in edits)
                / len(edits)
                if edits else None
            ),
            "reasons": dict(Counter(i["reason"] for i in items if i["reason"]).most_common()),
            "cited_articles": dict(cited_articles.most_common(6)),
        }
