import os
import sqlite3

# from src.networking import PATH
PATH = "/home/mikolaj/Documents/!LIBRUS_APLIKACJA/"


def get_db_path():
    try:
        db_path = os.path.join(PATH, "librus_data.db")
    except Exception:
        db_path = "librus_data.db"

    return db_path


def init_db():
    with sqlite3.connect(get_db_path()) as conn:
        cursor = conn.cursor()
        # Tworzymy tabelę z kolumną 'category'
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS grades (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                subject TEXT,
                category TEXT,      -- NOWA KOLUMNA
                grade_text TEXT,    -- np. "5+"
                weight INTEGER,
                date TEXT,
                teacher TEXT,
                title TEXT,
                description TEXT,
                semester INTEGER
            )
        """)
        conn.commit()


def add_grades(oceny):
    pass


if __name__ == "__main__":
    init_db()
