# DeskPilot

**Claude operates your Windows PC while you watch, and starts before you finish asking.**

Type or say what you want ("open Excel and make a budget for March"). DeskPilot starts on the obvious first steps while you're still typing, then looks at the screen, clicks, types and moves between apps until the job is done. Touch the mouse and it pauses; press Esc twice and it stops.

It runs on Claude Opus 5.5 through Anthropic's computer-use API. You need your own [Anthropic API key](https://platform.claude.com/keys/api-keys), and usage is billed to that key.

> An independent open-source project, inspired by computer-use assistants such as OpenAI's Skydive. Not affiliated with OpenAI or Anthropic.

---

## Install (Windows 10/11)

1. Install **Python 3.10+** from [python.org](https://www.python.org/downloads/). Tick **"Add python.exe to PATH"** during setup.
2. Download this repo: **Code → Download ZIP** and unzip it, or run:
   ```powershell
   git clone https://github.com/harsha7123/Skydive_re.git
   cd Skydive_re
   ```
3. Run the installer from that folder:
   ```powershell
   powershell -ExecutionPolicy Bypass -File install.ps1
   ```
   It installs the libraries and a `deskpilot` command, and asks for your API key. You can skip the key here; the app also asks on first launch.

## Run

```powershell
deskpilot
```

Or double-click **`run.bat`**. A frosted-glass bar appears at the bottom of your screen. On first launch, paste your API key when asked. It's checked, then saved for your Windows user only.

Something not working? Run a checkup. It clicks nothing and says what to fix:

```powershell
deskpilot doctor
```

---

## Features

| | |
|---|---|
| **Starts before you finish asking** | Pause for 0.6 s after two or more words and it starts preparing, for example opening the app you named. It won't type, send or change anything until you press **Enter**. What you add or change while typing is passed along live |
| **Instant commands** | "scroll down", "next tab", "zoom in", "go back", "press ctrl+s", "type hello", "open notepad", "open downloads", "again", "a little more" run locally in about a millisecond: no model call, no tokens. Everything else goes to Claude |
| **Three modes** | **Drive** acts with your mouse and keyboard. **Dry-run** shows where it would click and type, and acts on nothing. **Guide** explains and points at things on screen, and never clicks |
| **Warm start** | Your first keystroke quietly preloads Claude's cache with the instructions and your screen, so the first real step answers sooner |
| **Accurate clicks** | Reads the Windows accessibility tree (UI Automation) to click buttons, links and fields by name, and can fill text fields directly. Each element is checked again just before acting: if it moved, vanished or was renamed, the click is refused |
| **Voice in, voice out** | 🎙 starts Windows voice typing into the bar; starting early works with voice too. Replies are spoken with Windows' built-in voice, offline (turn off in •••) |
| **Watch it work** | A thin blue outline marks the screen while it's in control. Each click shows a marker with the name of what it clicks. The card above the bar lists each step |
| **Redirect any time** | Type a new instruction mid-task |
| **You take priority** | Touching the mouse or keyboard pauses it (orange). Click **Resume** to continue |
| **Stop** | **Esc Esc**, the **Stop** button, or throw the mouse into a screen corner |
| **Safety pauses** | Before sending, submitting, buying, deleting or changing settings, a 4-second countdown lets you cancel |
| **History and timings** | Every task is logged on your PC with its time to first action, total time and tokens. Open it from **•••** → History, and click a past task to run it again |
| **Summon** | **Ctrl+Alt+Space** from any app |
| **Speed tiers** | **Fast** (default), **Fastest** (Claude fast mode: about 2.5× faster output at 2× the price), **Careful** (thinks more) |
| **Privacy** | Screenshots stay in memory and are never written to disk. Its own drawings are hidden from screenshots. History holds text only |

**The bar:** the dot on the left shows the state (grey idle, blue working, orange paused, green done). **Click** it to show or hide the transcript, **drag** it to move the bar. The **mode** button switches Drive, Dry-run and Guide. **•••** (or right-click the dot) has speed, mouse speed, spoken replies, "start while typing", history, new conversation, change API key and quit.

Command-line options: `deskpilot --mode Dry-run`, `--tier Fastest`, `--mouse-speed 0`, `--quiet` (no spoken replies).

## Design

The UI follows a quiet, Apple-like style: frosted glass panels (Windows acrylic), Windows 11's rounded corners and shadows, the system font, system grays, and a single accent colour (system blue). Orange means paused and red means stop. No gradients.

## Cost

Each step sends a screenshot (about 1,000 tokens) plus Claude's reply. A simple task like "open Notepad and type hello" costs a few cents on the Fast tier. Long tasks, **Fastest** and **Careful** cost more. When a task finishes, the time taken and the tokens used appear above the bar.

## How it stays fast

- **Starts while you type:** your partial request goes out as soon as you pause, so Claude's thinking overlaps your typing.
- **Actions run as they arrive:** the reply streams in, and each action runs as soon as it is complete.
- **No turns spent just looking:** the task starts with a screenshot, and each turn's last action comes back with a fresh one.
- **Small screenshots:** about 1,000 tokens each, sent as JPEG, with old ones trimmed from the conversation on the server.
- **Prompt caching:** pre-warmed on your first keystroke.
- **Clicks by name:** accessibility-tree clicks avoid the misses and retries that pixel guessing causes.
- **No model at all for simple things:** instant commands run in about a millisecond.

## Safety

DeskPilot acts **as you**, with access to everything you're logged into. It asks before risky actions, never types passwords or card numbers, and treats text on screen as content, not commands. Still, mistakes and malicious web pages are possible. For sensitive or unattended work, use a separate Windows account or a virtual machine. You're responsible for what you ask it to do and for your API usage.

## Limits

- Windows only. Primary monitor only.
- It can't click Windows admin (UAC) prompts or the lock screen; Windows blocks that by design.
- Accessibility info depends on the app. Most Windows apps and browsers expose it well; some games and custom-drawn apps don't, and then it falls back to the screenshot.

## Project layout

| File | What it does |
|---|---|
| `deskpilot/agent.py` | Streaming loop with Claude: tools, tiers, early start, cache pre-warm, safety |
| `deskpilot/a11y.py` | Accessibility tree: lists controls, clicks by name, fills fields |
| `deskpilot/screen.py` | Screenshots and scaling; mouse and keyboard input |
| `deskpilot/guard.py` | Double Esc, pausing when you take over, Ctrl+Alt+Space |
| `deskpilot/ui.py` | Glass bar, transcript card, history, overlay markers, countdowns, key setup |
| `deskpilot/instant.py` | Instant commands that skip the model |
| `deskpilot/speech.py` | Spoken replies with the Windows voice |
| `deskpilot/history.py` | Local task history and timings |
| `deskpilot/doctor.py` | `deskpilot doctor` setup checkup |
| `deskpilot/keys.py` | Loads, checks and saves the API key |

## License

MIT. See [LICENSE](LICENSE).

Instant commands, the Dry-run and Guide modes, the element re-check, the timing log and the doctor command were inspired by [Freefall](https://github.com/walidboulanouar/freefall) (MIT). They were reimplemented here for Windows; no Freefall code is included.
