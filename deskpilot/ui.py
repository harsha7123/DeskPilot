"""Tk UI: a floating pill at the bottom of the screen, a transcript card above it,
and a click-through overlay for the screen glow, click rings and drawings.

All public methods may be called from the agent thread; they hop onto the Tk thread via a queue.
"""
import ctypes
import math
import queue
import threading
import tkinter as tk

TRANSPARENT = "#010203"
BG, CARD, FIELD = "#111318", "#15171d", "#1d2029"
FG, MUTED, FAINT = "#f2f4f8", "#9aa3b2", "#5c6370"
BLUE, VIOLET, AMBER, RED = "#5b8cff", "#a46bff", "#ffb547", "#ff6b6b"
FONT = "Segoe UI"

GWL_EXSTYLE, WS_EX_LAYERED, WS_EX_TRANSPARENT, WS_EX_TOOLWINDOW = -20, 0x80000, 0x20, 0x80
WDA_EXCLUDEFROMCAPTURE = 0x11
_u32, _gdi = ctypes.windll.user32, ctypes.windll.gdi32

W, PILL_H, CARD_H, GAP = 660, 58, 210, 10


def _hwnd(win) -> int:
    win.update_idletasks()
    return _u32.GetAncestor(win.winfo_id(), 2)  # GA_ROOT


def _round(win, w, h, r):
    _u32.SetWindowRgn(_hwnd(win), _gdi.CreateRoundRectRgn(0, 0, w + 1, h + 1, r, r), True)


def _no_taskbar(win):
    h = _hwnd(win)
    _u32.SetWindowLongW(h, GWL_EXSTYLE, _u32.GetWindowLongW(h, GWL_EXSTYLE) | WS_EX_TOOLWINDOW)


def _mix(c1, c2, t):
    a = [int(c1[i:i + 2], 16) for i in (1, 3, 5)]
    b = [int(c2[i:i + 2], 16) for i in (1, 3, 5)]
    return "#" + "".join(f"{round(x + (y - x) * t):02x}" for x, y in zip(a, b))


class UI:
    def __init__(self, screen, tier="Fast", tiers=("Fast", "Fastest", "Careful")):
        self.screen = screen
        self.agent = None
        self.tiers = tiers
        self.q: queue.Queue = queue.Queue()
        self.mode = "idle"          # idle | working | paused
        self._phase = 0.0
        self._moved = False
        self.root = tk.Tk()
        self.root.withdraw()
        self.tier = tk.StringVar(value=tier)
        self._build_overlay()
        self._build_card()
        self._build_pill()
        self.root.after(30, self._pump)
        self.root.after(40, self._animate)

    # ================================================================ overlay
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
        h = _hwnd(o)
        style = _u32.GetWindowLongW(h, GWL_EXSTYLE)
        _u32.SetWindowLongW(h, GWL_EXSTYLE, style | WS_EX_LAYERED | WS_EX_TRANSPARENT | WS_EX_TOOLWINDOW)
        _u32.SetWindowDisplayAffinity(h, WDA_EXCLUDEFROMCAPTURE)  # Claude's screenshots skip all of this
        self.overlay = o

    def _draw_glow(self):
        c, m = self.canvas, self.screen.mon
        c.delete("glow")
        if self.mode == "idle":
            return
        w, h = m["width"], m["height"]
        t = (math.sin(self._phase) + 1) / 2
        base = _mix(BLUE, VIOLET, t) if self.mode == "working" else AMBER
        for i, k in enumerate((0.0, 0.45, 0.75)):           # three bands fading inward
            col = _mix(base, "#000000", k)
            c.create_rectangle(i * 3, i * 3, w - 1 - i * 3, h - 1 - i * 3, outline=col, width=3, tags="glow")
        c.tag_lower("glow")

    def _flash(self, xy):
        m = self.screen.mon
        x, y = xy[0] - m["left"], xy[1] - m["top"]
        tag = f"f{x}_{y}_{id(xy)}"
        for i, r in enumerate((8, 16, 24, 30)):
            self.root.after(i * 45, lambda r=r, i=i: self.canvas.create_oval(
                x - r, y - r, x + r, y + r, outline=_mix(BLUE, VIOLET, i / 3), width=3, tags=tag))
        self.root.after(520, lambda: self.canvas.delete(tag))

    def _annotate(self, a, screen):
        c, tag, m = self.canvas, "note", screen.mon
        def real(xy):
            rx, ry = screen.to_real(xy)
            return rx - m["left"], ry - m["top"]
        shape, text = a.get("shape"), a.get("text")
        tx = ty = None
        if shape == "box" and a.get("region") and len(a["region"]) == 4:
            x0, y0 = real(a["region"][:2]); x1, y1 = real(a["region"][2:])
            c.create_rectangle(x0, y0, x1, y1, outline=VIOLET, width=4, tags=tag)
            tx, ty = x0, y1 + 10
        elif a.get("coordinate") and len(a["coordinate"]) == 2:
            x, y = real(a["coordinate"])
            if shape == "circle":
                c.create_oval(x - 36, y - 36, x + 36, y + 36, outline=VIOLET, width=5, tags=tag)
                tx, ty = x + 44, y - 14
            elif shape == "arrow":
                c.create_line(x - 110, y - 110, x - 8, y - 8, fill=VIOLET, width=6, arrow="last",
                              arrowshape=(22, 26, 9), capstyle="round", tags=tag)
                tx, ty = x - 130, y - 150
            else:
                tx, ty = x, y
        if text and tx is not None:
            t = c.create_text(tx, ty, text=text, anchor="nw", fill="white", font=(FONT, 15, "bold"), tags=tag)
            bx = c.bbox(t)
            c.tag_lower(c.create_rectangle(bx[0] - 10, bx[1] - 5, bx[2] + 10, bx[3] + 5,
                                           fill=VIOLET, outline="", tags=tag), t)
        self.root.after(9000, lambda: c.delete(tag))

    # ================================================================ transcript card
    def _build_card(self):
        m = self.screen.mon
        x = m["left"] + (m["width"] - W) // 2
        y = m["top"] + m["height"] - 64 - PILL_H - GAP - CARD_H
        c = tk.Toplevel(self.root, bg=CARD)
        c.overrideredirect(True)
        c.attributes("-topmost", True)
        c.geometry(f"{W}x{CARD_H}+{x}+{y}")
        head = tk.Frame(c, bg=CARD); head.pack(fill="x", padx=16, pady=(10, 0))
        self.note_var = tk.StringVar(value="")
        tk.Label(head, textvariable=self.note_var, fg=MUTED, bg=CARD, font=(FONT, 9, "italic"),
                 anchor="w").pack(side="left", fill="x", expand=True)
        tk.Button(head, text="✕", command=self.clear_log, bg=CARD, fg=FAINT, bd=0, cursor="hand2",
                  activebackground=CARD, activeforeground=FG, font=(FONT, 10)).pack(side="right")
        self.logbox = tk.Text(c, bg=CARD, fg=FG, bd=0, wrap="word", font=(FONT, 11), padx=16, pady=6,
                              state="disabled", cursor="arrow", highlightthickness=0, spacing1=3, spacing3=3)
        self.logbox.pack(fill="both", expand=True, pady=(0, 10))
        self.logbox.tag_configure("you", foreground="#c9d6ff", font=(FONT, 11, "bold"))
        self.logbox.tag_configure("claude", foreground=FG)
        self.logbox.tag_configure("system", foreground=MUTED, font=(FONT, 10))
        self.logbox.tag_configure("error", foreground=RED)
        self.logbox.tag_configure("action", foreground=FAINT, font=("Cascadia Mono", 9))
        _round(c, W, CARD_H, 28)
        _no_taskbar(c)
        c.withdraw()
        self.card, self.card_shown = c, False

    def _show_card(self, on=True):
        if on and not self.card_shown:
            self.card.deiconify(); self.card.attributes("-topmost", True)
        elif not on and self.card_shown:
            self.card.withdraw()
        self.card_shown = on

    # ================================================================ pill
    def _build_pill(self):
        m = self.screen.mon
        x = m["left"] + (m["width"] - W) // 2
        y = m["top"] + m["height"] - 64 - PILL_H
        p = tk.Toplevel(self.root, bg=BG)
        p.title("DeskPilot")
        p.overrideredirect(True)
        p.attributes("-topmost", True)
        p.geometry(f"{W}x{PILL_H}+{x}+{y}")
        self.pill = p

        self.orb = tk.Canvas(p, width=34, height=34, bg=BG, highlightthickness=0, cursor="hand2")
        self.orb.pack(side="left", padx=(14, 8))
        # Orb: click toggles the transcript, drag moves the bar, right-click opens the menu.
        self.orb.bind("<ButtonPress-1>", self._drag_start)
        self.orb.bind("<B1-Motion>", self._drag_move)
        self.orb.bind("<ButtonRelease-1>", lambda e: self._show_card(not self.card_shown)
                      if not self._moved else None)
        self.orb.bind("<Button-3>", self._menu)

        self.entry = tk.Entry(p, bg=BG, fg=FG, insertbackground=FG, bd=0, font=(FONT, 12),
                              highlightthickness=0, relief="flat")
        self.entry.pack(side="left", fill="x", expand=True, ipady=8)
        self.entry.bind("<Return>", lambda e: self._send())
        self.entry.bind("<FocusIn>", lambda e: self._placeholder(False))
        self.entry.bind("<FocusOut>", lambda e: self._placeholder(True))
        self._ph = True
        self._placeholder(True)
        # Start early: when the user pauses mid-sentence, hand the partial request to the agent.
        self.early_start = True
        self._typed, self._typed_at, self._drafted = "", 0.0, ""
        self.root.after(200, self._watch_typing)

        def chip(text, cmd, fg=FG, bg=FIELD, font=(FONT, 10)):
            b = tk.Label(p, text=text, fg=fg, bg=bg, font=font, padx=11, pady=5, cursor="hand2")
            b.bind("<Button-1>", lambda e: cmd())
            b.bind("<Enter>", lambda e: b.config(bg=_mix(bg, "#ffffff", 0.08)))
            b.bind("<Leave>", lambda e: b.config(bg=bg))
            return b

        self.tier_btn = chip(f"{self.tier.get()} ▾", self._tier_menu, fg=MUTED)
        self.tier_btn.pack(side="left", padx=4)
        chip("🎤", self._dictate).pack(side="left", padx=4)
        self.stop_btn = chip("■  Stop", lambda: self.agent.stop(), fg="white", bg="#3b1f24")
        self.resume_btn = chip("▶  Resume", lambda: self.agent.resume(), fg="#1b1205", bg=AMBER,
                               font=(FONT, 10, "bold"))
        self.go_btn = chip("↑", self._send, fg="white", bg=BLUE, font=(FONT, 12, "bold"))
        self.go_btn.pack(side="left", padx=(4, 14))
        _round(p, W, PILL_H, PILL_H)
        _no_taskbar(p)
        p.update_idletasks()
        self.bar_hwnd = _hwnd(p)
        self.entry.focus_set()

    def _placeholder(self, on):
        if on and not self.entry.get():
            self._ph = True
            self.entry.config(fg=FAINT)
            self.entry.insert(0, "Ask DeskPilot to do anything…")
        elif not on and self._ph:
            self._ph = False
            self.entry.delete(0, "end")
            self.entry.config(fg=FG)

    def _set_buttons(self):
        for b in (self.stop_btn, self.resume_btn, self.go_btn):
            b.pack_forget()
        if self.mode == "paused":   # no room for send here; Enter still sends a redirect
            self.resume_btn.pack(side="left", padx=4)
            self.stop_btn.pack(side="left", padx=(4, 14))
            return
        if self.mode == "working":
            self.stop_btn.pack(side="left", padx=4)
        self.go_btn.pack(side="left", padx=(4, 14))

    def _animate(self):
        self._phase += 0.12
        o = self.orb
        o.delete("all")
        if self.mode == "working":
            r = 11 + 3 * math.sin(self._phase * 1.6)
            for i in range(5, 0, -1):
                rr = r + i * 1.6
                o.create_oval(17 - rr, 17 - rr, 17 + rr, 17 + rr, outline="",
                              fill=_mix(BG, _mix(BLUE, VIOLET, (math.sin(self._phase) + 1) / 2), 0.16 * (6 - i)))
            o.create_oval(17 - r, 17 - r, 17 + r, 17 + r, outline="",
                          fill=_mix(BLUE, VIOLET, (math.sin(self._phase) + 1) / 2))
        elif self.mode == "paused":
            o.create_oval(6, 6, 28, 28, outline="", fill=AMBER)
            o.create_rectangle(13, 12, 15, 22, fill="#1b1205", outline="")
            o.create_rectangle(19, 12, 21, 22, fill="#1b1205", outline="")
        else:
            o.create_oval(7, 7, 27, 27, outline="", fill=_mix(BLUE, VIOLET, 0.35))
            o.create_oval(12, 11, 19, 16, outline="", fill=_mix(BLUE, "#ffffff", 0.5))
        if int(self._phase / 0.12) % 2 == 0:
            self._draw_glow()
        self.root.after(40, self._animate)

    def _menu(self, e):
        m = tk.Menu(self.root, tearoff=0, bg=CARD, fg=FG, activebackground=FIELD, bd=0)
        sp = tk.Menu(m, tearoff=0, bg=CARD, fg=FG, activebackground=FIELD)
        for label, v in (("Instant", 0.0), ("Fast", 0.1), ("Normal", 0.25), ("Slow (easy to follow)", 0.5)):
            sp.add_command(label=("● " if abs(self.screen.mouse_speed - v) < 0.01 else "   ") + label,
                           command=lambda v=v: setattr(self.screen, "mouse_speed", v))
        m.add_cascade(label="Mouse speed", menu=sp)
        m.add_command(label=("● " if self.early_start else "   ") + "Start while I'm still typing",
                      command=lambda: setattr(self, "early_start", not self.early_start))
        m.add_command(label="New conversation", command=lambda: self.agent.new_chat())
        m.add_separator()
        m.add_command(label="Quit DeskPilot", command=self.quit)
        m.tk_popup(e.x_root, e.y_root)

    def _tier_menu(self):
        m = tk.Menu(self.root, tearoff=0, bg=CARD, fg=FG, activebackground=FIELD, bd=0)
        info = {"Fast": "quick steps", "Fastest": "~2.5x faster model, 2x price", "Careful": "thinks more"}
        for t in self.tiers:
            m.add_command(label=f"{'● ' if t == self.tier.get() else '   '}{t}  —  {info.get(t, '')}",
                          command=lambda t=t: self._set_tier(t))
        x, y = self.tier_btn.winfo_rootx(), self.tier_btn.winfo_rooty()
        m.tk_popup(x, y - 90)

    def _set_tier(self, t):
        self.tier.set(t)
        self.tier_btn.config(text=f"{t} ▾")
        if self.agent:
            self.agent.tier = t

    def _drag_start(self, e):
        self._moved = False
        self._dx, self._dy = e.x_root - self.pill.winfo_x(), e.y_root - self.pill.winfo_y()

    def _drag_move(self, e):
        x, y = e.x_root - self._dx, e.y_root - self._dy
        if abs(x - self.pill.winfo_x()) + abs(y - self.pill.winfo_y()) > 3:
            self._moved = True
        self.pill.geometry(f"+{x}+{y}")
        self.card.geometry(f"+{x}+{y - GAP - CARD_H}")

    PAUSE_TO_START = 0.6   # seconds of no typing before the partial request is sent
    MIN_WORDS = 2

    def _watch_typing(self):
        """Polls the box (also catches Win+H voice typing, which doesn't fire key events)."""
        import time
        text = "" if self._ph else self.entry.get().strip()
        now = time.monotonic()
        if text != self._typed:
            if text and not self._typed and self.agent and not self.agent.busy:
                self.agent.prewarm()           # first keystroke: get Claude's cache ready
            self._typed, self._typed_at = text, now
        elif (self.early_start and self.agent and text and text != self._drafted
              and now - self._typed_at >= self.PAUSE_TO_START
              and len(text.split()) >= self.MIN_WORDS
              and (not self.agent.busy or self.agent.drafting)):
            self._drafted = text
            self.agent.draft(text)
        if not text and self._drafted and self.agent and self.agent.drafting:
            self._drafted = ""
            self.agent.cancel_draft()          # the user cleared the box: abandon the early start
        self.root.after(150, self._watch_typing)

    def _send(self):
        if self._ph:
            return
        text = self.entry.get().strip()
        if text:
            self.entry.delete(0, "end")
            self._typed = self._drafted = ""
            self.agent.start(text)

    def _dictate(self):
        # Windows' built-in voice typing (Win+H) types straight into the focused box.
        self.focus()
        import pyautogui
        self.root.after(150, lambda: pyautogui.hotkey("win", "h"))

    def focus(self):
        self.pill.deiconify()
        self.pill.attributes("-topmost", True)
        self.pill.focus_force()
        self.entry.focus_set()

    def user_is_on_bar(self) -> bool:
        """Thread-safe (pure Win32): is the user working with DeskPilot's own windows?"""
        class RECT(ctypes.Structure):
            _fields_ = [("l", ctypes.c_long), ("t", ctypes.c_long), ("r", ctypes.c_long), ("b", ctypes.c_long)]
        class POINT(ctypes.Structure):
            _fields_ = [("x", ctypes.c_long), ("y", ctypes.c_long)]
        fg = _u32.GetForegroundWindow()
        pid = ctypes.c_ulong()
        _u32.GetWindowThreadProcessId(fg, ctypes.byref(pid))
        if pid.value == ctypes.windll.kernel32.GetCurrentProcessId():
            return True
        rc, pt = RECT(), POINT()
        _u32.GetWindowRect(self.bar_hwnd, ctypes.byref(rc))
        _u32.GetCursorPos(ctypes.byref(pt))
        return rc.l <= pt.x <= rc.r and rc.t - GAP - CARD_H <= pt.y <= rc.b

    # ================================================================ first-run API key
    def ask_key(self, reason="Paste your Anthropic API key to get started."):
        from . import keys
        d = tk.Toplevel(self.root, bg=CARD)
        d.overrideredirect(True)
        d.attributes("-topmost", True)
        m = self.screen.mon
        w, h = 560, 200
        d.geometry(f"{w}x{h}+{m['left'] + (m['width'] - w) // 2}+{m['top'] + (m['height'] - h) // 3}")
        tk.Label(d, text="DeskPilot setup", fg=FG, bg=CARD, font=(FONT, 13, "bold")).pack(anchor="w", padx=22, pady=(18, 2))
        msg = tk.Label(d, text=reason, fg=MUTED, bg=CARD, font=(FONT, 10), wraplength=w - 44, justify="left")
        msg.pack(anchor="w", padx=22)
        link = tk.Label(d, text="Get a key at platform.claude.com/keys/api-keys", fg=BLUE, bg=CARD,
                        font=(FONT, 9, "underline"), cursor="hand2")
        link.pack(anchor="w", padx=22)
        link.bind("<Button-1>", lambda e: __import__("webbrowser").open("https://platform.claude.com/keys/api-keys"))
        row = tk.Frame(d, bg=CARD); row.pack(fill="x", padx=22, pady=14)
        e = tk.Entry(row, show="•", bg=FIELD, fg=FG, insertbackground=FG, bd=0, font=(FONT, 11))
        e.pack(side="left", fill="x", expand=True, ipady=7, padx=(0, 8))

        def save(*_):
            key = e.get().strip()
            if not key:
                return
            msg.config(text="Checking the key…", fg=MUTED)
            def work():
                err = keys.check(key)
                def done():
                    if err:
                        msg.config(text=err, fg=RED)
                        return
                    keys.save(key)
                    if self.agent:
                        self.agent.client = None          # rebuilt with the new key on next use
                    d.destroy()
                    self.log("system", "API key saved. Type what you want done.")
                    self.focus()
                self._call(done)
            threading.Thread(target=work, daemon=True).start()

        b = tk.Label(row, text="Save", bg=BLUE, fg="white", font=(FONT, 10, "bold"), padx=16, pady=6, cursor="hand2")
        b.bind("<Button-1>", save); b.pack(side="left")
        q = tk.Label(row, text="Quit", bg=FIELD, fg=MUTED, font=(FONT, 10), padx=12, pady=6, cursor="hand2")
        q.bind("<Button-1>", lambda ev: self.quit()); q.pack(side="left", padx=(6, 0))
        e.bind("<Return>", save)
        _round(d, w, h, 24)
        d.focus_force(); e.focus_set()

    # ================================================================ confirm countdown
    def _confirm(self, text, seconds, done):
        d = tk.Toplevel(self.root, bg=CARD)
        d.overrideredirect(True)
        d.attributes("-topmost", True)
        m = self.screen.mon
        w, h = 540, 128
        d.geometry(f"{w}x{h}+{m['left'] + (m['width'] - w) // 2}+{m['top'] + 70}")
        tk.Label(d, text="ABOUT TO", fg=AMBER, bg=CARD, font=(FONT, 8, "bold")).pack(anchor="w", padx=20, pady=(14, 0))
        tk.Label(d, text=text, fg=FG, bg=CARD, font=(FONT, 12, "bold"), wraplength=w - 40,
                 justify="left").pack(anchor="w", padx=20)
        row = tk.Frame(d, bg=CARD); row.pack(fill="x", padx=20, pady=12)
        bar = tk.Canvas(row, width=200, height=4, bg=FIELD, highlightthickness=0); bar.pack(side="left", pady=8)
        state = {"done": False, "t0": None}

        def finish(ok):
            if not state["done"]:
                state["done"] = True
                d.destroy()
                done(ok)

        for label, ok, bg, fg in (("Cancel", False, "#3b1f24", "#ffc9c9"), ("Do it now", True, BLUE, "white")):
            b = tk.Label(row, text=label, bg=bg, fg=fg, font=(FONT, 10, "bold"), padx=14, pady=5, cursor="hand2")
            b.bind("<Button-1>", lambda e, ok=ok: finish(ok))
            b.pack(side="right", padx=(8, 0))
        _round(d, w, h, 24)
        _no_taskbar(d)
        import time as _t
        state["t0"] = _t.monotonic()

        def tick():
            if state["done"]:
                return
            frac = min(1.0, (_t.monotonic() - state["t0"]) / seconds)
            bar.delete("all")
            bar.create_rectangle(0, 0, 200 * (1 - frac), 4, fill=AMBER, outline="")
            if frac >= 1:
                return finish(True)
            d.after(30, tick)
        tick()

    # ================================================================ thread-safe API
    def _call(self, fn, *args):
        self.q.put((fn, args))

    def _pump(self):
        try:
            while True:
                fn, args = self.q.get_nowait()
                fn(*args)
        except queue.Empty:
            pass
        self.root.after(20, self._pump)

    def log(self, who, text):
        def do():
            self._show_card(True)
            self.logbox.config(state="normal")
            prefix = {"system": "", "error": "⚠  "}.get(who, "")
            sep = "\n" if self.logbox.index("end-1c") != "1.0" else ""
            self.logbox.insert("end", sep + prefix + text, who)
            self.logbox.see("end-1c")
            self.logbox.config(state="disabled")
        self._call(do)

    def action(self, name, a):
        brief = ""
        if name == "type":
            t = a.get("text", "")
            brief = f'"{t[:36]}…"' if len(t) > 36 else f'"{t}"'
        elif name == "key":
            brief = a.get("text", "")
        elif "coordinate" in a:
            brief = f"{a['coordinate'][0]},{a['coordinate'][1]}"
        elif name == "scroll":
            brief = a.get("scroll_direction", "")
        self.log("action", f"  {name.replace('_', ' ')} {brief}")

    def note(self, text):
        self._call(lambda: self.note_var.set(text.replace("\n", " ")[:110]))

    def status(self, text):
        self.note(text)

    def clear_log(self):
        def do():
            self.logbox.config(state="normal"); self.logbox.delete("1.0", "end"); self.logbox.config(state="disabled")
            self.note_var.set("")
            self._show_card(False)
        self._call(do)

    def _set_mode(self, mode, note=None):
        self.mode = mode
        self._set_buttons()
        self._draw_glow()
        if note is not None:
            self.note_var.set(note)

    def working(self):
        self._call(self._set_mode, "working", "Working…")

    def paused(self, why):
        self._call(self._set_mode, "paused", f"Paused — you used the {why}. Resume when ready.")

    def idle(self, summary=""):
        self._call(self._set_mode, "idle", summary)

    def refocus(self):
        def do():
            _u32.SetForegroundWindow(self.bar_hwnd)
            self.focus()
            self.entry.icursor("end")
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
