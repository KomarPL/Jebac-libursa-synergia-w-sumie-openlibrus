from httpx import get
from kivy.app import App
from kivy.uix.label import Label
from kivy.uix.screenmanager import ScreenManager
from librus_apix.grades import get_grades

from src.login import LoginScreen
from src.networking import check_session_status


class LibrusApp(App):
    def build(self):
        sm = ScreenManager()
        status, client = check_session_status()
        if status:
            sm.add_widget(Label(text="ZALOGOWANO POMYSLNIE"))
            print("""

                  POSZLO

                  """)
        else:
            sm.add_widget(LoginScreen(name="Login"))

        return sm


if __name__ == "__main__":
    LibrusApp().run()
