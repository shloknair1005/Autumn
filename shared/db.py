"""Database connection and migration runner for Autumn SQLite database."""

import sqlite3
from pathlib import Path
from typing import List, Optional
from shared.config import DB_PATH, MIGRATIONS_DIR, DATA_DIR


def connect(db_path: Optional[Path] = None) -> sqlite3.Connection:
    """Connect to SQLite database with WAL mode and row factory."""
    target_path = db_path or DB_PATH
    target_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(target_path), check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode = WAL;")
    conn.execute("PRAGMA busy_timeout = 5000;")
    conn.execute("PRAGMA synchronous = NORMAL;")
    return conn


def apply_migrations(db_path: Optional[Path] = None, migrations_dir: Optional[Path] = None) -> List[str]:
    """Apply any pending SQL migrations in ascending name order."""
    target_db = db_path or DB_PATH
    target_migrations = migrations_dir or MIGRATIONS_DIR

    conn = connect(target_db)
    applied: List[str] = []

    try:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS _migrations (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT UNIQUE NOT NULL,
                applied_at TEXT NOT NULL DEFAULT (datetime('now', 'utc'))
            );
        """)
        conn.commit()

        cur = conn.execute("SELECT name FROM _migrations;")
        already_applied = {row["name"] for row in cur.fetchall()}

        if target_migrations.exists():
            migration_files = sorted(target_migrations.glob("*.sql"))
            for sql_file in migration_files:
                if sql_file.name not in already_applied:
                    with open(sql_file, "r", encoding="utf-8") as f:
                        sql = f.read()
                    conn.executescript(sql)
                    conn.execute("INSERT INTO _migrations (name) VALUES (?);", (sql_file.name,))
                    conn.commit()
                    applied.append(sql_file.name)
    finally:
        conn.close()

    return applied


if __name__ == "__main__":
    applied = apply_migrations()
    print(f"Applied migrations: {applied}")
