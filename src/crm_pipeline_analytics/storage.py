"""SQLite deal repository: indexed stage/source/owner columns for filtering,
full history as JSON payload."""
from __future__ import annotations

import json
import sqlite3
import threading
from pathlib import Path

from .errors import ValidationError
from .serialization import deal_from_dict, deal_to_dict

_SCHEMA = """
CREATE TABLE IF NOT EXISTS deals (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    source TEXT NOT NULL,
    owner TEXT NOT NULL DEFAULT '',
    stage TEXT NOT NULL,
    amount TEXT NOT NULL,
    payload TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_deals_stage ON deals(stage);
CREATE INDEX IF NOT EXISTS idx_deals_source ON deals(source);
"""


class DealRepository:
    def __init__(self, db_path):
        self.db_path = str(db_path)
        if self.db_path != ":memory:":
            Path(self.db_path).parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.Lock()
        self._conn = sqlite3.connect(self.db_path, check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        with self._lock:
            self._conn.executescript(_SCHEMA)
            self._conn.commit()

    def save(self, deal):
        with self._lock:
            existed = self._conn.execute(
                "SELECT 1 FROM deals WHERE id=?", (deal.id,)).fetchone()
            self._conn.execute(
                "INSERT INTO deals(id,name,source,owner,stage,amount,payload)"
                " VALUES (?,?,?,?,?,?,?) ON CONFLICT(id) DO UPDATE SET"
                " name=excluded.name, source=excluded.source, owner=excluded.owner,"
                " stage=excluded.stage, amount=excluded.amount,"
                " payload=excluded.payload",
                (deal.id, deal.name, deal.source, deal.owner,
                 deal.current_stage.value, str(deal.amount),
                 json.dumps(deal_to_dict(deal))))
            self._conn.commit()
        return not existed

    def get(self, deal_id):
        with self._lock:
            row = self._conn.execute(
                "SELECT payload FROM deals WHERE id=?", (deal_id,)).fetchone()
        return deal_from_dict(json.loads(row["payload"])) if row else None

    def delete(self, deal_id):
        with self._lock:
            cur = self._conn.execute("DELETE FROM deals WHERE id=?", (deal_id,))
            self._conn.commit()
            return cur.rowcount > 0

    def list(self, limit=50, offset=0, stage=None, source=None, owner=None):
        if limit < 1 or limit > 500:
            raise ValidationError("limit must be between 1 and 500")
        if offset < 0:
            raise ValidationError("offset cannot be negative")
        where, params = [], []
        for column, value in (("stage", stage), ("source", source),
                              ("owner", owner)):
            if value:
                where.append(f"{column} = ?"); params.append(value)
        clause = (" WHERE " + " AND ".join(where)) if where else ""
        with self._lock:
            total = self._conn.execute(
                f"SELECT COUNT(*) FROM deals{clause}", params).fetchone()[0]
            rows = self._conn.execute(
                f"SELECT payload FROM deals{clause} ORDER BY id LIMIT ? OFFSET ?",
                [*params, limit, offset]).fetchall()
        return {"items": [deal_from_dict(json.loads(r["payload"])) for r in rows],
                "total": total, "limit": limit, "offset": offset}

    def all(self):
        with self._lock:
            rows = self._conn.execute(
                "SELECT payload FROM deals ORDER BY id").fetchall()
        return [deal_from_dict(json.loads(r["payload"])) for r in rows]

    def close(self):
        with self._lock:
            self._conn.close()
