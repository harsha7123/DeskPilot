"""Tk UI in a quiet, Apple-like style: frosted-glass panels (Windows acrylic), system colours,
one accent (system blue), no gradients.

  * the bar: a floating glass field at the bottom of the screen
  * the transcript: a glass card above it
  * a click-through overlay for the working outline, click markers and drawings
    (hidden from screenshots, so Claude never sees it)

All public methods may be called from the agent thread; they hop onto the Tk thread via a queue.
"""
import ctypes
import math
import queue
import threading
import time
import tkinter as tk
import tkinter.font as tkfont

# ---- Apple system palette (dark appearance) --------------------------------------------------
GLASS = "#000000"           # pure black is drawn as frosted glass by the acrylic backdrop
LABEL, LABEL2, LABEL3 = "#f5f5f7", "#a1a1a6", "#6e6e73"
FILL, FILL_HI = "#2c2c2e", "#3a3a3c"
BLUE, BLUE_HI = "#0a84ff", "#409cff"
ORANGE, RED, GREEN = "#ff9f0a", "#ff453a", "#30d158"
TINT = 0xEC1E1C1C           # acrylic tint, AABBGGRR (used by Windows versions that honour it)
TRANSPARENT = "#010203"     # colour key of the overlay

GWL_EXSTYLE, WS_EX_LAYERED, WS_EX_TRANSPARENT, WS_EX_TOOLWINDOW = -20, 0x80000, 0x20, 0x80
WDA_EXCLUDEFROMCAPTURE = 0x11
_u32, _dwm = ctypes.windll.user32, ctypes.windll.dwmapi

W, BAR_H, CARD_H, GAP, BOTTOM = 700, 56, 230, 10, 72
MODES_INFO = {"Drive": "acts with your mouse and keyboard", "Dry-run": "shows what it would do, acts on nothing",
              "Guide": "explains and points, never clicks"}
TIERS_INFO = {"Auto": "picks Haiku, Sonnet or Opus for each task", "Fast": "Opus 5.5, quick steps", "Fastest": "Opus 5.5 fast mode, 2× price", "Careful": "Opus 5.5, thinks more"}


def _hwnd(win) -> int:
    win.update_idletasks()
    return _u32.GetAncestor(win.winfo_id(), 2)  # GA_ROOT


class _Accent(ctypes.Structure):
    _fields_ = [("state", ctypes.c_int), ("flags", ctypes.c_int), ("color", ctypes.c_uint), ("anim", ctypes.c_int)]


class _WCAData(ctypes.Structure):
    _fields_ = [("attr", ctypes.c_int), ("data", ctypes.c_void_p), ("size", ctypes.c_size_t)]


def _glass(win):
    """Frosted glass, rounded corners and the system shadow (Windows 11; Windows 10 gets the glass)."""
    h = _hwnd(win)
    for attr, val in ((33, 2), (20, 1)):         # DWMWA_WINDOW_CORNER_PREFERENCE=ROUND, dark mode
        v = ctypes.c_int(val)
        _dwm.DwmSetWindowAttribute(h, attr, ctypes.byref(v), 4)
    # ACCENT_ENABLE_ACRYLICBLURBEHIND with the system tint (flags 0): measured over a white window it keeps
    # the panel dark and button colours close to true; a custom tint (flags 2) washes them out.
    acc = _Accent(4, 0, TINT, 0)
    data = _WCAData(19, ctypes.cast(ctypes.byref(acc), ctypes.c_void_p), ctypes.sizeof(acc))
    _u32.SetWindowCompositionAttribute(h, ctypes.byref(data))
    _u32.SetWindowLongW(h, GWL_EXSTYLE, _u32.GetWindowLongW(h, GWL_EXSTYLE) | WS_EX_TOOLWINDOW)


def _capsule_image(widget, w, h, fill):
    """An anti-aliased capsule (drawn 4x and scaled down), cached per Tk instance, size and colour."""
    root = widget._root()
    caps = root.__dict__.setdefault("_deskpilot_caps", {})
    key = (w, h, fill)
    if key not in caps:
        from PIL import Image, ImageDraw, ImageTk
        s = 4
        im = Image.new("RGB", (w * s, h * s), (0, 0, 0))
        ImageDraw.Draw(im).rounded_rectangle((0, 0, w * s - 1, h * s - 1), radius=h * s // 2, fill=fill)
        caps[key] = ImageTk.PhotoImage(im.resize((w, h), Image.LANCZOS), master=root)
    return caps[key]


class Capsule(tk.Canvas):
    """A rounded, Apple-style button."""

    def __init__(self, parent, family, text, cmd, fg, bg, hover, bold=False, size=10, padx=12, h=30):
        super().__init__(parent, bg=GLASS, highlightthickness=0, cursor="hand2", height=h, width=10)
        self.family, self.size, self.bold, self.padx, self.h = family, size, bold, padx, h
        self.text, self.fg, self.bg, self.hover, self._hot = text, fg, bg, hover, False
        self.bind("<Button-1>", lambda e: cmd())
        self.bind("<Enter>", lambda e: self._set_hot(True))
        self.bind("<Leave>", lambda e: self._set_hot(False))
        self._render()

    def _set_hot(self, on):
        self._hot = on
        self._render()

    def set(self, text=None, fg=None):
        self.text = self.text if text is None else text
        self.fg = self.fg if fg is None else fg
        self._render()

    def _render(self):
        f = (self.family, self.size, "bold" if self.bold else "normal")
        w = tkfont.Font(family=self.family, size=self.size, weight="bold" if self.bold else "normal").measure(self.text)
        w = max(self.h, w + 2 * self.padx)
        self.config(width=w)
        self.delete("all")
        if self.bg != GLASS or self._hot:
            self.create_image(0, 0, anchor="nw", image=_capsule_image(self, w, self.h, self.hover if self._hot else self.bg))
        self.create_text(w / 2, self.h / 2, text=self.text, fill=self.fg, font=f)


def _font_family():
    fams = set(tkfont.families())
    for f in ("SF Pro Text", "Segoe UI Variable Text", "Segoe UI"):
        if f in fams:
            return f
    return "Segoe UI"


class UI:
    def __init__(self, screen, tier="Auto", tiers=("Auto", "Fast", "Fastest", "Careful")):
        self.screen = screen
        self.agent = None
        self.tiers = tiers
        self.q: queue.Queue = queue.Queue()
        self.mode = "idle"          # idle | working | paused | done
        self._phase = 0.0
        self._moved = False
        self.root = tk.Tk()
        self.root.withdraw()
        self.F = _font_family()
        self.tier = tk.StringVar(value=tier)
        self.run_mode = tk.StringVar(value="Drive")
        self._build_overlay()
        self._build_card()
        self._build_bar()
        self.root.after(30, self._pump)
        self.root.after(50, self._animate)

    def font(self, size, weight="normal", slant="roman"):
        return (self.F, size, weight, slant) if slant != "roman" else (self.F, size, weight)

    # ================================================================ small building blocks
    def _chip(self, parent, text, cmd, fg=LABEL, bg=FILL, hover=FILL_HI, bold=False, size=10, padx=12, h=30):
        return Capsule(parent, self.F, text, cmd, fg, bg, hover, bold, size, padx, h)

    def _menu(self):
        return tk.Menu(self.root, tearoff=0, bg="#2c2c2e", fg=LABEL, activebackground=BLUE,
                       activeforeground="white", bd=0, font=self.font(10))

    def _wrapped_lines(self, text, font, width) -> tuple[int, int]:
        """How many lines a Label with this wraplength will need, and the height of one line."""
        import tkinter.font as tkfont
        f = tkfont.Font(root=self.root, font=font)
        lines, cur = 1, ""
        for word in text.split():
            trial = f"{cur} {word}".strip()
            if cur and f.measure(trial) > width:
                lines, cur = lines + 1, word
            else:
                cur = trial
        return lines, f.metrics("linespace")

    def _panel(self, w, h, x=None, y=None):
        m = self.screen.mon
        d = tk.Toplevel(self.root, bg=GLASS)
        d.overrideredirect(True)
        d.attributes("-topmost", True)
        x = m["left"] + (m["width"] - w) // 2 if x is None else x
        y = m["top"] + (m["height"] - h) // 3 if y is None else y
        d.geometry(f"{w}x{h}+{x}+{y}")
        _glass(d)
        return d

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

    def _draw_outline(self):
        """A thin, solid outline around the screen while DeskPilot is in control."""
        c, m = self.canvas, self.screen.mon
        c.delete("edge")
        if self.mode not in ("working", "paused"):
            return
        col = BLUE if self.mode == "working" else ORANGE
        c.create_rectangle(1, 1, m["width"] - 2, m["height"] - 2, outline=col, width=3, tags="edge")
        c.tag_lower("edge")

    def _pill(self, x, y, text, fg="white", bg=BLUE, anchor="nw", tag="note", size=11):
        """A rounded label on the overlay."""
        c = self.canvas
        t = c.create_text(x, y, text=text, anchor=anchor, fill=fg, font=self.font(size, "bold"), tags=tag)
        x0, y0, x1, y1 = c.bbox(t)
        x0, y0, x1, y1 = x0 - 10, y0 - 5, x1 + 10, y1 + 5
        r = (y1 - y0) / 2
        pts = [x0 + r, y0, x1 - r, y0, x1, y0, x1, y0 + r, x1, y1 - r, x1, y1, x1 - r, y1,
               x0 + r, y1, x0, y1, x0, y1 - r, x0, y0 + r, x0, y0]
        c.tag_lower(c.create_polygon(pts, smooth=True, fill=bg, outline="", tags=tag), t)

    def _flash(self, xy, label=None):
        m = self.screen.mon
        x, y = xy[0] - m["left"], xy[1] - m["top"]
        tag = f"f{x}_{y}_{time.monotonic_ns()}"
        c = self.canvas
        for i, r in enumerate((22, 16, 11)):           # a ring that closes in on the target
            self.root.after(i * 60, lambda r=r: (c.delete(tag + "r"), c.create_oval(
                x - r, y - r, x + r, y + r, outline=BLUE, width=3, tags=(tag, tag + "r"))))
        self.root.after(180, lambda: c.create_oval(x - 4, y - 4, x + 4, y + 4, fill=BLUE, outline="white",
                                                   width=2, tags=tag))
        if label:
            self._pill(x + 18, y + 14, label, tag=tag, size=10)
        self.root.after(900, lambda: c.delete(tag))

    def _annotate(self, a, screen):
        c, tag, m = self.canvas, "note", screen.mon

        def real(xy):
            rx, ry = screen.to_real(xy)
            return rx - m["left"], ry - m["top"]
        shape, text = a.get("shape"), a.get("text")
        tx = ty = None
        if shape == "box" and a.get("region") and len(a["region"]) == 4:
            x0, y0 = real(a["region"][:2]); x1, y1 = real(a["region"][2:])
            c.create_rectangle(x0, y0, x1, y1, outline=ORANGE, width=3, tags=tag)
            tx, ty = x0, y1 + 10
        elif a.get("coordinate") and len(a["coordinate"]) == 2:
            x, y = real(a["coordinate"])
            if shape == "circle":
                c.create_oval(x - 34, y - 34, x + 34, y + 34, outline=ORANGE, width=3, tags=tag)
                tx, ty = x + 42, y - 12
            elif shape == "arrow":
                c.create_line(x - 100, y - 100, x - 8, y - 8, fill=ORANGE, width=4, arrow="last",
                              arrowshape=(18, 22, 7), capstyle="round", tags=tag)
                tx, ty = x - 120, y - 136
            else:
                tx, ty = x, y
        if text and tx is not None:
            self._pill(tx, ty, text, fg="#1c1c1e", bg=ORANGE, tag=tag, size=12)
        self.root.after(9000, lambda: c.delete(tag))

    # ================================================================ transcript card
    def _build_card(self):
        m = self.screen.mon
        x = m["left"] + (m["width"] - W) // 2
        y = m["top"] + m["height"] - BOTTOM - BAR_H - GAP - CARD_H
        c = self._panel(W, CARD_H, x, y)
        head = tk.Frame(c, bg=GLASS); head.pack(fill="x", padx=18, pady=(12, 0))
        self.note_var = tk.StringVar(value="")
        tk.Label(head, textvariable=self.note_var, fg=LABEL2, bg=GLASS, font=self.font(9),
                 anchor="w").pack(side="left", fill="x", expand=True)
        self._chip(head, "History", self.show_history, fg=LABEL2, bg=GLASS, hover=FILL, size=9, padx=8).pack(side="right")
        self._chip(head, "Clear", self.clear_log, fg=LABEL2, bg=GLASS, hover=FILL, size=9, padx=8).pack(side="right")
        self.logbox = tk.Text(c, bg=GLASS, fg=LABEL, bd=0, wrap="word", font=self.font(11), padx=18, pady=6,
                              state="disabled", cursor="arrow", highlightthickness=0, spacing1=4, spacing3=2,
                              selectbackground=FILL_HI, inactiveselectbackground=FILL)
        self.logbox.pack(fill="both", expand=True, pady=(2, 12))
        self.logbox.tag_configure("you", foreground=LABEL, font=self.font(11, "bold"))
        self.logbox.tag_configure("claude", foreground=LABEL)
        self.logbox.tag_configure("system", foreground=LABEL2, font=self.font(10))
        self.logbox.tag_configure("error", foreground=RED)
        self.logbox.tag_configure("action", foreground=LABEL3, font=("Cascadia Mono", 9))
        self.logbox.tag_configure("model", foreground=BLUE, font=self.font(10, "bold"))
        c.withdraw()
        self.card, self.card_shown = c, False

    def _show_card(self, on=True):
        if on and not self.card_shown:
            self.card.deiconify(); self.card.attributes("-topmost", True)
        elif not on and self.card_shown:
            self.card.withdraw()
        self.card_shown = on

    # ================================================================ the bar
    def _build_bar(self):
        m = self.screen.mon
        x = m["left"] + (m["width"] - W) // 2
        y = m["top"] + m["height"] - BOTTOM - BAR_H
        p = self._panel(W, BAR_H, x, y)
        p.title("DeskPilot")
        self.pill = p

        self.dot = tk.Canvas(p, width=26, height=26, bg=GLASS, highlightthickness=0, cursor="fleur")
        self.dot.pack(side="left", padx=(16, 6))
        # Status dot: click shows the transcript, drag moves the bar, right-click opens settings.
        self.dot.bind("<ButtonPress-1>", self._drag_start)
        self.dot.bind("<B1-Motion>", self._drag_move)
        self.dot.bind("<ButtonRelease-1>", lambda e: self._show_card(not self.card_shown)
                      if not self._moved else None)
        self.dot.bind("<Button-3>", lambda e: self._settings_menu(e.x_root, e.y_root))

        self.entry = tk.Entry(p, bg=GLASS, fg=LABEL, insertbackground=BLUE, bd=0, font=self.font(13),
                              highlightthickness=0, relief="flat", insertwidth=2,
                              selectbackground=BLUE, selectforeground="white")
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

        self.mode_btn = self._chip(p, f"{self.run_mode.get()} ▾", self._mode_menu, fg=LABEL2, padx=11)
        self.mode_btn.pack(side="left", padx=3)
        self._chip(p, "🎙", self._dictate, fg=LABEL2, padx=0, size=11).pack(side="left", padx=3)
        self.more_btn = self._chip(p, "•••", lambda: self._settings_menu(), fg=LABEL2, padx=0, size=9)
        self.more_btn.pack(side="left", padx=3)
        self.stop_btn = self._chip(p, "Stop", lambda: self.agent.stop(), fg="white", bg=RED, hover="#ff6961",
                                   bold=True, padx=14)
        self.resume_btn = self._chip(p, "Resume", lambda: self.agent.resume(), fg="#1c1c1e", bg=ORANGE,
                                     hover="#ffb340", bold=True, padx=14)
        self.go_btn = self._chip(p, "↑", self._send, fg="white", bg=BLUE, hover=BLUE_HI, bold=True, size=13, padx=0, h=32)
        self.go_btn.pack(side="left", padx=(3, 12))
        p.update_idletasks()
        self.bar_hwnd = _hwnd(p)
        self.entry.focus_set()

    def offer_retry(self, text: str):
        """Put an interrupted task back in the bar, ready to send with Enter."""
        def do():
            self._placeholder(False)
            self.entry.delete(0, "end")
            self.entry.insert(0, text)
            # Not typing: it must wait for Enter, never start early by itself.
            self._typed, self._typed_at, self._drafted = text, time.monotonic(), text
            self.log("system", "Your last task was cut off (DeskPilot closed while it ran). "
                               "It's back in the bar: press Enter to run it again, or clear it.")
        self._call(do)

    def _placeholder(self, on):
        if on and not self.entry.get():
            self._ph = True
            self.entry.config(fg=LABEL3)
            self.entry.insert(0, "Ask DeskPilot to do anything")
        elif not on and self._ph:
            self._ph = False
            self.entry.delete(0, "end")
            self.entry.config(fg=LABEL)

    def _set_buttons(self):
        for b in (self.stop_btn, self.resume_btn, self.go_btn):
            b.pack_forget()
        if self.mode == "paused":
            self.resume_btn.pack(side="left", padx=3)
            self.stop_btn.pack(side="left", padx=(3, 12))
            return
        if self.mode == "working":
            self.stop_btn.pack(side="left", padx=3)
        self.go_btn.pack(side="left", padx=(3, 12))

    def _animate(self):
        self._phase += 0.1
        d = self.dot
        if self.mode != "working" and getattr(self, "_drawn", None) == self.mode:
            self.root.after(50, self._animate)       # static states: nothing to redraw
            return
        self._drawn = self.mode
        d.delete("all")
        cx = cy = 13
        if self.mode == "working":                       # a calm breathing ring
            r = 6 + 1.5 * math.sin(self._phase * 1.4)
            d.create_oval(cx - r - 4, cy - r - 4, cx + r + 4, cy + r + 4, outline=BLUE, width=1.5)
            d.create_oval(cx - r, cy - r, cx + r, cy + r, outline="", fill=BLUE)
        elif self.mode == "paused":
            d.create_oval(cx - 8, cy - 8, cx + 8, cy + 8, outline="", fill=ORANGE)
            d.create_rectangle(cx - 3.5, cy - 4, cx - 1.5, cy + 4, fill="#1c1c1e", outline="")
            d.create_rectangle(cx + 1.5, cy - 4, cx + 3.5, cy + 4, fill="#1c1c1e", outline="")
        elif self.mode == "done":
            d.create_oval(cx - 8, cy - 8, cx + 8, cy + 8, outline="", fill=GREEN)
            d.create_line(cx - 4, cy, cx - 1, cy + 3, cx + 4, cy - 3, fill="white", width=2, capstyle="round")
        else:
            d.create_oval(cx - 6, cy - 6, cx + 6, cy + 6, outline=LABEL3, width=1.5)
        self.root.after(50, self._animate)

    # ================================================================ menus
    def _popup(self, m, x=None, y=None, anchor=None):
        if x is None:
            anchor = anchor or self.more_btn
            x, y = anchor.winfo_rootx(), anchor.winfo_rooty()
            m.update_idletasks()
            y -= m.winfo_reqheight() + 6
        m.tk_popup(x, y)

    def _settings_menu(self, x=None, y=None):
        m = self._menu()
        mode = self._menu()
        for k, info in MODES_INFO.items():
            mode.add_radiobutton(label=f"{k}  —  {info}", variable=self.run_mode, value=k,
                                 command=lambda k=k: self._set_mode_choice(k))
        m.add_cascade(label="Mode", menu=mode)
        tier = self._menu()
        for t in self.tiers:
            tier.add_radiobutton(label=f"{t}  —  {TIERS_INFO.get(t, '')}", variable=self.tier, value=t,
                                 command=lambda t=t: self._set_tier(t))
        m.add_cascade(label="Speed", menu=tier)
        sp = self._menu()
        for label, v in (("Instant", 0.0), ("Fast", 0.1), ("Normal", 0.25), ("Slow (easy to follow)", 0.5)):
            sp.add_command(label=("✓  " if abs(self.screen.mouse_speed - v) < 0.01 else "     ") + label,
                           command=lambda v=v: setattr(self.screen, "mouse_speed", v))
        m.add_cascade(label="Mouse speed", menu=sp)
        m.add_separator()
        speaking = bool(self.agent and self.agent.speaker.enabled)
        m.add_command(label=("✓  " if speaking else "     ") + "Speak replies",
                      command=lambda: setattr(self.agent.speaker, "enabled", not speaking))
        m.add_command(label=("✓  " if self.early_start else "     ") + "Start while I'm still typing",
                      command=lambda: setattr(self, "early_start", not self.early_start))
        m.add_separator()
        m.add_command(label="     History…", command=self.show_history)
        m.add_command(label="     New conversation", command=lambda: self.agent.new_chat())
        m.add_command(label="     Change API key…", command=lambda: self.ask_key("Paste a new Anthropic API key."))
        m.add_separator()
        m.add_command(label="     Quit DeskPilot", command=self.quit)
        self._popup(m, x, y)

    def _mode_menu(self):
        m = self._menu()
        for k, info in MODES_INFO.items():
            m.add_radiobutton(label=f"{k}  —  {info}", variable=self.run_mode, value=k,
                              command=lambda k=k: self._set_mode_choice(k))
        self._popup(m, anchor=self.mode_btn)

    def _set_mode_choice(self, k):
        self.run_mode.set(k)
        self.mode_btn.set(f"{k} ▾", LABEL2 if k == "Drive" else ORANGE)
        if self.agent:
            self.agent.mode = k

    def _set_tier(self, t):
        self.tier.set(t)
        if self.agent:
            self.agent.tier = t

    def sync_from_agent(self):
        """Show the agent's starting mode and tier on the bar."""
        if self.agent:
            self._set_mode_choice(self.agent.mode)
            self._set_tier(self.agent.tier)

    def _drag_start(self, e):
        self._moved = False
        self._dx, self._dy = e.x_root - self.pill.winfo_x(), e.y_root - self.pill.winfo_y()

    def _drag_move(self, e):
        x, y = e.x_root - self._dx, e.y_root - self._dy
        if abs(x - self.pill.winfo_x()) + abs(y - self.pill.winfo_y()) > 3:
            self._moved = True
        self.pill.geometry(f"+{x}+{y}")
        self.card.geometry(f"+{x}+{y - GAP - CARD_H}")

    # ================================================================ history
    def show_history(self):
        from . import history
        w, h = 620, 400
        d = self._panel(w, h)
        head = tk.Frame(d, bg=GLASS); head.pack(fill="x", padx=20, pady=(16, 4))
        tk.Label(head, text="History", fg=LABEL, bg=GLASS, font=self.font(15, "bold")).pack(side="left")
        self._chip(head, "Done", d.destroy, fg="white", bg=BLUE, hover=BLUE_HI, bold=True).pack(side="right")

        def clear():
            history.clear(); d.destroy(); self.show_history()
        self._chip(head, "Clear", clear, fg=LABEL2).pack(side="right", padx=6)
        tk.Label(d, text="Stored only on this PC. Click a task to put it back in the bar.", fg=LABEL3, bg=GLASS,
                 font=self.font(9)).pack(anchor="w", padx=20)
        box = tk.Text(d, bg=GLASS, fg=LABEL, bd=0, wrap="word", font=self.font(10), padx=20, pady=8,
                      cursor="arrow", highlightthickness=0, spacing1=6)
        box.pack(fill="both", expand=True, pady=(4, 14))
        box.tag_configure("task", foreground=LABEL, font=self.font(11, "bold"))
        box.tag_configure("meta", foreground=LABEL3, font=self.font(9))
        box.tag_configure("res", foreground=LABEL2)
        box.tag_configure("err", foreground=RED)
        items = history.recent(25)
        if not items:
            box.insert("end", "Nothing yet. Tasks you run appear here.", "meta")
        for i, e in enumerate(items):
            tag = f"t{i}"
            box.insert("end", (e.get("text") or "…")[:90] + "\n", ("task", tag))
            box.tag_bind(tag, "<Button-1>", lambda ev, t=e.get("text", ""): (d.destroy(), self._prefill(t)))
            box.tag_bind(tag, "<Enter>", lambda ev, tag=tag: box.tag_configure(tag, foreground=BLUE))
            box.tag_bind(tag, "<Leave>", lambda ev, tag=tag: box.tag_configure(tag, foreground=LABEL))
            if e.get("instant"):
                meta = f"{e['at']}  ·  instant, {e.get('ms', 0)} ms, no model call"
            else:
                tok = e.get("tokens") or {}
                models = " → ".join(e.get("models_used") or ([e["model"]] if e.get("model") else []))
                meta = (f"{e['at']}  ·  {e.get('mode', '')}  ·  " + (f"{models}  ·  " if models else "") +
                        f"{e.get('seconds', 0)} s total  ·  first action "
                        f"{e.get('first_action_s') or '–'} s  ·  {tok.get('in', 0) + tok.get('cached', 0):,} in / "
                        f"{tok.get('out', 0):,} out")
            box.insert("end", meta + "\n", "meta")
            if e.get("error"):
                box.insert("end", e["error"][:160] + "\n", "err")
            elif e.get("result"):
                box.insert("end", e["result"][:160] + "\n", "res")
        box.config(state="disabled")
        d.bind("<Escape>", lambda ev: d.destroy())
        d.focus_force()

    def _prefill(self, text):
        self.focus()
        self._placeholder(False)
        self.entry.delete(0, "end")
        self.entry.insert(0, text)

    # ================================================================ typing / sending
    PAUSE_TO_START = 0.6   # seconds of no typing before the partial request is sent
    MIN_WORDS = 2

    def _watch_typing(self):
        """Polls the box (also catches Win+H voice typing, which doesn't fire key events)."""
        text = "" if self._ph else self.entry.get().strip()
        now = time.monotonic()
        if text != self._typed:
            if text and self.agent and not self.agent.busy:
                self.agent.prewarm(text)       # get the right model's cache ready (it skips repeats)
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

    # ================================================================ API key
    def ask_key(self, reason="Paste your Anthropic API key to get started."):
        from . import keys
        w, h = 560, 214
        d = self._panel(w, h)
        tk.Label(d, text="Welcome to DeskPilot", fg=LABEL, bg=GLASS, font=self.font(15, "bold")).pack(
            anchor="w", padx=24, pady=(20, 2))
        msg = tk.Label(d, text=reason, fg=LABEL2, bg=GLASS, font=self.font(10), wraplength=w - 48, justify="left")
        msg.pack(anchor="w", padx=24)
        link = tk.Label(d, text="Get a key at platform.claude.com", fg=BLUE, bg=GLASS, font=self.font(10),
                        cursor="hand2")
        link.pack(anchor="w", padx=24, pady=(2, 0))
        link.bind("<Button-1>", lambda e: __import__("webbrowser").open("https://platform.claude.com/keys/api-keys"))
        field = tk.Frame(d, bg=FILL); field.pack(fill="x", padx=24, pady=(14, 0))
        e = tk.Entry(field, show="•", bg=FILL, fg=LABEL, insertbackground=BLUE, bd=0, font=self.font(11),
                     highlightthickness=0)
        e.pack(fill="x", ipady=8, padx=10)
        row = tk.Frame(d, bg=GLASS); row.pack(fill="x", padx=24, pady=14)

        def save(*_):
            key = e.get().strip()
            if not key:
                return
            msg.config(text="Checking the key…", fg=LABEL2)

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

        self._chip(row, "Continue", save, fg="white", bg=BLUE, hover=BLUE_HI, bold=True).pack(side="right")
        self._chip(row, "Quit", self.quit, fg=LABEL).pack(side="right", padx=8)
        tk.Label(row, text="Saved to your Windows user account only.", fg=LABEL3, bg=GLASS,
                 font=self.font(9)).pack(side="left")
        e.bind("<Return>", save)
        d.focus_force(); e.focus_set()

    # ================================================================ confirm countdown
    def _confirm(self, text, seconds, done):
        m = self.screen.mon
        w = 540
        lines, line_h = self._wrapped_lines(text, self.font(12, "bold"), w - 44)
        h = 132 + (lines - 1) * line_h            # grow for long text, so the buttons are never covered
        d = self._panel(w, h, y=m["top"] + 64)
        tk.Label(d, text="Allow this?", fg=ORANGE, bg=GLASS, font=self.font(9, "bold")).pack(anchor="w", padx=22, pady=(16, 0))
        tk.Label(d, text=text, fg=LABEL, bg=GLASS, font=self.font(12, "bold"), wraplength=w - 44,
                 justify="left").pack(anchor="w", padx=22)
        row = tk.Frame(d, bg=GLASS); row.pack(fill="x", padx=22, pady=12)
        bar = tk.Canvas(row, width=120, height=4, bg=FILL, highlightthickness=0); bar.pack(side="left", pady=8)
        left = tk.Label(row, text="", fg=LABEL3, bg=GLASS, font=self.font(9)); left.pack(side="left", padx=8)
        state = {"done": False, "t0": time.monotonic()}

        def finish(ok):
            if not state["done"]:
                state["done"] = True
                d.destroy()
                done(ok)

        self._chip(row, "Allow now", lambda: finish(True), fg="white", bg=BLUE, hover=BLUE_HI, bold=True).pack(side="right")
        self._chip(row, "Cancel", lambda: finish(False), fg=LABEL).pack(side="right", padx=8)

        def tick():
            if state["done"]:
                return
            frac = min(1.0, (time.monotonic() - state["t0"]) / seconds)
            bar.delete("all")
            bar.create_rectangle(0, 0, 120 * (1 - frac), 4, fill=ORANGE, outline="")
            left.config(text=f"cancels in {max(0, seconds - (time.monotonic() - state['t0'])):.0f} s")
            if frac >= 1:
                return finish(False)           # no answer means no: nothing risky happens while you're away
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
            prefix = {"error": "⚠  "}.get(who, "")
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

    def _set_state(self, mode, note=None):
        self.mode = mode
        self._set_buttons()
        self._draw_outline()
        if note is not None:
            self.note_var.set(note)
        if mode == "done":
            self.root.after(2500, lambda: self.mode == "done" and self._set_state("idle"))

    def working(self):
        self._call(self._set_state, "working", "Working…")

    def paused(self, why):
        self._call(self._set_state, "paused", f"Paused because you used the {why}. Resume when you're ready.")

    def idle(self, summary=""):
        self._call(self._set_state, "done", summary)

    def refocus(self):
        def do():
            _u32.SetForegroundWindow(self.bar_hwnd)
            self.focus()
            self.entry.icursor("end")
        self._call(do)

    def flash(self, real_xy, label=None):
        self._call(self._flash, real_xy, label)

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
