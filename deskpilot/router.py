"""Auto model routing: send each request to the smallest Claude model that can do it well.

Routing is local (a few regexes, well under a millisecond), so it adds no request and no tokens.

    light     Haiku 5.5,  effort low     open / click / switch / short typing    $0.10 / $0.50 per MTok
    standard  Sonnet 5.5, effort medium  ordinary multi-step work                 $2 / $10
    heavy     Opus 5.5,   effort medium  analysis, writing, research, long tasks  $4 / $20

A task that struggles on its model moves up one level (see Agent._maybe_escalate); it never moves down
mid-task, because each switch starts a new prompt cache for the new model.
"""
import re
from dataclasses import dataclass

HAIKU, SONNET, OPUS = "claude-haiku-5-5", "claude-sonnet-5-5", "claude-opus-5-5"

LEVELS = {
    "light":    {"model": HAIKU,  "effort": "low",    "label": "Haiku 5.5"},
    "standard": {"model": SONNET, "effort": "medium", "label": "Sonnet 5.5"},
    "heavy":    {"model": OPUS,   "effort": "medium", "label": "Opus 5.5"},
}
ORDER = ["light", "standard", "heavy"]

# Turns a model may take on one task before the task moves up a level.
TURN_BUDGET = {"light": 8, "standard": 20}
# Consecutive turns with a failed action before moving up.
ERROR_BUDGET = 2

_HEAVY = re.compile(r"\b("
                    r"analy[sz]\w*|compar\w*|summar\w*|research\w*|review\w*|evaluat\w*|assess\w*|investigat\w*|"
                    r"explain\w*|why|reason\w*|insight\w*|recommend\w*|decid\w*|plan|planning|strateg\w*|"
                    r"calculat\w*|forecast\w*|budget\w*|reconcil\w*|formula\w*|pivot|chart\w*|graph\w*|"
                    r"spreadsheet\w*|excel|report\w*|essay|article|proposal|cover letter|resume|cv|"
                    r"draft\w*|compose|rewrite|proofread\w*|translat\w*|"
                    r"code|coding|debug\w*|script|program\w*|"
                    r"organi[sz]e\w*|categori[sz]e\w*|sort out|clean up|extract\w*|"
                    r"find the best|cheapest|best price|which is better|pros and cons"
                    r")\b", re.I)
_WRITE_LONG = re.compile(r"\b(write|reply|respond|answer)\b.*\b(email|letter|message|post|note|reply|review)\b", re.I)
_LIGHT = re.compile(r"^(please\s+)?("
                    r"open|launch|start|close|quit|exit|minimi[sz]e|maximi[sz]e|restore|switch to|go to|"
                    r"show( me)?|bring up|click|double[- ]click|right[- ]click|press|select|scroll|"
                    r"play|pause|stop|resume|mute|unmute|turn (up|down|on|off)|volume|"
                    r"search( for)?|look up|navigate to|visit|refresh|reload|go back|go forward|new tab|close tab|"
                    r"type|copy|paste|save|undo|redo|zoom|lock|take a screenshot|empty"
                    r")\b", re.I)
_MULTI = re.compile(r"\b(then|after that|afterwards|and also|as well as|finally|next)\b|;|\n|\d\.\s", re.I)


@dataclass
class Route:
    level: str
    reason: str

    @property
    def model(self): return LEVELS[self.level]["model"]

    @property
    def effort(self): return LEVELS[self.level]["effort"]

    @property
    def label(self): return LEVELS[self.level]["label"]


def route(text: str) -> Route:
    t = " ".join(text.split())
    words = len(t.split())
    if not t:
        return Route("standard", "empty request")
    m = _HEAVY.search(t)
    if m:
        return Route("heavy", f'needs thinking ("{m.group(0).lower()}")')
    if _WRITE_LONG.search(t) and words > 6:
        return Route("heavy", "writing for you")
    if words > 30:
        return Route("heavy", "long request")
    steps = len(_MULTI.findall(t)) + t.lower().count(" and ")
    if _LIGHT.search(t) and words <= 12 and steps <= 1:
        return Route("light", "quick UI task")
    return Route("standard", "multi-step task" if steps else "everyday task")


def up(level: str) -> str | None:
    i = ORDER.index(level)
    return ORDER[i + 1] if i + 1 < len(ORDER) else None


def heavier(a: str, b: str) -> str:
    return a if ORDER.index(a) >= ORDER.index(b) else b
