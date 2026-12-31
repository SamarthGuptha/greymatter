from dataclasses import dataclass
import platform, os, subprocess,time
from typing import Dict,Optional,Tuple, List
from config import APP_LAUNCH_ALIASES, AUTONOMY
import ctypes
from ctypes import wintypes

user32 = ctypes.windll.user32
dwmapi = ctypes.windll.dwmapi

SWMINIMIZE = 6
WMCLOSE=0x0010
GWLEXSTYLE = -20
WSEXTOOLWINDOW = 0x00000080
SPIGETWORKAREA = 0x0030
DWMWACLOAKED = 14
WNDENUMPROC = ctypes.WINFUNCTYPE(wintypes.BOOL,wintypes.HWND, wintypes.LPARAM)

class LASTINPUTINFO(ctypes.Structure):
    _fields_ = [
        ("cbSize", wintypes.UINT),
        ("dwTime", wintypes.DWORD)
    ]

@dataclass
class WindowInfo:
    hwnd: int
    title: str
    left: int
    top: int
    right: int
    bottom: int
    is_foreground: bool = False
    idle_seconds: float = 0.0

    @property
    def width(self) -> int: return self.right - self.left
    @property
    def height(self) -> int: return self.bottom - self.top
    @property
    def short_name(self) -> str:
        parts = [seg.strip() for seg in self.title.replace("—", "-").split("-") if seg.strip()]
        candidate = parts[-1] if parts else self.title
        return candidate[:14] + (".." if len(candidate) > 14 else "")
    @property
    def is_protected(self) -> bool:
        low = self.title.lower()
        return any(kw in low for kw in AUTONOMY["protected_window_keywords"])

class WindowsBridge:
    def __init__(self) -> None:
        self._own_pid = os.getpid()
        self._last_active_ts: Dict[int,float] = {}

    def get_work_area(self, dpr: float=1.0) -> Tuple[int, int, int, int]:
        try:
            rect = wintypes.RECT()
            user32.SystemParametersInfoW(SPIGETWORKAREA, 0, ctypes.byref(rect), 0)
            scale = max(1.0, float(dpr))
            return (
                int(rect.left/scale),
                int(rect.top/scale),
                int(rect.right/scale),
                int(rect.bottom/scale)
            )
        except Exception: return (0, 0, 1280, 720)

    def get_user_idle_seconds(self) -> float:
        try:
            lii = LASTINPUTINFO()
            lii.cbSize = ctypes.sizeof(LASTINPUTINFO)
            if user32.GetLastInputInfo(ctypes.byref(lii)):
                tick_now = ctypes.windll.kernel32.GetTickCount()
                elapsed_ms = (tick_now - lii.dwTime) & 0xFFFFFFFF
                return elapsed_ms/1000.0
        except Exception: pass
        return 0.0

    def is_cloaked(self, hwnd: int) -> bool:
        try:
            cloaked = wintypes.DWORD(0)
            hr = dwmapi.DwmGetWindowAttribute(hwnd, DWMWACLOAKED, ctypes.byref(cloaked), ctypes.sizeof(cloaked))
            return hr == 0 and cloaked.value !=0
        except Exception: return False


    def get_open_window(self, dpr: float = 1.0) -> List[WindowInfo]:
        now = time.monotonic()
        scale=max(1.0, float(dpr))
        fg_hwnd = user32.GetForegroundWindow()
        results: List[WindowInfo] = []
        seen_hwnds = set()

        def enum_cb(hwnd: int, _lparam: int) -> bool:
            try:
                if not user32.IsWindowVisible(hwnd) or user32.IsIconic(hwnd): return True
                pid = wintypes.DWORD(0)
                user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
                if pid.value == self._own_pid: return True
                exStyle = user32.GetWindowLongW(hwnd, GWLEXSTYLE)
                if exStyle & WSEXTOOLWINDOW: return True
                if self.is_cloaked(hwnd): return True
                length = user32.GetWindowTextLengthW(hwnd)
                if length <=0: return True
                buf = ctypes.create_unicode_buffer(length+1)
                user32.GetWindowTextW(hwnd,buf, length+1)
                title = buf.value.strip()
                if not title or title in (
                    "Program Manager",
                    "Windows Input Experience",
                    "Microsoft Text Input Application"
                ): return True


                rect = wintypes.RECT()
                if not user32.GetWindowRect(hwnd,ctypes.byref(rect)): return True
                left = int(rect.left/scale)
                top = int(rect.top/scale)
                right=int(rect.right/scale)
                bottom = int(rect.bottom/scale)

                if (right-left) <220 or (bottom-top) < 120: return True
                if top <-12 or bottom <=40: return True


                is_fg = hwnd == fg_hwnd
                seen_hwnds.add(hwnd)
                if is_fg or hwnd not in self._last_active_ts: self._last_active_ts[hwnd] = now

                idle_sec = 0.0 if is_fg else max(0.0, now-self._last_active_ts[hwnd])
                results.append(
                    WindowInfo(
                        hwnd=hwnd,
                        title=title,
                        left=left,
                        top=top,
                        right=right,
                        bottom=bottom,
                        is_foreground=is_fg,
                        idle_seconds = idle_sec
                    )
                )
            except Exception: pass
            return True
        try: user32.EnumWindows(WNDENUMPROC(enum_cb), 0)
        except Exception: return []

        for stale in list(self._last_active_ts.keys()):
            if stale not in seen_hwnds: del self._last_active_ts[stale]

        return results

    def get_window_info(self, hwnd: int, dpr: float = 1.0) -> Optional[WindowInfo]:
        try:
            if not user32.IsWindow(hwnd) or not user32.IsWindowVisible(hwnd) or user32.IsIconic(hwnd): return None
            rect = wintypes.RECT()
            if not user32.GetWindowRect(hwnd, ctypes.byref(rect)): return None
            length = user32.GetWindowTextLengthW(hwnd)
            buf = ctypes.create_unicode_buffer(length+1)
            user32.GetWindowTextW(hwnd, buf,length+1)
            scale = max(1.0, float(dpr))

            return WindowInfo(
                hwnd = hwnd,
                title = buf.value.strip(),
                left = int(rect.left/scale),
                top = int(rect.top/scale),
                right = int(rect.right / scale),
                bottom = int(rect.bottom/scale),
                is_foreground = (hwnd == user32.GetForegroundWindow())
            )
        except Exception: return None


    def find_window(self, query: str, dpr: float = 1.0) -> Optional[WindowInfo]:
        q = query.strip().lower()
        windows = self.get_open_window(dpr=dpr)
        if not q or q in ("this", "active", "current"):
            for w in windows:
                if w.is_foreground: return w
            return windows[0]



        for w in windows:
            if q in w.title.lower(): return w
        return None


    def minimize_window(self, hwnd: int) -> bool:
        try: return bool(user32.ShowWindow(hwnd, SWMINIMIZE))
        except Exception: return False


    def close_window(self, hwnd: int) -> bool:
        try: return bool(user32.PostMessageW(hwnd, WMCLOSE, 0, 0))
        except Exception: return False

    def focusmode(self, dpr: float =1.0) -> int:
        windows = self.get_open_windows(dpr=dpr)
        if not windows: return 0
        fg = next((w for w in windows if w.is_foreground), windows[0])
        count = 0
        for w in windows:
            if w.hwnd != fg.hwnd and not w.is_protected:
                if self.minimize_window(w.hwnd): count+=1
        return count


    def launch_app(self, app_query: str) -> Tuple[bool, str]:
        key = app_query.strip().lower()
        if not key: return False, "open what?"

        target = APP_LAUNCH_ALIASES.gey(key, key)
        try:
            os.startfile(target)
            return True, f"opening {key}!!!"
        except Exception:
            return False, f"cant find {key} :( "

