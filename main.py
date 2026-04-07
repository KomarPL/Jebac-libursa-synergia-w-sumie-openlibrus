from kivy.app import App
from kivy.uix.label import Label
from kivy.uix.screenmanager import ScreenManager

from src.networking import check_session_status
from src.views import GradesView, LoginScreen


class LibrusApp(App):
    def build(self):
        sm = ScreenManager()
        status, client = check_session_status()
        if status:
            sm.add_widget(Label(text="ZALOGOWANO POMYSLNIE"))
        else:
            sm.add_widget(LoginScreen(name="Login"))

        return sm


if __name__ == "__main__":
    LibrusApp().run()
