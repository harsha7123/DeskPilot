"""Local task history and timing log (%APPDATA%\\DeskPilot\\history.jsonl). Text only: no screenshots."""
import json
import os
import time

DIR = os.path.join(os.environ.get("APPDATA", os.path.expanduser("~")), "DeskPilot")
FILE = os.path.join(DIR, "history.jsonl")


def record(entry: dict) -> None:
    try:
        os.makedirs(DIR, exist_ok=True)
        entry = {"at": time.strftime("%Y-%m-%d %H:%M:%S"), **entry}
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
    try:
        os.remove(FILE)
    except OSError:
        pass
