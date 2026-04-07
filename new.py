import os
import sqlite3

from src.networking import PATH


def get_db_connection():
    try:
        db_path = os.path.join(PATH, "librus_data.db")
    except Exception:
        db_path = "librus_data.db"

    conn = sqlite3.connect(db_path)
    # conn.row_factory = sqlite3.Row
    return conn


def init_db():
    conn = get_db_connection()
    cursor = conn.cursor()

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS user_profile (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            login TEXT NOT NULL,
            lucky_number INTEGER,
            last_sync TEXT
        )
    """)

    conn.commit()
    conn.close()


if __name__ == "__main__":
    get_db_connection()
    init_db()
