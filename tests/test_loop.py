"""The streaming loop: request shape, tool results, auto screenshots, timings, history."""
import base64
import io
import math

from PIL import Image

from conftest import text, tool, turn
from deskpilot import history


def test_screenshot_is_small(screen):
    blk = screen.screenshot()
    img = Image.open(io.BytesIO(base64.b64decode(blk["source"]["data"])))
    assert blk["source"]["media_type"] == "image/jpeg"
    assert max(img.size) <= 1176
    assert math.ceil(img.width / 28) * math.ceil(img.height / 28) <= 1100     # about 1,000 tokens


def test_request_and_tool_results(make_agent):
    ag, api, ui = make_agent([
        turn([text("Checking."), tool("t1", "cursor_position", computer=True),
              tool("t2", "annotate", {"shape": "circle", "coordinate": [5, 5]}),
              tool("t3", "confirm_action", {"description": "Send it"})]),
        turn([text("Done.")], stop="end_turn"),
    ], tier="Fastest")
    ag._loop("test task")
    r0, r1 = api.requests
    assert r0["model"] == "claude-opus-5-5"
    assert r0["speed"] == "fast" and r0["output_config"]["effort"] == "low"
    assert r0["tools"][0] == {"type": "computer_toolset_20260801"}
    assert r0["fallbacks"] == "default"
    assert r0["context_management"]["edits"][0]["keep"]["value"] == 6
    first = r0["messages"][0]["content"]
    assert [first[0]["type"], first[1]["type"]] == ["image", "text"], "the task starts with a screenshot"

    results = r1["messages"][-1]["content"]
    assert results[0]["toolset_name"] == "computer"
    assert isinstance(results[0]["content"], str), "no screenshot after cursor_position"
    assert "toolset_name" not in results[1]
    assert results[2]["content"].startswith("cancelled")
    assert all("_kind" not in r for r in results)
    assert ("confirm", "Send it") in ui.calls


def test_screenshot_after_acting(make_agent):
    ag, _, _ = make_agent([turn([text("ok")], stop="end_turn")])
    fake = [{"type": "tool_result", "tool_use_id": "x", "toolset_name": "computer", "_kind": "left_click",
             "content": "OK"}]
    ag._attach_screenshot(fake)
    assert [x["type"] for x in fake[0]["content"]] == ["text", "image"] and "_kind" not in fake[0]


def test_run_records_history_and_timings(make_agent):
    ag, _, ui = make_agent([turn([text("All done.")], stop="end_turn")])
    ag._task_label = "say done"
    ag._run("say done")
    e = history.recent(1)[0]
    assert e["text"] == "say done" and e["result"] == "All done." and e["error"] is None
    assert e["first_token_s"] is not None and e["turns"] == 1
    assert "idle" in ui.names()
