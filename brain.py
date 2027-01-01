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

    def on_petted(self) -> None:
        if self.dnd_mode:
            self.on_emote("zzz")
            return

        self.boredom = max(0.0, self.boredom -18.0)
        self.mischief = max(0.0, self.mischief - 10.0)
        self.on_emote("heart")
        if self.state in ("sleep", "idle_calm", "idle_alert"):
            self._enter_state(random.choice(["clean_1", "idle_calm"]),2.4)


    def start_drag(self) -> None:
        self.dragging = True
        self.active_task = None
        self.perched_hwnd = None
        self.perched_window = None
        self.vx=0.0
        self.vy = 0.0
        self.animation = "idle_alert"
        self.state = "dragged"
    def end_drag(self) ->None:
        self.dragging = False
        self.fall_start_y = self.y
        self.vy = 0.0
        self._enter_state("falling",5.0, anim="jump")

    def trigger_zoomies(self) -> None:
        self.dnd_mode = False
        self.active_task = None
        self.zoomies_left = random.randint(3, 5)
        self.on_emote("sparkle")
        self.start_zoom_leg()


    def queue_window_action(self,kind: str, target: Optional[WindowInfo],auto_triggered: bool = False) -> bool:
        if not target:
            self.on_speech("no window found :(", None, None)

        self.dnd_mode = False
        self.paused_for_popup = False

        btn_offset = 44 if kind in ("close", "ask_close") else 112
        destx = max(
            float(target.left+8),
            min(float(target.right - btn_offset - self.width*0.5), float(self.work_right - self.width))
        )

        desty = self.windowSurfaceY(target)
        self.active_task = PhysicalTask(
            kind=kind,
            target_hwnd = target.hwnd,
            target_title = target.short_name,
            phase = "approach",
            targetX = destx,
            targetY = desty,
            auto_triggered = auto_triggered
        )

        if self.perched_hwnd == target.hwnd:
            self.active_task.phase = "walk_to_btn"
            self._enter_state("task_walk",5.0, anim="move_zoom")
        else:
            land_x = max(float(target.left+12), min(destx - 60, float(target.right - self.width - 12)))
            self._start_jump_to(
                land_x,
                desty,
                after_state="task_walk",
                target_hwnd = target.hwnd
            )
        return True

    def execute_focus_mode(self,dpr: float) -> None:
        self.dnd_mode = False
        self.active_task = None
        count = self.bridge.focusmode(dpr=dpr)
        self.on_emote("sparkle")
        if count>0: self.on_speech(f"hid {count} windows! focus!", None, None)
        else: self.on_speech("all clear! focus time!", None, None)

        corner_x = float(self.work_right - self.width - 36)
        self._start_jump_to(
            corner_x,
            self.floor_Y(),
            after_state = "sleep",
            target_hwnd=None
        )

    def tick(self, dt:float, cursor_x: float, cursor_y: float, dpr:float) -> None:
        if self.dragging: return
        self.spook_cooldown = max(0.0, self.spook_cooldown-dt)

        self.window_refresh_timer-=dt
        if self.window_refresh_timer <= 0.0:
            self.window_refresh_timer = 0.65
            self.work_left, self.work_top, self.work_right, self.work_bottom = (self.bridge.get_work_area(dpr=dpr))
            self.window_cache = self.bridge.get_open_window(dpr=dpr)

        if self.perched_hwnd is not  None and self.state !="jumping":
           live_win = self.bridge.get_window_info(self.perched_hwnd, dpr=dpr)
           if live_win is None or live_win.top<-12:
               self.perched_hwnd = None
               self.perched_window = None
               self.fall_start_y = self.y
               self.vy = -80
               self.on_emote("shock")
               self._enter_state("falling", 5.0, anim="scared")
           else:
               self.perched_window = live_win
               self.y = self.windowSurfaceY(live_win)
               self.x =max(float(live_win.left - self.width*0.2), min(self.x, float(live_win.right - self.width*0.8)))

        idle_sec = self.bridge.get_user_idle_seconds()
        if idle_sec < 25.0: self.active_workSeconds+=dt
        elif idle_sec>120.0:
            self.active_workSeconds = 0.0
            self.next_break = AUTONOMY["break_reminder_seconds"]

        self._update_stats(dt, idle_sec)
        self._process_cursor(dt, cursor_x, cursor_y)

        if self.paused_for_popup:
            self.vx = 0.0
            self.animation = "idle_alert"
            return
        if self.dnd_mode:
            self.animation = "sleep"
            if random.random() < dt * 0.18: self.on_emote("zzz")
            return

        if self.state == "jumping": self._tick_jumping(dt)
        elif self.state == "falling": self._tick_falling(dt)
        elif self.state == "task_walk": self._tick_task_walk(dt, dpr)
        elif self.state == "task_paw": self._tick_task_paw(dt, dpr)
        elif self.state in ("move_walk", "move_zoom"): self._tick_walking(dt)
        else: self._tick_stationary(dt, idle_sec, cursor_x, cursor_y, dpr)

        self.autonomy_check_timer-=dt
        if self.autonomy_check_timer <=0.0:
            self.autonomy_check_timer = 12.0
            self._run_autonomy_checks(idle_sec, dpr)



    def _enter_state(self, state:str, duration: float, anim: Optional[str] = None) -> None:
        self.state = state
        self.state_timer = duration
        self.animation = anim or state

    def _update_stats(self, dt:float, idle_sec: float) -> None:
        if self.state == "sleep":
            self.energy = min(100.0,self.energy+dt*3.8)
            self.boredom = max(0.0, self.boredom-dt*1.2)
        elif self.state == "move_zoom":
            self.energy = max(0.0, self.energy-dt*2.5)
            self.boredom = max(0.0, self.boredom-dt*3.0)
        elif self.state in ("move_walk", "jumping","paw"):
            self.energy = max(0.0, self.energy-dt*0.8)
            self.boredom = max(0.0, self.boredom-dt*1.0)
        else:
            self.energy = max(0.0, self.energy-dt*0.18)
            self.boredom = min(100.0, self.boredom+dt*0.65)
            if self.energy>40.0: self.mischief = min(100.0, self.mischief+dt*0.55)

        if idle_sec>AUTONOMY["afk_sleep_seconds"] and self.active_task is None:
            self.energy = max(0.0, self.energy-dt*2.5)

    def _process_cursor(self, dt:float, cx:float, cy:float) -> None:
        now = time.monotonic()
        if self._last_cursor is None:
            self._last_cursor = (cx,cy,now)
            return

