# main.py
#
# RingRhythm – merged version

import os
os.environ["KIVY_NO_ARGS"] = "1"

import kivy
kivy.require("2.2.0")

import sys
import random
import threading

from kivy.app import App
from kivy.lang import Builder
from kivy.clock import Clock
from kivy.core.audio import SoundLoader
from kivy.properties import (
    ListProperty,
    NumericProperty,
    StringProperty,
    BooleanProperty,
)
from kivy.uix.screenmanager import ScreenManager, Screen

# -------------------------
# KV layout
# -------------------------
KV = r'''
#:import ToggleButton kivy.uix.togglebutton.ToggleButton
<HomeScreen>:
    name: 'home'
    BoxLayout:
        orientation: 'vertical'
        padding: 12
        spacing: 12

        Label:
            text: 'Choose workout categories (tap to toggle)'
            size_hint_y: None
            height: '28dp'

        GridLayout:
            id: categories_grid
            cols: 3
            size_hint_y: None
            height: self.minimum_height
            row_default_height: '44dp'
            row_force_default: True
            spacing: 8

        BoxLayout:
            size_hint_y: None
            height: '40dp'
            spacing: 8
            Label:
                text: 'Round time (s)'
                size_hint_x: 0.4
            TextInput:
                id: round_time
                text: str(root.round_time)
                input_filter: 'int'
                multiline: False

        BoxLayout:
            size_hint_y: None
            height: '40dp'
            spacing: 8
            Label:
                text: 'Rounds'
                size_hint_x: 0.4
            TextInput:
                id: rounds_input
                text: str(root.rounds)
                input_filter: 'int'
                multiline: False

        BoxLayout:
            size_hint_y: None
            height: '40dp'
            spacing: 8
            Label:
                text: 'Move interval (s)'
                size_hint_x: 0.4
            TextInput:
                id: move_interval_input
                text: str(root.move_interval)
                input_filter: 'float'
                multiline: False

        Button:
            text: 'Start'
            size_hint_y: None
            height: '48dp'
            on_release: root.start_pressed()

<WorkoutScreen>:
    name: 'workout'
    BoxLayout:
        orientation: 'vertical'
        padding: 12
        spacing: 12

        BoxLayout:
            size_hint_y: None
            height: '44dp'
            Button:
                text: '< Back'
                size_hint_x: None
                width: '90dp'
                on_release: root.on_back()
            Label:
                text: root.header_text

        Label:
            text: root.current_move
            font_size: '36dp'
            size_hint_y: None
            height: '140dp'

        Label:
            text: root.timer_display
            size_hint_y: None
            height: '48dp'

        BoxLayout:
            size_hint_y: None
            height: '48dp'
            Button:
                text: 'Pause / Resume'
                on_release: root.toggle_pause()
            Button:
                text: 'Stop'
                on_release: root.stop_and_back()
'''

# -------------------------
# Moves/categories
# -------------------------
CATEGORIES = {
    'Punches': ['Jab (1)', 'Cross (2)', 'Lead Hook (3)', 'Rear Hook (4)', 'Uppercut (5)'],
    'Footwork': ['Step Forward', 'Step Back', 'L-step', 'Circle Left', 'Circle Right'],
    'Attack': ['Combo 1', 'Combo 2', 'Power Shot'],
    'Defend': ['Parry', 'Block', 'Slip', 'Bob'],
    'Angles': ['Angle Left', 'Angle Right', 'Pivot'],
}

# -------------------------
# Helpers
# -------------------------
def get_bell_path():
    return os.path.join(os.path.dirname(os.path.abspath(__file__)), 'bell.wav')

def play_bell_file():
    try:
        bell_path = get_bell_path()
        if os.path.exists(bell_path):
            sound = SoundLoader.load(bell_path)
            if sound:
                sound.play()
                return True
    except Exception:
        pass

    # Fallback: Windows beep
    try:
        if sys.platform.startswith('win'):
            import winsound
            winsound.Beep(800, 200)
            return True
    except Exception:
        pass

    # Final fallback: terminal bell
    try:
        print('\a', end='', flush=True)
    except Exception:
        pass

    return False

# -------------------------
# TTS (IMPROVED)
# -------------------------
_pyttsx3_engine = None
_pyttsx3_lock = threading.Lock()

# -------------------------
# TTS helpers
# -------------------------
def _pyttsx3_speak(text):
    try:
        import pyttsx3
        engine = pyttsx3.init()
        engine.say(text)
        engine.runAndWait()
    except Exception:
        print('[SPEAK]', text)


def speak_text_nonblocking(text):
    # Try plyer first
    try:
        from plyer import tts
        tts.speak(text)
        return
    except Exception:
        pass

    # Fallback to pyttsx3 in a thread
    try:
        threading.Thread(
            target=_pyttsx3_speak,
            args=(text,),
            daemon=True
        ).start()
    except Exception:
        print('[SPEAK]', text)