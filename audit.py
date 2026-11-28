"""Local audit log (SQLite). Every question and answer is recorded on this machine only."""
import json
import sqlite3
from datetime import datetime

from common import load_config, path

SCHEMA = """CREATE TABLE IF NOT EXISTS audit (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    ts TEXT NOT NULL,
    user TEXT,
    model TEXT,
    question TEXT,
    answer TEXT,
    sources TEXT,
    first_token_s REAL,
    total_s REAL,
    offline INTEGER
)"""


def _conn(cfg=None):
    cfg = cfg or load_config()
    p = path(cfg, "audit_db")
    p.parent.mkdir(parents=True, exist_ok=True)
    c = sqlite3.connect(p)
    c.execute(SCHEMA)
    return c


def log(question, answer, model, hits, stats, offline, user="demo-user", cfg=None):
    sources = [f"{h['source']} ({h['location']})" for h in hits]
    with _conn(cfg) as c:
        c.execute("INSERT INTO audit (ts,user,model,question,answer,sources,first_token_s,total_s,offline) "
                  "VALUES (?,?,?,?,?,?,?,?,?)",
                  (datetime.now().isoformat(timespec="seconds"), user, model, question, answer,
                   json.dumps(sources, ensure_ascii=False), stats.get("first_token_s"), stats.get("total_s"),
                   int(bool(offline))))


def recent(limit=200, cfg=None):
    with _conn(cfg) as c:
        cur = c.execute("SELECT ts,user,model,question,answer,sources,first_token_s,total_s,offline "
                        "FROM audit ORDER BY id DESC LIMIT ?", (limit,))
        cols = [d[0] for d in cur.description]
        return [dict(zip(cols, r)) for r in cur.fetchall()]
