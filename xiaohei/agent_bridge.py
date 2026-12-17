"""多源 Agent 状态池、优先级仲裁、通知收件箱与快捷动作协议（零外部依赖）。"""
from __future__ import annotations

import json
import os
import threading
import time
from typing import Optional

from . import config as _cfg
from .config import STATES

# 来源徽标映射（用于气泡角标与事件面板）
SOURCE_LABELS: dict[str, str] = {
    "antigravity": "AG",
    "claude_code": "CC",
    "workbuddy": "WB",
    "cursor": "CR",
    "cli": "CLI",
    "mcp": "MCP",
    "default": "",
}

# 状态展示优先级：等待审批 > 报错 > 运行中 > 思考中 > 完成 > 待命/睡眠
STATE_PRIORITY: dict[str, int] = {
    "waiting": 5,
    "failed": 4,
    "running": 3,
    "thinking": 2,
    "done": 1,
    "idle": 0,
    "sleeping": 0,
}

# 各状态默认自动过期时间（秒），防止异常退出的 Agent 永久卡住状态
STATE_TTL_SEC: dict[str, float] = {
    "waiting": 900.0,
    "failed": 300.0,
    "running": 600.0,
    "thinking": 300.0,
    "done": 120.0,
    "idle": 60.0,
    "sleeping": 3600.0,
}

VALID_ACTION_TYPES = ("open", "focus", "copy", "code", "rerun")
MAX_EVENTS = 25


def _ensure_dir() -> None:
    os.makedirs(_cfg.USER_PET_DIR, exist_ok=True)


def _atomic_write_json(path: str, payload: object, indent: Optional[int] = None) -> None:
    _ensure_dir()
    tmp = f"{path}.{os.getpid()}.{threading.get_ident()}.tmp"
    try:
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(payload, f, ensure_ascii=False, indent=indent)
        for attempt in range(4):
            try:
                os.replace(tmp, path)
                return
            except PermissionError:
                if attempt >= 3:
                    raise
                time.sleep(0.015 * (attempt + 1))
    finally:
        if os.path.exists(tmp):
            try:
                os.remove(tmp)
            except OSError:
                pass


def normalize_source(source: str) -> str:
    s = (source or "default").strip().lower().replace("-", "_").replace(" ", "_")
    return s or "default"


def source_badge(source: str) -> str:
    key = normalize_source(source)
    if key in SOURCE_LABELS:
        return SOURCE_LABELS[key]
    return key[:4].upper()


def normalize_action(action: Optional[dict]) -> Optional[dict]:
    """校验并标准化气泡点击动作（open / focus / copy / code / rerun）。"""
    if not isinstance(action, dict):
        return None
    atype = str(action.get("type", "") or "").strip().lower()
    target = str(action.get("target", "") or "").strip()
    if atype not in VALID_ACTION_TYPES or not target:
        return None
    out: dict = {
        "type": atype,
        "target": target,
        "label": str(action.get("label", "") or "").strip(),
    }
    if atype == "rerun" and action.get("cwd"):
        out["cwd"] = str(action["cwd"]).strip()
    return out


def _read_raw_status() -> dict:
    try:
        with open(_cfg.STATUS_JSON, "r", encoding="utf-8") as f:
            data = json.load(f)
        if isinstance(data, dict):
            return data
    except Exception:
        pass
    return {}


def _prune_sources(sources: dict, now: float) -> dict[str, dict]:
    alive: dict[str, dict] = {}
    if not isinstance(sources, dict):
        return alive
    for raw_key, entry in sources.items():
        if not isinstance(entry, dict):
            continue
        st = str(entry.get("state", "idle"))
        if st not in STATES:
            st = "idle"
        updated = float(entry.get("updated", 0.0) or 0.0)
        ttl = STATE_TTL_SEC.get(st, 300.0)
        if updated > 0.0 and (now - updated) > ttl:
            continue
        key = normalize_source(str(raw_key))
        alive[key] = {
            "source": key,
            "state": st,
            "msg": str(entry.get("msg", "") or ""),
            "step": str(entry.get("step", "") or ""),
            "progress": entry.get("progress") if isinstance(entry.get("progress"), dict) else None,
            "action": normalize_action(entry.get("action")),
            "updated": updated or now,
        }
    return alive


def select_primary_entry(
    sources: dict[str, dict],
    pinned_source: Optional[str] = None,
) -> tuple[str, dict]:
    """按优先级（waiting > failed > running > thinking > done > idle）与最近更新时间选出主展示项。"""
    if not sources:
        return "default", {
            "source": "default",
            "state": "idle",
            "msg": "",
            "step": "",
            "progress": None,
            "action": None,
            "updated": 0.0,
        }
    if pinned_source:
        pk = normalize_source(pinned_source)
        if pk in sources and sources[pk]["state"] != "idle":
            return pk, sources[pk]
    best_key = max(
        sources.keys(),
        key=lambda k: (
            STATE_PRIORITY.get(sources[k].get("state", "idle"), 0),
            float(sources[k].get("updated", 0.0) or 0.0),
        ),
    )
    return best_key, sources[best_key]


def active_source_keys(sources: dict[str, dict]) -> list[str]:
    """返回所有非 idle/sleeping 的活跃来源，按优先级和更新时间降序排列。"""
    keys = [k for k, v in sources.items() if v.get("state") not in ("idle", "sleeping")]
    keys.sort(
        key=lambda k: (
            STATE_PRIORITY.get(sources[k].get("state", "idle"), 0),
            float(sources[k].get("updated", 0.0) or 0.0),
        ),
        reverse=True,
    )
    return keys


def read_events(limit: int = 20) -> list[dict]:
    """读取最近 Agent 通知事件历史（最新在前）。"""
    try:
        with open(_cfg.EVENTS_JSON, "r", encoding="utf-8") as f:
            data = json.load(f)
        if isinstance(data, list):
            return [e for e in data if isinstance(e, dict)][: max(0, int(limit))]
    except Exception:
        pass
    return []


def append_event(
    source: str,
    state: str,
    msg: str,
    step: str = "",
    action: Optional[dict] = None,
    now: Optional[float] = None,
) -> Optional[dict]:
    """将有意义的 Agent 状态变更记录到通知收件箱（自动去重与截断）。"""
    clean_msg = (msg or "").strip()
    if state in ("idle", "sleeping") and not clean_msg:
        return None
    if state == "idle" and clean_msg == "待命":
        return None
    if not clean_msg and not step:
        return None

    ts = time.time() if now is None else float(now)
    src = normalize_source(source)
    norm_act = normalize_action(action)
    events = read_events(limit=MAX_EVENTS)

    # 连续相同来源 + 状态 + 消息在 5 秒内不重复入队
    if events:
        top = events[0]
        if (
            top.get("source") == src
            and top.get("state") == state
            and top.get("msg") == clean_msg
            and abs(ts - float(top.get("ts", 0.0) or 0.0)) < 5.0
        ):
            return None

    ev = {
        "id": f"{int(ts * 1000)}_{src}",
        "ts": ts,
        "source": src,
        "state": state,
        "msg": clean_msg or step,
        "step": (step or "").strip(),
        "action": norm_act,
    }
    events.insert(0, ev)
    events = events[:MAX_EVENTS]
    try:
        _atomic_write_json(_cfg.EVENTS_JSON, events, indent=2)
    except Exception:
        pass
    return ev


def clear_events() -> None:
    try:
        _atomic_write_json(_cfg.EVENTS_JSON, [], indent=2)
    except Exception:
        pass


def upsert_source_status(
    state: str,
    msg: str = "",
    step: str = "",
    progress: Optional[dict] = None,
    action: Optional[dict] = None,
    source: str = "default",
    now: Optional[float] = None,
    record_event: bool = True,
) -> dict:
    """更新指定来源的状态并仲裁主展示状态，原子写入 status.json（完全兼容旧版单通道字段）。"""
    ts = time.time() if now is None else float(now)
    st = state if state in STATES else "idle"
    src = normalize_source(source)
    norm_act = normalize_action(action)

    raw = _read_raw_status()
    sources = _prune_sources(raw.get("sources") or {}, ts)

    if st == "idle" and not msg and not step and src != "default":
        sources.pop(src, None)
    else:
        sources[src] = {
            "source": src,
            "state": st,
            "msg": str(msg or ""),
            "step": str(step or ""),
            "progress": progress if isinstance(progress, dict) else None,
            "action": norm_act,
            "updated": ts,
        }

    primary_src, primary = select_primary_entry(sources)
    active_keys = active_source_keys(sources)

    payload: dict = {
        "state": primary["state"],
        "msg": primary["msg"],
        "step": primary["step"],
        "progress": primary["progress"],
        "source": primary_src,
        "active_count": len(active_keys),
        "sources": sources,
        "updated": ts,
    }
    if primary.get("action"):
        payload["action"] = primary["action"]

    _atomic_write_json(_cfg.STATUS_JSON, payload)

    if record_event and st in ("waiting", "failed", "done", "running", "thinking"):
        append_event(src, st, msg, step, norm_act, now=ts)

    return payload


def read_agent_snapshot(
    pinned_source: Optional[str] = None,
    now: Optional[float] = None,
) -> dict:
    """读取当前多源 Agent 状态快照；兼容不含 sources 字段的旧版 status.json。"""
    ts = time.time() if now is None else float(now)
    raw = _read_raw_status()
    if not raw:
        return {
            "source": "default",
            "state": "idle",
            "msg": "",
            "step": "",
            "progress": None,
            "action": None,
            "sources": {},
            "active_sources": [],
            "active_count": 0,
        }

    if isinstance(raw.get("sources"), dict) and raw["sources"]:
        sources = _prune_sources(raw["sources"], ts)
        primary_src, primary = select_primary_entry(sources, pinned_source=pinned_source)
        act_keys = active_source_keys(sources)
        return {
            "source": primary_src,
            "state": primary["state"],
            "msg": primary["msg"],
            "step": primary["step"],
            "progress": primary["progress"],
            "action": primary.get("action"),
            "sources": sources,
            "active_sources": act_keys,
            "active_count": len(act_keys),
        }

    st = str(raw.get("state", "idle"))
    if st not in STATES:
        st = "idle"
    src = normalize_source(str(raw.get("source", "default") or "default"))
    act = normalize_action(raw.get("action"))
    is_active = st not in ("idle", "sleeping")
    entry = {
        "source": src,
        "state": st,
        "msg": str(raw.get("msg", "") or ""),
        "step": str(raw.get("step", "") or ""),
        "progress": raw.get("progress") if isinstance(raw.get("progress"), dict) else None,
        "action": act,
        "updated": float(raw.get("updated", ts) or ts),
    }
    return {
        "source": src,
        "state": st,
        "msg": entry["msg"],
        "step": entry["step"],
        "progress": entry["progress"],
        "action": act,
        "sources": {src: entry} if is_active else {},
        "active_sources": [src] if is_active else [],
        "active_count": 1 if is_active else 0,
    }


def cycle_active_source(current_source: Optional[str], now: Optional[float] = None) -> Optional[str]:
    """在多个活跃 Agent 之间轮切展示焦点。"""
    snap = read_agent_snapshot(now=now)
    act = snap["active_sources"]
    if not act:
        return None
    if len(act) == 1:
        return act[0]
    cur = normalize_source(current_source or "")
    if cur in act:
        return act[(act.index(cur) + 1) % len(act)]
    return act[0]
