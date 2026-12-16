"""Run reports: each task saves its steps, cost and timings; `deskpilot inspect` prints them."""
import os

from conftest import text, tool, turn
from deskpilot import runs

FAKE_KEY = "sk-ant-" + "api03-" + "abcdefghijklmnopqrstuv"


def test_run_saves_steps_and_cost(make_agent):
    ag, _, _ = make_agent([
        turn([text("Pointing."), tool("t1", "annotate", {"shape": "circle", "coordinate": [5, 5]}),
              tool("t2", "confirm_action", {"description": "Send it"})]),
        turn([text("All done.")], stop="end_turn"),
    ])
    ag._task_label = "point at it"
    ag._run("point at it")
    run = runs.load()
    assert run["task"] == "point at it" and run["result"] == "All done." and run["error"] is None
    kinds = [s["kind"] for s in run["steps"]]
    assert kinds == ["tool", "tool", "turn", "turn"], "actions run while the turn streams, then the turn ends"
    turns = [s for s in run["steps"] if s["kind"] == "turn"]
    assert all(t["model"] == "Opus 5.5" for t in turns)
    tools = [s for s in run["steps"] if s["kind"] == "tool"]
    assert tools[0]["name"] == "annotate" and tools[0]["ok"] and "at (5, 5)" in tools[0]["detail"]
    assert tools[1]["name"] == "confirm_action" and tools[1]["ok"]
    # 2 turns x (1200 in + 900 cached + 50 out) on Opus 5.5 at $4 / $20 per million
    expected = 2 * (1200 * 4 + 900 * 0.4 + 50 * 20) / 1e6
    assert abs(run["cost_usd"] - expected) < 1e-6


def test_report_and_advice():
    run = {"task": "x", "models_used": ["Haiku 5.5", "Sonnet 5.5"], "seconds": 10, "model_s": 9,
           "actions_s": 1, "turns": 3, "tokens": {"in": 100, "cached": 50, "out": 10}, "cost_usd": 0.001,
           "steps": [{"kind": "turn", "t": 0.1, "model": "Haiku 5.5", "s": 2.0, "out": 5},
                     {"kind": "tool", "t": 2.1, "name": "left_click", "detail": "at (1, 2)", "ms": 40, "ok": True},
                     {"kind": "tool", "t": 2.2, "name": "click_element", "detail": "#4", "ms": 900, "ok": False,
                      "error": "element moved"},
                     {"kind": "tool", "t": 3.2, "name": "type", "detail": '"hi"', "ms": 30, "ok": True}]}
    out = runs.report(run)
    assert "Haiku 5.5 → Sonnet 5.5" in out
    assert "✗ click_element #4" in out and "(element moved)" in out
    assert "Slowest action: click_element (900 ms)" in out
    assert "1 action(s) failed" in out and "Auto moved up from Haiku 5.5 to Sonnet 5.5" in out


def test_secrets_masked_and_old_runs_pruned(monkeypatch):
    monkeypatch.setattr(runs, "KEEP", 3)
    for i in range(5):
        runs.save({"task": f"type {FAKE_KEY}", "n": i, "steps": [{"kind": "tool", "detail": FAKE_KEY}]})
    files = os.listdir(runs.folder())
    assert len(files) == 3
    raw = "".join(open(os.path.join(runs.folder(), f), encoding="utf-8").read() for f in files)
    assert FAKE_KEY not in raw
    assert runs.load()["n"] == 4


def test_inspect_with_no_runs(capsys):
    assert runs.inspect() == 1
    assert "No runs recorded yet" in capsys.readouterr().out
