"""Run reports: every task leaves a step-by-step record you can inspect afterwards.

Each run is saved as %APPDATA%\\DeskPilot\\runs\\<time>.json: every model turn (which model, how long, tokens) and
every action (what it was, how long it took, whether it worked), with keys and card numbers masked and no
screenshots. The last KEEP runs are kept. `deskpilot inspect` prints the latest one with an estimated cost and
what slowed it down."""
import json
import os
import time

KEEP = 50
# US$ per million tokens (input, output). Cache reads cost a tenth of input; cache writes are counted as input.
PRICES = {"Haiku 5.5": (0.10, 0.50), "Sonnet 5.5": (2.0, 10.0), "Opus 5.5": (4.0, 20.0)}


def folder() -> str:
    from . import history                  # next to the history file, so tests that move it move this too
    return os.path.join(os.path.dirname(history.FILE), "runs")


def turn_cost(model: str, tokens_in: int, cached: int, out: int, fast: bool = False) -> float:
    p_in, p_out = PRICES.get(model, PRICES["Opus 5.5"])
    usd = (tokens_in * p_in + cached * p_in * 0.1 + out * p_out) / 1e6
    return usd * 2 if fast else usd


def save(run: dict) -> str | None:
    from .safety import redact
    try:
        d = folder()
        os.makedirs(d, exist_ok=True)
        # Runs in the same second get -000, -001, ... after the highest so far, so names sort in order and never clash.
        stamp = time.strftime("%Y%m%d-%H%M%S")
        same = [int(f[len(stamp) + 1:-5]) for f in os.listdir(d)
                if f.startswith(stamp + "-") and f[len(stamp) + 1:-5].isdigit()]
        path = os.path.join(d, f"{stamp}-{max(same, default=-1) + 1:03d}.json")
        with open(path, "x", encoding="utf-8") as f:
            json.dump(redact(run), f, ensure_ascii=False, indent=1)
        for old in sorted(os.listdir(d))[:-KEEP]:
            os.remove(os.path.join(d, old))
        return path
    except OSError:
        return None


def load(n: int = 1) -> dict | None:
    """The n-th most recent run (1 = latest)."""
    try:
        d = folder()
        files = sorted(f for f in os.listdir(d) if f.endswith(".json"))
        with open(os.path.join(d, files[-n]), encoding="utf-8") as f:
            return json.load(f)
    except (OSError, IndexError, ValueError):
        return None


def advice(run: dict) -> list[str]:
    out = []
    total = run.get("seconds") or 0
    tools = [s for s in run.get("steps", []) if s.get("kind") == "tool"]
    failed = [s for s in tools if not s.get("ok")]
    if total and run.get("model_s", 0) > 0.7 * total and len(tools) > 2:
        out.append("Most of the time was the model deciding the next step. A more specific request "
                   "(name the app, the file, the button) usually means fewer steps.")
    if failed:
        out.append(f"{len(failed)} action(s) failed and had to be redone: see the ✗ lines above.")
    if run.get("turns", 0) >= 20:
        out.append("This took many steps. Splitting it into smaller requests is often faster and cheaper.")
    if len(run.get("models_used", [])) > 1:
        out.append(f"Auto moved up from {run['models_used'][0]} to {run['models_used'][-1]} during the task.")
    if run.get("error"):
        out.append(f"It stopped with an error: {run['error']}. `deskpilot doctor` checks the setup.")
    return out or ["Nothing to improve: it went straight through."]


def report(run: dict) -> str:
    t = run.get("tokens", {})
    lines = [
        f"Task      {run.get('task') or '(no text)'}",
        f"When      {run.get('at', '?')}   ·   mode {run.get('mode', '?')}   ·   tier {run.get('tier', '?')}",
        f"Models    {' → '.join(run.get('models_used') or ['?'])}",
        f"Time      {run.get('seconds', 0):.1f} s total   ·   first action {run.get('first_action_s') or '–'} s"
        f"   ·   model {run.get('model_s', 0):.1f} s   ·   actions {run.get('actions_s', 0):.1f} s",
        f"Tokens    {t.get('in', 0) + t.get('cached', 0):,} in ({t.get('cached', 0):,} cached)   ·   "
        f"{t.get('out', 0):,} out   ·   about ${run.get('cost_usd', 0):.4f}",
        "",
        "Steps",
    ]
    # A turn is saved when it ends but timed from when it started, so list everything by start time.
    for s in sorted(run.get("steps", []), key=lambda s: s.get("t", 0)):
        if s.get("kind") == "turn":
            lines.append(f"  {s['t']:6.1f}s  ◆ {s['model']} thought for {s['s']:.1f} s "
                         f"({s.get('out', 0):,} tokens out)")
        else:
            mark = "✓" if s.get("ok") else "✗"
            detail = f" {s['detail']}" if s.get("detail") else ""
            err = f"  ({s['error']})" if s.get("error") else ""
            lines.append(f"  {s['t']:6.1f}s  {mark} {s['name']}{detail}  ·  {s['ms']} ms{err}")
    tools = [s for s in run.get("steps", []) if s.get("kind") == "tool"]
    if tools:
        slow = max(tools, key=lambda s: s["ms"])
        lines += ["", f"Slowest action: {slow['name']} ({slow['ms']} ms)"]
    if run.get("result"):
        lines += ["", f"Reply     {run['result']}"]
    lines += ["", "What would help"] + [f"  · {a}" for a in advice(run)]
    return "\n".join(lines)


def inspect(n: int = 1) -> int:
    run = load(n)
    if not run:
        print("No runs recorded yet. Run a task in DeskPilot first.")
        return 1
    print(report(run))
    return 0
