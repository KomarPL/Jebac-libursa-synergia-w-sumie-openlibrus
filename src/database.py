import os
import sqlite3
from sys import exception

from src.networking import PATH


# ── Settings keys ────────────────────────────────────────────────────────────
SETTING_AVG_METHOD = "avg_method"
SETTING_PLUS_VALUE = "plus_value"            # numeric value of + modifier (default 0.5)
SETTING_MINUS_VALUE = "minus_value"          # numeric value of - modifier (default -0.25)

AVG_METHOD_BOTH_IMPROVED = "both_improved"   # obie poprawione oceny
AVG_METHOD_SECOND = "second"                  # druga ocena
AVG_METHOD_BETTER = "better"                  # lepsza ocena (default)

DEFAULT_PLUS_VALUE = 0.5
DEFAULT_MINUS_VALUE = -0.25


def _parse_desc(raw_desc):
    """
    Parse the raw API description into a clean comment.
    The raw format is typically:
        "Ocena: 5\nPrzedmiot: Matematyka\nKategoria: kartkówka\nData: ...\nNauczyciel: ...\nDodał: ..."
    or:
        "Ocena: 5\nPrzedmiot: ...\nKomentarz: some comment\n..."
    We extract the 'Komentarz' field if present, otherwise return empty string.
    """
    if not raw_desc:
        return ""
    raw_desc = str(raw_desc).strip()
    # Try to find Komentarz field
    for line in raw_desc.split("\n"):
        line = line.strip()
        if line.lower().startswith("komentarz:"):
            return line.split(":", 1)[1].strip()
    return ""


def _cleanup_descriptions(db_path="librus_data.db"):
    """Fix existing descriptions in the database that contain raw API text."""
    import re
    with sqlite3.connect(db_path) as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT id, desc FROM grades WHERE desc IS NOT NULL AND desc != ''")
        rows = cursor.fetchall()
        updated = 0
        for row_id, raw_desc in rows:
            # Check if this looks like raw API data (contains "Ocena:" or "Przedmiot:")
            if "Ocena:" in raw_desc or "Przedmiot:" in raw_desc:
                clean = _parse_desc(raw_desc)
                cursor.execute("UPDATE grades SET desc = ? WHERE id = ?", (clean, row_id))
                updated += 1
        conn.commit()
        if updated:
            print(f"Cleaned up {updated} grade descriptions.")


def get_db_path():
    try:
        db_path = os.path.join(PATH, "librus_data.db")
    except Exception:
        db_path = "librus_data.db"
    return db_path


def remove_db(db_path="librus_data.db"):
    try:
        if os.path.exists(db_path):
            os.remove(db_path)
    except PermissionError:
        print(
            f"Błąd: Plik {db_path} jest otwarty przez inny program (np. DB Browser). Zamknij go i spróbuj ponownie."
        )
    except Exception as e:
        print(f"Wystąpił nieoczekiwany błąd podczas usuwania bazy: {e}")


def init_db():
    with sqlite3.connect(get_db_path()) as conn:
        cursor = conn.cursor()
        cursor.execute("""
        CREATE TABLE IF NOT EXISTS grades (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            subject TEXT,
            grade TEXT,
            value REAL,
            category TEXT,
            date TEXT,
            weight INTEGER,
            semester INTEGER,
            teacher TEXT,
            desc TEXT,
            href TEXT UNIQUE
        )
        """)
        cursor.execute("""
        CREATE TABLE IF NOT EXISTS timetable (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            weekday INTEGER,
            lesson_number INTEGER,
            subject TEXT,
            teacher_and_classroom TEXT,
            date_from TEXT
        )
        """)
        cursor.execute("""
        CREATE TABLE IF NOT EXISTS schedule (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            event_date TEXT,
            title TEXT,
            description TEXT,
            event_type TEXT
        )
        """)
        cursor.execute("""
        CREATE TABLE IF NOT EXISTS attendance (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            symbol TEXT,
            date TEXT,
            subject TEXT,
            semester INTEGER
        )
        """)
        cursor.execute("""
        CREATE TABLE IF NOT EXISTS messages (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT,
            sender TEXT,
            date TEXT,
            content TEXT,
            href TEXT UNIQUE,
            is_read INTEGER DEFAULT 0
        )
        """)
        cursor.execute("""
        CREATE TABLE IF NOT EXISTS student_info (
            key TEXT PRIMARY KEY,
            value TEXT
        )
        """)
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS settings (
                key TEXT PRIMARY KEY,
                value TEXT
            )
        """)

    conn.commit()
    set_default_settings(db_path=get_db_path())
    _cleanup_descriptions(db_path=get_db_path())
    return conn


def add_grades(numeric_grades, db_path="librus_data.db"):
    if not numeric_grades:
        print("Brak danych do dodania.")
        return

    to_insert = []
    queue = (
        list(numeric_grades)
        if isinstance(numeric_grades, (list, tuple))
        else [numeric_grades]
    )

    while queue:
        current = queue.pop(0)
        if isinstance(current, (list, tuple)):
            queue.extend(list(current))
            continue
        if isinstance(current, dict) or hasattr(current, "items"):
            for subject, grades_list in current.items():
                for g in grades_list:
                    try:
                        g_val = getattr(g, "grade", None)
                        if g_val is None and isinstance(g, dict):
                            g_val = g.get("grade")
                        if g_val is not None:
                            raw_desc = getattr(g, "desc", "")
                            clean_comment = _parse_desc(raw_desc)
                            to_insert.append(
                                (
                                    subject,
                                    str(g_val),
                                    getattr(g, "value", None),
                                    getattr(g, "category", "Inne"),
                                    getattr(g, "date", ""),
                                    getattr(g, "weight", 0),
                                    getattr(g, "semester", 1),
                                    getattr(g, "teacher", ""),
                                    getattr(g, "href", ""),
                                    clean_comment,
                                )
                            )
                    except Exception as e:
                        print(f"Pominięto rekord przedmiotu {subject}: {e}")
                        continue

    if not to_insert:
        print("Przetworzono dane, ale nie znaleziono żadnych ocen do zapisu.")
        return

    with sqlite3.connect(db_path) as conn:
        cursor = conn.cursor()
        query = """
            INSERT OR REPLACE INTO grades (
                subject, grade, value, category, date, weight, semester, teacher, href, desc
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """
        cursor.executemany(query, to_insert)
        conn.commit()
        print(f"--- SYNCHRONIZACJA ZAKOŃCZONA ---")
        print(f"Znaleziono ocen: {len(to_insert)}")
        print(f"Zaktualizowano/Dodano wierszy: {cursor.rowcount}")


def add_announcements(announcements_list, db_path="librus_data.db"):
    if not announcements_list:
        return
    to_insert = []
    for a in announcements_list:
        to_insert.append((a.title, a.author, a.description, a.date))
    try:
        with sqlite3.connect(db_path) as conn:
            cursor = conn.cursor()
            cursor.executemany(
                """
                INSERT OR IGNORE INTO announcements (title, author, description, date)
                VALUES (?, ?, ? , ?)
            """,
                to_insert,
            )
        print(f"Zsynchronizowano ogłoszenia. Dodano nowych: {cursor.rowcount}")
    except sqlite3.Error as e:
        print(f"Błąd bazy danych (announcements): {e}")


def add_student_info(student_info, db_path="librus_data.db"):
    if not student_info:
        return
    data = [
        ("name", student_info.name),
        ("class_name", student_info.class_name),
        ("number", str(student_info.number)),
        ("tutor", student_info.tutor),
        ("school", student_info.school),
        ("lucky_number", str(student_info.lucky_number)),
    ]
    try:
        with sqlite3.connect(db_path) as conn:
            cursor = conn.cursor()
            cursor.executemany(
                "INSERT OR REPLACE INTO student_info (key, value) VALUES (?, ?)", data
            )
        print("Informacje o uczniu i szczęśliwy numer zostały zsynchronizowane.")
    except sqlite3.Error as e:
        print(f"Błąd bazy danych (student_info): {e}")


def fetch_subjects(fetch_empty=False, db_path="librus_data.db"):
    try:
        with sqlite3.connect(db_path) as conn:
            cursor = conn.cursor()
            if fetch_empty:
                query = "SELECT name FROM subjects ORDER BY name ASC"
            else:
                query = "SELECT DISTINCT subject FROM grades ORDER BY subject ASC"
            cursor.execute(query)
            return [row[0] for row in cursor.fetchall()]
    except Exception as e:
        print(e)


def get_detailed_grades_by_subject(subject, db_path="librus_data.db"):
    """Pobiera z bazy listę ocen dla danego przedmiotu."""
    try:
        with sqlite3.connect(db_path) as conn:
            cursor = conn.cursor()
            query = "SELECT grade, category, date, desc, teacher, weight FROM grades WHERE subject = ?"
            cursor.execute(query, (subject,))
            return cursor.fetchall()
    except sqlite3.Error as e:
        print(f"Błąd bazy danych w get_detailed_grades: {e}")
        return []


def get_subjects_with_recent_grades(db_path="librus_data.db"):
    try:
        with sqlite3.connect(db_path) as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT DISTINCT subject FROM grades")
            subjects = [row[0] for row in cursor.fetchall()]
            result = []
            for sub in subjects:
                cursor.execute(
                    "SELECT grade FROM grades WHERE subject = ? ORDER BY date DESC LIMIT 10",
                    (sub,),
                )
                grades = [row[0] for row in cursor.fetchall()]
                result.append({"name": sub, "recent_grades": grades})
            return result
    except sqlite3.Error:
        return []


def set_setting(key, value, db_path="librus_data.db"):
    with sqlite3.connect(db_path) as conn:
        cursor = conn.cursor()
        cursor.execute(
            "INSERT OR REPLACE INTO settings (key, value) VALUES (?, ?)",
            (key, str(value)),
        )


def get_setting(key, default=None, db_path="librus_data.db"):
    with sqlite3.connect(db_path) as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT value FROM settings WHERE key = ?", (key,))
        row = cursor.fetchone()
        return row[0] if row else default


def set_default_settings(db_path="librus_data.db"):
    if get_setting(SETTING_AVG_METHOD, db_path=db_path) is None:
        set_setting(SETTING_AVG_METHOD, AVG_METHOD_BETTER, db_path=db_path)
    if get_setting(SETTING_PLUS_VALUE, db_path=db_path) is None:
        set_setting(SETTING_PLUS_VALUE, str(DEFAULT_PLUS_VALUE), db_path=db_path)
    if get_setting(SETTING_MINUS_VALUE, db_path=db_path) is None:
        set_setting(SETTING_MINUS_VALUE, str(DEFAULT_MINUS_VALUE), db_path=db_path)


if __name__ == "__main__":
    init_db()
