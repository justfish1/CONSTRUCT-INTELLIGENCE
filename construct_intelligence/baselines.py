"""Append-only, hash-verifiable project baseline revisions using SQLite."""
from __future__ import annotations
import hashlib, json, sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path

class BaselineStore:
    def __init__(self, database: str | Path = "construct_intelligence.db"):
        self.database = str(database)
        with self._connect() as db:
            db.execute("""CREATE TABLE IF NOT EXISTS baseline_revisions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                project_id TEXT NOT NULL,
                revision INTEGER NOT NULL,
                captured_at TEXT NOT NULL,
                payload_json TEXT NOT NULL,
                sha256 TEXT NOT NULL,
                UNIQUE(project_id, revision)
            )""")
            columns = {r[1] for r in db.execute("PRAGMA table_info(baseline_revisions)")}
            if "organization_id" not in columns:
                db.execute("ALTER TABLE baseline_revisions ADD COLUMN organization_id TEXT")
            # Enforce append-only history at the database layer, not just in the API.
            db.execute("""CREATE TRIGGER IF NOT EXISTS baseline_no_update
                BEFORE UPDATE ON baseline_revisions BEGIN
                SELECT RAISE(ABORT, 'baseline revisions are immutable'); END""")
            db.execute("""CREATE TRIGGER IF NOT EXISTS baseline_no_delete
                BEFORE DELETE ON baseline_revisions BEGIN
                SELECT RAISE(ABORT, 'baseline revisions are immutable'); END""")

    @contextmanager
    def _connect(self):
        db = sqlite3.connect(self.database, timeout=10)
        db.row_factory = sqlite3.Row
        try:
            yield db
            db.commit()
        except Exception:
            db.rollback()
            raise
        finally:
            db.close()

    def create_revision(self, organization_id: str, project_id: str, payload: dict) -> dict:
        if not isinstance(organization_id, str) or not organization_id.strip():
            raise ValueError("organization_id is required")
        if not isinstance(project_id, str) or not project_id.strip():
            raise ValueError("project_id is required")
        if not isinstance(payload, dict) or not payload:
            raise ValueError("A non-empty baseline payload is required")
        canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
        digest = hashlib.sha256(canonical.encode("utf-8")).hexdigest()
        captured = datetime.now(timezone.utc).isoformat()
        with self._connect() as db:
            db.execute("BEGIN IMMEDIATE")
            row = db.execute("SELECT COALESCE(MAX(revision), 0) AS n FROM baseline_revisions WHERE organization_id=? AND project_id=?", (organization_id, project_id)).fetchone()
            revision = row["n"] + 1
            db.execute("INSERT INTO baseline_revisions(organization_id,project_id,revision,captured_at,payload_json,sha256) VALUES(?,?,?,?,?,?)",
                       (organization_id, project_id, revision, captured, canonical, digest))
        return {"organization_id": organization_id, "project_id": project_id, "revision": revision, "captured_at": captured,
                "sha256": digest, "payload": payload}

    def history(self, organization_id: str, project_id: str) -> list[dict]:
        with self._connect() as db:
            rows = db.execute("SELECT revision,captured_at,payload_json,sha256 FROM baseline_revisions WHERE organization_id=? AND project_id=? ORDER BY revision", (organization_id, project_id)).fetchall()
        return [{"organization_id": organization_id, "project_id": project_id, "revision": r["revision"], "captured_at": r["captured_at"],
                 "payload": json.loads(r["payload_json"]), "sha256": r["sha256"],
                 "hash_valid": hashlib.sha256(r["payload_json"].encode("utf-8")).hexdigest() == r["sha256"]} for r in rows]
