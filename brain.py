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
        else: self._tick_stationary(dt, idle_sec)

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
        if self.last_cursor is None:
            self._last_cursor = (cx,cy,now)
            return

        lx,ly, lt = self._last_cursor
        elapsed = max(0.008,now-lt)
        speed = math.hypot(cx-lx, cy-ly)/elapsed
        self._last_cursor = (cx, cy, now)
        if self.dnd_mode or self.paused_for_popup or self.active_task is not None: return
        cat_cx = self.x+self.width*0.5
        cat_cy = self.y+self.height*0.5
        dist = math.hypot(cx-cat_cx, cy-cat_cy)

        if(
            speed>PHYSICS["cursor_spook_speed"] and dist<PHYSICS["cursor_spook_radius"]
            and self.spook_cooldown <= 0.0
            and self.state  not in ("jumping", "falling","scared")
        ):
            self.spook_cooldown = 4.5
            self.facing_right = cx<cat_cx
            self.on_emote("shock")
            self._enter_state("scared", 0.55)
            return


        if (
            self.state in "idle_calm" and dist<PHYSICS["cursor_play_radius"]
            and speed <350.0 and self.energy>30.0
            and random.random()<dt*(0.35+self.mischief/180.0)
        ):
            self.facing_right = cx>= cat_cx
            self.mischief = max(0.0, self.mischief-15.0)
            self.post_paw_innocence = random.random()<0.55
            self._enter_state("paw", 0.55)


    def _start_jump_to(self, dest_x: float, dest_y: float, after_state: str, target_hwnd: Optional[int]) -> None:
        self.jump_start = (self.x, self.y)
        self.jump_end = (dest_x, dest_y)
        self.jump_elapsed = 0.0
        dist = math.hypot(dest_x - self.x, dest_y - self.y)
        self.jump_duration = max(0.32, min(0.75, dist/650.0))
        self.jump_after_state = after_state
        self.jump_after_hwnd = target_hwnd
        self.facing_right = dest_x>=self.x
        self.perched_hwnd = None
        self.perched_window = None
        self._enter_state("jumping", self.jump_duration, anim="jump")

    def _tick_jumping(self, dt:float) -> None:
        self.jump_elapsed+=dt

        t = min(1.0, self.jump_elapsed/max(0.01, self.jump_duration))
        sx,sy = self.jump_start
        ex,ey = self.jump_end
        arc_height = max(55.0, min(170.0, abs(ex-sx)*0.22 + abs(ey-sy)*0.2))
        self.x = sx+(ex-sx)*t
        self.y = sy+(ey-sy)*t - math.sin(t*math.pi)*arc_height

        if t>=1.0:
            self.x, self.y = ex, ey
            self.perched_hwnd = self.jump_after_hwnd
            if self.jump_after_state == "task_walk" and self.active_task:
                self.active_task.phase = "walk_to_btn"
                self._enter_state("task_walk", 5.0, anim = "move_zoom")
            else: self._enter_state(self.jump_after_state, random.uniform(1.5, 3.5))

    def _tick_falling(self, dt:float) -> None:
        self.vy = min(PHYSICS["max_fall_speed"], self.vy+PHYSICS["gravity"]*dt)
        self.y += self.vy*dt

        cat_cx = self.x+self.width*0.5
        if self.vy>0:
            for win in self.window_cache:
                surface_y = self.windowSurfaceY(win)
                if(
                    win.left +12<=cat_cx<=win.right-12
                    and self.y>=surface_y
                    and self.y - self.vy*dt<=surface_y+18
                ):
                    self.y = surface_y
                    self.vy = 0.0
                    self.perched_hwnd = win.hwnd
                    self.perched_window = win
                    self._finish_landing()
                    return

        floor = self.floor_Y()
        if self.y>=floor:
            self.y = floor
            self.vy = 0.0
            self.perched_hwnd = None
            self.perched_window = None
            self._finish_landing()

    def _finish_landing(self) -> None:
        fell_distance = self.y-self.fall_start_y
        if fell_distance > PHYSICS["scary_fall_height"]:
            self.on_emote("shock")
            self._enter_state("scared", 0.65)
        else:
            self._enter_state("idle_alert", 1.2)


    def _tick_task_walk(self, dt:float, dpr:float) -> None:
        task = self.active_task
        if not task:
            self._enter_state("idle_calm", 2.0)
            return

        if task.target_hwnd:
            live = self.bridge.get_window_info(task.target_hwnd, dpr=dpr)
            if not live:
                self.active_task = None
                self._enter_state("idle_alert",1.5)
                return
            btn_offset = 44 if task.kind in ("close", "ask_close") else 112
            task.targetX = max(float(live.left+8), min(float(live.right - btn_offset - self.width*0.5), float(self.work_right - self.width)))
            self.y = self.windowSurfaceY(live)

        dx = task.targetX - self.x
        if abs(dx) <=10.0:
            self.x = task.targetX
            self.facing_right = True
            task.phase = "paw"
            self._enter_state("task_paw",0.5, anim="paw")
            return
        self.facing_right = dx>0
        step = PHYSICS["zoom_speed"]*0.85*dt
        self.x += step if dx>0 else -step
    def _tick_task_paw(self, dt:float, dpr: float) -> None:
        self.state_timer-=dt
        if self.state_timer>0.0: return

        task = self.active_task
        self.active_task = None
        if not task:
            self._enter_state("clean_1", 2.0)
            return

        if task.kind == "minimize" and task.target_hwnd:
            ye = self.bridge.minimize_window(task.target_hwnd)
            if ye:
                self.on_emote("sparkle")
                if not task.auto_triggered:
                    self.on_speech(f"booped {task.target_title}!", None, None)
            self._enter_state("clean_2", 2.2)
        elif task.kind == "close" and task.target_hwnd:
            ye = self.bridge.close_window(task.target_hwnd)
            if ye:
                self.on_emote("sparkle")
                self.on_speech(f"shooed {task.target_title}!", None, None)
            self._enter_state("clean_1",2.4)


        elif task.kind == "ask_close" and task.target_hwnd:
            hwnd = task.target_hwnd
            label = task.target_title

            def confirm_close() -> None:
                live = self.bridge.get_window_info(hwnd, dpr=dpr)
                if live: self.queue_window_action("close", live, auto_triggered=False)

            def reject_close() -> None:
                self.on_emote("shock")
                self._enter_state("scared", 0.6)
                self._post_paw_innocence = True

            self.on_speech(f"close {label}?", confirm_close, reject_close)
            self._enter_state("idle_alert", 6.0)


    def _tick_walking(self, dt: float) -> None:
        speed = PHYSICS["zoom_speed"] if self.state == "move_zoom" else PHYSICS["walk_speed"]
        direction = 1.0 if self.facing_right else -1.0
        self.x += direction*speed*dt
        self.state_timer -=dt
        if self.perched_window is not None:
            minx = float(self.perched_window.left+4)
            maxx = float(self.perched_window.right - self.width-4)
        else:
            minx = float(self.work_left+4)
            maxx = float(self.work_right - self.width-4)


        hit_edge = False
        if self.x<=minx:
            self.x=minx
            hit_edge = True
        elif self.x>=maxx:
            self.x=maxx
            hit_edge = True


        if hit_edge:
            if self.zoomies_left>0:
                self.facing_right = not self.facing_right
                self.zoomies_left -= 1
                if self.zoomies_left == 0: self._enter_state("clean_1",2.2)
                return

            if self.perched_window is not None and random.random()<0.45:
                self._enter_state("idle_alert",1.2)
                if random.random()<0.5:
                    dest_x = max(float(self.work_left+24), min(self.x+(90 if self.facing_right else -90), float(self.work_right-self.width-24)))
                    self._start_jump_to(dest_x,self.floor_Y(), after_state = "idle_calm", target_hwnd=None)
                    return


            self.facing_right = not self.facing_right
            self._enter_state("idle_calm", random.uniform(1.0,2.2))
            return

        if self.state_timer <=0.0:
            if self.zoomies_left>0:
                self.zoomies_left -=1
                self.start_zoom_leg()
            elif self.post_paw_innocence:
                self.post_paw_innocence = False
                self._enter_state(random.choice(["clean_1","clean_2"]), random.uniform(2.5, 4.0))
            else: self._pick_autonomous_state()

    def _tick_stationary(self, dt:float, idle_sec: float) -> None:
        self.state_timer-=dt
        if self.state == "sleep" and random.random()<dt*0.25: self.on_emote("zzz")
        if self.state_timer>0.0: return

        if self.state == "scared":
            self._enter_state("move_zoom", random.uniform(0.65, 1.1))
            return

        if self.state == "paw" and self.post_paw_innocence:
            self.facing_right = not self.facing_right
            self._enter_state("move_zoom",0.55)
            return

        if idle_sec>AUTONOMY["afk_sleep_seconds"] and self.state!="sleep":
            self._enter_state("sleep", random.uniform(10.0, 20.0))
            self.on_emote("zzz")
            return

        self._pick_autonomous_state()


    def start_zoom_leg(self) -> None:
        self.facing_right = random.choice([True, False])
        if random.random() < 0.35 and self.perched_window is None:
            hop_x = max(float(self.work_left+20), min(self.x+(160 if self.facing_right else -160), float(self.work_right - self.width - 20)))
            self._start_jump_to(hop_x, self.floor_Y(), after_state="move_zoom", target_hwnd=None)
        else:
            self._enter_state("move_zoom", random.uniform(0.9, 1.7))


    def _pick_autonomous_state(self) -> None:
        if self.energy<24.0:
            self._enter_state("sleep", random.uniform(8.0, 16.0))
            self.on_emote("zzz")
            return

        if self.boredom>72.0 and self.energy>55.0 and random.random()<0.45:
            self.trigger_zoomies()
            return

        if self.mischief>58.0 and self.window_cache and random.random()<0.38:
            candidates = [w for w in self.window_cache if w.hwnd != self.perched_hwnd and w.top>70]
            if candidates:
                target = random.choice(candidates[:3])
                land_x = random.uniform(
                   float(target.left+16),
                    max(float(target.left+20), float(target.right-self.width-16))
                )
                self.mischief = max(0.0, self.mischief-20.0)
                self._start_jump_to(land_x, self.windowSurfaceY(target), after_state="idle_alert", target_hwnd=target.hwnd)
                return
        if self.perched_window is not None and random.random()<0.28:
            dest_x = max(float(self.work_left+20), min(self.x+random.uniform(-120, 120), float(self.work_right-self.width-20)))
            self._start_jump_to(dest_x,self.floor_Y(), after_state="idle_calm", target_hwnd=None)
            return



        roll = random.random()
        if roll<0.30:
            self.facing_right = random.choice([True, False])
            self._enter_state("move_walk", random.uniform(1.8,4.2))
        elif roll<0.48: self._enter_state("idle_calm", random.uniform(2.5, 5.0))
        elif roll<0.64: self._enter_state("idle_alert", random.uniform(1.8,3.4))
        elif roll<0.78: self._enter_state("clean_1", random.uniform(2.2, 4.0))
        elif roll < 0.9: self._enter_state("clean_2", random.uniform(2.2, 4.0))
        else: self._enter_state("sleep", random.uniform(6.0,12.0))


    def _run_autonomy_checks(self, idle_sec:float, dpr:float) -> None:
        if self.dnd_mode or self.paused_for_popup or self.active_task is not None: return
        if idle_sec>45.0: return

        if self.active_workSeconds>=self.next_break:
            self.next_break=self.active_workSeconds + AUTONOMY["break_snooze_seconds"]
            msg = random.choice(["stretch!", "water?", "blink + rest eyes!"])
            self.on_emote("heart")
            self.on_speech(msg,None,None)
            self._enter_state("paw",0.7)
            return


        windows=self.bridge.get_open_window(dpr=dpr)
        if not windows: return
        for win in windows:
            if not win.is_foreground and not win.is_protected and win.idle_seconds >= AUTONOMY["safe_auto_minimize_idle_sec"]:
                self.queue_window_action("minimize", win, auto_triggered=True)
                return


        now = time.monotonic()
        if len(windows)>=AUTONOMY["clutter_window_threshold"] and (now - self.last_ask_close)>=AUTONOMY["ask_close_cooldown_sec"]:
            stale = [w for w in windows if not w.is_foreground and not w.is_protected and w.idle_seconds >= AUTONOMY["ask_close_idle_sec"]]
            if stale: self.last_ask_close = now
            victim = max(stale, key=lambda w: w.idle_seconds)
            self.queue_window_action("ask_close",victim, auto_triggered=True)


