"""SQLite persistence for resumes and analyses."""

import json
import os
import sqlite3
from pathlib import Path


DATA_DIR = Path(os.environ.get("JOB_MATCHER_DATA_DIR", Path(__file__).resolve().parent.parent / "data"))
DB_PATH = DATA_DIR / "job_matcher.sqlite3"


def connect() -> sqlite3.Connection:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(DB_PATH)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    return connection


def init_db() -> None:
    with connect() as db:
        db.executescript("""
            CREATE TABLE IF NOT EXISTS resumes (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                filename TEXT NOT NULL,
                text TEXT NOT NULL,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            );
            CREATE TABLE IF NOT EXISTS analyses (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                resume_id INTEGER NOT NULL REFERENCES resumes(id),
                job_url TEXT,
                job_text TEXT NOT NULL,
                result_json TEXT NOT NULL,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            );
        """)


def save_resume(filename: str, text: str) -> int:
    with connect() as db:
        cursor = db.execute("INSERT INTO resumes (filename, text) VALUES (?, ?)", (filename, text))
        return cursor.lastrowid


def get_resume(resume_id: int) -> sqlite3.Row | None:
    with connect() as db:
        return db.execute("SELECT * FROM resumes WHERE id = ?", (resume_id,)).fetchone()


def save_analysis(resume_id: int, job_url: str | None, job_text: str, result: dict) -> int:
    with connect() as db:
        cursor = db.execute(
            "INSERT INTO analyses (resume_id, job_url, job_text, result_json) VALUES (?, ?, ?, ?)",
            (resume_id, job_url, job_text, json.dumps(result)),
        )
        return cursor.lastrowid


def recent_analyses(limit: int) -> list[dict]:
    with connect() as db:
        rows = db.execute("""SELECT a.id, a.resume_id, a.job_url, a.job_text, a.result_json,
                           a.created_at, r.filename FROM analyses a JOIN resumes r ON a.resume_id = r.id
                           ORDER BY a.id DESC LIMIT ?""", (limit,)).fetchall()
    return [{"id": row["id"], "resume_id": row["resume_id"], "filename": row["filename"],
             "job_url": row["job_url"], "job_text": row["job_text"], "created_at": row["created_at"],
             "result": json.loads(row["result_json"])} for row in rows]
