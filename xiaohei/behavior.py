"""双层行为状态机（主行为 + 微动作）、渐进式空闲等级与帧选择。"""
from __future__ import annotations

import random
import time
from typing import Optional

from .config import (
    AFFECTION_LEVEL_NAMES,
    BEHAVIOR_FRAME_MAP,
    HOVER_WAVE_DELAY,
    IDLE_LEVEL_THRESHOLDS,
    MAIN_BEHAVIORS,
    MICRO_ACTIONS,
    WAVE_COOLDOWN,
    WAVE_DURATION,
)


def affection_level(affection: int) -> int:
    """好感度等级 0-5（每 50 点一级）。"""
    return max(0, min(5, affection // 50))


def affection_level_name(affection: int) -> str:
    return AFFECTION_LEVEL_NAMES[affection_level(affection)]


class BehaviorEngine:
    """管理小黑的主行为、微动作叠加、渐进空闲等级与动作帧索引。"""

    def __init__(self, now: Optional[float] = None) -> None:
        t = time.time() if now is None else now
        self.behavior: str = "sit"
        self.behavior_start: float = t
        self.behavior_end: float = t + 8.0
        self.behavior_cooldowns: dict[str, float] = {}
        self.behavior_check_at: float = 0.0

        self.micro_action: Optional[str] = None
        self.micro_until: float = 0.0
        self.micro_cooldowns: dict[str, float] = {}
        self.micro_check_at: float = 0.0

        self.idle_level: int = 0
        self.wave_cooldown_until: float = 0.0
        self.wave_done_this_hover: bool = False

    def compute_idle_level(self, last_interact: float, now: Optional[float] = None) -> int:
        t = time.time() if now is None else now
        idle_time = max(0.0, t - last_interact)
        level = 0
        for i, thresh in enumerate(IDLE_LEVEL_THRESHOLDS):
            if idle_time >= thresh:
                level = i
        return min(level, len(IDLE_LEVEL_THRESHOLDS) - 1)

    def pick_next_behavior(self, last_interact: float, now: Optional[float] = None) -> str:
        t = time.time() if now is None else now
        self.idle_level = self.compute_idle_level(last_interact, t)
        candidates: list[tuple[str, float]] = []
        total_weight = 0.0
        for name, (weight, _cooldown, _min, _max) in MAIN_BEHAVIORS.items():
            if name in self.behavior_cooldowns and t < self.behavior_cooldowns[name]:
                continue
            if name == self.behavior and name != "sit":
                continue
            w = float(weight)
            if self.idle_level >= 2:
                if name in ("sit", "yawn", "stretch"):
                    w *= 1.0 + self.idle_level * 0.4
                elif name in ("lookaround", "groom", "paw_lick"):
                    w *= max(0.3, 1.0 - self.idle_level * 0.15)
            candidates.append((name, w))
            total_weight += w
        if not candidates:
            return "sit"
        r = random.uniform(0, total_weight)
        acc = 0.0
        for name, w in candidates:
            acc += w
            if r <= acc:
                return name
        return candidates[-1][0]

    def update_behavior(self, last_interact: float, now: Optional[float] = None) -> None:
        t = time.time() if now is None else now
        if t < self.behavior_end:
            return
        _, cooldown, _, _ = MAIN_BEHAVIORS.get(self.behavior, (1, 2, 1, 3))
        self.behavior_cooldowns[self.behavior] = t + cooldown
        next_b = self.pick_next_behavior(last_interact, t)
        self.behavior = next_b
        _, _, min_d, max_d = MAIN_BEHAVIORS.get(next_b, (1, 2, 1, 3))
        self.behavior_start = t
        self.behavior_end = t + random.uniform(min_d, max_d)

    def update_micro_action(
        self,
        state: str,
        cursor_in_window: bool,
        hover_since: Optional[float],
        now: Optional[float] = None,
    ) -> bool:
        """更新微动作；如果触发了悬停挥手则返回 True 以便外层触发问候气泡。"""
        t = time.time() if now is None else now
        if self.micro_action and t >= self.micro_until:
            self.micro_action = None
        if self.micro_action or state != "idle":
            return False

        if (
            cursor_in_window
            and hover_since is not None
            and t - hover_since >= HOVER_WAVE_DELAY
            and t >= self.wave_cooldown_until
            and not self.wave_done_this_hover
        ):
            self.micro_action = "wave"
            self.micro_until = t + WAVE_DURATION
            self.wave_cooldown_until = t + WAVE_COOLDOWN
            self.wave_done_this_hover = True
            return True

        for name, (prob, cooldown, min_d, max_d) in MICRO_ACTIONS.items():
            if name in self.micro_cooldowns and t < self.micro_cooldowns[name]:
                continue
            if random.random() < prob:
                self.micro_action = name
                self.micro_until = t + random.uniform(min_d, max_d)
                self.micro_cooldowns[name] = t + cooldown
                break
        return False

    def pick_frame_index(self, state: str, t: float, frame_count: int) -> Optional[int]:
        """根据状态、主行为和微动作选择帧索引（返回 None 表示使用默认坐姿）。"""
        if frame_count <= 0:
            return None
        if state == "sleeping":
            return 1 if frame_count > 1 else 0
        if state != "idle":
            return None

        base_idx = BEHAVIOR_FRAME_MAP.get(self.behavior, 0)

        if self.micro_action == "slow_blink":
            base_idx = 1
        elif self.micro_action == "wave":
            base_idx = 5 if frame_count > 5 else 0

        return base_idx if base_idx < frame_count else 0
