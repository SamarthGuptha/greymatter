from pathlib import Path
import sys

def getbase_dir() -> Path:
    if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"): return Path(sys._MEIPASS)
    return Path(__file__).resolve().parent

BASE_DIR = getbase_dir()
ASSETS_DIR = BASE_DIR / "assets"
SPRITESHEET_PATH = ASSETS_DIR / "cat_spritesheet.png"
PIXEL_FONT_PATH = ASSETS_DIR / "pixel_font.ttf"

DEFAULT_SCALE = 3
MIN_SCALE=2
MAX_SCALE=4
TICK_MS = 33

PALETTE = {
    "cream": "#FFF8EE",
    "cream_dark": "#EFE5D5",
    "slate":"#262936",
    "slate_muted": "#5A6073",
    "shadow": "#1B1E2A",
    "mint":"A8E6CF",
    "mint_hover": "#8EDCC0",
    "coral": "#FFAAA5",
    "periwinkle": "#A5C8FF",
    "periwinkle_hover": "89B6FF",
    "lavender":"#D4C4FB",
    "lavender_hover": "#C0AAF8",
    "amber": "#FFE194"
}

SPRITE_CONFIG = {
    "frame_width": 32,
    "frame_height": 32,
    "foot_offset_px": 2,
    "default_facing_right": True,
    "animations": {
        "idle_calm": {"row":0, "start_col":0, "frames": 4, "fps": 6.0, "loop": True},
        "idle_alert": {"row": 1, "start_col": 0, "frames": 4, "fps":6.0, "loop": True},
        "clean_1": {"row": 2, "start_col": 0, "frames": 4, "fps": 6.0, "loop": True},
        "clean_2": {"row": 3, "start_col": 0, "frames": 4, "fps": 6.0, "loop": True},
        "move_walk":{"row": 4, "start_col": 0, "frames": 8, "fps": 10.0, "loop": True},
        "move_zoom":{"row": 5, "start_col": 0, "frames": 8, "fps": 12.0, "loop": True},
        "sleep":{"row": 6, "start_col": 0, "frames": 4, "fps": 3.0, "loop": True},
        "paw":{"row": 7, "start_col": 0, "frames": 6, "fps": 10.0, "loop": False},
        "jump":{"row": 8, "start_col": 0, "frames": 7, "fps": 10.0, "loop": False},
        "scared":{"row": 9, "start_col": 0, "frames": 8, "fps": 10.0, "loop": False}
    }
}

PHYSICS = {
    "walk_speed": 115.0,
    "zoom_speed": 290.0,
    "gravity": 1350.0,
    "max_feel_speed": 950.0,
    "scary_fall_height": 220.0,
    "cursor_spook_speed": 1850.0,
    "cursor_spook_radius": 115.0,
    "cursor_play_radius": 150.0,
    "jump_duration": 0.45
}

AUTONOMY = {
    "afk_sleep_seconds": 150.0,
    "break_reminder_seconds": 45*60,
    "break_snooze_seconds": 15*60,
    "safe_auto_minimize_idle_sec":30*60,
    "clutter_window_threshold": 6,
    "ask_close_idle_sec": 20*60,
    "ask_close_cooldown_sec": 8*60,
    "protected_window_keywords": [
        "task manager",
        "obs",
        "zoom",
        "teams",
        "meet",
        "premiere",
        "davinci",
        "blender",
        "visual studio",
        "vs code",
        "pycharm"
    ]
}
HOTKEYMOD = 0x0001
HOTKEYVK = 0x43
HOTKEYLABEL = "Alt+C"

APP_LAUNCH_ALIASES = {
    "notepad": "notepad.exe",
    "calc": "calc.exe",
    "calculator": "calc.exe",
    "explorer": "explorer.exe",
    "files": "explorer.exe",
    "cmd": "cmd.exe",
    "terminal": "wt.exe",
    "paint": "mspaint.exe",
    "chrome": "chrome",
    "edge": "msedge",
    "firefox": "firefox",
    "spotify": "spotify",
    "discord": "discord",
    "code": "code",
    "vscode": "code"
}