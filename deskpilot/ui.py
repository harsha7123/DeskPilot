"""Tk UI: a floating command bar plus a click-through overlay for drawings.

All methods may be called from the agent thread; they hop onto the Tk thread via a queue.
"""
import ctypes
import queue
import threading
import tkinter as tk
from tkinter import ttk

TRANSPARENT = "#010203"
ACCENT = "#ff5a36"
BG, FG, MUTED = "#16181d", "#eceff4", "#9aa3b2"

GWL_EXSTYLE, WS_EX_LAYERED, WS_EX_TRANSPARENT, WS_EX_TOOLWINDOW = -20, 0x80000, 0x20, 0x80
WDA_EXCLUDEFROMCAPTURE = 0x11
_u32 = ctypes.windll.user32


def _hwnd(win) -> int:
    return _u32.GetAncestor(win.winfo_id(), 2)  # GA_ROOT


class UI:
    def __init__(self, screen):
        self.screen = screen
        self.agent = None
        self.q: queue.Queue = queue.Queue()
        self.root = tk.Tk()
        self.root.title("DeskPilot")
        self.root.withdraw()
        self._build_overlay()
        self._build_bar()
        self.root.after(30, self._pump)

    # ---------------------------------------------------------------- overlay
    def _build_overlay(self):
        m = self.screen.mon
        o = tk.Toplevel(self.root)
        o.overrideredirect(True)
        o.geometry(f"{m['width']}x{m['height']}+{m['left']}+{m['top']}")
        o.configure(bg=TRANSPARENT)
        o.attributes("-topmost", True)
        o.attributes("-transparentcolor", TRANSPARENT)
        self.canvas = tk.Canvas(o, bg=TRANSPARENT, highlightthickness=0)
        self.canvas.pack(fill="both", expand=True)
        o.update_idletasks()
        h = _hwnd(o)
        style = _u32.GetWindowLongW(h, GWL_EXSTYLE)
        _u32.SetWindowLongW(h, GWL_EXSTYLE, style | WS_EX_LAYERED | WS_EX_TRANSPARENT | WS_EX_TOOLWINDOW)
        _u32.SetWindowDisplayAffinity(h, WDA_EXCLUDEFROMCAPTURE)  # Claude's screenshots skip the drawings
        self.overlay = o

    def _draw_later_clear(self, tag, ms):
        self.root.after(ms, lambda: self.canvas.delete(tag))

    def _flash(self, xy):
        m = self.screen.mon
        x, y = xy[0] - m["left"], xy[1] - m["top"]
        tag = f"f{id(xy)}"
        for i, r in enumerate((10, 18, 26)):
            self.root.after(i * 70, lambda r=r: self.canvas.create_oval(
                x - r, y - r, x + r, y + r, outline=ACCENT, width=3, tags=tag))
        self._draw_later_clear(tag, 700)

    def _annotate(self, a, screen):
        c, tag = self.canvas, "note"
        m = screen.mon
        def real(xy):
            rx, ry = screen.to_real(xy)
            return rx - m["left"], ry - m["top"]
        shape, text = a.get("shape"), a.get("text")
        tx = ty = None
        if shape == "box" and a.get("region"):
            x0, y0 = real(a["region"][:2]); x1, y1 = real(a["region"][2:])
            c.create_rectangle(x0, y0, x1, y1, outline=ACCENT, width=4, tags=tag)
            tx, ty = x0, y1 + 8
        elif a.get("coordinate"):
            x, y = real(a["coordinate"])
            if shape == "circle":
                c.create_oval(x - 38, y - 38, x + 38, y + 38, outline=ACCENT, width=5, tags=tag)
                tx, ty = x + 44, y - 12
            elif shape == "arrow":
                c.create_line(x - 110, y - 110, x - 8, y - 8, fill=ACCENT, width=6, arrow="last",
                              arrowshape=(22, 26, 9), tags=tag)
                tx, ty = x - 120, y - 140
            else:
                tx, ty = x, y
        if text and tx is not None:
            t = c.create_text(tx, ty, text=text, anchor="nw", fill="white",
                              font=("Segoe UI", 16, "bold"), tags=tag)
            bx = c.bbox(t)
            c.tag_lower(c.create_rectangle(bx[0] - 8, bx[1] - 4, bx[2] + 8, bx[3] + 4,
                                           fill=ACCENT, outline="", tags=tag), t)
        self._draw_later_clear(tag, 9000)

    # ---------------------------------------------------------------- command bar
    def _build_bar(self):
        b = tk.Toplevel(self.root, bg=BG)
        b.title("DeskPilot")
        b.overrideredirect(True)
        b.attributes("-topmost", True)
        b.attributes("-alpha", 0.96)
        w, h = 720, 290
        m = self.screen.mon
        b.geometry(f"{w}x{h}+{m['left'] + m['width'] - w - 24}+{m['top'] + m['height'] - h - 72}")
        self.bar = b

        top = tk.Frame(b, bg=BG); top.pack(fill="x", padx=12, pady=(10, 4))
        title = tk.Label(top, text="● DeskPilot", fg=ACCENT, bg=BG, font=("Segoe UI", 11, "bold"))
        title.pack(side="left")
        for wdg in (top, title):  # drag the bar around
            wdg.bind("<ButtonPress-1>", self._drag_start)
            wdg.bind("<B1-Motion>", self._drag_move)
        tk.Button(top, text="✕", command=self.quit, bg=BG, fg=MUTED, bd=0,
                  activebackground=BG, font=("Segoe UI", 11)).pack(side="right")
        tk.Button(top, text="New chat", command=lambda: self.agent.new_chat(), bg=BG, fg=MUTED, bd=0,
                  activebackground=BG, font=("Segoe UI", 9)).pack(side="right", padx=6)
        self.status_var = tk.StringVar(value="Ready")
        tk.Label(top, textvariable=self.status_var, fg=MUTED, bg=BG, font=("Segoe UI", 9),
                 anchor="w").pack(side="left", padx=10, fill="x", expand=True)

        self.logbox = tk.Text(b, height=8, bg="#0f1115", fg=FG, bd=0, wrap="word",
                              font=("Segoe UI", 10), padx=8, pady=6, state="disabled")
        self.logbox.pack(fill="both", expand=True, padx=12)
        for t, col in (("you", "#8ab4ff"), ("claude", FG), ("system", MUTED), ("error", "#ff6b6b"),
                       ("action", "#6b7280")):
            self.logbox.tag_configure(t, foreground=col)

        row = tk.Frame(b, bg=BG); row.pack(fill="x", padx=12, pady=8)
        self.entry = tk.Entry(row, bg="#0f1115", fg=FG, insertbackground=FG, bd=0, font=("Segoe UI", 12))
        self.entry.pack(side="left", fill="x", expand=True, ipady=7, padx=(0, 6))
        self.entry.bind("<Return>", lambda e: self._send())
        btn = dict(bd=0, font=("Segoe UI", 10, "bold"), padx=10, pady=5, cursor="hand2")
        tk.Button(row, text="🎤", command=self._dictate, bg="#2a2f3a", fg=FG, **btn).pack(side="left", padx=2)
        tk.Button(row, text="Go", command=self._send, bg=ACCENT, fg="white", **btn).pack(side="left", padx=2)
        self.resume_btn = tk.Button(row, text="Resume", command=lambda: self.agent.resume(),
                                    bg="#2f7d4f", fg="white", **btn)
        tk.Button(row, text="Stop", command=lambda: self.agent.stop(), bg="#3a2a2a", fg="#ffb4b4",
                  **btn).pack(side="left", padx=2)

        foot = tk.Frame(b, bg=BG); foot.pack(fill="x", padx=12, pady=(0, 8))
        tk.Label(foot, text="Mouse speed", fg=MUTED, bg=BG, font=("Segoe UI", 9)).pack(side="left")
        self.speed = ttk.Scale(foot, from_=0.6, to=0.0, value=self.screen.mouse_speed, length=140,
                               command=lambda v: setattr(self.screen, "mouse_speed", float(v)))
        self.speed.pack(side="left", padx=6)
        tk.Label(foot, text="Esc Esc = stop  ·  touch mouse/keys = pause", fg=MUTED, bg=BG,
                 font=("Segoe UI", 9)).pack(side="right")
        self.entry.focus_set()
        b.update_idletasks()
        self.bar_hwnd = _hwnd(b)

    def user_is_on_bar(self) -> bool:
        """Thread-safe (pure Win32): is the user working with DeskPilot's own bar or dialogs?"""
        class RECT(ctypes.Structure):
            _fields_ = [("l", ctypes.c_long), ("t", ctypes.c_long), ("r", ctypes.c_long), ("b", ctypes.c_long)]
        class POINT(ctypes.Structure):
            _fields_ = [("x", ctypes.c_long), ("y", ctypes.c_long)]
        fg = _u32.GetForegroundWindow()
        pid = ctypes.c_ulong()
        _u32.GetWindowThreadProcessId(fg, ctypes.byref(pid))
        if pid.value == ctypes.windll.kernel32.GetCurrentProcessId():
            return True   # keyboard focus is on one of our windows
        rc, pt = RECT(), POINT()
        _u32.GetWindowRect(self.bar_hwnd, ctypes.byref(rc))
        _u32.GetCursorPos(ctypes.byref(pt))
        return rc.l <= pt.x <= rc.r and rc.t <= pt.y <= rc.b

    def _drag_start(self, e):
        self._dx, self._dy = e.x_root - self.bar.winfo_x(), e.y_root - self.bar.winfo_y()

    def _drag_move(self, e):
        self.bar.geometry(f"+{e.x_root - self._dx}+{e.y_root - self._dy}")

    def _send(self):
        text = self.entry.get().strip()
        if text:
            self.entry.delete(0, "end")
            self.agent.start(text)

    def _dictate(self):
        # Windows' built-in voice typing (Win+H) types straight into the focused box.
        self.bar.focus_force(); self.entry.focus_set()
        import pyautogui
        self.root.after(150, lambda: pyautogui.hotkey("win", "h"))

    # ---------------------------------------------------------------- confirm countdown
    def _confirm(self, text, seconds, done):
        d = tk.Toplevel(self.root, bg=BG)
        d.overrideredirect(True)
        d.attributes("-topmost", True)
        m = self.screen.mon
        d.geometry(f"520x130+{m['left'] + (m['width'] - 520) // 2}+{m['top'] + 80}")
        tk.Label(d, text="About to:", fg=MUTED, bg=BG, font=("Segoe UI", 9)).pack(anchor="w", padx=14, pady=(12, 0))
        tk.Label(d, text=text, fg=FG, bg=BG, font=("Segoe UI", 12, "bold"), wraplength=490,
                 justify="left").pack(anchor="w", padx=14)
        row = tk.Frame(d, bg=BG); row.pack(fill="x", padx=14, pady=10)
        left = tk.IntVar(value=seconds)
        lbl = tk.Label(row, fg=MUTED, bg=BG, font=("Segoe UI", 10)); lbl.pack(side="left")
        state = {"done": False}
        def finish(ok):
            if not state["done"]:
                state["done"] = True
                d.destroy()
                done(ok)
        tk.Button(row, text="Cancel", command=lambda: finish(False), bg="#3a2a2a", fg="#ffb4b4", bd=0,
                  font=("Segoe UI", 10, "bold"), padx=14, pady=4).pack(side="right")
        tk.Button(row, text="Do it now", command=lambda: finish(True), bg=ACCENT, fg="white", bd=0,
                  font=("Segoe UI", 10, "bold"), padx=14, pady=4).pack(side="right", padx=6)
        def tick():
            if state["done"]:
                return
            if left.get() <= 0:
                return finish(True)
            lbl.config(text=f"Continuing in {left.get()} s…")
            left.set(left.get() - 1)
            d.after(1000, tick)
        tick()

    # ---------------------------------------------------------------- thread-safe API
    def _call(self, fn, *args):
        self.q.put((fn, args))

    def _pump(self):
        try:
            while True:
                fn, args = self.q.get_nowait()
                fn(*args)
        except queue.Empty:
            pass
        self.root.after(30, self._pump)

    def log(self, who, text):
        def do():
            self.logbox.config(state="normal")
            prefix = {"you": "You: ", "you (redirect)": "You: ", "claude": "", "system": "· ",
                      "error": "⚠ "}.get(who, "")
            tag = "you" if who.startswith("you") else who
            self.logbox.insert("end", prefix + text + "\n", tag)
            self.logbox.see("end")
            self.logbox.config(state="disabled")
        self._call(do)

    def log_action(self, name, a):
        brief = {k: v for k, v in a.items() if k != "text" or name in ("key", "type")}
        if name == "type" and len(a.get("text", "")) > 40:
            brief["text"] = a["text"][:40] + "…"
        self.log("action", f"  ↳ {name} {brief if brief else ''}")

    def status(self, text):
        def do():
            self.status_var.set(text)
            self.resume_btn.pack_forget()
        self._call(do)

    def paused(self, why):
        def do():
            self.status_var.set(f"Paused - you used the {why}. Resume when ready.")
            self.resume_btn.pack(side="left", padx=2)
        self._call(do)

    def flash(self, real_xy):
        self._call(self._flash, real_xy)

    def annotate(self, a, screen):
        self._call(self._annotate, a, screen)

    def confirm(self, text, seconds) -> bool:
        """Blocks the calling (agent) thread until the user decides or time runs out."""
        ev, out = threading.Event(), {}
        def done(ok):
            out["ok"] = ok
            ev.set()
        self._call(self._confirm, text, seconds, done)
        ev.wait()
        return out["ok"]

    def quit(self):
        if self.agent:
            self.agent.stop()
        self.root.after(100, self.root.destroy)

    def run(self):
        self.root.mainloop()
