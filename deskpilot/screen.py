"""Screen capture and input on Windows, in the scaled coordinate space Claude sees."""
import base64
import ctypes
import io
import time

# Must run before pyautogui/mss/tk read any sizes, so pixels match the real display.
try:
    ctypes.windll.shcore.SetProcessDpiAwareness(2)
except Exception:
    try:
        ctypes.windll.user32.SetProcessDPIAware()
    except Exception:
        pass

import mss
import pyautogui
from PIL import Image

pyautogui.FAILSAFE = True   # slamming the mouse into a corner also aborts
pyautogui.PAUSE = 0          # no built-in delay between actions

# 1176 = 42 x 28 px tiles, so a 16:9 screen costs 42 x 24 = ~1k image tokens per screenshot.
# Text stays readable; Claude can zoom when it needs detail.
MAX_LONG_EDGE = 1176

# Claude uses xdotool-style key names; map them to pyautogui names.
KEY_MAP = {
    "return": "enter", "kp_enter": "enter", "escape": "esc", "backspace": "backspace",
    "page_up": "pageup", "page_down": "pagedown", "prior": "pageup", "next": "pagedown",
    "super": "win", "super_l": "win", "meta": "win", "cmd": "win", "control": "ctrl",
    "control_l": "ctrl", "ctrl_l": "ctrl", "alt_l": "alt", "shift_l": "shift",
    "delete": "delete", "space": "space", "tab": "tab", "home": "home", "end": "end",
    "up": "up", "down": "down", "left": "left", "right": "right", "insert": "insert",
    "print": "printscreen", "caps_lock": "capslock", "menu": "apps",
}


def _key(name: str) -> str:
    k = name.strip().lower()
    return KEY_MAP.get(k, k)


def _combo(text: str) -> list[str]:
    return [_key(p) for p in text.split("+") if p.strip()]


# ---- Unicode clipboard via Win32 (Tk isn't safe to use from the agent thread) ----
_CF_UNICODETEXT, _GMEM_MOVEABLE = 13, 0x0002
_u32, _k32 = ctypes.windll.user32, ctypes.windll.kernel32
_k32.GlobalAlloc.restype = ctypes.c_void_p
_k32.GlobalLock.restype = ctypes.c_void_p
_k32.GlobalLock.argtypes = [ctypes.c_void_p]
_k32.GlobalUnlock.argtypes = [ctypes.c_void_p]
_u32.GetClipboardData.restype = ctypes.c_void_p
_u32.SetClipboardData.argtypes = [ctypes.c_uint, ctypes.c_void_p]


def _clipboard_get():
    if not _u32.OpenClipboard(None):
        return None
    try:
        h = _u32.GetClipboardData(_CF_UNICODETEXT)
        if not h:
            return None
        p = _k32.GlobalLock(h)
        try:
            return ctypes.wstring_at(p)
        finally:
            _k32.GlobalUnlock(h)
    finally:
        _u32.CloseClipboard()


def _clipboard_set(text: str):
    data = ctypes.create_unicode_buffer(text)
    size = ctypes.sizeof(data)
    for _ in range(10):
        if _u32.OpenClipboard(None):
            break
        time.sleep(0.05)
    else:
        raise RuntimeError("clipboard is busy")
    try:
        _u32.EmptyClipboard()
        h = _k32.GlobalAlloc(_GMEM_MOVEABLE, size)
        p = _k32.GlobalLock(h)
        ctypes.memmove(p, data, size)
        _k32.GlobalUnlock(h)
        _u32.SetClipboardData(_CF_UNICODETEXT, h)
    finally:
        _u32.CloseClipboard()


class Screen:
    def __init__(self, mouse_speed: float = 0.1):
        self._sct = getattr(mss, "MSS", None)() if hasattr(mss, "MSS") else mss.mss()
        mon = self._sct.monitors[1]            # primary display
        self.mon = mon
        self.width, self.height = mon["width"], mon["height"]
        scale = min(1.0, MAX_LONG_EDGE / max(self.width, self.height))
        self.sw, self.sh = round(self.width * scale), round(self.height * scale)
        self.factor = self.width / self.sw     # scaled -> real
        self.mouse_speed = mouse_speed         # seconds per move; 0 = instant

    # ---- coordinates -------------------------------------------------
    def to_real(self, xy):
        x, y = xy
        x = min(max(int(x), 0), self.sw - 1)
        y = min(max(int(y), 0), self.sh - 1)
        return self.mon["left"] + round(x * self.factor), self.mon["top"] + round(y * self.factor)

    def to_scaled(self, x, y):
        return round((x - self.mon["left"]) / self.factor), round((y - self.mon["top"]) / self.factor)

    # ---- capture -----------------------------------------------------
    def _grab(self) -> Image.Image:
        shot = self._sct.grab(self.mon)
        return Image.frombytes("RGB", shot.size, shot.bgra, "raw", "BGRX")

    @staticmethod
    def _png_block(img: Image.Image) -> dict:
        buf = io.BytesIO()
        # JPEG: same token cost as PNG but far fewer bytes, so requests upload faster.
        img.save(buf, format="JPEG", quality=72)
        data = base64.b64encode(buf.getvalue()).decode()   # kept in memory only, never written to disk
        return {"type": "image", "source": {"type": "base64", "media_type": "image/jpeg", "data": data}}

    def screenshot(self) -> dict:
        return self._png_block(self._grab().resize((self.sw, self.sh), Image.BILINEAR))

    def zoom(self, region) -> dict:
        x0, y0 = self.to_real(region[:2])
        x1, y1 = self.to_real(region[2:])
        x0, x1 = sorted((x0, x1))
        y0, y1 = sorted((y0, y1))
        img = self._grab().crop((x0 - self.mon["left"], y0 - self.mon["top"],
                                 max(x1, x0 + 1) - self.mon["left"], max(y1, y0 + 1) - self.mon["top"]))
        img.thumbnail((MAX_LONG_EDGE, MAX_LONG_EDGE))
        return self._png_block(img)

    # ---- input -------------------------------------------------------
    def _move(self, xy):
        if xy is not None:
            x, y = self.to_real(xy)
            pyautogui.moveTo(x, y, duration=self.mouse_speed)

    def _with_mods(self, mods, fn):
        keys = _combo(mods) if mods else []
        for k in keys:
            pyautogui.keyDown(k)
        try:
            fn()
        finally:
            for k in reversed(keys):
                pyautogui.keyUp(k)

    def click(self, button="left", clicks=1, coordinate=None, text=None):
        self._move(coordinate)
        self._with_mods(text, lambda: pyautogui.click(button=button, clicks=clicks, interval=0.04))

    def click_real(self, x: int, y: int, button="left", clicks=1):
        """Click at real screen pixels (used for accessibility-tree elements)."""
        pyautogui.moveTo(x, y, duration=self.mouse_speed)
        pyautogui.click(button=button, clicks=clicks, interval=0.04)

    def drag(self, start, end, text=None):
        self._move(start)
        x, y = self.to_real(end)
        self._with_mods(text, lambda: pyautogui.dragTo(x, y, duration=max(self.mouse_speed, 0.2), button="left"))

    def scroll(self, direction, amount, coordinate=None, text=None):
        self._move(coordinate)
        amount = int(amount or 3)
        def do():
            if direction in ("up", "down"):
                pyautogui.scroll(120 * amount * (1 if direction == "up" else -1))
            else:
                pyautogui.hscroll(120 * amount * (1 if direction == "right" else -1))
        self._with_mods(text, do)

    def type_text(self, text: str):
        # Clipboard paste handles any Unicode; pyautogui.write only does ASCII.
        if text.isascii() and "\n" not in text:
            pyautogui.write(text, interval=0)
            return
        old = _clipboard_get()
        _clipboard_set(text.replace("\n", "\r\n"))
        pyautogui.hotkey("ctrl", "v")
        time.sleep(0.2)
        if old is not None:
            _clipboard_set(old)

    def key(self, text: str, repeat: int = 1):
        for _ in range(max(1, min(int(repeat or 1), 100))):
            pyautogui.hotkey(*_combo(text))

    def hold_key(self, text: str, duration: float):
        keys = _combo(text)
        for k in keys:
            pyautogui.keyDown(k)
        time.sleep(min(float(duration), 300))
        for k in reversed(keys):
            pyautogui.keyUp(k)

    def cursor(self) -> str:
        x, y = self.to_scaled(*pyautogui.position())
        return f"X={x}, Y={y}"
