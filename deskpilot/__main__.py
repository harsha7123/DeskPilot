"""Run with:  deskpilot   (or  python -m deskpilot)   [--tier Fast|Fastest|Careful]
Also:  deskpilot doctor   (check the setup)   ·   deskpilot inspect [--run N]   (report of the last task)"""
import argparse
import threading

from .screen import Screen      # imported first: sets DPI awareness
from . import crashlog, history, keys
from .agent import Agent, MODES, TIERS
from .guard import Guard
from .ui import UI

HOTKEY = "<ctrl>+<alt>+<space>"


def main():
    p = argparse.ArgumentParser(prog="deskpilot")
    p.add_argument("command", nargs="?", choices=["doctor", "inspect"],
                   help="doctor: check the setup and exit; inspect: step-by-step report of the last task")
    p.add_argument("--run", type=int, default=1, help="with inspect: which run to show (1 = latest)")
    p.add_argument("--tier", default="Auto", choices=list(TIERS),
                   help="Auto (default: Haiku, Sonnet or Opus per task), or pin Opus 5.5: "
                        "Fast, Fastest (fast mode, 2x price) or Careful (thinks more)")
    p.add_argument("--mode", default="Drive", choices=list(MODES),
                   help="Drive (acts), Dry-run (shows, doesn't act) or Guide (explains and points)")
    p.add_argument("--mouse-speed", type=float, default=0.1, help="seconds per mouse move (0 = instant)")
    p.add_argument("--quiet", action="store_true", help="don't speak replies aloud")
    p.add_argument("--no-memory", action="store_true",
                   help="don't remember how tasks went or offer that to Claude as a hint")
    args = p.parse_args()
    if args.command == "doctor":
        from .doctor import run
        raise SystemExit(run())
    if args.command == "inspect":
        import sys
        from .runs import inspect
        if hasattr(sys.stdout, "reconfigure"):
            sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        raise SystemExit(inspect(args.run))

    if crashlog.already_running():
        import ctypes
        ctypes.windll.user32.MessageBoxW(None, "DeskPilot is already running.\n\nPress Ctrl+Alt+Space to open it.",
                                         "DeskPilot", 0x40)
        raise SystemExit(0)

    have_key = keys.load()          # also finds a key saved after this terminal was opened

    screen = Screen(mouse_speed=args.mouse_speed)
    ui = UI(screen, tier=args.tier, tiers=tuple(TIERS))
    crashlog.install(ui.root)

    def on_user_input(kind):
        if not ui.user_is_on_bar():
            agent.pause(kind)

    guard = Guard(on_stop=lambda: agent.stop(), on_user_input=on_user_input)
    guard.summon_hotkey(HOTKEY, lambda: ui._call(ui.focus))
    agent = Agent(ui, guard, screen, tier=args.tier)
    agent.mode = args.mode
    agent.speaker.enabled = not args.quiet
    agent.use_memory = not args.no_memory
    ui.agent = agent
    ui.sync_from_agent()
    if not have_key:
        ui.root.after(300, ui.ask_key)
    cut_off = history.interrupted()
    if cut_off:
        ui.offer_retry(cut_off)
    # Load the Anthropic SDK while the user starts typing, not before the bar appears.
    threading.Thread(target=lambda: __import__("anthropic"), daemon=True).start()
    guard.start()
    try:
        ui.run()
    finally:
        guard.stop()


if __name__ == "__main__":
    main()
