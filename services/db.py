import os
import sqlite3
from typing import Optional, List, Dict, Any
import pandas as pd

DEFAULT_DB_PATH = os.path.join(os.path.dirname(os.path.dirname(__file__)), "data", "caregrid.db")

def get_connection(db_path: str = DEFAULT_DB_PATH) -> sqlite3.Connection:
    os.makedirs(os.path.dirname(db_path), exist_ok=True)
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    return conn

def init_db(db_path: str = DEFAULT_DB_PATH) -> None:
    os.makedirs(os.path.dirname(db_path), exist_ok=True)
    with get_connection(db_path) as conn:
        cursor = conn.cursor()
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS cases (
                case_id TEXT PRIMARY KEY,
                date TEXT,
                zone TEXT,
                age_group TEXT,
                gender TEXT,
                condition TEXT,
                severity_score REAL,
                request_type TEXT,
                resource_requested TEXT,
                wait_hours REAL,
                outcome TEXT,
                priority_label TEXT,
                cluster_id INTEGER,
                lat REAL,
                lng REAL
            );
        """)
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_cases_date ON cases(date);")
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_cases_zone ON cases(zone);")
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_cases_condition ON cases(condition);")
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_cases_priority ON cases(priority_label);")

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS centers (
                center_id TEXT PRIMARY KEY,
                zone TEXT UNIQUE,
                name TEXT,
                beds INTEGER,
                staff INTEGER,
                medicine_units INTEGER,
                camps_capacity INTEGER
            );
        """)

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS alerts (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                date TEXT,
                zone TEXT,
                metric TEXT,
                value REAL,
                score REAL,
                status TEXT DEFAULT 'Open'
            );
        """)
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_alerts_date ON alerts(date);")
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_alerts_status ON alerts(status);")

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS reports (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                created_at TEXT,
                title TEXT,
                body_md TEXT
            );
        """)
        conn.commit()

def is_db_initialized(db_path: str = DEFAULT_DB_PATH) -> bool:
    if not os.path.exists(db_path):
        return False
    try:
        with get_connection(db_path) as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT count(*) FROM sqlite_master WHERE type='table' AND name='cases';")
            if cursor.fetchone()[0] == 0:
                return False
            cursor.execute("SELECT count(*) FROM cases;")
            count = cursor.fetchone()[0]
            return count >= 1000
    except Exception:
        return False

def save_cases(df: pd.DataFrame, db_path: str = DEFAULT_DB_PATH) -> None:
    init_db(db_path)
    with get_connection(db_path) as conn:
        df.to_sql("cases", conn, if_exists="replace", index=False)
        conn.execute("CREATE INDEX IF NOT EXISTS idx_cases_date ON cases(date);")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_cases_zone ON cases(zone);")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_cases_condition ON cases(condition);")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_cases_priority ON cases(priority_label);")

def get_cases(
    db_path: str = DEFAULT_DB_PATH,
    zones: Optional[List[str]] = None,
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
    conditions: Optional[List[str]] = None,
    limit: Optional[int] = None
) -> pd.DataFrame:
    query = "SELECT * FROM cases WHERE 1=1"
    params: List[Any] = []

    if zones:
        placeholders = ",".join("?" for _ in zones)
        query += f" AND zone IN ({placeholders})"
        params.extend(zones)

    if start_date:
        query += " AND date >= ?"
        params.append(str(start_date))

    if end_date:
        query += " AND date <= ?"
        params.append(str(end_date))

    if conditions:
        placeholders = ",".join("?" for _ in conditions)
        query += f" AND condition IN ({placeholders})"
        params.extend(conditions)

    query += " ORDER BY date DESC"
    if limit:
        query += f" LIMIT {int(limit)}"

    with get_connection(db_path) as conn:
        df = pd.read_sql_query(query, conn, params=params)
        return df

def save_centers(df: pd.DataFrame, db_path: str = DEFAULT_DB_PATH) -> None:
    init_db(db_path)
    with get_connection(db_path) as conn:
        df.to_sql("centers", conn, if_exists="replace", index=False)

def get_centers(db_path: str = DEFAULT_DB_PATH) -> pd.DataFrame:
    with get_connection(db_path) as conn:
        return pd.read_sql_query("SELECT * FROM centers ORDER BY center_id ASC", conn)

def save_alerts(df: pd.DataFrame, db_path: str = DEFAULT_DB_PATH, append: bool = False) -> None:
    init_db(db_path)
    with get_connection(db_path) as conn:
        if not append:
            conn.execute("DELETE FROM alerts;")
        df.to_sql("alerts", conn, if_exists="append", index=False)

def get_alerts(db_path: str = DEFAULT_DB_PATH, status: Optional[str] = None, limit: Optional[int] = None) -> pd.DataFrame:
    query = "SELECT * FROM alerts WHERE 1=1"
    params: List[Any] = []
    if status and status != "All":
        query += " AND status = ?"
        params.append(status)
    query += " ORDER BY date DESC, id DESC"
    if limit:
        query += f" LIMIT {int(limit)}"
    with get_connection(db_path) as conn:
        return pd.read_sql_query(query, conn, params=params)

def update_alert_status(alert_id: int, new_status: str, db_path: str = DEFAULT_DB_PATH) -> bool:
    with get_connection(db_path) as conn:
        cursor = conn.cursor()
        cursor.execute("UPDATE alerts SET status = ? WHERE id = ?", (new_status, alert_id))
        conn.commit()
        return cursor.rowcount > 0

def save_report(title: str, body_md: str, created_at: str, db_path: str = DEFAULT_DB_PATH) -> int:
    init_db(db_path)
    with get_connection(db_path) as conn:
        cursor = conn.cursor()
        cursor.execute(
            "INSERT INTO reports (created_at, title, body_md) VALUES (?, ?, ?)",
            (created_at, title, body_md)
        )
        conn.commit()
        return cursor.lastrowid

def get_reports(db_path: str = DEFAULT_DB_PATH, limit: int = 20) -> List[Dict[str, Any]]:
    with get_connection(db_path) as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT id, created_at, title, body_md FROM reports ORDER BY id DESC LIMIT ?", (limit,))
        rows = cursor.fetchall()
        return [dict(row) for row in rows]
