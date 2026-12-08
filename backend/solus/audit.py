"""Secret audit: does any stored text still hold something redact() would
hide? Reports counts per place, never the values. With scrub=True the small
curated stores (facts, notes, summaries, memory files, standing rules,
promises) are rewritten with the secret masked; chat history is reported
only, never edited here."""
from __future__ import annotations

import json
import os

from .redact import redact

# (table, text column, scrubbable)
_TABLES = [
    ("memory", "text", True), ("daily_notes", "text", True),
    ("constraints", "text", True), ("commitments", "text", True),
    ("summary_versions", "text", True),
    ("messages", "content", False), ("history_archive", "content", False),
    ("app_history", "text", False), ("task_notes", "text", False),
    ("tasks", "result", False),
]


def secret_audit(store, scrub: bool = False) -> dict:
    found: dict = {}
    fixed = 0
    for tbl, col, can in _TABLES:
        try:
            rows = store.db.execute(
                f"SELECT rowid AS rid, {col} AS t FROM {tbl} "
                f"WHERE {col} IS NOT NULL").fetchall()
        except Exception:
            continue
        n = 0
        for r in rows:
            t = r["t"]
            if not isinstance(t, str) or not t:
                continue
            red = redact(t)
            if red == t:
                continue
            n += 1
            if scrub and can:
                if tbl == "memory":
                    # the search index holds the old text: drop it first
                    try:
                        store.db.execute(
                            "INSERT INTO memory_fts(memory_fts, rowid, text)"
                            " VALUES('delete', ?, ?)", (r["rid"], t))
                        store.db.execute(
                            "INSERT INTO memory_fts(rowid, text) "
                            "VALUES (?, ?)", (r["rid"], red))
                    except Exception:
                        pass
                store.db.execute(
                    f"UPDATE {tbl} SET {col}=? WHERE rowid=?",
                    (red, r["rid"]))
                fixed += 1
        if n:
            found[tbl] = n
    store.db.commit()
    for k in [k for (k,) in store.db.execute(
            "SELECT k FROM kv WHERE k='chat_summary' "
            "OR k LIKE 'chat_summary:%'").fetchall()]:
        try:
            d = json.loads(store.kv_get(k, "{}"))
        except ValueError:
            continue
        t = d.get("text") if isinstance(d, dict) else None
        if isinstance(t, str) and redact(t) != t:
            found["summary"] = found.get("summary", 0) + 1
            if scrub:
                d["text"] = redact(t)
                store.kv_set(k, json.dumps(d))
                fixed += 1
    try:
        from . import memfiles
        for key in ("user", "memory", "people", "projects"):
            body = memfiles.read(store.data_dir, key)
            if body and redact(body) != body:
                found["memory_files"] = found.get("memory_files", 0) + 1
                if scrub:
                    memfiles.write(store.data_dir, key, redact(body))
                    fixed += 1
    except Exception:
        pass
    return {"clean": not found, "found": found,
            "scrubbed": fixed if scrub else 0}
