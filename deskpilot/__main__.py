"""Run with:  python -m deskpilot   [--effort low|medium|high|xhigh]"""
import argparse

from .screen import Screen      # imported first: sets DPI awareness
from .agent import Agent
from .guard import Guard
from .ui import UI


def main():
    p = argparse.ArgumentParser(prog="deskpilot")
    p.add_argument("--effort", default="medium", choices=["low", "medium", "high", "xhigh", "max"],
                   help="how hard Claude thinks per step: lower is faster")
    p.add_argument("--mouse-speed", type=float, default=0.25, help="seconds per mouse move (0 = instant)")
    args = p.parse_args()

    screen = Screen(mouse_speed=args.mouse_speed)
    ui = UI(screen)

    def on_user_input(kind):
        if not ui.user_is_on_bar():
            agent.pause(kind)

    guard = Guard(on_stop=lambda: agent.stop(), on_user_input=on_user_input)
    agent = Agent(ui, guard, screen, effort=args.effort)
    ui.agent = agent
    ui.log("system", f"Ready. Screen {screen.width}x{screen.height}, Claude sees {screen.sw}x{screen.sh}. "
                     "Type what you want done, or press 🎤 to talk.")
    guard.start()
    try:
        ui.run()
    finally:
        guard.stop()


if __name__ == "__main__":
    main()
