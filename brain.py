import math,random,time
from dataclasses import dataclass
from typing import Callable, List, Optional, Tuple
from config import AUTONOMY,PHYSICS
from win_bridge import WindowInfo, WindowsBridge

@dataclass
class PhysicalTask:
    kind: str
    target_hwnd: Optional[int] = None
    target_title: str = ""
    phase: str = "approach"
    targetX: float = 0.0
    targetY:float = 0.0
    auto_triggered: bool = False

class catbrain:
    def __init__(self,
        win_bridge: WindowsBridge,
        on_emote: Callable[[str], None],
        on_speech: Callable[[str, Optional[Callable[[], None]], Optional[Callable[[], None]]], None]
    ) -> None:
        self.bridge=win_bridge
        self.on_emote = on_emote
        self.on_speech = on_speech

        self.x:float = 300.0
        self.y:float = 300.0
        self.vx:float = 0.0
        self.vy:float = 0.0
        self.facing_right: bool = True

        self.width: int=96
        self.height: int=96
        self.foot_offset: int = 0
        self.work_left: int = 0
        self.work_top: int = 0
        self.work_right: int = 1280
        self.work_bottom: int = 720



        self.state: str = "idle_calm"
        self.animation: str = "idle_calm"
        self.state_timer: float = 2.0
        self.dnd_mode: bool = False
        self.paused_for_popup: bool = False
        self.dragging:bool = False

        self.jump_start: Tuple[float, float] = (0.0, 0.0)
        self.jump_end: Tuple[float, float] = (0.0, 0.0)
        self.jump_elapsed: float = 0.0
        self.jump_duration: float = PHYSICS["jump_duration"]
        self.jump_after_state: str = "idle_alert"
        self.jump_target_hwnd: Optional[int] = None
        self.perched_hwnd: Optional[int] = None
        self.perched_window: Optional[WindowInfo] = None
        self.fall_start_y: float = 0.0

        self.energy: float = 82.0
        self.boredom: float = 35.0
        self.mischief: float = 48.0

        self.active_task: Optional[PhysicalTask] = None
        self.post_paw_innocence: bool = False
        self.zoomies_left: int = 0

        self.last_cursor: Optional[Tuple[float, float, float, float]] = None
        self.spook_cooldown: float = 0.0
        self.autonomy_check_timer: float = 8.0
        self.last_ask_close: float = 0.0
        self.active_workSeconds: float = 0.0
        self.next_break: float = AUTONOMY["break_reminder_seconds"]
        self.window_cache: List[WindowInfo] = []
        self.window_refresh_timer: float = 0.0


    def sync_geometry(self, width:int, height: int, foot_offset:int, dpr: float) -> None:
        self.width=width
        self.height=height
        self.foot_offset = foot_offset
        self.work_left, self.work_top, self.work_right, self.work_bottom = (self.bridge.get_work_area(dpr=dpr))

    def place_on_taskbar(self, dpr:float)->None:
        self.work_left, self.work_top, self.work_right, self.work_bottom = (self.bridge.get_work_area(dpr=dpr))
        self.x = max(self.work_left+80, self.work_right - self.width -140)
        self.y = self.floor_Y()
        self.perched_hwnd=None
        self.perched_window = None

    def floor_Y(self) -> float: return float(self.work_bottom - self.height + self.foot_offset)
    def windowSurfaceY(self, win:WindowInfo) -> float: return float(win.top - self.height+self.foot_offset)
    def set_dnd(self, enabled: bool)-> None:
        self.dnd_mode=enabled
        self.active_task = None
        if enabled:
            self._enter_state("sleep", 9999.0)
            self.on_emote("zzz")
        else:
            self.energy = max(self.energy, 65.0)
            self._enter_state("idle_alert", 1.8)
            self.on_emote("sparkle")

    def _enter_state(self) -> None:
        return
