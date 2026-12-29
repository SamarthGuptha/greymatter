from typing import Dict, List, Optional
from pathlib import Path
from config import SPRITE_CONFIG, SPRITESHEET_PATH
import PyQt6.QtCore import Qt, QRect
from PyQt6.Qt import QColor, QImage, QPainter, QPixmap, QTransform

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


