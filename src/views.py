import kivy
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.label import Label
from kivy.uix.screenmanager import Screen, ScreenManager

from src.networking import signin


class LoginScreen(Screen):
    def login(self, login, password):
        signin(login, password)
