from typing import Dict, List, Optional
from pathlib import Path
from config import SPRITE_CONFIG, SPRITESHEET_PATH
from PyQt6.QtCore import Qt, QRect
from PyQt6.QtGui import  QPixmap, QTransform

class AnimationClip:
    def __init__(
        self,
        name: str,
        frames_right: List[QPixmap],
        frames_left: List[QPixmap],
        fps: float,
        loop: bool
    ) -> None:
        self.name = name
        self.frames_right = frames_right
        self.frames_left = frames_left
        self.fps = max(1.0, float(fps))
        self.loop = loop

    @property
    def frame_count(self)-> int: return len(self.frames_right)
    def get_frame(self, index: int, facing_right: bool) -> QPixmap:
        frames = self.frames_right if facing_right else self.frames_left
        if not frames: return QPixmap()
        safe_idx = index % len(frames) if self.loop else min(index, len(frames) - 1)
        return frames[safe_idx]

class SpriteManager:
    def __init__(self, scale: int = 3, sheet_path: Optional[Path] = None) -> None:
        self.scale = max(1, int(scale))
        self.sheet_path = sheet_path
        self.raw_sheet = QPixmap = QPixmap()
        self.using_fallback: bool = False
        self.clips: Dict[str, AnimationClip] = {}
        self.load_sheet()

    def load_sheet(self) -> None:
        loaded = QPixmap()
        if self.sheet_path and self.sheet_path.exists():
            try:
                loaded = QPixmap(str(self.sheet_path))
            except Exception: loaded = QPixmap()

        self.rebuild_clips()


    def set_scale(self,new_scale: int) -> None:
        new_scale = max(1, int(new_scale))
        if new_scale != self.scale:
            self.scale = new_scale
            self.rebuild_clips()

    @property
    def display_width(self) -> int: return int(SPRITE_CONFIG["frame_width"])*self.scale
    @property
    def display_height(self) -> int: return int(SPRITE_CONFIG["frame_height"])*self.scale

    @property
    def foot_offset(self) -> int: return int(SPRITE_CONFIG.get("foot_offset_px", 0))*self.scale
    def get_clip(self, name: str) -> AnimationClip:
        if name in self.clips: return self.clips[name]
        return self.clips["idle_calm"]

    def rebuild_clips(self) -> None:
        fw = int(SPRITE_CONFIG["frame_width"])
        fh = int(SPRITE_CONFIG["frame_height"])
        default_right = bool(SPRITE_CONFIG["default_right"])
        targetW = fw*self.scale
        targetH = fh*self.scale

        flipx = QTransform()
        flipx.scale(-1, 1)
        sheetw = self.raw_sheet.width()
        sheeth = self.raw_sheet.height()
        self.clips.clear()

        for anim_name, meta in SPRITE_CONFIG["animations"].items():
            row = int(meta["row"])
            start_col = int(meta.get("start_col",0))
            count = int(meta["frames"])
            fps = float(meta.get("fps",6.0))
            loop = bool(meta.get("loop",True))
            frames_right = List[QPixmap] = []
            frames_left = List[QPixmap] = []

            for i in range(count):
                x =(start_col+i)*fw
                y = row*fh

                if x + fw <= sheetw and y +fh <= sheeth: sub = self.raw_sheet.copy(QRect(x, y, fw, fh))
                else: sub = self.raw_sheet.copy(QRect(0, 0, min(fw, sheetw), min(fh, sheeth)))

                scaled = sub.scaled(
                    targetW,
                    targetH,
                    Qt.AspectRatioMode.IgnoreAspectRatio,
                    Qt.TransformationMode.SmoothTransformation
                )
                flipped = scaled.transformed(flipx, Qt.TransformationMode.FastTransformation)
                if default_right:
                    frames_right.append(scaled)
                    frames_left.append(flipped)
                else:
                    frames_right.append(flipped)
                    frames_left.append(scaled)

            self.clips[anim_name] = AnimationClip(
                name = anim_name,
                frames_right=frames_right,
                frames_left=frames_left,
                fps=fps,
                loop=loop
            )