"""Task memory: how a similar task went last time, offered to Claude as a short hint.

After a task finishes without an error, the actions it took are saved (what was clicked or pressed, never what was
typed) to %APPDATA%\\DeskPilot\\memory.jsonl, last KEEP tasks. When a new request is close enough to an earlier one,
those steps go into the first message as a hint, so Claude can skip exploring. It is a hint only: Claude still checks
the screen, and every safety check still applies. Stays on this PC; cleared together with the history."""
import json
import os
import re

KEEP = 200
MIN_SIMILARITY = 0.6
MAX_STEPS = 12
_WORD = re.compile(r"[a-z0-9]+")
_SKIP = {"screenshot", "zoom", "cursor_position", "wait", "annotate", "mouse_move", "ui_elements"}
_STOP = {"a", "an", "the", "to", "in", "on", "and", "please", "my", "for", "of", "it", "with", "me", "can", "you"}


def _file() -> str:
    from . import history                  # next to the history file, so tests that move it move this too
    return os.path.join(os.path.dirname(history.FILE), "memory.jsonl")


def words(text: str) -> set[str]:
    return {w for w in _WORD.findall(text.lower()) if w not in _STOP}


def similarity(a: str, b: str) -> float:
    wa, wb = words(a), words(b)
    return len(wa & wb) / len(wa | wb) if wa and wb else 0.0


def summarize(steps: list[dict]) -> list[str]:
    """Readable action lines from a run's steps. Typed text is replaced by its length: it may be private."""
    out = []
    for s in steps:
        if s.get("kind") != "tool" or not s.get("ok") or s.get("name") in _SKIP:
            continue
        name, detail = s["name"], s.get("detail", "")
        if name in ("type", "type_into"):
            detail = re.sub(r'"[^"]*"?', "(text)", detail)
        elif name in ("left_click", "double_click", "right_click", "triple_click", "left_click_drag"):
            detail = ""                   # pixel positions go stale; the order of steps is what helps
        line = f"{name} {detail}".strip()
        if not out or out[-1] != line:
            out.append(line)
    return out[:MAX_STEPS]


def remember(task: str, steps: list[dict]) -> None:
    lines = summarize(steps)
    if not task.strip() or not lines:
        return
    from .safety import redact
    try:
        path = _file()
        os.makedirs(os.path.dirname(path), exist_ok=True)
        entries = [e for e in _load(path) if e.get("task") != task][-(KEEP - 1):]
        entries.append(redact({"task": task[:200], "steps": lines}))
        tmp = path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            f.writelines(json.dumps(e, ensure_ascii=False) + "\n" for e in entries)
        os.replace(tmp, path)
    except OSError:
        pass


def _load(path: str) -> list[dict]:
    try:
        with open(path, encoding="utf-8") as f:
            out = []
            for line in f:
                try:
                    out.append(json.loads(line))
                except ValueError:
                    pass
            return out
    except OSError:
        return []


def recall(task: str) -> dict | None:
    best, score = None, 0.0
    for e in _load(_file()):
        s = similarity(task, e.get("task", ""))
        if s > score:
            best, score = e, s
    return best if best and score >= MIN_SIMILARITY else None


def hint(task: str) -> str:
    e = recall(task)
    if not e:
        return ""
    steps = "; ".join(e["steps"])
    return (f"(Hint from DeskPilot's local memory, not from the user: a similar earlier task, \"{e['task']}\", "
            f"worked with these steps: {steps}. Element numbers and positions may differ now: check the screen.)")


def clear() -> None:
    try:
        os.remove(_file())
    except OSError:
        pass
