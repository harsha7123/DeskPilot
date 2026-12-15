"""Run with:  deskpilot   (or  python -m deskpilot)   [--tier Fast|Fastest|Careful]"""
import argparse

from .screen import Screen      # imported first: sets DPI awareness
from . import keys
from .agent import Agent, TIERS
from .guard import Guard
from .ui import UI

HOTKEY = "<ctrl>+<alt>+<space>"


def main():
    p = argparse.ArgumentParser(prog="deskpilot")
    p.add_argument("--tier", default="Fast", choices=list(TIERS),
                   help="Fast (default), Fastest (fast mode, 2x price) or Careful (thinks more)")
    p.add_argument("--mouse-speed", type=float, default=0.1, help="seconds per mouse move (0 = instant)")
    args = p.parse_args()

    have_key = keys.load()          # also finds a key saved after this terminal was opened

    screen = Screen(mouse_speed=args.mouse_speed)
    ui = UI(screen, tier=args.tier, tiers=tuple(TIERS))

    def on_user_input(kind):
        if not ui.user_is_on_bar():
            agent.pause(kind)

    guard = Guard(on_stop=lambda: agent.stop(), on_user_input=on_user_input)
    guard.summon_hotkey(HOTKEY, lambda: ui._call(ui.focus))
    agent = Agent(ui, guard, screen, tier=args.tier)
    ui.agent = agent
    if not have_key:
        ui.root.after(300, ui.ask_key)
    guard.start()
    try:
        ui.run()
    finally:
        guard.stop()


if __name__ == "__main__":
    main()
