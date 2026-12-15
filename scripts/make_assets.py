"""Builds the README images in assets/.

    python scripts/make_assets.py

The hero, bar and confirmation images are real captures of DeskPilot's UI, shown over a mock
desktop this script draws full-screen first, so nothing from your own screen is captured.
The logo, states and modes images are drawn with Pillow. Clicks and typing: none.
"""
import ctypes
import os
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
OUT = os.path.join(ROOT, "assets")

from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageTk  # noqa: E402

from deskpilot.screen import Screen  # noqa: E402  (sets DPI awareness)

BLUE, ORANGE, GREEN, RED = (10, 132, 255), (255, 159, 10), (48, 209, 88), (255, 69, 58)
INK, INK2, INK3 = (29, 29, 31), (110, 110, 115), (174, 174, 178)
PAPER = (245, 245, 247)
FONTS = r"C:\Windows\Fonts"


def font(size, weight="Regular"):
    try:
        f = ImageFont.truetype(os.path.join(FONTS, "SegUIVar.ttf"), size)
        f.set_variation_by_name(weight)
        return f
    except Exception:
        name = {"Regular": "segoeui.ttf", "Semibold": "seguisb.ttf", "Bold": "segoeuib.ttf"}.get(weight, "segoeui.ttf")
        return ImageFont.truetype(os.path.join(FONTS, name), size)


def supersample(w, h, draw_fn, bg=(0, 0, 0, 0), s=3):
    im = Image.new("RGBA", (w * s, h * s), bg)
    draw_fn(ImageDraw.Draw(im), s)
    return im.resize((w, h), Image.LANCZOS)


# ------------------------------------------------------------------ drawn images
def icon(size):
    """The app icon: a blue rounded square with the 'working' ring and dot."""
    def d(dr, s):
        S = size * s
        dr.rounded_rectangle((0, 0, S - 1, S - 1), radius=int(S * 0.23), fill=BLUE)
        c, r = S / 2, S * 0.26
        dr.ellipse((c - r, c - r, c + r, c + r), outline="white", width=max(1, int(S * 0.055)))
        r2 = S * 0.13
        dr.ellipse((c - r2, c - r2, c + r2, c + r2), fill="white")
    return supersample(size, size, d)


def logo(dark):
    w, h = 640, 160
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    im.alpha_composite(icon(112), (16, 24))
    ImageDraw.Draw(im).text((152, 80), "DeskPilot", font=font(84, "Semibold"), anchor="lm",
                            fill=PAPER if dark else INK)
    im.save(os.path.join(OUT, f"deskpilot-logo-{'dark' if dark else 'light'}.png"))


def states():
    labels = [("Idle", "Ready for a request"), ("Working", "In control, outline on"),
              ("Paused", "You touched the mouse"), ("Done", "Finished, with timings")]
    W, H, cw = 1200, 300, 270
    def d(dr, s):
        dr.rounded_rectangle((0, 0, W * s - 1, H * s - 1), radius=28 * s, fill=(28, 28, 30))
        for i, (name, sub) in enumerate(labels):
            cx, cy = (60 + i * (cw + 20) + cw / 2) * s, 110 * s
            if name == "Idle":
                r = 22 * s; dr.ellipse((cx - r, cy - r, cx + r, cy + r), outline=(110, 110, 115), width=4 * s)
            elif name == "Working":
                r = 30 * s; dr.ellipse((cx - r, cy - r, cx + r, cy + r), outline=BLUE, width=3 * s)
                r = 19 * s; dr.ellipse((cx - r, cy - r, cx + r, cy + r), fill=BLUE)
            elif name == "Paused":
                r = 26 * s; dr.ellipse((cx - r, cy - r, cx + r, cy + r), fill=ORANGE)
                for dx in (-8, 4):
                    dr.rounded_rectangle((cx + dx * s, cy - 11 * s, cx + (dx + 5) * s, cy + 11 * s), radius=2 * s, fill=INK)
            else:
                r = 26 * s; dr.ellipse((cx - r, cy - r, cx + r, cy + r), fill=GREEN)
                dr.line((cx - 11 * s, cy, cx - 3 * s, cy + 8 * s, cx + 12 * s, cy - 8 * s), fill="white", width=5 * s, joint="curve")
            dr.text((cx, 190 * s), name, font=font(30 * s, "Semibold"), fill=PAPER, anchor="mm")
            dr.text((cx, 230 * s), sub, font=font(20 * s), fill=(161, 161, 166), anchor="mm")
    supersample(W, H, d).save(os.path.join(OUT, "deskpilot-states.png"))


def modes():
    cards = [("Drive", "Acts with your mouse and keyboard, like a person. Touch the mouse to take over.", BLUE),
             ("Dry-run", "Shows where it would click and type. Acts on nothing.", (142, 142, 147)),
             ("Guide", "Explains and points things out on screen. Never clicks.", ORANGE)]
    W, H, cw = 1200, 330, 360
    def d(dr, s):
        for i, (name, text, col) in enumerate(cards):
            x0 = (30 + i * (cw + 30)) * s
            dr.rounded_rectangle((x0, 20 * s, x0 + cw * s, (H - 20) * s), radius=26 * s, fill=PAPER,
                                 outline=(229, 229, 234), width=2 * s)
            dr.rounded_rectangle((x0 + 30 * s, 50 * s, x0 + 30 * s + 64 * s, 50 * s + 30 * s), radius=15 * s, fill=col)
            dr.text((x0 + 30 * s, 120 * s), name, font=font(36 * s, "Semibold"), fill=INK, anchor="ls")
            words, line, y = text.split(), "", 168
            for wd in words:
                trial = (line + " " + wd).strip()
                if dr.textlength(trial, font=font(21 * s)) > (cw - 60) * s:
                    dr.text((x0 + 30 * s, y * s), line, font=font(21 * s), fill=INK2, anchor="ls"); line, y = wd, y + 30
                else:
                    line = trial
            dr.text((x0 + 30 * s, y * s), line, font=font(21 * s), fill=INK2, anchor="ls")
        dr.text((W / 2 * s, (H - 4) * s), "", font=font(10 * s))
    supersample(W, H, d).save(os.path.join(OUT, "deskpilot-modes.png"))


# ------------------------------------------------------------------ mock desktop
def mock_desktop(w, h):
    """A calm wallpaper with a Notepad-style window, all drawn here."""
    im = Image.new("RGB", (w, h), (200, 206, 214))
    dr = ImageDraw.Draw(im)
    # soft shapes on the wallpaper so the frosted glass has something to blur
    for (cx, cy, r, col) in ((w * 0.18, h * 0.85, 330, (122, 162, 214)), (w * 0.86, h * 0.78, 300, (232, 196, 150)),
                             (w * 0.78, h * 0.16, 240, (150, 196, 180))):
        dr.ellipse((cx - r, cy - r, cx + r, cy + r), fill=col)
    im = im.filter(ImageFilter.GaussianBlur(90))
    win = (w // 2 - 520, 110, w // 2 + 520, h - 190)
    shadow = Image.new("L", (w, h), 0)
    ImageDraw.Draw(shadow).rounded_rectangle((win[0], win[1] + 18, win[2], win[3] + 18), radius=12, fill=90)
    im.paste((40, 40, 50), (0, 0), shadow.filter(ImageFilter.GaussianBlur(28)))
    dr = ImageDraw.Draw(im)
    dr.rounded_rectangle(win, radius=12, fill=(255, 255, 255), outline=(214, 214, 220))
    x0, y0, x1 = win[0], win[1], win[2]
    dr.text((x0 + 22, y0 + 24), "Thank you.txt  —  Notepad", font=font(18), fill=INK, anchor="lm")
    cy, bx = y0 + 24, x1 - 120                               # minimise, maximise, close
    dr.line((bx - 7, cy, bx + 7, cy), fill=INK2, width=1)
    dr.rectangle((bx + 39, cy - 7, bx + 53, cy + 7), outline=INK2, width=1)
    dr.line((bx + 85, cy - 7, bx + 99, cy + 7), fill=INK2, width=1)
    dr.line((bx + 85, cy + 7, bx + 99, cy - 7), fill=INK2, width=1)
    dr.text((x0 + 22, y0 + 66), "File      Edit      View", font=font(17), fill=INK, anchor="lm")
    save = (x1 - 130, y0 + 50, x1 - 24, y0 + 84)
    dr.rounded_rectangle(save, radius=7, fill=(243, 243, 245), outline=(214, 214, 220))
    dr.text(((save[0] + save[2]) / 2, (save[1] + save[3]) / 2), "Save", font=font(16), fill=INK, anchor="mm")
    dr.line((x0, y0 + 96, x1, y0 + 96), fill=(229, 229, 234), width=1)
    body = ["Hi Sam,", "", "Thank you so much for helping with the move on Saturday.",
            "I couldn't have done it without you, and the pizza is on me next time.", "", "See you soon,", "Alex"]
    for i, line in enumerate(body):
        dr.text((x0 + 34, y0 + 140 + i * 34), line, font=font(21), fill=INK, anchor="lm")
    return im, ((save[0] + save[2]) // 2, (save[1] + save[3]) // 2)


def capture(box, name):
    import mss
    with (mss.MSS() if hasattr(mss, "MSS") else mss.mss()) as sc:
        g = sc.grab(box)
    Image.frombytes("RGB", g.size, g.rgb).save(os.path.join(OUT, name))


def ui_shots():
    import tkinter as tk
    from deskpilot.ui import UI, _hwnd, W as BW, BAR_H, CARD_H, GAP, BOTTOM

    class Speaker: enabled = True
    class Agent:
        busy = drafting = False; mode, tier, speaker = "Drive", "Fast", Speaker()
        def prewarm(self, text=''): pass
        def stop(self): pass
        def resume(self): pass

    screen = Screen()
    m = screen.mon
    ui = UI(screen)
    ui.agent = Agent(); ui.sync_from_agent()
    desk, save_xy = mock_desktop(m["width"], m["height"])
    back = tk.Toplevel(ui.root)
    back.overrideredirect(True)
    back.geometry(f"{m['width']}x{m['height']}+{m['left']}+{m['top']}")
    back.attributes("-topmost", True)
    cv = tk.Canvas(back, highlightthickness=0, bd=0); cv.pack(fill="both", expand=True)
    photo = ImageTk.PhotoImage(desk, master=ui.root)
    cv.create_image(0, 0, anchor="nw", image=photo)
    back.update()
    for wdg in (ui.overlay, ui.card, ui.pill):              # panels above the mock desktop
        wdg.attributes("-topmost", False); wdg.attributes("-topmost", True); wdg.lift()
    ctypes.windll.user32.SetWindowDisplayAffinity(_hwnd(ui.overlay), 0)   # let the overlay be captured here

    def settle(t=1.2):
        end = time.monotonic() + t
        while time.monotonic() < end:
            ui.root.update(); time.sleep(0.02)

    ui.log("you", "Write a thank-you note to Sam in Notepad and save it")
    ui.log("action", "  click element 4  ·  Notepad")
    ui.log("action", '  type "Hi Sam, Thank you so much for helping…"')
    ui.log("claude", "Wrote the note. Saving it now.")
    ui.working()
    settle(0.3)
    ui.note_var.set("Working…  ·  first action 1.4 s")
    c = ui.canvas
    x, y = save_xy[0] - m["left"], save_xy[1] - m["top"]
    c.create_oval(x - 16, y - 16, x + 16, y + 16, outline="#0a84ff", width=3, tags="shot")
    c.create_oval(x - 4, y - 4, x + 4, y + 4, fill="#0a84ff", outline="white", width=2, tags="shot")
    ui._pill(x + 18, y + 14, "Save", tag="shot", size=10)
    settle()

    cx = m["left"] + m["width"] // 2
    top = m["top"] + 70
    bottom = m["top"] + m["height"] - BOTTOM + 34
    capture({"left": cx - 640, "top": top, "width": 1280, "height": bottom - top}, "deskpilot-hero.png")
    by = m["top"] + m["height"] - BOTTOM - BAR_H
    capture({"left": cx - BW // 2 - 24, "top": by - 24, "width": BW + 48, "height": BAR_H + 48}, "deskpilot-bar.png")

    # Auto model switching: the transcript lines are the ones the agent writes (Agent._set_level)
    c.delete("shot")
    ui.clear_log()
    ui.log("you", "Switch to Notepad")
    ui.log("model", "◆ Auto: Haiku 5.5  ·  quick UI task")
    ui.log("you", "Proofread the note and rewrite it to sound warmer")
    ui.log("model", "◆ Auto: Opus 5.5  ·  needs thinking (\"proofread\")")
    ui.log("claude", "Rewrote the note in a warmer tone and fixed one typo.")
    ui.working()
    settle(0.3)
    ui.note_var.set("Opus 5.5  ·  rewriting the note")
    settle()
    capture({"left": cx - 640, "top": top, "width": 1280, "height": bottom - top}, "deskpilot-auto.png")

    # Card + bar only (smaller, easier to read in the README)
    panel = {"left": cx - 420, "top": bottom - (CARD_H + GAP + BAR_H + 64), "width": 840,
             "height": CARD_H + GAP + BAR_H + 64}

    # Riding out a dropped connection: the lines and countdown Agent._turn_resilient writes
    ui.clear_log()
    ui.log("you", "Fill in the delivery form with my home address")
    ui.log("model", "◆ Auto: Sonnet 5.5  ·  everyday task")
    ui.log("action", "  type into element 4  ·  Street")
    ui.log("system", "Connection lost; the task is paused and will carry on by itself.")
    ui.working()
    settle(0.3)
    ui.note_var.set("Connection lost. Retrying in 12 s  ·  Esc twice to stop")
    settle()
    capture(panel, "deskpilot-reconnect.png")

    # A task cut off by a crash or restart, back in the bar (ui.offer_retry)
    ui.clear_log(); ui._set_state("idle", "")
    ui.offer_retry("Write a thank-you note to Sam and save it")
    settle()
    capture(panel, "deskpilot-resume.png")
    ui.entry.delete(0, "end")

    def confirm_shot(text, name):
        before = set(ui.root.winfo_children())
        ui._confirm(text, 30, lambda ok: None)
        settle()
        capture({"left": cx - 300, "top": m["top"] + 40, "width": 600, "height": 180}, name)
        for w in set(ui.root.winfo_children()) - before:
            w.destroy()

    ui.clear_log(); ui.idle("")
    confirm_shot("Send the email to Sam", "deskpilot-confirm.png")
    confirm_shot('Click "Place your order"', "deskpilot-safety.png")   # the local check (Agent._gate_click)
    ui.root.destroy()


if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    logo(False); logo(True)
    states(); modes()
    ui_shots()
    for f in sorted(os.listdir(OUT)):
        print(f, Image.open(os.path.join(OUT, f)).size)
