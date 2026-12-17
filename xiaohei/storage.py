"""运行时状态、用户偏好、窗口位置与成长统计的原子持久化。"""
from __future__ import annotations

import json
import os
import time
from typing import Optional, Tuple

from .agent_bridge import (
    normalize_action,
    read_agent_snapshot,
    upsert_source_status,
)
from .config import (
    ACCESSORY_KEYS,
    DEFAULT_PREFS,
    DEFAULT_STATS,
    POSITION_JSON,
    PREFS_JSON,
    STATES,
    STATS_JSON,
    STATUS_JSON,
    USER_PET_DIR,
)


def ensure_user_dir() -> None:
    os.makedirs(USER_PET_DIR, exist_ok=True)


def _atomic_write_json(path: str, payload: dict, indent: Optional[int] = None) -> None:
    ensure_user_dir()
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, indent=indent)
    os.replace(tmp, path)


def write_status(
    state: str,
    msg: str = "",
    step: str = "",
    progress: Optional[dict] = None,
    action: Optional[dict] = None,
    source: str = "default",
) -> None:
    upsert_source_status(
        state=state,
        msg=msg,
        step=step,
        progress=progress,
        action=action,
        source=source,
    )


def read_status() -> Tuple[str, str, str, Optional[dict]]:
    snap = read_agent_snapshot()
    return (
        snap["state"],
        snap["msg"],
        snap["step"],
        snap["progress"],
    )


def read_status_action() -> Optional[dict]:
    """读取 status.json 中可选的气泡点击动作（open / focus / copy / code / rerun）。"""
    snap = read_agent_snapshot()
    return normalize_action(snap.get("action"))


def _sanitize_prefs(raw: dict) -> dict:
    out = dict(DEFAULT_PREFS)
    for k, default_val in DEFAULT_PREFS.items():
        if k not in raw:
            continue
        v = raw[k]
        if isinstance(default_val, bool):
            if isinstance(v, bool):
                out[k] = v
        elif isinstance(default_val, int):
            if isinstance(v, (int, float)) and not isinstance(v, bool):
                out[k] = int(round(v))
        elif isinstance(default_val, float):
            if isinstance(v, (int, float)) and not isinstance(v, bool):
                out[k] = float(v)
        elif isinstance(default_val, str):
            if isinstance(v, str):
                out[k] = v
    # 合理范围保护
    out["pet_scale"] = max(0.6, min(1.6, float(out.get("pet_scale", 1.0))))
    out["pomodoro_focus_min"] = max(1, min(120, int(out.get("pomodoro_focus_min", 25))))
    out["pomodoro_break_min"] = max(1, min(60, int(out.get("pomodoro_break_min", 5))))
    out["waiting_remind_sec"] = max(15, min(600, int(out.get("waiting_remind_sec", 60))))
    if out.get("accessory") not in ACCESSORY_KEYS:
        out["accessory"] = "none"
    if out.get("autoplay_level") not in ("off", "normal", "lively"):
        out["autoplay_level"] = "normal"
    return out


def read_prefs() -> dict:
    """读取 prefs.json；缺失或损坏的字段回退默认值。"""
    try:
        with open(PREFS_JSON, "r", encoding="utf-8") as f:
            d = json.load(f)
        if isinstance(d, dict):
            return _sanitize_prefs(d)
    except Exception:
        pass
    return dict(DEFAULT_PREFS)


def write_prefs(prefs: dict) -> None:
    """持久化用户偏好（供设置面板与右键菜单实时保存）。"""
    out = _sanitize_prefs(prefs)
    try:
        _atomic_write_json(PREFS_JSON, out, indent=2)
    except Exception:
        pass


def read_position() -> Tuple[int, int]:
    try:
        with open(POSITION_JSON, "r", encoding="utf-8") as f:
            d = json.load(f)
        return int(d.get("x", 700)), int(d.get("y", 400))
    except Exception:
        return 700, 400


def write_position(x: int, y: int) -> None:
    try:
        _atomic_write_json(POSITION_JSON, {"x": int(x), "y": int(y)})
    except Exception:
        pass


def read_stats() -> dict:
    """读取累计统计（含好感度、每日喂食计数、番茄钟周期等）。"""
    if not os.path.exists(STATS_JSON):
        return dict(DEFAULT_STATS)
    try:
        with open(STATS_JSON, "r", encoding="utf-8") as f:
            d = json.load(f)
        out = dict(DEFAULT_STATS)
        for k, default_val in DEFAULT_STATS.items():
            if k not in d:
                continue
            if isinstance(default_val, str) and isinstance(d[k], str):
                out[k] = d[k]
            elif isinstance(default_val, (int, float)) and isinstance(d[k], (int, float)):
                out[k] = d[k]
        return out
    except Exception:
        return dict(DEFAULT_STATS)


def write_stats(stats: dict) -> None:
    try:
        _atomic_write_json(STATS_JSON, stats)
    except Exception:
        pass
