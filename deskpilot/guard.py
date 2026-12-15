"""Watches the real keyboard and mouse.

- Escape pressed twice within 0.6 s stops the agent.
- Any physical mouse or keyboard input while the agent runs pauses it: the user wins.
Events the agent itself injects are told apart by Windows' "injected" flag (pynput >= 1.8).
"""
import threading
import time

from pynput import keyboard, mouse


def _injected(args) -> bool:
    return bool(args and isinstance(args[-1], bool) and args[-1])


class Guard:
    DOUBLE_ESC = 0.6

    def __init__(self, on_stop, on_user_input):
        self.on_stop = on_stop
        self.on_user_input = on_user_input
        self.armed = False            # only react while a task runs
        self._last_esc = 0.0
        self._last_move = None
        self.acting_until = 0.0     # fallback when the injected flag isn't available
        self._kb = keyboard.Listener(on_press=self._press)
        self._ms = mouse.Listener(on_move=self._move, on_click=self._click, on_scroll=self._scroll)

        self._hot = None

    def summon_hotkey(self, combo: str, callback):
        """Global shortcut that works from any app, e.g. '<ctrl>+<alt>+<space>'."""
        self._hot = keyboard.GlobalHotKeys({combo: callback})

    def start(self):
        self._kb.start()
        self._ms.start()
        if self._hot:
            self._hot.start()

    def stop(self):
        self._kb.stop()
        self._ms.stop()
        if self._hot:
            self._hot.stop()

    def _ours(self, args) -> bool:
        return _injected(args) or time.monotonic() < self.acting_until

    # ---- callbacks (pynput passes `injected` as the last positional arg) ----
    def _press(self, key, *args):
        if not self.armed or _injected(args):
            return
        if key == keyboard.Key.esc:          # Esc always counts, even mid-action
            now = time.monotonic()
            if now - self._last_esc < self.DOUBLE_ESC:
                self._last_esc = 0.0
                threading.Thread(target=self.on_stop, daemon=True).start()
                return
            self._last_esc = now
            return
        if not self._ours(args):
            self.on_user_input("keyboard")

    def _move(self, x, y, *args):
        if self._ours(args) or not self.armed:
            return
        # ignore tiny jitter
        if self._last_move and abs(x - self._last_move[0]) + abs(y - self._last_move[1]) < 12:
            return
        self._last_move = (x, y)
        self.on_user_input("mouse")

    def _click(self, x, y, button, pressed, *args):
        if pressed and not self._ours(args) and self.armed:
            self.on_user_input("mouse")

    def _scroll(self, x, y, dx, dy, *args):
        if not self._ours(args) and self.armed:
            self.on_user_input("mouse")

    def arm(self):
        import pyautogui
        self._last_move = pyautogui.position()
        self.armed = True

    def disarm(self):
        self.armed = False
