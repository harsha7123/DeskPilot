# DeskPilot

Claude operates your Windows desktop while you watch. Tell it what you want, by typing or by voice, and it looks at the screen, clicks, types and moves between apps. You can interrupt or redirect it at any time.

It runs on Claude Opus 5.5 (`claude-opus-5-5`) through the computer-use toolset (`computer_toolset_20260801`).

## Using it

| | |
|---|---|
| **Ask** | Type in the floating bar at the bottom of the screen, or press 🎤 to start Windows voice typing |
| **Summon** | **Ctrl+Alt+Space** from any app |
| **Watch** | The screen edge glows while it works. Each click shows a ring. The card above the bar lists each step |
| **Starts while you type** | If you pause for 0.8 s after at least 3 words, it starts on the obvious first steps, such as opening the app you named. It doesn't type, send or change anything until you press Enter. Keyboard focus comes back to the bar after each step. Turn this off from the orb's right-click menu |
| **Redirect** | Type a new instruction while it works. Claude reads it on its next step |
| **You take priority** | Touching the mouse or keyboard pauses it (amber glow). Click **Resume** to continue |
| **Stop** | **Esc Esc**, or **Stop** |
| **Risky steps** | Before it sends, submits, buys, deletes or changes settings, a 4-second countdown lets you cancel |
| **"Where is…?"** | It circles or labels things on screen instead of clicking them |
| **Orb** | Click it to show or hide the transcript. Drag it to move the bar. Right-click it for mouse speed, a new conversation, or quit |

### Speed tiers (▾ in the bar)

| Tier | What it does | Cost |
|---|---|---|
| **Fast** (default) | Low effort: short thinking per step | standard |
| **Fastest** | Low effort plus fast mode (~2.5× faster output) | 2× per token |
| **Careful** | High effort, for tricky multi-step work | standard, but more tokens per step |

## How it stays fast and cheap

- **Acts while Claude is still writing.** The response streams, and each action runs as soon as its part arrives.
- **No turns spent just looking.** The task starts with a screenshot. Each turn ends with one attached to the last action's result, so Claude never needs a separate turn to look.
- **Small screenshots.** They are sent at 1176 px wide, about 1,000 tokens each, as JPEG so uploads are small. Claude can `zoom` when it needs detail.
- **Trimmed context.** Once a conversation passes 30k tokens, the server drops old screenshots and keeps the last 6.
- **Cached prompt.** The system prompt is short and never changes, so it is cached and the shared part of each request is re-read cheaply.
- **No input delays.** Mouse moves take 0.1 s by default and keystrokes have no artificial delay.

When a task ends, the time taken and the tokens used appear above the bar.

## Setup

```powershell
pip install -r requirements.txt
```

Sign in to the Claude API (a Claude Console account, separate from claude.ai):

```powershell
ant auth login
```

Or set `ANTHROPIC_API_KEY` instead.

## Run

```powershell
python -m deskpilot
```

Options: `--tier Fast|Fastest|Careful` and `--mouse-speed 0.1`.

## Files

- `deskpilot/agent.py` contains the streaming loop with Claude, the speed tiers, the safety checks and stop/pause/redirect.
- `deskpilot/screen.py` handles screenshots and scaling, and turns Claude's actions into mouse and keyboard input.
- `deskpilot/guard.py` handles double Esc, pausing when you take over, and the global shortcut.
- `deskpilot/ui.py` contains the floating bar, transcript card, screen glow, click rings, drawings and countdown.

## Notes and limits

- It uses your primary monitor only.
- It acts on your real desktop with your logged-in accounts. For unattended use, run it in a VM or a separate Windows account.
- It never types passwords or card numbers. It asks you to do those parts.
- Screenshots stay in memory and are never written to disk. The glow, rings and drawings are left out of Claude's screenshots.
- Throwing the mouse into a screen corner also aborts it (pyautogui failsafe).
