"""Audit log in SQLite: every automatic decision and every human review is recorded."""
import json
import sqlite3
from datetime import datetime, timezone

from . import config

SCHEMA = """
create table if not exists decisions (
  id integer primary key autoincrement,
  app_id text, created_at text, mode text, decision text, confidence real, threshold real,
  reasons text, checks text, trace text,
  reviewer text, review_decision text, review_note text, reviewed_at text
)"""


def _db():
    config.DATA.mkdir(exist_ok=True)
    con = sqlite3.connect(config.AUDIT_DB)
    con.row_factory = sqlite3.Row
    con.execute(SCHEMA)
    return con


def log_decision(result) -> int:
    with _db() as con:
        cur = con.execute(
            "insert into decisions (app_id, created_at, mode, decision, confidence, threshold, reasons, checks, trace) "
            "values (?,?,?,?,?,?,?,?,?)",
            (result.app_id, datetime.now(timezone.utc).isoformat(timespec="seconds"), result.mode, result.decision,
             result.confidence, result.threshold, json.dumps(result.reasons),
             json.dumps([c.__dict__ for c in result.checks]), json.dumps(result.trace)))
        return cur.lastrowid


def pending_reviews():
    with _db() as con:
        return [dict(r) for r in con.execute(
            "select * from decisions where decision='Human review' and review_decision is null order by id desc")]


def record_review(decision_id: int, reviewer: str, review_decision: str, note: str):
    with _db() as con:
        con.execute("update decisions set reviewer=?, review_decision=?, review_note=?, reviewed_at=? where id=?",
                    (reviewer, review_decision, note, datetime.now(timezone.utc).isoformat(timespec="seconds"), decision_id))


def all_decisions():
    with _db() as con:
        return [dict(r) for r in con.execute("select * from decisions order by id desc")]


def clear():
    with _db() as con:
        con.execute("delete from decisions")
