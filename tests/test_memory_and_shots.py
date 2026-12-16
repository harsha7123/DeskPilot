"""Task memory (a hint from how a similar task went) and skipping screenshots when nothing changed."""
from PIL import Image, ImageDraw

from conftest import text, tool, turn
from deskpilot import history, memory


def steps(*items):
    return [{"kind": "tool", "name": n, "detail": d, "ok": ok} for n, d, ok in items]


def test_remembers_actions_but_never_typed_text():
    memory.remember("write a note to Sam in Notepad", steps(
        ("key", '"super"', True), ("type", '"notepad"', True), ("key", '"Return"', True),
        ("type", '"Dear Sam, my PIN is 1234"', True), ("left_click", "at (5, 5)", True),
        ("click_element", "[Save] #4", True), ("screenshot", "", True), ("key", '"ctrl+z"', False)))
    e = memory.recall("Write a note to Sam in notepad please")
    assert e and e["steps"][0] == 'key "super"'
    flat = " ".join(e["steps"])
    assert "Dear Sam" not in flat and "1234" not in flat and "notepad\"" not in flat, "typed text is never kept"
    assert "[Save]" in flat and "at (5, 5)" not in flat and "ctrl+z" not in flat, "no pixels, no failed steps"


def test_only_similar_tasks_are_recalled():
    memory.remember("rename the file report.docx to final.docx", steps(("key", '"F2"', True)))
    assert memory.recall("rename the file report.docx to final.docx")
    assert memory.recall("what's the weather in Paris") is None


def test_cleared_with_the_history():
    memory.remember("open the downloads folder", steps(("key", '"super+e"', True)))
    history.clear()
    assert memory.recall("open the downloads folder") is None


def test_hint_reaches_claude_and_a_successful_task_is_remembered(make_agent):
    memory.remember("save the note in notepad", steps(("key", '"ctrl+s"', True)))
    ag, api, ui = make_agent([
        turn([tool("t1", "annotate", {"shape": "circle", "coordinate": [5, 5]})]),
        turn([text("Done.")], stop="end_turn")])
    ag._task_label = "save the note in notepad"
    ag._run("save the note in notepad")
    first = api.requests[0]["messages"][0]["content"]
    hint = [b["text"] for b in first if b.get("type") == "text" and "local memory" in b.get("text", "")]
    assert hint and 'key "ctrl+s"' in hint[0] and "not from the user" in hint[0]


def test_memory_can_be_turned_off(make_agent):
    memory.remember("save the note in notepad", steps(("key", '"ctrl+s"', True)))
    ag, api, _ = make_agent([turn([text("Done.")], stop="end_turn")])
    ag.use_memory = False
    ag._task_label = "save the note in notepad"
    ag._run("save the note in notepad")
    assert "local memory" not in str(api.requests[0]["messages"][0]["content"])


# ---- screenshots ------------------------------------------------------------------------------------------------
class StillScreen:
    """A screen whose picture only changes when the test says so."""

    def __init__(self):
        self.img, self.sent = Image.new("RGB", (400, 300), "white"), 0

    def settled(self, max_wait=0.5):
        return self.img

    def block(self, img):
        self.sent += 1
        return {"type": "image", "source": {"type": "base64", "media_type": "image/jpeg", "data": "x"}}


def acted():
    return [{"type": "tool_result", "tool_use_id": "a", "toolset_name": "computer", "_kind": "left_click",
             "content": "OK"}]


def test_unchanged_screen_is_described_not_resent(make_agent):
    ag, _, _ = make_agent([turn([text("ok")], stop="end_turn")])
    ag.screen = StillScreen()
    first, second = acted(), acted()
    ag._attach_screenshot(first)
    ag._attach_screenshot(second)
    assert ag.screen.sent == 1, "the same picture is sent once"
    assert isinstance(second[0]["content"], str) and "Nothing visible changed" in second[0]["content"]
    ImageDraw.Draw(ag.screen.img).text((50, 50), "x", fill="black")     # one character appears
    third = acted()
    ag._attach_screenshot(third)
    assert ag.screen.sent == 2 and third[0]["content"][1]["type"] == "image"


def test_a_real_screenshot_is_sent_after_a_few_skips(make_agent):
    ag, _, _ = make_agent([turn([text("ok")], stop="end_turn")])
    ag.screen = StillScreen()
    for _ in range(6):
        ag._attach_screenshot(acted())
    assert ag.screen.sent == 2, "1 image, 3 skips, then a fresh image so Claude never loses sight of the screen"
