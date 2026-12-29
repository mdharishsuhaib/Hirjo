"""Local SQLite store for reviewer accounts, audit events and backups."""

from __future__ import annotations

import hashlib
import json
import os
import secrets
import shutil
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = ROOT / "data"
DB_PATH = DATA_DIR / "hirjo.db"
BACKUP_DIR = ROOT / "backups"
SESSION_KEY_PATH = DATA_DIR / "session.key"


def configure_paths(data_dir: Path, backup_dir: Path | None = None) -> None:
    global DATA_DIR, DB_PATH, BACKUP_DIR, SESSION_KEY_PATH
    DATA_DIR = Path(data_dir)
    DB_PATH = DATA_DIR / "hirjo.db"
    SESSION_KEY_PATH = DATA_DIR / "session.key"
    BACKUP_DIR = Path(backup_dir) if backup_dir is not None else DATA_DIR / "backups"


@contextmanager
def _connect():
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH, timeout=10)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.execute("PRAGMA busy_timeout = 10000")
    conn.execute("PRAGMA journal_mode = WAL")
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_store() -> None:
    with _connect() as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS reviewers (
                reviewer_id TEXT PRIMARY KEY,
                salt TEXT NOT NULL,
                password_hash TEXT NOT NULL,
                created_at_utc TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS audit_events (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                event TEXT NOT NULL,
                payload TEXT NOT NULL,
                created_at_utc TEXT NOT NULL
            );
            """
        )


def session_secret() -> str:
    env_secret = os.environ.get("HIRJO_SESSION_SECRET", "").strip()
    if env_secret:
        return env_secret
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    if SESSION_KEY_PATH.exists():
        return SESSION_KEY_PATH.read_text(encoding="utf-8").strip()
    secret = secrets.token_hex(32)
    SESSION_KEY_PATH.write_text(secret, encoding="utf-8")
    return secret


def _hash_password(password: str, salt: str) -> str:
    return hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt.encode("utf-8"), 120_000).hex()


def register_or_login(reviewer_id: str, passphrase: str) -> dict:
    reviewer_id = (reviewer_id or "").strip()
    passphrase = passphrase or ""
    if len(reviewer_id) < 3 or len(reviewer_id) > 60:
        raise ValueError("Reviewer identifier must be between 3 and 60 characters.")
    if len(passphrase) < 8:
        raise ValueError("Passphrase must be at least 8 characters.")
    init_store()
    created = False
    with _connect() as conn:
        row = conn.execute(
            "SELECT reviewer_id, salt, password_hash FROM reviewers WHERE reviewer_id = ?",
            (reviewer_id,),
        ).fetchone()
        if row is None:
            salt = secrets.token_hex(16)
            conn.execute(
                "INSERT INTO reviewers (reviewer_id, salt, password_hash, created_at_utc) VALUES (?, ?, ?, ?)",
                (reviewer_id, salt, _hash_password(passphrase, salt), datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")),
            )
            created = True
        elif not secrets.compare_digest(row["password_hash"], _hash_password(passphrase, row["salt"])):
            raise ValueError("Reviewer identifier or passphrase is incorrect.")
    record_audit("reviewer_registered" if created else "reviewer_login", {"reviewer_id": reviewer_id})
    return {"reviewer_id": reviewer_id, "created": created}


def record_audit(event: str, payload: dict) -> None:
    init_store()
    with _connect() as conn:
        conn.execute(
            "INSERT INTO audit_events (event, payload, created_at_utc) VALUES (?, ?, ?)",
            (event, json.dumps(payload), datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")),
        )


INBOX_PATH = Path(__file__).resolve().parent / "knowledge" / "evidence_inbox.json"


def backup_store() -> dict:
    init_store()
    BACKUP_DIR.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    db_target = BACKUP_DIR / f"hirjo-{stamp}.db"
    inbox_target = BACKUP_DIR / f"evidence-inbox-{stamp}.json"
    if DB_PATH.exists():
        with _connect() as conn:
            dest = sqlite3.connect(db_target)
            try:
                conn.backup(dest)
            finally:
                dest.close()
    if INBOX_PATH.exists():
        shutil.copy2(INBOX_PATH, inbox_target)
    record_audit("backup_created", {"database": db_target.name, "inbox": inbox_target.name})
    return {"database_backup": str(db_target), "inbox_backup": str(inbox_target)}


def latest_backup() -> dict | None:
    if not BACKUP_DIR.exists():
        return None
    databases = sorted(BACKUP_DIR.glob("hirjo-*.db"))
    inboxes = sorted(BACKUP_DIR.glob("evidence-inbox-*.json"))
    if not databases or not inboxes:
        return None
    return {"database_backup": databases[-1], "inbox_backup": inboxes[-1]}


def restore_store(database_backup: Path, inbox_backup: Path, inbox_dest: Path | None = None) -> dict:
    database_backup = Path(database_backup)
    inbox_backup = Path(inbox_backup)
    target_inbox = Path(inbox_dest) if inbox_dest is not None else INBOX_PATH
    if not database_backup.exists() or not inbox_backup.exists():
        raise FileNotFoundError("Backup files are missing.")
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    for suffix in ("-wal", "-shm"):
        sidecar = Path(str(DB_PATH) + suffix)
        if sidecar.exists():
            sidecar.unlink()
    shutil.copy2(database_backup, DB_PATH)
    shutil.copy2(inbox_backup, target_inbox)
    init_store()
    record_audit("backup_restored", {"database": database_backup.name, "inbox": inbox_backup.name})
    return {"database": str(DB_PATH), "inbox": str(target_inbox)}
