"""Local task history and timing log (%APPDATA%\\DeskPilot\\history.jsonl). Text only: no screenshots.
API keys and card numbers are masked before anything is written.

running.txt (next to it) holds the task in progress, so a task cut off by a crash, a restart or a power cut is offered
again at the next start."""
import json
import os
import time

DIR = os.path.join(os.environ.get("APPDATA", os.path.expanduser("~")), "DeskPilot")
FILE = os.path.join(DIR, "history.jsonl")


def record(entry: dict) -> None:
    try:
        os.makedirs(DIR, exist_ok=True)
        from .safety import redact
        entry = redact({"at": time.strftime("%Y-%m-%d %H:%M:%S"), **entry})
        with open(FILE, "a", encoding="utf-8") as f:
            f.write(json.dumps(entry, ensure_ascii=False) + "\n")
    except OSError:
        pass


def recent(n: int = 15) -> list[dict]:
    try:
        with open(FILE, encoding="utf-8") as f:
            lines = f.readlines()[-n:]
    except OSError:
        return []
    out = []
    for line in reversed(lines):
        try:
            out.append(json.loads(line))
        except ValueError:
            pass
    return out


def clear() -> None:
    """Forget the history, and with it the task memory (memory.py) built from it."""
    try:
        os.remove(FILE)
    except OSError:
        pass
    from . import memory
    memory.clear()


def _running_file() -> str:
    return os.path.join(os.path.dirname(FILE), "running.txt")   # next to the history (tests move both)


def mark_running(text: str) -> None:
    from .safety import redact
    try:
        os.makedirs(os.path.dirname(FILE), exist_ok=True)
        with open(_running_file(), "w", encoding="utf-8") as f:
            f.write(redact(text)[:500])
    except OSError:
        pass


def clear_running() -> None:
    try:
        os.remove(_running_file())
    except OSError:
        pass


def interrupted() -> str | None:
    """The task that was running when DeskPilot last closed unexpectedly (read once, then forgotten)."""
    try:
        with open(_running_file(), encoding="utf-8") as f:
            text = f.read().strip()
    except OSError:
        return None
    clear_running()
    return text or None
