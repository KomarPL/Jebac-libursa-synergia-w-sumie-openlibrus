from kivy.uix.screenmanager import Screen, ScreenManager

from src.networking import signin


class LoginScreen(Screen):
    def login(self, login, password):
        signin(login, password)
