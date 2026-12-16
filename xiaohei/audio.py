"""音效播放管理：带优先级、概率、独立冷却与静音控制。"""
from __future__ import annotations

import os
import random
import threading
import time
from typing import Callable

from .config import DONE_CHIME_WAV, SOUND_META, SOUNDS, SOUNDS_DIR


def play_wav(path: str) -> None:
    """异步播放一个 wav 文件；非 Windows 或文件缺失时静默跳过。"""
    try:
        import winsound

        if not os.path.isfile(path):
            return
        winsound.PlaySound(
            path,
            winsound.SND_FILENAME | winsound.SND_ASYNC | winsound.SND_NODEFAULT,
        )
    except Exception:
        pass


class SoundManager:
    """负责音效节流、优先级抢占与冷却调度。"""

    def __init__(self, is_enabled: Callable[[], bool]) -> None:
        self._is_enabled = is_enabled
        self._last_sound_at = 0.0
        self._last_sound_priority = 0
        self._sound_last: dict[str, float] = {}

    def play(self, kind: str) -> bool:
        """按优先级/概率/冷却决定是否播放；返回 True 表示已派发播放。"""
        if not self._is_enabled():
            return False
        meta = SOUND_META.get(kind, {"priority": 1, "probability": 1.0, "cooldown": 0.2})
        if meta["probability"] < 1.0 and random.random() > meta["probability"]:
            return False
        wav_name = SOUNDS.get(kind)
        if not wav_name:
            return False
        now = time.time()
        last_play = self._sound_last.get(kind, 0.0)
        if now - last_play < meta["cooldown"]:
            return False
        if now - self._last_sound_at < 0.08 and meta["priority"] <= self._last_sound_priority:
            return False

        self._last_sound_at = now
        self._last_sound_priority = meta["priority"]
        self._sound_last[kind] = now
        full_path = os.path.join(SOUNDS_DIR, wav_name)
        threading.Thread(target=play_wav, args=(full_path,), daemon=True).start()
        return True

    def play_done_chime(self) -> bool:
        """播放任务完成提示音。"""
        if not self._is_enabled():
            return False
        full_path = os.path.join(SOUNDS_DIR, DONE_CHIME_WAV)
        threading.Thread(target=play_wav, args=(full_path,), daemon=True).start()
        return True
