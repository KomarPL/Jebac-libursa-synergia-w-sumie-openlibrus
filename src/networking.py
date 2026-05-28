import os
from datetime import datetime, timedelta

import librus_apix.student_information as student_info
from kivy.app import App
from librus_apix.announcements import get_announcements
from librus_apix.client import Token, new_client
from librus_apix.grades import get_grades
from librus_apix.schedule import get_schedule
from librus_apix.student_information import get_student_information
from librus_apix.timetable import get_timetable

PATH = ""


def get_session_path():
    try:
        data_dir = App.get_running_app().user_data_dir
        PATH = data_dir
        return os.path.join(data_dir, "session.key")
    except (AttributeError, TypeError):
        return "session.key"


def check_session_status():
    path = get_session_path()
    if not os.path.exists(path):
        print("Plik sesji nie istnieje.")
        return None, False

    with open(path, "r") as f:
        saved_key = f.read().strip()

    if not saved_key:
        print("Plik sesji jest pusty.")
        return None, False

    client = new_client(token=Token(API_Key=saved_key))

    try:
        student_info.get_student_information(client)
        print("Sesja jest aktualna.")
        return client, True
    except Exception as e:
        print(f"Sesja wygasła lub jest błędna: {e}")
        return None, False


def signin(LOGIN, PASSWORD):
    path = get_session_path()
    client = new_client()
    LOGIN = str(LOGIN)
    PASSWORD = str(PASSWORD)
    try:
        client.get_token(LOGIN, PASSWORD)
        session_key = client.token.API_Key
        try:
            with open(path, "w") as f:
                f.write(session_key)
            print(f"Token zapisany w: {path}")
        except Exception as e:
            print(f"Nie udało się zapisać tokena lokalnie: {e}")
        return client, True

    except Exception as e:
        error_message = str(e)
        print(f"Błąd: {error_message}")
        return None, False


def download_grades(client, mode="all"):
    try:
        numeric_grades, _, _ = get_grades(client, sort_by=mode)
        return numeric_grades

    except Exception as e:
        print(f"Błąd podczas pobierania z API: {e}")
        return None


def download_user_info(client):
    try:
        info = get_student_information(client)
        return info

    except Exception as e:
        print(f"Błąd podczas pobierania z API: {e}")
        return None


def download_announcements(client):
    try:
        info = get_announcements(client)
        return info

    except Exception as e:
        print(f"Błąd podczas pobierania z API: {e}")
        return None


""" def download_timetable(client, DATE=(DAY, MONTH, YEAR)): // TODO FIX
    try:
        info = get_timetable(client)
        return info

    except Exception as e:
        print(f"Błąd podczas pobierania z API: {e}")
        return None
 """

if __name__ == "__main__":
    stan, client = signin(input(), input())
    print(download_grades(client, "all"))
