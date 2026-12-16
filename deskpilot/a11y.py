"""Windows UI Automation (the accessibility tree) for precise clicks and typing.

Claude calls `ui_elements` to get a short numbered list of the controls in the active window
(buttons, fields, links, menu items...) with their real positions, then `click_element` /
`type_into` by number. That's more accurate than guessing pixels from a screenshot, and
`type_into` can set a field's text directly without keystrokes.
"""
import ctypes
import os
import time

import uiautomation as auto

_u32 = ctypes.windll.user32
_GW_HWNDNEXT, _GWL_EXSTYLE, _WS_EX_TOOLWINDOW = 2, -20, 0x80


def target_window() -> int:
    """The app window the user sees: the foreground window, skipping DeskPilot's own windows."""
    me = os.getpid()
    h = _u32.GetForegroundWindow()
    while h:
        pid = ctypes.c_ulong()
        _u32.GetWindowThreadProcessId(h, ctypes.byref(pid))
        visible = _u32.IsWindowVisible(h) and not _u32.IsIconic(h)
        tool = _u32.GetWindowLongW(h, _GWL_EXSTYLE) & _WS_EX_TOOLWINDOW
        if pid.value != me and visible and not tool and _u32.GetWindowTextLengthW(h) > 0:
            return h
        h = _u32.GetWindow(h, _GW_HWNDNEXT)
    return 0

_k32 = ctypes.windll.kernel32
_GA_ROOT, _QUERY_LIMITED = 2, 0x1000
_IS_PASSWORD = 30019             # UIA_IsPasswordPropertyId


def _pid(h: int) -> int:
    pid = ctypes.c_ulong()
    _u32.GetWindowThreadProcessId(h, ctypes.byref(pid))
    return pid.value


def _process_name(pid: int) -> str:
    h = _k32.OpenProcess(_QUERY_LIMITED, False, pid)
    if not h:
        return ""
    try:
        buf, size = ctypes.create_unicode_buffer(520), ctypes.c_ulong(520)
        if _k32.QueryFullProcessImageNameW(h, 0, buf, ctypes.byref(size)):
            return os.path.basename(buf.value)
        return ""
    finally:
        _k32.CloseHandle(h)


def _text(h: int, fn) -> str:
    buf = ctypes.create_unicode_buffer(256)
    fn(h, buf, 256)
    return buf.value


def foreground() -> dict:
    """The window keystrokes go to: its program (e.g. "powershell.exe", or "Run box"), title, and whether it is
    one of DeskPilot's own windows. Never raises."""
    try:
        h = _u32.GetForegroundWindow()
        if not h:
            return {"process": "", "title": "", "ours": False}
        pid = _pid(h)
        title, cls = _text(h, _u32.GetWindowTextW), _text(h, _u32.GetClassNameW)
        proc = _process_name(pid)
        if cls == "#32770" and proc.lower() == "explorer.exe" and title in ("Run", "Ausführen", "Exécuter",
                                                                             "Ejecutar", "Esegui", "चलाएँ"):
            proc = "Run box"
        return {"process": proc, "title": title, "ours": pid == os.getpid()}
    except Exception:
        return {"process": "", "title": "", "ours": False}


def own_window_at(x: int, y: int) -> bool:
    """True if real pixel (x, y) is on one of DeskPilot's own windows (Claude must never click itself)."""
    try:
        import ctypes.wintypes as wt
        h = _u32.WindowFromPoint(wt.POINT(int(x), int(y)))
        return bool(h) and _pid(_u32.GetAncestor(h, _GA_ROOT) or h) == os.getpid()
    except Exception:
        return False


INTERACTIVE = {
    "ButtonControl", "EditControl", "HyperlinkControl", "MenuItemControl", "ListItemControl",
    "TabItemControl", "CheckBoxControl", "RadioButtonControl", "ComboBoxControl", "TreeItemControl",
    "SplitButtonControl", "MenuBarControl", "DataItemControl", "DocumentControl", "SpinnerControl",
    "SliderControl", "HeaderItemControl",
}
SHORT = {"ButtonControl": "button", "EditControl": "field", "HyperlinkControl": "link",
         "MenuItemControl": "menuitem", "ListItemControl": "item", "TabItemControl": "tab",
         "CheckBoxControl": "checkbox", "RadioButtonControl": "radio", "ComboBoxControl": "dropdown",
         "TreeItemControl": "treeitem", "SplitButtonControl": "button", "MenuBarControl": "menubar",
         "DataItemControl": "cell", "DocumentControl": "document", "SpinnerControl": "spinner",
         "SliderControl": "slider", "HeaderItemControl": "header"}


class Accessibility:
    def __init__(self, screen, max_items: int = 70, budget_s: float = 1.5):
        self.screen = screen
        self.max_items = max_items
        self.budget_s = budget_s
        self._found: dict[int, auto.Control] = {}
        self._names: dict[int, str] = {}

    def list(self, contains: str = "") -> str:
        """Compact list of interactive controls in the foreground window, one per line:
        `id kind "name" @x,y` (screenshot coordinates)."""
        with auto.UIAutomationInitializerInThread(debug=False):
            hwnd = target_window()
            if not hwnd:
                return "No active window."
            top = auto.ControlFromHandle(hwnd)
            needle = contains.lower().strip()
            m = self.screen.mon
            lines, found, names, t0 = [], {}, {}, time.monotonic()
            for ctrl, _depth in auto.WalkControl(top, maxDepth=25):
                if time.monotonic() - t0 > self.budget_s or len(found) >= self.max_items:
                    lines.append("(list truncated; pass `contains` to narrow it)")
                    break
                kind = ctrl.ControlTypeName
                if kind not in INTERACTIVE:
                    continue
                try:
                    if ctrl.IsOffscreen or not ctrl.IsEnabled:
                        continue
                    r = ctrl.BoundingRectangle
                except Exception:
                    continue
                if r.width() <= 2 or r.height() <= 2:
                    continue
                name = (ctrl.Name or "").strip().replace("\n", " ")
                if kind == "EditControl" and not name:
                    name = (ctrl.AutomationId or "text field")
                if not name and kind not in ("EditControl", "DocumentControl"):
                    continue
                if needle and needle not in name.lower():
                    continue
                cx, cy = (r.left + r.right) // 2, (r.top + r.bottom) // 2
                if not (m["left"] <= cx < m["left"] + m["width"] and m["top"] <= cy < m["top"] + m["height"]):
                    continue
                i = len(found) + 1
                found[i] = ctrl
                names[i] = (ctrl.Name or "").strip()
                sx, sy = self.screen.to_scaled(cx, cy)
                lines.append(f'{i} {SHORT.get(kind, kind)} "{name[:60]}" @{sx},{sy}')
            self._found, self._names = found, names
            title = (top.Name or "").strip()[:80]
            head = f'Window: "{title}" — {len(found)} controls (ids valid until the next ui_elements call)'
            return "\n".join([head] + lines) if found else head + "\nNo labelled controls found; use the screenshot."

    def _get(self, i) -> auto.Control:
        ctrl = self._found.get(int(i))
        if ctrl is None:
            raise ValueError(f"no element {i}; call ui_elements again")
        return ctrl

    def center(self, i) -> tuple[int, int]:
        with auto.UIAutomationInitializerInThread(debug=False):
            r = self._get(i).BoundingRectangle
            return (r.left + r.right) // 2, (r.top + r.bottom) // 2

    def verify(self, i) -> tuple[int, int, str]:
        """Re-read element i right before acting. Returns (x, y, name) in real pixels, or raises if the
        element is gone, hidden or no longer has the name Claude saw."""
        with auto.UIAutomationInitializerInThread(debug=False):
            ctrl = self._get(i)
            try:
                r = ctrl.BoundingRectangle
                name = (ctrl.Name or "").strip()
                gone = ctrl.IsOffscreen or r.width() <= 2 or r.height() <= 2
            except Exception:
                gone, name, r = True, "", None
            seen = self._names.get(int(i), "")
            if gone:
                raise ValueError(f"element {i} is no longer on screen; call ui_elements again")
            if seen and name and name != seen:
                raise ValueError(f'element {i} changed from "{seen}" to "{name}"; call ui_elements again')
            return (r.left + r.right) // 2, (r.top + r.bottom) // 2, (name or seen)[:80]

    def set_text(self, i, text: str) -> bool:
        """Set a field's value directly via the Value pattern. Returns False if unsupported."""
        with auto.UIAutomationInitializerInThread(debug=False):
            ctrl = self._get(i)
            try:
                vp = ctrl.GetValuePattern()
                if vp and not vp.IsReadOnly:
                    ctrl.SetFocus()
                    vp.SetValue(text)
                    return True
            except Exception:
                pass
            return False

    _CLICKABLE = {"ButtonControl", "HyperlinkControl", "MenuItemControl", "SplitButtonControl", "ListItemControl",
                  "TabItemControl"}

    def label_at(self, x: int, y: int) -> str:
        """Name of the button or link at real pixel (x, y), or "" (used by the safety check before a pixel
        click; a few milliseconds, and never raises). Web pages often make "buttons" from plain boxes or text,
        so when no real button is found it falls back to the nearest short named box or text around the point."""
        fallback = ""
        try:
            with auto.UIAutomationInitializerInThread(debug=False):
                ctrl = auto.ControlFromPoint(int(x), int(y))
                for _ in range(6):
                    if ctrl is None:
                        break
                    name = (ctrl.Name or "").strip()
                    if ctrl.ControlTypeName in self._CLICKABLE:
                        return name[:80]
                    if not fallback and name and len(name) <= 60 and ctrl.ControlTypeName in self._BOXES:
                        fallback = name
                    ctrl = ctrl.GetParentControl()
        except Exception:
            pass
        return fallback[:80]

    _BOXES = {"GroupControl", "TextControl", "CustomControl", "ImageControl", "PaneControl"}

    def focused(self) -> dict:
        """The control with keyboard focus: its type, name and whether it is a password field. Never raises."""
        try:
            with auto.UIAutomationInitializerInThread(debug=False):
                c = auto.GetFocusedControl()
                return {"type": c.ControlTypeName, "name": (c.Name or "").strip()[:80],
                        "password": bool(c.GetPropertyValue(_IS_PASSWORD))}
        except Exception:
            return {"type": "", "name": "", "password": False}

    def is_password(self, i) -> bool:
        try:
            with auto.UIAutomationInitializerInThread(debug=False):
                return bool(self._get(i).GetPropertyValue(_IS_PASSWORD))
        except Exception:
            return False

    # Window checks (module functions; methods here so tests can replace them)
    @staticmethod
    def foreground() -> dict:
        return foreground()

    @staticmethod
    def own_window_at(x: int, y: int) -> bool:
        return own_window_at(x, y)
