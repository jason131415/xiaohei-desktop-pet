"""小黑桌面宠物成就系统与垂钓图鉴逻辑（基于 stats.json，无外部依赖）。"""
from __future__ import annotations

from typing import Callable

# 垂钓战利品图鉴定义
FISHING_CODEX_ITEMS: tuple[dict, ...] = (
    {
        "key": "fish",
        "stat_key": "catches_fish",
        "icon": "🐟",
        "name": "肥美小鱼干",
        "rarity": "常见",
        "desc": "小黑最爱的经典加餐",
    },
    {
        "key": "koi",
        "stat_key": "catches_koi",
        "icon": "🎏",
        "name": "稀有金锦鲤",
        "rarity": "稀有",
        "desc": "好运爆棚的金色传说",
    },
    {
        "key": "slipper",
        "stat_key": "catches_slipper",
        "icon": "🩴",
        "name": "神秘破拖鞋",
        "rarity": "趣味",
        "desc": "不知谁遗落在桌面下的拖鞋",
    },
    {
        "key": "can",
        "stat_key": "catches_can",
        "icon": "🥫",
        "name": "空易拉罐",
        "rarity": "趣味",
        "desc": "费半天劲钓上来的空罐头",
    },
)


def _stat_int(stats: dict, key: str) -> int:
    try:
        return max(0, int(stats.get(key, 0) or 0))
    except Exception:
        return 0


def _codex_collected_count(stats: dict) -> int:
    return sum(1 for item in FISHING_CODEX_ITEMS if _stat_int(stats, item["stat_key"]) > 0)


# (id, icon, title, desc, progress_fn(stats) -> (cur, target))
ACHIEVEMENT_DEFS: tuple[tuple[str, str, str, str, Callable[[dict], tuple[int, int]]], ...] = (
    ("first_pat", "🐾", "初次撸猫", "累计撸猫 1 次", lambda s: (_stat_int(s, "total_pats"), 1)),
    ("combo_master", "⚡", "无影手", "摸头连击达到 10 次", lambda s: (_stat_int(s, "max_combo"), 10)),
    ("mouse_hunter", "🐭", "捕鼠能手", "累计抓到 5 只老鼠", lambda s: (_stat_int(s, "mice_caught"), 5)),
    ("wand_ace", "🪶", "逗猫达人", "逗猫棒捕获 10 次", lambda s: (_stat_int(s, "wand_catches"), 10)),
    ("yarn_rally", "🧶", "传球搭档", "毛线球传球达到 5 连击", lambda s: (_stat_int(s, "yarn_rally_max"), 5)),
    ("laser_sniper", "🔴", "红点猎手", "按住激光红点 10 次", lambda s: (_stat_int(s, "laser_catches"), 10)),
    ("first_koi", "🎏", "锦鲤附体", "钓到稀有金锦鲤", lambda s: (_stat_int(s, "catches_koi"), 1)),
    ("fishing_collector", "🎣", "全图鉴钓王", "集齐全部 4 种垂钓战利品", lambda s: (_codex_collected_count(s), 4)),
    ("pomodoro_5", "🍅", "专注伙伴", "累计完成 5 个番茄钟", lambda s: (_stat_int(s, "pomodoro_cycles"), 5)),
    ("best_friend", "💖", "灵魂挚友", "好感度达到 100", lambda s: (_stat_int(s, "affection"), 100)),
)

ACHIEVEMENT_REWARD_AFFECTION = 5


def parse_unlocked_ids(stats: dict) -> set[str]:
    raw = str(stats.get("unlocked_achievements", "") or "")
    return {tok.strip() for tok in raw.split(",") if tok.strip()}


def serialize_unlocked_ids(ids: set[str]) -> str:
    return ",".join(sorted(ids))


def evaluate_achievements(stats: dict) -> list[dict]:
    """返回所有成就的当前进度与解锁状态。"""
    saved = parse_unlocked_ids(stats)
    result: list[dict] = []
    for ach_id, icon, title, desc, prog_fn in ACHIEVEMENT_DEFS:
        cur, target = prog_fn(stats)
        unlocked = (ach_id in saved) or (cur >= target)
        shown_cur = min(cur, target)
        result.append(
            {
                "id": ach_id,
                "icon": icon,
                "title": title,
                "desc": desc,
                "current": shown_cur,
                "target": target,
                "unlocked": unlocked,
            }
        )
    return result


def check_new_achievements(stats: dict) -> list[dict]:
    """检测新解锁的成就并就地写回 stats['unlocked_achievements']，返回本次新解锁列表。"""
    saved = parse_unlocked_ids(stats)
    newly_unlocked: list[dict] = []
    for item in evaluate_achievements(stats):
        if item["unlocked"] and item["id"] not in saved:
            saved.add(item["id"])
            newly_unlocked.append(item)
    if newly_unlocked:
        stats["unlocked_achievements"] = serialize_unlocked_ids(saved)
    return newly_unlocked


def evaluate_fishing_codex(stats: dict) -> list[dict]:
    """返回 4 种垂钓战利品的收集状态与数量。"""
    out: list[dict] = []
    for item in FISHING_CODEX_ITEMS:
        cnt = _stat_int(stats, item["stat_key"])
        out.append(
            {
                **item,
                "count": cnt,
                "collected": cnt > 0,
            }
        )
    return out
