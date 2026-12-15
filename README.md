# DeskPilot

Claude operates your Windows desktop while you watch. You type or say what you want, and Claude looks at the screen, clicks, types and moves between apps. You can interrupt or redirect it at any time.

Powered by Claude Opus 5.5 (`claude-opus-5-5`) through the computer-use toolset (`computer_toolset_20260801`).

## Features

| Feature | How it works here |
|---|---|
| Talk or type | Type in the bar, or press 🎤, which starts Windows voice typing (Win+H) in the bar |
| Watch it work | Visible mouse movement, plus an orange ring wherever it clicks |
| Redirect mid-task | Type a new instruction while it runs. It's passed to Claude on the next step |
| You take priority | Touching the mouse or keyboard pauses it. Click **Resume** to continue |
| Stop | **Stop** button, or press **Esc twice** |
| Pause before risky steps | Before sending, submitting, buying, deleting or changing settings, a countdown lets you cancel. Shift+Delete always gets one |
| Points things out | Ask "where is…" or "show me how…" and it circles, boxes or labels things on screen instead of doing them |
| Adjustable mouse speed | Slider in the bar, or `--mouse-speed` |
| Speed / quality | `--effort low` is fastest; `high` / `xhigh` think harder per step |
| Privacy | Screenshots stay in memory and are never written to disk. The drawings are hidden from Claude's screenshots |

## Setup

```powershell
pip install -r requirements.txt
```

Sign in to the Claude API (a Claude Console account, not claude.ai):

```powershell
ant auth login
```

Or set `ANTHROPIC_API_KEY` instead.

## Run

```powershell
python -m deskpilot
```

Options: `--effort low|medium|high|xhigh|max` (default `medium`), `--mouse-speed 0.25`.

## Files

- `deskpilot/agent.py` runs the loop with Claude: tools, safety checks, and stop/pause/redirect.
- `deskpilot/screen.py` takes screenshots, scales them, and turns Claude's actions into mouse and keyboard input.
- `deskpilot/guard.py` watches for double Esc and for you taking over the mouse or keyboard.
- `deskpilot/ui.py` holds the command bar, the click-through overlay and the countdown dialog.

## Notes and limits

- It uses the primary monitor only.
- Each step costs API tokens, mostly for screenshots (about 1.4k tokens each at 1366×768). Old screenshots are cleared from the context automatically.
- It acts on your real desktop with your logged-in accounts. Anthropic recommends a VM or a separate Windows account for unattended use.
- It never types passwords or card numbers. It asks you to do those parts.
- Moving the mouse into a screen corner also aborts it (pyautogui failsafe).
