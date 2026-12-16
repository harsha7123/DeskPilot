"""Builds the README images in assets/.

    python scripts/make_assets.py

The hero, bar and confirmation images and the demo GIF are real captures of DeskPilot's UI, shown over a mock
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
NOTE = ["Hi Sam,", "", "Thank you so much for helping with the move on Saturday.",
        "I couldn't have done it without you, and the pizza is on me next time.", "", "See you soon,", "Alex"]


def mock_desktop(w, h, body=None, title="Thank you.txt  —  Notepad", caret=False):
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
    dr.text((x0 + 22, y0 + 24), title, font=font(18), fill=INK, anchor="lm")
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
    body = NOTE if body is None else body
    for i, line in enumerate(body):
        dr.text((x0 + 34, y0 + 140 + i * 34), line, font=font(21), fill=INK, anchor="lm")
    if caret:
        i = max(0, len(body) - 1)
        cx = x0 + 34 + (dr.textlength(body[-1], font=font(21)) if body else 0) + 2
        dr.line((cx, y0 + 140 + i * 34 - 13, cx, y0 + 140 + i * 34 + 13), fill=INK, width=2)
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

    def confirm_shot(text, name, height=180):
        before = set(ui.root.winfo_children())
        ui._confirm(text, 30, lambda ok: None)
        settle()
        capture({"left": cx - 300, "top": m["top"] + 40, "width": 600, "height": height}, name)
        for w in set(ui.root.winfo_children()) - before:
            w.destroy()

    ui.clear_log(); ui.idle("")
    confirm_shot("Send the email to Sam", "deskpilot-confirm.png")
    confirm_shot('Click "Place your order"', "deskpilot-safety.png")   # the local check (Agent._gate_click)
    # 0.8.0 checks, with the exact wording of Agent._gate_enter / _gate_actions (safety.enter_risk)
    confirm_shot("Press Enter in powershell.exe (this runs the command)", "deskpilot-enter-check.png", 210)
    confirm_shot("Type into a password field", "deskpilot-password-check.png")

    # Task memory: the line Agent._loop logs when memory.hint() finds a similar earlier task
    ui.log("you", "Save the note to Sam as a PDF")
    ui.log("system", "Using what worked for a similar task before.")
    ui.log("model", "◆ Auto: Sonnet 5.5  ·  everyday task")
    ui.log("action", "  key ctrl+p")
    ui.log("action", "  click element 6  ·  Microsoft Print to PDF")
    ui.log("claude", "Saved it as Thank you.pdf in Documents.")
    ui.idle("Sonnet 5.5 · 6.8s · first action 1.1s")
    settle()
    capture(panel, "deskpilot-memory.png")
    ui.clear_log(); ui.idle("")
    demo_gif(ui, cv, m, settle, panel_box={"left": cx - 640, "top": top, "width": 1280, "height": bottom - top})
    ui.root.destroy()


def demo_gif(ui, cv, m, settle, panel_box, width=760):
    """assets/deskpilot-demo.gif: the real UI, stepped through one task over the drawn desktop.
    Scripted (no model call, no real input): each step shows what the app displays at that point."""
    import mss
    frames = []
    sc = mss.MSS() if hasattr(mss, "MSS") else mss.mss()
    photos = []

    def desk(**kw):
        im, save_xy = mock_desktop(m["width"], m["height"], **kw)
        ph = ImageTk.PhotoImage(im, master=ui.root)
        photos.append(ph)
        cv.delete("all")                                   # the back window holds only the desktop
        cv.create_image(0, 0, anchor="nw", image=ph)
        return save_xy

    def snap(ms, t=0.15):
        settle(t)
        g = sc.grab(panel_box)
        im = Image.frombytes("RGB", g.size, g.rgb)
        im = im.resize((width, round(im.height * width / im.width)), Image.LANCZOS)
        frames.append((im, ms))

    def ring(xy, label):
        c = ui.canvas
        x, y = xy[0] - m["left"], xy[1] - m["top"]
        c.create_oval(x - 16, y - 16, x + 16, y + 16, outline="#0a84ff", width=3, tags="demo")
        c.create_oval(x - 4, y - 4, x + 4, y + 4, fill="#0a84ff", outline="white", width=2, tags="demo")
        ui._pill(x + 18, y + 14, label, tag="demo", size=10)

    def unring():
        ui.canvas.delete("demo")

    win_x0, win_y0 = m["left"] + m["width"] // 2 - 520, m["top"] + 110

    ui.clear_log(); ui._set_state("idle", ""); ui._show_card(False)
    ui.entry.delete(0, "end"); ui._ph = False
    desk(body=[], title="Untitled  —  Notepad", caret=True)
    snap(900, 0.6)

    request = "Write a thank-you note to Sam in Notepad and save it"
    words = request.split(" ")
    for i in range(1, len(words) + 1):                       # typing in the bar, a word at a time
        ui.entry.delete(0, "end"); ui.entry.insert(0, " ".join(words[:i])); ui.entry.xview("end")
        snap(140 if i < len(words) else 700, 0.05)

    ui.entry.delete(0, "end")                                # Enter
    ui.log("you", request)
    ui.log("model", "◆ Auto: Opus 5.5  ·  writing for you")
    ui.working(); settle(0.2)
    ui.note_var.set("Opus 5.5  ·  starting")
    snap(1100)

    body_xy = (win_x0 + 300, win_y0 + 180)
    ui.log("action", "  click element 4  ·  Text editor")
    ring(body_xy, "Text editor")
    ui.note_var.set("Clicking the page")
    snap(900)
    unring()

    ui.log("action", '  type "Hi Sam, Thank you so much for helping…"')
    ui.note_var.set("Writing the note")
    for n in range(1, len(NOTE) + 1):                        # the note appears line by line
        lines = NOTE[:n]
        if lines[-1] == "" and n < len(NOTE):
            continue
        desk(body=lines, title="*Untitled  —  Notepad", caret=True)
        snap(380, 0.05)

    save_xy = desk(body=NOTE, title="*Untitled  —  Notepad")
    ui.log("claude", "Wrote the note. Saving it now.")
    ui.log("action", "  click element 9  ·  Save")
    ui.log("action", '  type "Thank you.txt"  ·  key Return')
    ring(save_xy, "Save")
    ui.note_var.set("Saving as Thank you.txt")
    snap(1100)
    unring()

    desk(body=NOTE, title="Thank you.txt  —  Notepad")
    ui.log("claude", "Saved the note as Thank you.txt.")
    ui._set_state("done", "Opus 5.5  ·  done")
    snap(3200)

    sc.close()
    pal = frames[0][0].quantize(colors=160, method=Image.Quantize.MEDIANCUT)
    imgs = [f.quantize(palette=pal, dither=Image.Dither.NONE) for f, _ in frames]
    path = os.path.join(OUT, "deskpilot-demo.gif")
    imgs[0].save(path, save_all=True, append_images=imgs[1:], duration=[d for _, d in frames],
                 loop=0, optimize=True, disposal=1)
    print("demo gif:", len(frames), "frames,", round(os.path.getsize(path) / 1024), "KB")


def inspect_shot():
    """`deskpilot inspect` in a terminal window. The report text comes from runs.report() on a sample run."""
    from deskpilot import runs
    run = {"task": "Write a thank-you note to Sam in Notepad and save it", "at": "2026-12-16 18:42:07",
           "mode": "Drive", "tier": "Auto", "models_used": ["Opus 5.5"], "seconds": 7.6, "first_action_s": 1.9,
           "model_s": 4.0, "actions_s": 2.9, "turns": 3, "tokens": {"in": 3520, "cached": 27900, "out": 612},
           "cost_usd": 0.0375, "result": "Saved the note as Thank you.txt in Documents.",
           "steps": [{"kind": "turn", "t": 0.0, "model": "Opus 5.5", "s": 1.8, "out": 402},
                     {"kind": "tool", "t": 1.9, "name": "click_element", "detail": "[Text editor] #3", "ms": 180,
                      "ok": True},
                     {"kind": "tool", "t": 2.1, "name": "type", "detail": '"Hi Sam, Thank you so much for helping…"',
                      "ms": 2410, "ok": True},
                     {"kind": "turn", "t": 4.6, "model": "Opus 5.5", "s": 0.9, "out": 120},
                     {"kind": "tool", "t": 5.5, "name": "key", "detail": '"ctrl+s"', "ms": 90, "ok": True},
                     {"kind": "tool", "t": 5.7, "name": "type", "detail": '"Thank you"', "ms": 140, "ok": True},
                     {"kind": "tool", "t": 5.9, "name": "key", "detail": '"Return"', "ms": 60, "ok": True},
                     {"kind": "turn", "t": 6.2, "model": "Opus 5.5", "s": 1.3, "out": 90}]}
    lines = ["PS C:\\Users\\you> deskpilot inspect", ""] + runs.report(run).split("\n")
    lh, pad, top = 24, 28, 46
    w = 1000
    h = top + pad + lh * len(lines) + pad

    def d(dr, k):
        dr.rounded_rectangle((0, 0, w * k - 1, h * k - 1), radius=12 * k, fill=(12, 12, 14),
                             outline=(58, 58, 64), width=k)
        dr.text((18 * k, 23 * k), "Windows PowerShell", font=font(15 * k), fill=(200, 200, 205), anchor="lm")
        f = ImageFont.truetype("C:/Windows/Fonts/consola.ttf", 17 * k)
        sym = ImageFont.truetype("C:/Windows/Fonts/seguisym.ttf", 15 * k)   # ✓ ✗ ◆, which Consolas lacks
        cell = f.getlength("M")

        def put(x, y, line, col):
            for ch in line:                         # one monospace cell per character, symbols from Segoe
                if ch in "✓✗◆":
                    c = (48, 209, 88) if ch == "✓" else (255, 105, 97) if ch == "✗" else (100, 170, 255)
                    dr.text((x + cell / 2, y), ch, font=sym, fill=c, anchor="mm")
                else:
                    dr.text((x, y), ch, font=f, fill=col, anchor="lm")
                x += cell
        for i, line in enumerate(lines):
            col = (125, 200, 255) if i == 0 else (235, 235, 238)
            if line.startswith(("Steps", "What would help", "Slowest")):
                col = (255, 214, 10) if line.startswith("What") else (235, 235, 238)
            if "✗" in line:
                col = (255, 105, 97)
            put(pad * k, (top + pad + i * lh) * k, line, col)
    supersample(w, h, d, bg=(0, 0, 0, 0)).save(os.path.join(OUT, "deskpilot-inspect.png"))


if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    logo(False); logo(True)
    states(); modes()
    ui_shots()
    inspect_shot()
    for f in sorted(os.listdir(OUT)):
        print(f, Image.open(os.path.join(OUT, f)).size)
