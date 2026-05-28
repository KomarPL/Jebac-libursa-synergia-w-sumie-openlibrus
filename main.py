from kivy.app import App
from kivy.factory import Factory
from kivy.uix.label import Label
from kivy.uix.screenmanager import ScreenManager

import src
import src.database
from src.database import init_db, remove_db
from src.grades import GradesView
from src.networking import check_session_status, get_grades, signin
from src.views import LoginScreen

DEBUG_MODE = True
ANIMATION_TYPE = "expand"  # "slide" or "expand"


class LibrusApp(App):
    animation_type = ANIMATION_TYPE

    def build(self):
        sm = ScreenManager()

        if DEBUG_MODE:
            sm.add_widget(GradesView(name="Grades"))
            sm.current = "Grades"
        else:
            status, client = check_session_status()
            if status:
                sm.add_widget(GradesView(name="Grades"))  # TODO: make a main viev
            else:
                sm.add_widget(LoginScreen(name="Login"))

        return sm


if __name__ == "__main__":
    remove_db()
    conn = init_db()

    src.database.remove_db()
    src.database.init_db()
    clie, bol = check_session_status()
    if not bol:
        clie, _ = signin(input("Login: "), input("Haslo: "))
        print("WAROTSC")
    if clie is not None:
        src.database.add_grades(get_grades(clie, "all"))
    LibrusApp().run()
