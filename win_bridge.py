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

    #def get_user_idle_seconds(self) -> float:
