# main.py
#
# Boxing workout app (complete)
# - Home screen: pick categories (Punches, Footwork, Attack, Defend, Angles, All Moves)
# - Inputs: Round time (s), Rounds, Move interval (s)
# - Start -> counts down 3-2-1 -> plays bell.wav (must be in same folder) -> begins round
# - At end of each round plays bell.wav
# - Moves are spoken out loud with a small interval between them (configurable)
# - Back button returns to home and cancels the workout
#
# Dependencies:
#   pip install kivy
#   pip install plyer        # optional: best for mobile/Android text-to-speech
#   pip install pyttsx3      # optional fallback for desktop TTS
#
# Run:
#   python main.py

import os
import sys
import random
import threading
from functools import partial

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
                size_hint_x: 0.6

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
                size_hint_x: 0.6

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
                size_hint_x: 0.6

        BoxLayout:
            size_hint_y: None
            height: '48dp'
            spacing: 8
            Button:
                text: 'Start'
                on_release: root.start_pressed()

        Label:
            id: hint_label
            text: root.hint_text
            size_hint_y: None
            height: '30dp'
            halign: 'left'
            valign: 'middle'
            text_size: self.size

<WorkoutScreen>:
    name: 'workout'
    BoxLayout:
        orientation: 'vertical'
        padding: 12
        spacing: 12

        # Timer at top:
        BoxLayout:
            size_hint_y: None
            height: '44dp'
            spacing: 8
            Button:
                text: '< Back'
                size_hint_x: None
                width: '90dp'
                on_release: root.on_back()
            Label:
                id: top_timer_label
                text: root.header_text
                halign: 'left'
                valign: 'middle'
                text_size: self.size

        Label:
            id: move_label
            text: root.current_move
            font_size: '36dp'
            size_hint_y: None
            height: '140dp'
            halign: 'center'
            valign: 'middle'
            text_size: self.size

        Label:
            id: timer_label
            text: root.timer_display
            font_size: '20dp'
            size_hint_y: None
            height: '48dp'
            halign: 'center'
            valign: 'middle'
            text_size: self.size

        BoxLayout:
            size_hint_y: None
            height: '48dp'
            spacing: 8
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
    'Angles': ['Angle Left', 'Angle Right', 'Pivot']
}


# -------------------------
# Helpers
# -------------------------
def get_bell_path():
    """
    Return full path to bell.wav located in same folder as this script.
    """
    base = os.path.dirname(os.path.abspath(__file__))
    return os.path.join(base, 'bell.wav')


def play_bell_file():
    """
    Play bell.wav using Kivy's SoundLoader (asynchronous).
    If file missing or fails to load, fallback to a short system beep or terminal bell.
    """
    try:
        bell_path = get_bell_path()
        if os.path.exists(bell_path):
            sound = SoundLoader.load(bell_path)
            if sound:
                # play asynchronously
                sound.play()
                return True
    except Exception:
        pass

    # Fallback: basic beep on windows or terminal bell
    try:
        if sys.platform.startswith('win'):
            import winsound
            winsound.Beep(800, 200)
            return True
    except Exception:
        pass

    try:
        print('\a', end='', flush=True)
    except Exception:
        pass

    return False


# TTS helpers: try plyer first then pyttsx3 in background thread.
# Global pyttsx3 engine and lock for thread-safe reuse
_pyttsx3_engine = None
_pyttsx3_lock = threading.Lock()

def _init_pyttsx3_engine():
    """Initialize pyttsx3 engine once and reuse it."""
    global _pyttsx3_engine
    if _pyttsx3_engine is None:
        try:
            import pyttsx3
            _pyttsx3_engine = pyttsx3.init()
        except Exception:
            pass
    return _pyttsx3_engine

def _pyttsx3_speak(text):
    """Speak text using pyttsx3 with thread-safe engine reuse."""
    try:
        with _pyttsx3_lock:
            engine = _init_pyttsx3_engine()
            if engine:
                engine.say(text)
                engine.runAndWait()
            else:
                print('[SPEAK]', text)
    except Exception:
        try:
            print('[SPEAK]', text)
        except Exception:
            pass


def speak_text_nonblocking(text):
    """
    Speak text without blocking the UI:
     - Try plyer.tts.speak() first (may be non-blocking on some platforms)
     - Otherwise use pyttsx3 in a background thread with a reusable engine
     - Final fallback: print
    """
    # Try plyer
    try:
        from plyer import tts  # type: ignore
        try:
            tts.speak(text)
            return
        except Exception:
            pass
    except Exception:
        pass

    # Fallback to pyttsx3 in a thread
    try:
        t = threading.Thread(target=_pyttsx3_speak, args=(text,), daemon=True)
        t.start()
        return
    except Exception:
        pass

    # Fallback to print
    try:
        print('[SPEAK]', text)
    except Exception:
        pass


# -------------------------
# Screens
# -------------------------
class HomeScreen(Screen):
    round_time = NumericProperty(30)        # default round length
    rounds = NumericProperty(3)             # default number of rounds
    move_interval = NumericProperty(2.0)    # default seconds between moves
    selected_categories = ListProperty([])
    hint_text = StringProperty('Tap categories to include them in the workout.')

    def on_pre_enter(self):
        # Build category buttons one frame after entering to ensure ids exist
        Clock.schedule_once(self.build_category_buttons, 0)

    def build_category_buttons(self, dt):
        grid = self.ids.get('categories_grid')
        if not grid:
            return
        grid.clear_widgets()
        from kivy.uix.togglebutton import ToggleButton
        for cat in list(CATEGORIES.keys()) + ['All Moves']:
            tb = ToggleButton(text=cat, size_hint_y=None, height='44dp')
            tb.bind(on_release=self.on_category_toggled)
            grid.add_widget(tb)

    def on_category_toggled(self, tb):
        cat = tb.text
        grid = self.ids.get('categories_grid')

        if cat == 'All Moves':
            if tb.state == 'down':
                # Un-toggle other toggles; "All Moves" is the only selection
                if grid:
                    for child in grid.children:
                        if child is tb:
                            continue
                        child.state = 'normal'
                self.selected_categories = ['All Moves']
                self.hint_text = 'All moves selected.'
            else:
                self.selected_categories = []
                self.hint_text = 'Tap categories to include them in the workout.'
            return

        # If All Moves was on, turn it off
        if grid:
            for child in grid.children:
                if child.text == 'All Moves':
                    child.state = 'normal'

        # Add or remove the category from selected_categories
        if tb.state == 'down':
            if cat not in self.selected_categories:
                self.selected_categories.append(cat)
        else:
            if cat in self.selected_categories:
                self.selected_categories.remove(cat)

        self.hint_text = f"Selected: {', '.join(self.selected_categories) or 'None'}"

    def start_pressed(self):
        # Safe input reading with fallbacks
        round_time_text = (self.ids.get('round_time').text if self.ids.get('round_time') else '')
        rounds_text = (self.ids.get('rounds_input').text if self.ids.get('rounds_input') else '')
        move_interval_text = (self.ids.get('move_interval_input').text if self.ids.get('move_interval_input') else '')

        try:
            rt = int(round_time_text)
            if rt < 1:
                rt = 1
        except Exception:
            rt = 30
        try:
            rds = int(rounds_text)
            if rds < 1:
                rds = 1
        except Exception:
            rds = 3
        try:
            mi = float(move_interval_text)
            if mi < 0.3:
                mi = 0.3
        except Exception:
            mi = 2.0

        self.round_time = rt
        self.rounds = rds
        self.move_interval = mi

        if not self.selected_categories:
            self.hint_text = 'You must select at least one category or "All Moves".'
            return

        # Build moves list
        if 'All Moves' in self.selected_categories:
            moves = []
            for ml in CATEGORIES.values():
                moves.extend(ml)
        else:
            moves = []
            for cat in self.selected_categories:
                moves.extend(CATEGORIES.get(cat, []))

        if not moves:
            self.hint_text = 'No moves found for selection. Pick categories again.'
            return

        # Shuffle moves for variety
        random.shuffle(moves)

        # Pass data to workout screen
        app = App.get_running_app()
        workout = app.root.get_screen('workout')
        workout.prepare_workout(moves, self.round_time, self.rounds, self.move_interval)
        app.root.current = 'workout'


class WorkoutScreen(Screen):
    header_text = StringProperty('Workout')
    current_move = StringProperty('Ready')
    timer_display = StringProperty('')

    _round_remaining = NumericProperty(0)
    _current_round = NumericProperty(0)
    _move_idx = NumericProperty(0)
    _sequence = ListProperty([])
    _round_time = NumericProperty(30)
    _rounds = NumericProperty(3)
    _move_interval = NumericProperty(2.0)
    _paused = BooleanProperty(False)

    _timer_event = None
    _move_event = None
    _countdown_event = None
    _countdown_value = NumericProperty(0)

    # Prepare workout data (called from HomeScreen)
    def prepare_workout(self, moves_list, round_time, rounds, move_interval):
        # Each round uses the same order of moves here; you can change to random per round if desired
        self._sequence = [moves_list.copy() for _ in range(rounds)]
        self._round_time = round_time
        self._rounds = rounds
        self._move_interval = move_interval
        self._current_round = 0
        self._move_idx = 0
        self._paused = False
        # Start with a countdown before the very first round
        self.start_countdown()

    # Start a 3-2-1 countdown (displayed). After countdown finishes we play bell.wav and start round.
    def start_countdown(self):
        # Cancel any leftover events
        self._cancel_events()
        self._countdown_value = 3
        self.current_move = str(int(self._countdown_value))
        self.header_text = f'Round {self._current_round + 1}/{self._rounds}'
        # schedule countdown every 1s
        if self._countdown_event:
            try:
                self._countdown_event.cancel()
            except Exception:
                pass
        self._countdown_event = Clock.schedule_interval(self._countdown_tick, 1.0)

    def _countdown_tick(self, dt):
        # Decrease and show next number
        self._countdown_value -= 1
        if self._countdown_value > 0:
            self.current_move = str(int(self._countdown_value))
            return
        # Countdown finished: stop countdown and play start bell, then start round
        if self._countdown_event:
            try:
                self._countdown_event.cancel()
            except Exception:
                pass
            self._countdown_event = None

        # Show "FIGHT!" briefly to indicate go
        self.current_move = 'FIGHT!'

        # Play the bell.wav (non-blocking). We start it in a thread because SoundLoader.play()
        # shouldn't block the UI but threading avoids rare platform issues.
        threading.Thread(target=play_bell_file, daemon=True).start()

        # Start the round shortly after bell starts (small delay so bell is audible before moves)
        Clock.schedule_once(lambda dt: self._start_round(), 0.35)

    def _start_round(self):
        # If all rounds completed, finish workout
        if self._current_round >= self._rounds:
            self._finish_workout()
            return

        # Setup round timer and scheduling events
        self._round_remaining = self._round_time
        self.header_text = f'Round {self._current_round + 1}/{self._rounds}'
        self.timer_display = f'{self._round_remaining}s left'

        # Cancel previous scheduled events if any
        if self._timer_event:
            try:
                self._timer_event.cancel()
            except Exception:
                pass
            self._timer_event = None
        if self._move_event:
            try:
                self._move_event.cancel()
            except Exception:
                pass
            self._move_event = None

        # Start countdown for the round (tick every second)
        self._timer_event = Clock.schedule_interval(self._tick_round, 1.0)

        # Reset move index and schedule move speaking at chosen interval
        self._move_idx = 0
        # Use schedule_interval for consistent spacing between moves
        self._move_event = Clock.schedule_interval(self._speak_next_move, self._move_interval)

    def _tick_round(self, dt):
        if self._paused:
            return
        self._round_remaining -= 1
        self.timer_display = f'{self._round_remaining}s left'
        if self._round_remaining <= 0:
            # End of round: cancel timers and play end bell
            if self._timer_event:
                try:
                    self._timer_event.cancel()
                except Exception:
                    pass
                self._timer_event = None
            if self._move_event:
                try:
                    self._move_event.cancel()
                except Exception:
                    pass
                self._move_event = None

            # Play end-of-round bell
            threading.Thread(target=play_bell_file, daemon=True).start()

            # Increment round and either finish or start the next round countdown after a short rest
            self._current_round += 1
            if self._current_round >= self._rounds:
                # All rounds done: finish
                Clock.schedule_once(lambda dt: self._finish_workout(), 0.6)
            else:
                # Short rest then do another 3-2-1 countdown before next round
                self.current_move = 'Rest'
                self.timer_display = ''
                Clock.schedule_once(lambda dt: self.start_countdown(), 1.0)

    def _speak_next_move(self, dt):
        if self._paused:
            return
        if self._current_round >= len(self._sequence):
            return
        seq = self._sequence[self._current_round]
        if not seq:
            return

        # cycle through the sequence; wrap to start
        if self._move_idx >= len(seq):
            self._move_idx = 0
        move = seq[self._move_idx]

        # Update UI first (so user can see the move even if TTS is slightly delayed)
        self.current_move = move

        # Speak the move in background so UI stays responsive
        # Simplified: directly call speak_text_nonblocking (it already handles threading)
        speak_text_nonblocking(move)

        self._move_idx += 1

    def toggle_pause(self):
        self._paused = not self._paused
        self.current_move = 'Paused' if self._paused else 'Resumed'

    def stop_and_back(self):
        # Cancel all scheduled events and return to home
        self._cancel_events()
        self.current_move = 'Stopped'
        self.timer_display = ''
        App.get_running_app().root.current = 'home'

    def on_back(self):
        self.stop_and_back()

    def _cancel_events(self):
        for ev_name in ('_timer_event', '_move_event', '_countdown_event'):
            ev = getattr(self, ev_name, None)
            if ev:
                try:
                    ev.cancel()
                except Exception:
                    pass
                setattr(self, ev_name, None)

    def _finish_workout(self):
        # Play finish bell, cancel events, show completion message and return to home after short pause
        threading.Thread(target=play_bell_file, daemon=True).start()
        self._cancel_events()
        self.current_move = 'Workout complete!'
        self.timer_display = ''
        Clock.schedule_once(lambda dt: setattr(App.get_running_app().root, 'current', 'home'), 1.5)


# -------------------------
# App startup
# -------------------------
class MyApp(App):
    def build(self):
        Builder.load_string(KV)
        sm = ScreenManager()
        sm.add_widget(HomeScreen(name='home'))
        sm.add_widget(WorkoutScreen(name='workout'))
        return sm


if __name__ == '__main__':
    MyApp().run()
