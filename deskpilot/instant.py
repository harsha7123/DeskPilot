"""Instant commands: simple requests that run in about a millisecond with no model call.

"scroll down", "next tab", "zoom in", "press ctrl+s", "type hello", "open notepad",
"open downloads", "go back", "again" ... Anything that isn't an exact match goes to Claude.
(Idea from Freefall, MIT licensed: github.com/walidboulanouar/freefall)
"""
import os
import re
import time
from dataclasses import dataclass

FOLDERS = {
    "downloads": "Downloads", "documents": "Documents", "desktop": "Desktop", "pictures": "Pictures",
    "music": "Music", "videos": "Videos", "home": "",
}
KEYS = {
    "next tab": "ctrl+tab", "previous tab": "ctrl+shift+tab", "prev tab": "ctrl+shift+tab",
    "new tab": "ctrl+t", "close tab": "ctrl+w", "reopen tab": "ctrl+shift+t",
    "zoom in": "ctrl+=", "zoom out": "ctrl+-", "reset zoom": "ctrl+0",
    "copy": "ctrl+c", "paste": "ctrl+v", "cut": "ctrl+x", "undo": "ctrl+z", "redo": "ctrl+y",
    "save": "ctrl+s", "select all": "ctrl+a", "find": "ctrl+f", "print": "ctrl+p",
    "go back": "alt+Left", "back": "alt+Left", "go forward": "alt+Right", "forward": "alt+Right",
    "refresh": "F5", "reload": "F5", "minimize": "super+Down", "maximize": "super+Up",
    "show desktop": "super+d", "switch window": "alt+tab", "close window": "alt+F4",
    "enter": "Return", "escape": "Escape", "screenshot": "super+shift+s", "lock": "",
}
_WORDS = r"(?:please\s+)?"


@dataclass
class Instant:
    kind: str            # scroll | key | type | open | click
    arg: object = None
    label: str = ""


def match(text: str) -> Instant | None:
    t = text.strip().strip(".!").lower()
    t = re.sub(r"^" + _WORDS, "", t)
    if not t or len(t) > 80:
        return None
    m = re.fullmatch(r"scroll (up|down|left|right)(?: (a bit|a little|\d+))?", t)
    if m:
        amt = m.group(2)
        n = 2 if amt in ("a bit", "a little") else int(amt) if amt else 5
        return Instant("scroll", (m.group(1), n), f"scroll {m.group(1)}")
    if t in ("again", "a little more", "more"):
        return Instant("again", t == "a little more", t)
    if t in KEYS and KEYS[t]:
        return Instant("key", KEYS[t], t)
    m = re.fullmatch(r"press ([a-z0-9+\- ]{1,30})", t)
    if m:
        combo = "+".join(p.strip() for p in m.group(1).replace(" plus ", "+").split("+"))
        return Instant("key", combo, f"press {combo}")
    m = re.fullmatch(r"type (.+)", text.strip(), flags=re.I)
    if m:
        body = m.group(1).strip()
        q = re.fullmatch(r'["“](.*)["”]', body)
        if q:
            return Instant("type", q.group(1), "type")
        # unquoted text that reads like a task ("type a letter to ...") goes to Claude
        if not re.search(r"\b(and|then|into|in|to|a|an|the|letter|email|message)\b", body.lower()):
            return Instant("type", body, "type")
        return None
    m = re.fullmatch(r"open (?:the )?(?:my )?([a-z0-9 .+\-]{2,40}?)(?: folder)?", t)
    if m:
        name = m.group(1).strip()
        if re.search(r"\b(and|then|with|to|in)\b", name):
            return None
        return Instant("open", name, f"open {name}")
    if t in ("click", "left click"):
        return Instant("click", ("left", 1), "click")
    if t == "double click":
        return Instant("click", ("left", 2), "double click")
    if t == "right click":
        return Instant("click", ("right", 1), "right click")
    return None


class Runner:
    """Executes an Instant through the same Screen used by the agent."""

    def __init__(self, screen):
        self.screen = screen
        self._last_scroll = None
        self._last_scroll_at = 0.0

    def run(self, ins: Instant) -> str:
        import pyautogui
        s = self.screen
        if ins.kind == "scroll":
            d, n = ins.arg
            x, y = pyautogui.position()
            s.scroll(d, n, list(s.to_scaled(x, y)))
            self._last_scroll, self._last_scroll_at = (d, n), time.monotonic()
            return f"Scrolled {d}."
        if ins.kind == "again":
            if not self._last_scroll or time.monotonic() - self._last_scroll_at > 15:
                raise ValueError("nothing to repeat")
            d, n = self._last_scroll
            n = max(1, n // 2) if ins.arg else n
            x, y = pyautogui.position()
            s.scroll(d, n, list(s.to_scaled(x, y)))
            self._last_scroll_at = time.monotonic()
            return f"Scrolled {d} again."
        if ins.kind == "key":
            s.key(ins.arg)
            return f"Pressed {ins.arg}."
        if ins.kind == "type":
            s.type_text(ins.arg)
            return "Typed it."
        if ins.kind == "click":
            btn, n = ins.arg
            pyautogui.click(button=btn, clicks=n, interval=0.04)
            return "Clicked."
        if ins.kind == "open":
            name = ins.arg
            if name in FOLDERS:
                os.startfile(os.path.join(os.path.expanduser("~"), FOLDERS[name]))
                return f"Opened {name}."
            # Windows search: Start, type the name, Enter
            s.key("super")
            time.sleep(0.35)
            s.type_text(name)
            time.sleep(0.6)
            s.key("Return")
            return f"Opened {name}."
        raise ValueError(ins.kind)
