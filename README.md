<h1 align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="assets/deskpilot-logo-dark.png">
    <source media="(prefers-color-scheme: light)" srcset="assets/deskpilot-logo-light.png">
    <img src="assets/deskpilot-logo-light.png" alt="DeskPilot" width="320">
  </picture>
</h1>

<p align="center">
  <a href="https://github.com/harsha7123/DeskPilot/actions/workflows/ci.yml"><img src="https://github.com/harsha7123/DeskPilot/actions/workflows/ci.yml/badge.svg" alt="CI"></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-MIT-blue" alt="License: MIT"></a>
  <img src="https://img.shields.io/badge/Windows-10%20%7C%2011-0a84ff" alt="Windows 10 and 11">
  <img src="https://img.shields.io/badge/Claude-Haiku%20%C2%B7%20Sonnet%20%C2%B7%20Opus-1c1c1e" alt="Claude Haiku, Sonnet and Opus">
</p>

<p align="center"><b>Claude operates your Windows PC while you watch, and starts before you finish asking.</b></p>

<p align="center">
  <img src="assets/deskpilot-demo.gif" alt="Demo: the request &quot;Write a thank-you note to Sam in Notepad and save it&quot; is typed into the DeskPilot bar. Auto picks Opus 5.5 for writing. DeskPilot clicks into an empty Notepad, the note appears line by line, it clicks Save, and the window title changes to Thank you.txt while the bar shows done." width="760">
  <br><sub>A scripted walk-through of the real DeskPilot interface (made by <code>scripts/make_assets.py</code>), not a recording of a live run.</sub>
</p>

Type or say what you want ("write a thank-you note to Sam in Notepad and save it"). DeskPilot starts on the obvious first steps while you are still typing, then looks at the screen, clicks, types and moves between apps until the job is done. Simple requests like "scroll down" or "next tab" run instantly with no model at all. Touch the mouse and it pauses; press **Esc twice** and it stops.

It runs on Claude through Anthropic's computer-use API, with your own [Anthropic API key](https://platform.claude.com/keys/api-keys). **Auto** picks the model per task: **Haiku 5.5** for quick clicks, **Sonnet 5.5** for everyday multi-step work, **Opus 5.5** for analysis and writing. Simple tasks cost a fraction of a cent and run faster.

> An independent open-source project, inspired by computer-use assistants such as OpenAI's Skydive and by [Freefall](https://github.com/walidboulanouar/freefall). Not affiliated with OpenAI or Anthropic.

## Install

Windows 10 or 11, with [Python 3.10+](https://www.python.org/downloads/) (tick **"Add python.exe to PATH"** during setup).

```powershell
git clone https://github.com/harsha7123/DeskPilot.git
cd DeskPilot
powershell -ExecutionPolicy Bypass -File install.ps1
```

No git? Download the ZIP from the [latest release](https://github.com/harsha7123/DeskPilot/releases/latest) (or **Code → Download ZIP**), unzip it, and run the last line in that folder. The installer adds the libraries and a `deskpilot` command, and can save your API key.

```powershell
deskpilot            # start it (or double-click run.bat)
deskpilot doctor     # what is missing, and how to fix it, in plain words
deskpilot inspect    # step-by-step report of the last task: time, cost, what slowed it down
```

On first launch, paste your API key when asked. It is checked, then saved for your Windows user only.

## How it works

```mermaid
flowchart LR
    T[You type or talk] -->|pause 0.6 s| E[Early start]
    T -->|Enter| R{Instant<br/>command?}
    R -->|yes, ~1 ms| P
    R -->|no| M{Auto: which<br/>model?}
    E --> M
    M -->|quick UI task| H[(Haiku 5.5)]
    M -->|everyday task| S[(Sonnet 5.5)]
    M -->|analysis, writing| O[(Opus 5.5)]
    H & S & O -->|streamed| L[Agent loop]
    L -.->|stuck: move up a model| M
    L -->|each action as soon as it is written| G[Mode and safety gate]
    G --> X[Accessibility first,<br/>pixels as fallback]
    X --> P[Your PC]
    P -->|fresh screenshot| L
    U[You: mouse, keys,<br/>Esc twice] -.->|pause or stop| L
```

The whole design is in [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).

## Features

- **Starts before you finish asking.** Pause for 0.6 s after two or more words and it starts preparing, for example opening the app you named. It won't type, send or change anything until you press **Enter**, and what you add while typing is passed along live.
- **Instant commands, no model.** "scroll down", "next tab", "zoom in", "go back", "press ctrl+s", "type hello", "open notepad", "open downloads", "again" and "a little more" run in about a millisecond with no API call and no tokens.
- **Accurate clicks.** Reads the Windows accessibility tree to click buttons, links and fields by name, and fills text fields directly. Each element is checked again just before acting; if it moved or changed, the click is refused.
- **Auto model switching.** Each request goes to the smallest Claude model that can do it well: Haiku 5.5, Sonnet 5.5 or Opus 5.5. Routing is local and instant, and a task that gets stuck moves up a model by itself (below).
- **Three modes.** Drive, Dry-run and Guide (below).
- **Voice in, voice out.** 🎙 starts Windows voice typing in the bar. Replies are spoken with the built-in Windows voice, offline.
- **Streams and acts.** Each action runs the moment Claude finishes writing it, and each step comes back with a fresh screenshot, so no turn is spent just looking.
- **Warm start.** As soon as you've typed two words, it preloads the cache of the model your request will use (Haiku, Sonnet or Opus) with the instructions and your screen.
- **Remembers what worked.** After a task succeeds, the steps it took are kept on your PC (what was clicked or pressed, never what was typed). Ask for something similar later and Claude gets those steps as a hint, so it skips exploring. Clearing History clears it; `deskpilot --no-memory` turns it off.
- **Sends less.** If nothing on screen changed after an action, Claude gets one line saying so instead of the same picture again (about 1,000 tokens saved each time), which also tells it the action may not have worked.
- **History and timings.** Every task is logged on your PC with time to first action, total time and tokens. Click a past task to run it again.
- **Speed settings.** **Auto** (default) picks the model per task. Or pin Opus 5.5: **Fast** (low effort), **Fastest** (fast mode: about 2.5× faster output at 2× the price), **Careful** (thinks more).
- **Keeps going through trouble.** A dropped connection, a busy or failing API, or a rate limit pauses the task and retries it by itself for about 4 minutes, with a countdown in the bar. Actions that already ran before a connection dropped are reported to Claude, so nothing is done twice or forgotten. Instant commands work offline.
- **Never loses a task.** If DeskPilot closes while a task runs (crash, restart, power cut), the task is back in the bar next time, waiting for Enter. Errors go to a local log instead of vanishing, and only one copy of DeskPilot can run, so two never fight over the mouse.
- **You stay in charge.** Your input pauses it, Esc twice stops it at any time, even while it waits to retry, and it asks before sending, buying, deleting or changing settings.

## The bar

<p align="center">
  <img src="assets/deskpilot-bar.png" alt="The DeskPilot bar: a status dot, the request field, the Drive mode button, microphone, more menu, Stop and Send buttons." width="620">
</p>

A frosted-glass bar sits at the bottom of the screen. **Ctrl+Alt+Space** brings it up from any app. The dot shows what it is doing; click it to show the transcript, drag it to move the bar. **•••** (or right-click the dot) has speed, mouse speed, spoken replies, "start while typing", history, new conversation, change API key and quit.

<p align="center">
  <img src="assets/deskpilot-states.png" alt="Four states of the status dot: Idle, a grey ring; Working, a blue dot with a ring; Paused, orange with a pause sign; Done, green with a check mark." width="820">
</p>

## Modes

<p align="center">
  <img src="assets/deskpilot-modes.png" alt="Three modes. Drive acts with your mouse and keyboard. Dry-run shows where it would click and type and acts on nothing. Guide explains and points, and never clicks." width="820">
</p>

| Mode | What it does | When you touch the mouse or keyboard |
|---|---|---|
| **Drive** (default) | Uses your mouse and keyboard, like a person | It pauses; click **Resume** or type a new instruction |
| **Dry-run** | Plans, and shows a marker where it would act. Posts nothing | Nothing to interrupt |
| **Guide** | Answers "how do I…?" and points at things on screen. Refuses every click and keystroke | Nothing to interrupt; you follow along |

Modes are enforced in the code that acts, not only in Claude's instructions. Pick one from the bar, or start with `deskpilot --mode Dry-run`.

Actions you can't undo ask first. If you don't answer within 30 seconds, the action is **cancelled**, so nothing risky happens while you're away:

<p align="center">
  <img src="assets/deskpilot-confirm.png" alt="A confirmation panel: Allow this? Send the email to Sam, with a countdown that says cancels in 29 s, and Cancel and Allow now buttons." width="460">
</p>

## Auto model switching

<p align="center"><img src="assets/deskpilot-auto.png" width="760" alt="DeskPilot's transcript: 'Switch to Notepad' runs on Claude Haiku 5.5 as a quick UI task, then 'Proofread the note and rewrite it to sound warmer' runs on Claude Opus 5.5"></p>

Each request is sorted locally, in well under a millisecond and with no extra API call, into one of three levels:

| Level | Model | Effort | For requests like | Price per million tokens (in / out) |
|---|---|---|---|---|
| Light | **Claude Haiku 5.5** | low | "switch to Chrome", "go to youtube.com", "mute the volume", "minimize everything" | $0.10 / $0.50 |
| Standard | **Claude Sonnet 5.5** | medium | "fill in this form with my details", "open Gmail and archive the newsletters" | $2 / $10 |
| Heavy | **Claude Opus 5.5** | medium | "analyze this spreadsheet", "write an email to my landlord", "compare these laptops", "make a budget in Excel" | $4 / $20 |

Heavy is chosen for words like analyze, compare, summarize, research, explain, plan, calculate, budget, report, write a letter or email, translate, code; or for requests over 30 words. Light is for short, single-step UI requests. Everything else is Standard. Requests that are [instant commands](#instant-commands) never reach a model.

**It moves up when needed, never down mid-task:**

- Two turns in a row with a failed action: the next model up takes over.
- Haiku takes more than 8 steps, or Sonnet more than 20: the next model up takes over.
- Haiku declines a step: the same step is retried on Sonnet. Sonnet and Opus use Anthropic's server-side fallback.
- You finish typing (or add to the request mid-task) and it now needs more: it moves up at once.

The transcript shows the model and the reason ("Auto: Haiku 5.5 · quick UI task", "↑ Switching to Sonnet 5.5 · actions kept failing"), and History records the models each task used. The cache warm-up targets the routed model, since each model has its own cache.

To always use Opus 5.5, choose **Fast**, **Fastest** or **Careful** in **•••** → Speed, or start with `deskpilot --tier Fast`. `deskpilot doctor` checks that your key can use all three models.

## Instant commands

| Say or type | Runs |
|---|---|
| scroll up / down [N], scroll down a bit | Scroll at the pointer |
| next tab, previous tab, new tab, close tab | `ctrl+tab`, `ctrl+shift+tab`, `ctrl+t`, `ctrl+w` |
| zoom in, zoom out, go back, refresh | `ctrl+=`, `ctrl+-`, `alt+Left`, `F5` |
| copy, paste, undo, save, select all, find | The usual shortcuts |
| press ctrl+shift+t, press enter | That key combination |
| type hello, type "see you at 5, ok" | Types the text (quote text that reads like a task) |
| open notepad, open the downloads folder | Opens an app through Start, or a folder |
| click, double click, right click | At the pointer |
| again, a little more | Repeats the last scroll (or half of it) within 15 seconds |

Anything else goes to Claude.

## Why it feels fast

| | |
|---|---|
| **Starts while you type** | Claude's planning overlaps your typing |
| **Actions run as they stream** | The first click happens while Claude is still writing the next one |
| **No turns spent looking** | Each step's result carries a fresh screenshot |
| **Small screenshots** | JPEG, about 1,000 tokens each; old ones are trimmed server-side |
| **No repeated screenshots** | An unchanged screen is described in one line instead of sent again |
| **Waits only as long as needed** | After each action it captures as soon as the screen stops changing (about 150 ms) instead of a fixed pause |
| **Knows how it went last time** | A similar earlier task's steps are passed as a hint, so fewer turns are spent exploring |
| **Warm cache** | Pre-warmed for the routed model while you type |
| **Clicks by name** | No misses and retries from pixel guessing |
| **No model for simple things** | Instant commands in about a millisecond |
| **Small model for small tasks** | Auto sends quick UI tasks to Haiku 5.5, the fastest Claude model |
| **Quick start-up** | The bar appears in about 1 s; the SDK loads in the background |

## Keeps going, never loses a task

<table>
  <tr>
    <td width="50%"><img src="assets/deskpilot-reconnect.png" alt="The transcript during a task: Connection lost; the task is paused and will carry on by itself. The status line reads Connection lost. Retrying in 12 s, Esc twice to stop."></td>
    <td width="50%"><img src="assets/deskpilot-resume.png" alt="After a restart: Your last task was cut off (DeskPilot closed while it ran). It's back in the bar: press Enter to run it again, or clear it. The bar holds the task text."></td>
  </tr>
  <tr>
    <td><b>Connection lost?</b> The task pauses and retries by itself, with a countdown.</td>
    <td><b>DeskPilot closed mid-task?</b> The task is back in the bar next time.</td>
  </tr>
</table>

- **Network and API trouble.** A dropped connection, a timeout, a busy API (529), a server error or a rate limit doesn't end the task. It waits 2 s, then longer, up to 60 s, and tries the same step again, for about 4 minutes in all. Esc twice stops it at any time, even while it waits.
- **Nothing done twice.** If some actions already ran when the connection dropped, Claude is told which ones and gets a fresh screenshot before it continues.
- **Crash, restart or power cut.** The task that was running comes back in the bar at the next start. It waits for you to press Enter; it never starts by itself.
- **Errors are kept, not lost.** Unexpected errors go to `%APPDATA%\DeskPilot\deskpilot.log` (about 1 MB at most, keys and card numbers masked). Attach it when you report a bug.
- **One copy at a time.** Starting DeskPilot again while it runs just says so, so two copies never fight over the mouse.
- **Offline.** Instant commands keep working without a connection.

## Remembers what worked

<p align="center"><img src="assets/deskpilot-memory.png" width="620" alt="The DeskPilot transcript: 'Save the note to Sam as a PDF', then 'Using what worked for a similar task before.', Auto picks Sonnet 5.5, it presses Ctrl+P, clicks Microsoft Print to PDF, and replies 'Saved it as Thank you.pdf in Documents.'"></p>
<p align="center"><sub>The real DeskPilot window with scripted transcript lines (made by <code>scripts/make_assets.py</code>), not a recorded task.</sub></p>

When a task succeeds, DeskPilot keeps the steps it took on your PC: the keys it pressed and the buttons it clicked, never the text it typed. The next time you ask for something similar, Claude gets those steps as a hint and the transcript says so, so it spends fewer turns finding its way. It is only a hint: Claude still checks the screen, and every safety check still applies. Clearing History clears it, and `deskpilot --no-memory` turns it off.

## See what each task did

Every task leaves a run report: each model turn (which model, how long it thought, tokens) and each action (what it did, how long it took, whether it worked). `deskpilot inspect` prints the latest one with an estimated cost and what would make it faster; `deskpilot inspect --run 2` shows the one before.

<p align="center"><img src="assets/deskpilot-inspect.png" width="760" alt="deskpilot inspect in PowerShell: the task, models, total time 7.6 s with first action at 1.9 s, tokens and an estimated cost of about $0.0375, then each step with its time, the slowest action and advice"></p>
<p align="center"><sub>The real report format, filled in from a sample run (made by <code>scripts/make_assets.py</code>), not a recorded task.</sub></p>

Reports are kept in `%APPDATA%\DeskPilot\runs` (the last 50), with keys and card numbers masked and no screenshots. They never leave your computer.

## What leaves your computer

| What | Goes to | When |
|---|---|---|
| Screenshots of your primary monitor | Anthropic | Each step of a task, and once when you start typing (cache warm-up) |
| Your request and the active window's accessibility text | Anthropic | Each step |
| Anything | Anyone else | Never. No telemetry |

Screenshots stay in memory and are never written to disk. DeskPilot's own overlay is hidden from screenshots. History (`%APPDATA%\DeskPilot\history.jsonl`), run reports, task memory and the error log (`deskpilot.log` beside it, capped at about 1 MB) hold text only, with keys, access tokens and card numbers masked; task memory never holds what was typed. Requests use HTTPS through the official Anthropic SDK and always go to `api.anthropic.com`, even if an environment variable says otherwise. Your API key stays inside DeskPilot: it is not put in the environment, so apps DeskPilot opens don't inherit it.

## Safety

DeskPilot acts **as you**, with access to everything you're signed in to.

- **Esc twice** stops everything. Touching the mouse or keyboard pauses it.
- **Asks before what you can't undo**: sending, submitting, buying, deleting, changing settings. No answer within 30 seconds means no.
- **Checks on your PC, not only in Claude's instructions.** Even if Claude forgets to ask, or a web page or email tries to trick it, DeskPilot itself asks before:
  - clicking a button named Send, Buy, Pay, Place order, Submit, Post, Delete, Install, Run, Confirm, Allow, Withdraw or similar (also common German, Spanish, French, Italian, Dutch, Polish and Hindi words), with any kind of click: single, double, triple, drag or mouse-down/up;
  - pressing Enter where it runs a command (PowerShell, Command Prompt, Windows Terminal, the Run box) or sends a message (Teams, Slack, WhatsApp, Discord and other chat apps, or a field named like "Type a message"), including a line break inside typed text;
  - key combinations that send, run or delete: Ctrl+Enter, Alt+S, Shift+Delete, Win+R, Win+X, however they're written;
  - typing into a password field, or typing anything that looks like a card number, an API key or an access token (Anthropic, OpenAI, AWS, GitHub, Slack, Google).
- **An OK covers one action.** When you approve something, it covers that one action, the one you were shown, and only in the current task. It never unlocks anything else.
- **It never operates itself.** Clicks on DeskPilot's own window and typing into its own bar are refused, so a web page can't make Claude "answer for you" in the bar.
- **Never types passwords or card numbers.** On-screen text is treated as content, never as instructions.
- **Your key is encrypted.** A key entered in DeskPilot or the installer is stored with Windows DPAPI, readable only by your Windows account, and wiped from the installer's memory after use. Keys, tokens and card numbers are masked in History, run reports and the error log. Text DeskPilot pastes is kept out of clipboard history (Win+V) and the clipboard is put back afterwards.
- **Esc always gets through.** Holding a key is capped at 5 seconds and lets go the moment you press Esc twice.
- **Dry-run and Guide** let you see what it would do before it does anything.

<table>
  <tr>
    <td width="50%"><img src="assets/deskpilot-enter-check.png" alt="Allow this? Press Enter in powershell.exe (this runs the command), cancels in 29 s, with Cancel and Allow now buttons."></td>
    <td width="50%"><img src="assets/deskpilot-password-check.png" alt="Allow this? Type into a password field, cancels in 29 s, with Cancel and Allow now buttons."></td>
  </tr>
  <tr>
    <td><b>Enter that runs a command</b> in PowerShell, Command Prompt, Windows Terminal or the Run box asks first. So does Enter that sends a chat message.</td>
    <td><b>Password fields</b> always ask, even if you approved something else a moment ago.</td>
  </tr>
</table>
<p align="center"><sub>The real confirmation panel, with the exact wording of the local checks, shown by <code>scripts/make_assets.py</code>.</sub></p>

<p align="center">
  <img src="assets/deskpilot-safety.png" alt="A confirmation from the local safety check: Allow this? Click &quot;Place your order&quot;, cancels in 29 s, with Cancel and Allow now buttons." width="460">
  <br><sub>DeskPilot itself spotted a button named "Place your order" and asks, even if Claude didn't.</sub>
</p>

Mistakes and malicious web pages are still possible. For sensitive or unattended work, use a separate Windows account or a virtual machine. Report vulnerabilities privately; see [SECURITY.md](SECURITY.md).

## Compared

| | DeskPilot | OpenAI Skydive | Freefall |
|---|---|---|---|
| Open source | Yes, MIT | No | Yes, MIT |
| Platform | Windows 10/11 | macOS | macOS |
| Model | Claude Haiku 5.5, Sonnet 5.5 or Opus 5.5, picked per task | OpenAI | Any (bring your own) |
| Model switching | Automatic per task: Haiku, Sonnet or Opus, moves up when stuck | Not documented | Separate fast decision model; planner chosen by you |
| Price | Free; you pay your API usage | ChatGPT paid plans | Free; you pay your model usage |

As of December 2026.

## FAQ

**Do I need an API key?** Yes, an Anthropic one. Get it at [platform.claude.com](https://platform.claude.com/keys/api-keys). Instant commands work without one.

**What does it cost?** With Auto, a quick task on Haiku 5.5 costs a fraction of a cent, an everyday task on Sonnet 5.5 a few cents, and analysis or writing on Opus 5.5 somewhat more. Instant commands are free. The model, time and tokens of each task are shown when it finishes and kept in History.

**Where is my key stored?** Encrypted with Windows DPAPI in `%APPDATA%\DeskPilot\key.dat`; only your Windows account on this PC can read it. It is sent only to Anthropic and never written to logs. Older versions kept it in plain text in your user environment variables; `deskpilot doctor` tells you if a copy is still there and how to remove it.

**What happens when my internet drops?** The task pauses and retries by itself for about 4 minutes, then stops with a message. Press Esc twice to stop sooner. Instant commands keep working offline.

**Where are errors logged?** In `%APPDATA%\DeskPilot\deskpilot.log`. It holds no screenshots, and keys and card numbers are masked. Attach it when you report a bug.

**Can it click admin (UAC) prompts or the lock screen?** No. Windows blocks that by design.

**Some app's buttons aren't found by name.** Accessibility depends on the app. Most Windows apps and browsers expose it well; some games and custom-drawn apps don't, and then DeskPilot falls back to the screenshot.

**Something isn't working.** Run `deskpilot doctor`.

## Limits

- Windows only, primary monitor only.
- Auto picks models from the wording of your request with simple rules, not by reading the screen. If a task lands on too small a model it moves up by itself; to skip that, pin Opus 5.5 with **Fast**, **Fastest** or **Careful**.
- The local checks rely on names Windows reports. A web chat box with no accessible name, or a button whose name doesn't say what it does, can slip past them; Claude's own instructions to ask still apply there.
- Live mode (always-on voice and screen) and other model providers are not included.

## Contributing

Pull requests are welcome. Tests run offline with a fake API and post no real input. See [CONTRIBUTING.md](CONTRIBUTING.md).

```powershell
python -m pip install -e ".[dev]"
python -m pytest
python scripts/make_assets.py     # rebuild the README images
```

Releases are cut by pushing a version tag; GitHub Actions tests it and publishes the release. See [RELEASE.md](RELEASE.md) and [CHANGELOG.md](CHANGELOG.md).

## License

MIT. See [LICENSE](LICENSE).

Instant commands, the Dry-run and Guide modes, the element re-check, the timing log and the doctor command were inspired by [Freefall](https://github.com/walidboulanouar/freefall) (MIT). They were reimplemented here for Windows; no Freefall code is included.

Task memory was inspired by the experience memory in [Agent S](https://github.com/simular-ai/Agent-S) (Apache-2.0), and telling Claude when an action changed nothing by the "verify after action" design of [DSH Computer Use for Windows](https://github.com/Altairpaca/dsh-computer-use-windows) (MIT). Both were written from scratch here; no code from either is included.

Run reports (`deskpilot inspect`) and tag-driven releases were inspired by [ZeneraNeo](https://github.com/zenera-ai/ZeneraNeo) (MIT), whose runs leave an inspectable trajectory. No ZeneraNeo code is included.
