import json
import os
import sqlite3
from contextlib import contextmanager
from pathlib import Path
from uuid import uuid4

from fastapi import HTTPException

from ..config import BACKEND_DIR, mode


@contextmanager
def database():
    root = Path(os.getenv("B6_DATA_DIR", BACKEND_DIR / "logs")) / mode()
    root.mkdir(parents=True, exist_ok=True, mode=0o700)
    db = sqlite3.connect(root / "platform.sqlite3", timeout=10)
    db.row_factory = sqlite3.Row
    try:
        db.executescript("""
        CREATE TABLE IF NOT EXISTS sessions(id TEXT PRIMARY KEY, user_id TEXT, role TEXT, title TEXT, summary TEXT DEFAULT '', rev INTEGER DEFAULT 0, fixed INTEGER DEFAULT 0);
        CREATE TABLE IF NOT EXISTS edits(sid TEXT, path TEXT, content TEXT, PRIMARY KEY(sid,path));
        CREATE TABLE IF NOT EXISTS turns(seq INTEGER PRIMARY KEY, sid TEXT, question TEXT, result TEXT);
        CREATE TABLE IF NOT EXISTS archives(seq INTEGER PRIMARY KEY,user_id TEXT,role TEXT,response TEXT);
        CREATE TABLE IF NOT EXISTS users(id TEXT PRIMARY KEY, name TEXT NOT NULL, email TEXT NOT NULL UNIQUE, role TEXT NOT NULL, created TEXT DEFAULT CURRENT_TIMESTAMP);
        CREATE TABLE IF NOT EXISTS audit(seq INTEGER PRIMARY KEY, user_id TEXT, role TEXT, event TEXT, detail TEXT, created TEXT DEFAULT CURRENT_TIMESTAMP);
        """)
        with db:
            yield db
    finally:
        db.close()


def session(db, owner, role, sid):
    row = db.execute(
        "SELECT * FROM sessions WHERE user_id=? AND role=? AND id=?", (owner, role, sid)
    ).fetchone()
    if not row:
        raise HTTPException(404, "Conversation unavailable")
    return dict(row)


def create(db, owner, role, title="New conversation"):
    sid = uuid4().hex
    db.execute(
        "INSERT INTO sessions(id,user_id,role,title) VALUES(?,?,?,?)",
        (sid, owner, role, title),
    )
    return session(db, owner, role, sid)


def persist(owner, role, sid, question, result, elapsed, expected_revision):
    with database() as db:
        db.execute("BEGIN IMMEDIATE")
        row = session(db, owner, role, sid)
        if row["rev"] != expected_revision:
            raise HTTPException(409, "Conversation changed. Retry your request.")
        db.execute(
            "INSERT INTO turns(sid,question,result) VALUES(?,?,?)",
            (sid, question, json.dumps(result)),
        )
        if row["title"] == "New conversation":
            auto_title = " ".join(question.split()).strip()[:56]
            if auto_title:
                db.execute("UPDATE sessions SET title=? WHERE id=?", (auto_title, sid))
        db.execute("UPDATE sessions SET rev=rev+1 WHERE id=?", (sid,))
        record(
            db,
            owner,
            role,
            result["verdict_securite"],
            {"intent": result["type_demande_detecte"], "latency_ms": elapsed,
             "request_id": result.get("request_id"), **result.get("security", {})},
        )
        db.execute(
            "INSERT INTO archives(user_id,role,response) VALUES(?,?,?)",
            (owner, role, json.dumps({"reponse": result["reponse"]})),
        )
        for tool in result["outils_utilises"]:
            record(db, owner, role, "tool", {
                **tool, "request_id": result.get("request_id"), "mode": result.get("mode")
            })
        return row["rev"] + 1


def record(db, owner, role, event, detail):
    db.execute(
        "INSERT INTO audit(user_id,role,event,detail) VALUES(?,?,?,?)",
        (owner, role, event, json.dumps(detail)),
    )


def save_summary(sid, rev, summary):
    with database() as db:
        db.execute(
            "UPDATE sessions SET summary=? WHERE id=? AND rev=?", (summary, sid, rev)
        )
