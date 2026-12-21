"""MySQL database helper module using mysql-connector-python."""

from contextlib import contextmanager
import json
import mysql.connector
from mysql.connector import Error

from config import Config


def get_db_connection():
    """Create and return a new MySQL database connection."""
    return mysql.connector.connect(
        host=Config.DB_HOST,
        port=Config.DB_PORT,
        user=Config.DB_USER,
        password=Config.DB_PASSWORD,
        database=Config.DB_NAME,
        charset="utf8mb4",
        collation="utf8mb4_unicode_ci",
    )


@contextmanager
def db_cursor(dictionary=True, commit=False):
    """Context manager yielding a cursor and closing connection cleanly."""
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=dictionary)
    try:
        yield cursor
        if commit:
            conn.commit()
    except Exception:
        if commit:
            conn.rollback()
        raise
    finally:
        cursor.close()
        conn.close()


def check_db_connection():
    """Return (True, None) if MySQL connection works, else (False, error_msg)."""
    try:
        conn = get_db_connection()
        conn.close()
        return True, None
    except Error as exc:
        return False, str(exc)


def upsert_skills_for_analysis(analysis_id, technical_skills, soft_skills):
    """
    Insert normalized skills into `skills` table if not already present,
    then link them in `analysis_skills` junction table.
    """
    combined = [(name, "technical") for name in technical_skills] + [
        (name, "soft") for name in soft_skills
    ]
    if not combined:
        return

    with db_cursor(dictionary=True, commit=True) as cursor:
        for skill_name, category in combined:
            clean_name = skill_name.strip()[:100]
            if not clean_name:
                continue
            cursor.execute(
                """
                INSERT INTO skills (name, category, subcategory)
                VALUES (%s, %s, %s)
                ON DUPLICATE KEY UPDATE category = VALUES(category)
                """,
                (
                    clean_name,
                    category,
                    "Technical Skill" if category == "technical" else "Soft Skill",
                ),
            )
            cursor.execute("SELECT id FROM skills WHERE name = %s", (clean_name,))
            row = cursor.fetchone()
            if row:
                cursor.execute(
                    """
                    INSERT IGNORE INTO analysis_skills (analysis_id, skill_id)
                    VALUES (%s, %s)
                    """,
                    (analysis_id, row["id"]),
                )


def safe_json_loads(raw, default):
    """Safely deserialize JSON stored in MySQL TEXT columns."""
    if raw is None:
        return default
    if isinstance(raw, (list, dict)):
        return raw
    try:
        return json.loads(raw)
    except (TypeError, ValueError):
        return default


def deserialize_analysis(row):
    """Convert raw analysis_results DB row into a template-friendly dict."""
    if not row:
        return None
    item = dict(row)
    item["technical_skills"] = safe_json_loads(item.get("technical_skills"), [])
    item["soft_skills"] = safe_json_loads(item.get("soft_skills"), [])
    item["education_summary"] = safe_json_loads(item.get("education_summary"), {})
    item["experience_summary"] = safe_json_loads(item.get("experience_summary"), {})
    item["matched_keywords"] = safe_json_loads(item.get("matched_keywords"), [])
    item["missing_keywords"] = safe_json_loads(item.get("missing_keywords"), [])
    item["suggestions"] = safe_json_loads(item.get("suggestions"), [])
    item["score_breakdown"] = safe_json_loads(item.get("score_breakdown"), {})
    return item
