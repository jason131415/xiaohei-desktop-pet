"""小黑桌面宠物主应用控制器（PetApp）：v7 含统一毛色、独立控制面板、系统托盘、三零食与全玩具增强。"""
from __future__ import annotations

import math
import os
import random
import re
import sys
import shutil
import subprocess
import time
import tkinter as tk
import webbrowser
from typing import Optional

from PIL import Image, ImageTk

from .achievements import ACHIEVEMENT_REWARD_AFFECTION, check_new_achievements
from .agent_bridge import cycle_active_source, read_agent_snapshot, source_badge
from .audio import SoundManager
from .behavior import BehaviorEngine, affection_level, affection_level_name
from .config import (
    ACCESSORIES,
    ANIM_FPS,
    AUTOPLAY_INTERVALS,
    AUTOPLAY_LEVEL_CHOICES,
    BEHAVIOR_CHECK_INTERVAL,
    BOX_AMBUSH_DIST,
    BOX_POP_DURATION,
    CAT_CHASE_SPEED,
    CAT_CHASE_VIEW_DIST,
    CAT_SIZE,
    CATNIP_DURATION,
    COMBO_WINDOW,
    CURSOR_NAP_IDLE,
    CURSOR_POUNCE_DIST,
    DANCE_DURATION,
    DIZZY_DURATION,
    EAT_DURATION,
    FEED_AFFECTION,
    FEED_DAILY_LIMIT,
    FEED_FULL_COUNT,
    FEED_FULL_DURATION,
    FISH_FALL_SPEED,
    FISH_SIZE,
    FISHBONE_DURATION,
    FISHING_BITE_DURATION,
    FISHING_CATCHES,
    FISHING_CELEBRATE_DURATION,
    FISHING_PULL_DURATION,
    FISHING_WAIT_RANGE,
    FRAMES_DIR,
    GRAVITY,
    HEART_LIFETIME,
    HEART_MAX_COUNT,
    LANDING_DURATION,
    LONELY_AFTER,
    LONELY_CHECK_INTERVAL,
    MICRO_CHECK_INTERVAL,
    MISCHIEF_CHECK_INTERVAL,
    MISCHIEF_PROB,
    MOOD_DECAY,
    MOUSE_CARRY_DURATION,
    MOUSE_CATCH_DIST,
    MUTTER_CHECK_INTERVAL,
    MUTTER_PROB,
    PAT_ANNOY_COUNT,
    PAT_ANNOY_WINDOW,
    PAW_PRINT_INTERVAL,
    PAW_PRINT_MAX_COUNT,
    PERCH_POLL_INTERVAL,
    POMODORO_BREAK,
    POMODORO_FOCUS,
    POUNCE_CHANCE_PER_TICK,
    POUNCE_COOLDOWN,
    POUNCE_DURATION,
    POUNCE_WINDUP,
    QUIPS,
    SAY_DURATION,
    SLEEP_AFTER_INACTIVITY,
    SLEEP_CHECK_INTERVAL,
    SNACK_META,
    SPARKLE_LIFETIME,
    SPARKLE_MAX_COUNT,
    SQUISH_DURATION,
    STATUS_JSON,
    TERMINAL_VELOCITY,
    TRANS_KEY,
    WAND_CATCH_DIST,
    WAND_STALK_DIST,
    WAND_TEASE_SPEED,
    WAND_TUG_BREAK_DIST,
    WAND_TUG_MAX_DURATION,
    WIN_H,
    WIN_W,
    YARN_CATCH_DIST,
    YARN_TANGLE_CHANCE,
    YARN_TANGLE_DURATION,
)
from .logging_util import log
from .renderer import composite_frame, load_idle_frames, load_sprite, to_bgra, to_hardcut_rgb
from .rig import CatRig
from .settings_ui import SettingsPanel
from .storage import (
    ensure_user_dir,
    read_position,
    read_prefs,
    read_stats,
    read_status,
    read_status_action,
    write_position,
    write_prefs,
    write_stats,
    write_status,
)
from .toys import ButterflySprite, LaserDot, MouseSprite, PawPrintSprite, WandSprite, YarnBallSprite
from .win32_platform import (
    GlobalHotkeyManager,
    LayeredRenderer,
    SessionMonitor,
    SingleInstanceLock,
    SystemTrayIcon,
    focus_window_by_title,
    get_foreground_window_rect,
    get_toplevel_hwnd,
    get_work_area,
    is_foreground_fullscreen,
    init_dpi,
    nudge_cursor,
    query_perched_window_rect,
)


class PetApp:
    """小黑桌面宠物主窗口与交互调度器。"""

    def __init__(self, instance_lock: Optional[SingleInstanceLock] = None) -> None:
        log(f"[init] start pid={os.getpid()} sys.stdout={sys.stdout} sys.stderr={sys.stderr}")
        self._instance_lock = instance_lock
        self.dpi_scale = init_dpi()

        ensure_user_dir()
        if not os.path.exists(STATUS_JSON):
            write_status("idle", "")

        # 外部状态与偏好（提前加载以支持自定义猫体缩放）
        self.state, self.msg, self.step, self.progress = read_status()
        self.status_action: Optional[dict] = read_status_action()
        self._say_action: Optional[dict] = None
        self.active_source: str = "default"
        self.active_agent_count: int = 0
        self._pinned_source: Optional[str] = None
        self._waiting_since: float = 0.0
        self._waiting_reminded: bool = False
        self._boot = True
        self.prefs = read_prefs()
        self.t0 = time.time()
        self.last_state = self.state

        eff_scale = self._effective_scale()
        self.phys_w = int(round(WIN_W * eff_scale))
        self.phys_h = int(round(WIN_H * eff_scale))

        # 精灵资源 + 2D 程序化骨骼
        self.cat_img = load_sprite()
        self.frames = load_idle_frames()
        self.rig = CatRig(size=CAT_SIZE)
        self.fish_image = self._load_optional_frame("fish.png")
        self.yarn_image = self._load_optional_frame("yarn.png")
        self.mouse_carry_img = self._load_optional_frame("mouse_sit_notail.png")

        # 子系统
        self.behavior_engine = BehaviorEngine(now=self.t0)
        self.sound = SoundManager(lambda: bool(self.prefs.get("sound", True)))

        # 统计与成长持久化
        self.stats = read_stats()
        self.stats["launches"] = int(self.stats.get("launches", 0)) + 1
        self.affection = int(self.stats.get("affection", 0))
        self.feeds_today = int(self.stats.get("feeds_today", 0))
        self.last_feed_date = str(self.stats.get("last_feed_date", ""))
        self.pomodoro_cycles = int(self.stats.get("pomodoro_cycles", 0))
        write_stats(self.stats)

        # 自动睡眠
        self.last_interact = self.t0
        self.sleep_check_at = 0.0

        # 物理与 Q 弹反馈
        self.phys_state = "ground"
        self.phys_vy = 0.0
        self.phys_landing_until = 0.0
        self.floor_y = 0
        self.squish_started_at = 0.0
        self._drag_vx = 0.0
        self.dizzy_until = 0.0
        self._shake_last_dir = 0
        self._shake_flips: list[float] = []
        self.cursor_napping = False
        self._cursor_idle_since = self.t0
        self._cursor_last_xy = (0, 0)
        self._session_start = self.t0
        self._care_check_at = self.t0
        self._work_care_reminded_h = 0
        self._ear_twitch_side = 0
        self._last_micro_action: Optional[str] = None

        # 光标互动
        self.cursor_x = 0
        self.cursor_y = 0
        self.cursor_in_window = False
        self.hover_since: Optional[float] = None
        self.pounce_state = "idle"
        self.pounce_until = 0.0
        self.pounce_cooldown_until = 0.0
        self.facing = 1

        # 激光笔（跟手 + 压住红点 + 近距窜逃）
        self.laser_active = False
        self.laser_dot: Optional[LaserDot] = None
        self.laser_target_x = 0.0
        self.laser_target_y = 0.0
        self.laser_caught_until = 0.0
        self.laser_pinned_until = 0.0
        self.laser_streak = 0

        # 桌面老鼠（支持自动续放）
        self.mouse_active = False
        self.mouse: Optional[MouseSprite] = None
        self.mouse_caught_until = 0.0
        self.mouse_carry_until = 0.0

        # 喂食（小鱼干 / 猫条 / 猫薄荷）
        self.fish_state: Optional[str] = None
        self.current_snack = "fish"
        self.fish_x = 0.0
        self.fish_y = 0.0
        self.eating_until = 0.0
        self.full_until = 0.0
        self.fishbone_until = 0.0
        self.catnip_until = 0.0
        self._catnip_sparkle_at = 0.0

        # 全桌面物理毛线球
        self.yarn_active = False
        self.yarn_ball: Optional[YarnBallSprite] = None
        self.yarn_play_until = 0.0
        self.yarn_groom_until = 0.0
        self.yarn_rally = 0
        self.yarn_tangled_until = 0.0
        self._yarn_tangle_cooldown_until = 0.0
        self._yarn_tangle_squish_at = 0.0

        # 物理绳摆逗猫棒（盯梢 / 起跳 / 拔河）
        self.wand_active = False
        self.wand_sprite: Optional[WandSprite] = None
        self.wand_state = "idle"
        self.wand_tug_start = 0.0
        self.wand_cooldown_until = 0.0
        self.wand_excitement = 0.0
        self.wand_jump_cooldown_until = 0.0
        self._wand_stalk_said_at = 0.0
        self._tug_lean = 0.0

        # 解压整活：快递纸箱 / 爪印 / 边缘偷看 / 连击
        self.box_active = False
        self.box_pop_until = 0.0
        self.paw_prints: list[PawPrintSprite] = []
        self._last_paw_print_at = 0.0
        self.edge_peeking = False
        self._mischief_check_at = self.t0
        self.pat_combo = 0
        self._last_pat_at = 0.0
        self._chasing_this_tick = False

        # 番茄钟（自定义时长 + 暂停/继续 + 跳过 + 专注眼镜）
        self.pomodoro_mode: Optional[str] = None
        self.pomodoro_end_at = 0.0
        self.pomodoro_paused = False
        self.pomodoro_remaining = 0.0

        # 窗口栖息（60ms 高频跟随 + 顶边踱步）
        self.perched = False
        self.perched_hwnd = 0
        self.perch_offset_x = 0
        self.perch_win_w = 0
        self.perch_check_at = 0.0
        self.perch_pace_dir = 1
        self.perch_pace_next_at = 0.0
        self.perch_pacing_until = 0.0

        # 粒子（爱心 + 星星）
        self.hearts: list[dict] = []
        self.sparkles: list[dict] = []

        # 性格系统
        self.mood = "normal"
        self.mood_since = self.t0
        self.say_text = ""
        self.say_until = 0.0
        self.pat_times: list[float] = []
        self.mutter_check_at = 0.0
        self.lonely_check_at = 0.0
        self.greeted = False

        # v13 搞笑跳舞 & 桌面垂钓状态
        self.dance_until = 0.0
        self._last_dance_beat_at = 0.0
        self.fishing_active = False
        self.fishing_phase: Optional[str] = None  # wait / bite / pull / celebrate
        self.fishing_phase_until = 0.0
        self.fishing_catch: Optional[str] = None
        self._fishing_manual_bonus = 0
        self.fish_caught = int(self.stats.get('fish_caught', 0))

        # v14 自主生活 AI（巡逻 / 追蝴蝶 / 生物钟 / 防打扰）
        self.auto_next_at = self.t0 + 18.0
        self.auto_patrol_target_x: Optional[float] = None
        self.butterfly: Optional[ButterflySprite] = None
        self.butterfly_end_at = 0.0
        self._auto_fish_remaining = 0
        self._auto_dance_silent = False
        self._auto_box_until = 0.0
        self._auto_peek_until = 0.0
        self._auto_perch_until = 0.0
        self._auto_patrol_until = 0.0
        self._suppress_next_release = False
        self._last_cursor_sample = (0, 0, 0.0)
        self._user_busy_until = 0.0

        # 隐藏 / 全屏避让 / 全局快捷键状态
        self._manual_hidden = False
        self._fullscreen_hidden = False
        self._window_hidden = False
        self._fullscreen_check_at = 0.0
        self.hotkey_manager: Optional[GlobalHotkeyManager] = None

        self._last_render_key = None

        # 创建主窗口
        self.root = tk.Tk()
        self.root.title("小黑")
        self.root.overrideredirect(True)
        self.root.attributes("-topmost", True)
        self.root.config(bg=TRANS_KEY)
        self.root.protocol("WM_DELETE_WINDOW", self._quit_app)

        x, y = read_position()
        try:
            sw, sh = self.root.winfo_screenwidth(), self.root.winfo_screenheight()
            x = max(0, min(int(x), max(0, sw - self.phys_w)))
            y = max(0, min(int(y), max(0, sh - self.phys_h)))
        except Exception:
            pass
        self.root.geometry(f"{self.phys_w}x{self.phys_h}+{x}+{y}")
        self.root.withdraw()
        self.root.update_idletasks()

        self.renderer: Optional[LayeredRenderer] = None
        try:
            hwnd = get_toplevel_hwnd(int(self.root.winfo_id()))
            r = LayeredRenderer(hwnd, self.phys_w, self.phys_h)
            if r.ok:
                self.renderer = r
            else:
                r.dispose()
        except Exception as e:
            log(f"[init] 分层窗口不可用，回落 transparentcolor: {e!r}")

        if self.renderer is None:
            self.root.attributes("-transparentcolor", TRANS_KEY)
            self.label: Optional[tk.Label] = tk.Label(
                self.root, bg=TRANS_KEY, bd=0, highlightthickness=0
            )
            self.label.pack()
        else:
            self.label = None

        self._drag: dict = {"dx": 0, "dy": 0, "moved": False}
        target = self.root if self.label is None else self.label
        for seq, fn in (
            ("<Button-1>", self.on_press),
            ("<B1-Motion>", self.on_drag),
            ("<ButtonRelease-1>", self.on_release),
            ("<Double-Button-1>", self.on_dblclick),
            ("<Button-3>", self.on_right),
            ("<Motion>", self.on_mouse_move),
            ("<Leave>", self.on_mouse_leave),
        ):
            target.bind(seq, fn)

        self.floor_y = self._compute_floor_y()

        # 独立控制面板 + Windows 系统托盘图标 + 全局快捷键
        self.settings_panel = SettingsPanel(self)
        self.tray_icon = SystemTrayIcon(
            callbacks={
                "open_settings": lambda: self.root.after(0, self._open_settings),
                "toggle_hide": lambda: self.root.after(0, self._toggle_hide),
                "toggle_dnd": lambda: self.root.after(0, self._toggle_dnd),
                "toggle_sound": lambda: self.root.after(0, self._toggle_sound),
                "reset_position": lambda: self.root.after(0, self._reset_position),
                "quit": lambda: self.root.after(0, self._quit_app),
            }
        )
        self.tray_icon.start()
        self._sync_global_hotkeys()

        self.root.deiconify()
        self.root.update_idletasks()
        self._tick()

        self.monitor = SessionMonitor()
        self.last_agent_write = 0.0
        self.auto_mode = True
        self._auto_tick()
        self._poll_status()
        self.root.after(600, self._greet)

        log("[init] entering mainloop")
        self.root.mainloop()
        log("[init] mainloop returned")

    @staticmethod
    def _load_optional_frame(filename: str) -> Optional[Image.Image]:
        path = os.path.join(FRAMES_DIR, filename)
        if os.path.isfile(path):
            return Image.open(path).convert("RGBA")
        return None

    def _effective_scale(self) -> float:
        pet_scale = max(0.6, min(1.6, float(self.prefs.get("pet_scale", 1.0))))
        return self.dpi_scale * pet_scale

    def _compute_floor_y(self) -> int:
        work = get_work_area()
        if work is not None:
            return max(0, work[3] - self.phys_h)
        try:
            return max(0, self.root.winfo_screenheight() - self.phys_h - 40)
        except Exception:
            return 800

    # ---- 设置面板与实时偏好 ----
    def _open_settings(self) -> None:
        panel = getattr(self, "settings_panel", None)
        if panel is not None:
            panel.open()

    def _set_pref_value(self, key: str, value) -> None:
        if key == "pet_scale":
            self._set_pet_scale(float(value))
            return
        self.prefs[key] = value
        write_prefs(self.prefs)
        self._last_render_key = None
        if key == "global_hotkeys":
            self._sync_global_hotkeys()
        elif key == "auto_hide_fullscreen" and not value and getattr(self, "_fullscreen_hidden", False):
            self._fullscreen_hidden = False
            self._apply_visibility()

    # ---- 全局快捷键、老板键与全屏自动避让 ----
    def _sync_global_hotkeys(self) -> None:
        enabled = bool(self.prefs.get("global_hotkeys", True))
        mgr = getattr(self, "hotkey_manager", None)
        if enabled:
            if mgr is None:
                mgr = GlobalHotkeyManager(
                    callbacks={
                        "toggle_hide": lambda: self.root.after(0, self._toggle_hide),
                        "toggle_dnd": lambda: self.root.after(0, self._toggle_dnd),
                        "toggle_pomodoro": lambda: self.root.after(0, self._toggle_pomodoro_hotkey),
                    }
                )
                mgr.start()
                self.hotkey_manager = mgr
        else:
            if mgr is not None:
                try:
                    mgr.dispose()
                except Exception:
                    pass
                self.hotkey_manager = None

    def _apply_visibility(self) -> None:
        should_hide = bool(
            getattr(self, "_manual_hidden", False)
            or getattr(self, "_fullscreen_hidden", False)
        )
        if should_hide == getattr(self, "_window_hidden", False):
            return
        self._window_hidden = should_hide
        try:
            if should_hide:
                self.root.withdraw()
            else:
                self.root.deiconify()
                self.root.attributes("-topmost", True)
                self._last_render_key = None
        except Exception:
            pass

    def _toggle_hide(self) -> None:
        self._manual_hidden = not getattr(self, "_manual_hidden", False)
        if not self._manual_hidden:
            self._fullscreen_hidden = False
            self._fullscreen_check_at = time.time() + 2.0
        self._apply_visibility()
        if not getattr(self, "_window_hidden", False):
            self.say("我回来啦~", duration=2.0)

    def _check_fullscreen_hide(self, now: float) -> None:
        if now - getattr(self, "_fullscreen_check_at", 0.0) < 1.0:
            return
        self._fullscreen_check_at = now
        if not bool(self.prefs.get("auto_hide_fullscreen", True)):
            if getattr(self, "_fullscreen_hidden", False):
                self._fullscreen_hidden = False
                self._apply_visibility()
            return
        fs = is_foreground_fullscreen()
        if fs != getattr(self, "_fullscreen_hidden", False):
            self._fullscreen_hidden = fs
            self._apply_visibility()

    def _toggle_pomodoro_hotkey(self) -> None:
        if self.pomodoro_mode is None:
            self._start_pomodoro("focus")
        else:
            self._toggle_pomodoro_pause()
        panel = getattr(self, "settings_panel", None)
        if panel is not None:
            panel.refresh()

    def _execute_say_action(self, action_override: Optional[dict] = None) -> bool:
        """执行气泡绑定的快捷动作（open / focus / copy / code / rerun）。"""
        act = action_override if isinstance(action_override, dict) else getattr(self, "_say_action", None)
        if not isinstance(act, dict):
            return False
        atype = str(act.get("type", "")).strip().lower()
        target = str(act.get("target", "")).strip()
        label = str(act.get("label", "") or "").strip()
        if not atype or not target:
            return False
        if action_override is None:
            self._say_action = None
        ok = False
        try:
            if atype == "open":
                if target.startswith(("http://", "https://")):
                    webbrowser.open(target)
                    ok = True
                elif os.path.exists(target) and hasattr(os, "startfile"):
                    os.startfile(target)  # type: ignore[attr-defined]
                    ok = True
                else:
                    webbrowser.open(target)
                    ok = True
                short = label or os.path.basename(target) or target
                self.say(f"已打开：{short}", duration=2.4)
            elif atype == "focus":
                ok = focus_window_by_title(target)
                self.say(
                    f"已切换到「{label or target}」" if ok else f"未找到窗口：{target}",
                    duration=2.4,
                )
            elif atype == "copy":
                self.root.clipboard_clear()
                self.root.clipboard_append(target)
                self.root.update()
                ok = True
                self.say(f"已复制：{label or '内容'}", duration=2.4)
            elif atype == "code":
                editor = shutil.which("code") or shutil.which("cursor") or shutil.which("antigravity")
                if editor:
                    subprocess.Popen([editor, "-g", target])
                    ok = True
                elif hasattr(os, "startfile"):
                    path_only = re.sub(r":\d+(?::\d+)?$", "", target) if not os.path.exists(target) else target
                    os.startfile(path_only)  # type: ignore[attr-defined]
                    ok = True
                short = label or os.path.basename(target) or target
                self.say(f"已跳转：{short}" if ok else f"未找到编辑器：{target}", duration=2.4)
            elif atype == "rerun":
                cwd = str(act.get("cwd", "") or "").strip() or None
                subprocess.Popen(target, shell=True, cwd=cwd)
                ok = True
                self.say(f"已重新运行：{label or target[:16]}", duration=2.4)
        except Exception as exc:
            log(f"[say_action] failed type={atype} target={target!r}: {exc!r}")
            self.say("操作执行失败", duration=2.2)
            return False
        if ok:
            if hasattr(self, "sound") and self.sound is not None:
                self.sound.play("pat_normal")
            if hasattr(self, "_trigger_squish"):
                self._trigger_squish()
        return ok

    def _cycle_agent_source(self) -> Optional[str]:
        nxt = cycle_active_source(getattr(self, "active_source", None))
        if not nxt:
            return None
        self._pinned_source = nxt
        snap = read_agent_snapshot(pinned_source=nxt)
        self.active_source = snap["source"]
        self.active_agent_count = snap["active_count"]
        self.state = snap["state"]
        self.msg = snap["msg"]
        self.step = snap["step"]
        self.progress = snap["progress"]
        self.status_action = snap["action"]
        badge = source_badge(self.active_source)
        shown = self.msg or self.step or self.state
        self.say(f"[{badge}] {shown}" if badge else shown, duration=5.0)
        self._say_action = self.status_action
        self._last_render_key = None
        return nxt

    def _check_waiting_reminder(self, now: float) -> bool:
        if self.state != "waiting" or bool(self.prefs.get("dnd", False)):
            self._waiting_since = 0.0
            self._waiting_reminded = False
            return False
        since = float(getattr(self, "_waiting_since", 0.0) or 0.0)
        if since <= 0.0:
            self._waiting_since = now
            self._waiting_reminded = False
            return False
        limit = max(15, int(self.prefs.get("waiting_remind_sec", 60)))
        if not getattr(self, "_waiting_reminded", False) and (now - since) >= limit:
            self._waiting_reminded = True
            act = getattr(self, "status_action", None)
            self.say("还在等你拍板哦~ 点击气泡切回窗口", duration=6.0)
            self._say_action = act
            if hasattr(self, "sound") and self.sound is not None:
                self.sound.play("mutter")
            return True
        return False

    def _check_achievements(self, save: bool = True) -> list[dict]:
        """检测新解锁成就，发放好感奖励并弹出庆祝气泡。"""
        newly = check_new_achievements(self.stats)
        if not newly:
            return []
        reward = ACHIEVEMENT_REWARD_AFFECTION * len(newly)
        self.affection = max(0, int(getattr(self, "affection", 0)) + reward)
        self.stats["affection"] = self.affection
        extra = check_new_achievements(self.stats)
        if extra:
            newly.extend(extra)
            self.affection = max(0, self.affection + ACHIEVEMENT_REWARD_AFFECTION * len(extra))
            self.stats["affection"] = self.affection
        if save:
            write_stats(self.stats)
        first = newly[0]
        if len(newly) == 1:
            msg = f"🏆 解锁成就「{first['icon']} {first['title']}」好感+{ACHIEVEMENT_REWARD_AFFECTION}!"
        else:
            msg = f"🏆 连解 {len(newly)} 项成就！{first['icon']}{first['title']}等"
        if hasattr(self, "sparkles"):
            self._spawn_sparkles(WIN_W // 2, WIN_H // 2 - 26, count=10)
        if hasattr(self, "hearts"):
            self._spawn_heart(WIN_W // 2, WIN_H // 2 - 24)
        if hasattr(self, "sound") and self.sound is not None:
            if hasattr(self.sound, "play_done_chime"):
                self.sound.play_done_chime()
            elif hasattr(self.sound, "play"):
                self.sound.play("pat_happy")
        self.say(msg, duration=4.2)
        panel = getattr(self, "settings_panel", None)
        if panel is not None:
            panel.refresh()
        return newly

    def _equip_accessory(self, key: str) -> bool:
        meta = {k: (label, req) for k, label, req in ACCESSORIES}
        if key not in meta:
            return False
        label, req = meta[key]
        if self.affection < req:
            self.say(f"好感度达到 {req} 就能解锁「{label}」啦~")
            return False
        self.prefs["accessory"] = key
        write_prefs(self.prefs)
        self._last_render_key = None
        self._trigger_squish()
        if key == "none":
            self.say("摘掉装饰，清爽一下~")
        else:
            self._spawn_sparkles(WIN_W // 2, WIN_H // 2 - 25, count=6)
            self.sound.play("pat_happy")
            self.say(f"戴上「{label}」，好不好看？")
        return True

    def _set_pet_scale(self, scale: float) -> None:
        clamped = round(max(0.6, min(1.6, float(scale))), 2)
        self.prefs["pet_scale"] = clamped
        write_prefs(self.prefs)

        eff = self._effective_scale()
        new_w = int(round(WIN_W * eff))
        new_h = int(round(WIN_H * eff))
        if new_w == self.phys_w and new_h == self.phys_h:
            return

        old_w, old_h = self.phys_w, self.phys_h
        try:
            cur_x, cur_y = self.root.winfo_x(), self.root.winfo_y()
            sw, sh = self.root.winfo_screenwidth(), self.root.winfo_screenheight()
            old_cx = cur_x + old_w // 2
            old_bottom = cur_y + old_h
            nx = max(0, min(sw - new_w, old_cx - new_w // 2))
            ny = max(0, min(sh - new_h, old_bottom - new_h))
        except Exception:
            nx, ny = 0, 0

        self.phys_w = new_w
        self.phys_h = new_h
        self.floor_y = self._compute_floor_y()
        try:
            self.root.geometry(f"{self.phys_w}x{self.phys_h}+{nx}+{ny}")
            write_position(nx, ny)
        except Exception:
            pass

        if self.renderer is not None:
            try:
                self.renderer.dispose()
            except Exception:
                pass
            try:
                hwnd = get_toplevel_hwnd(int(self.root.winfo_id()))
                r = LayeredRenderer(hwnd, self.phys_w, self.phys_h)
                if r.ok:
                    self.renderer = r
                else:
                    r.dispose()
                    self.renderer = None
            except Exception:
                self.renderer = None

        self._last_render_key = None
        self._trigger_squish()
        self.say(f"体型已切到 {int(round(clamped * 100))}%！")

    # ---- 主循环与渲染 ----
    def _tick(self) -> None:
        try:
            self._tick_body()
        except Exception as e:
            log(f"[tick] error: {e!r}")
        self.root.after(int(1000 / ANIM_FPS), self._tick)

    def _tick_body(self) -> None:
        now = time.time()
        self._check_waiting_reminder(now)
        self._check_fullscreen_hide(now)
        if getattr(self, "_window_hidden", False):
            self._update_pomodoro()
            return
        t = now - self.t0
        dt = 1.0 / ANIM_FPS
        dnd = bool(self.prefs.get("dnd", False))
        mischief_on = bool(self.prefs.get("mischief", True)) and not dnd
        self._chasing_this_tick = False

        # 全局光标轮询
        try:
            px, py = self.root.winfo_pointerxy()
            wx, wy = self.root.winfo_x(), self.root.winfo_y()
            in_win = (wx <= px < wx + self.phys_w and wy <= py < wy + self.phys_h)
        except Exception:
            px, py, in_win = self.cursor_x, self.cursor_y, self.cursor_in_window
        if math.hypot(px - self._cursor_last_xy[0], py - self._cursor_last_xy[1]) > 4:
            self._cursor_last_xy = (px, py)
            self._cursor_idle_since = now
            if self.cursor_napping:
                self.cursor_napping = False
                self._trigger_squish()
                self.phys_vy = -210.0 * self.dpi_scale
                self.phys_state = "falling"
                self.say(random.choice(QUIPS["cursor_nap_wake"]))
        self.cursor_x, self.cursor_y = px, py
        if in_win and not self.cursor_in_window:
            self.hover_since = now
        elif not in_win:
            self.hover_since = None
            self.behavior_engine.wave_done_this_hover = False
        self.cursor_in_window = in_win

        # 自动睡眠检查
        if now - self.sleep_check_at >= SLEEP_CHECK_INTERVAL:
            self.sleep_check_at = now
            if (
                self.state == "idle"
                and not self.fishing_active
                and now >= self.dance_until
                and self.butterfly is None
                and self.auto_patrol_target_x is None
                and now - self.last_interact > SLEEP_AFTER_INACTIVITY
            ):
                write_status("sleeping", "打盹中…")

        # 行为状态机
        if (
            self.state == "idle"
            and now - self.behavior_engine.behavior_check_at >= BEHAVIOR_CHECK_INTERVAL
            and self.pomodoro_mode != "focus"
        ):
            self.behavior_engine.behavior_check_at = now
            self.behavior_engine.update_behavior(self.last_interact, now)

        if self.state == "idle" and now - self.behavior_engine.micro_check_at >= MICRO_CHECK_INTERVAL:
            self.behavior_engine.micro_check_at = now
            waved = self.behavior_engine.update_micro_action(
                self.state, self.cursor_in_window, self.hover_since, now
            )
            if waved and not dnd:
                self.say(random.choice(["嗨！", "喵~", "你好呀"]))

        # 猫薄荷上头期间周期性冒出彩虹星光
        catnip_active = now < self.catnip_until
        if catnip_active and now - self._catnip_sparkle_at >= 0.45:
            self._catnip_sparkle_at = now
            self._spawn_sparkles(WIN_W // 2, WIN_H // 2 - 18, count=3)

        # 物理更新
        if self.phys_state == "falling":
            self._update_physics(dt)
        elif self.phys_state == "landing" and now >= self.phys_landing_until:
            self.phys_state = "ground"

        # 玩具与番茄钟更新
        if self.laser_active:
            self._update_laser_chase()
        if self.mouse_active:
            self._update_mouse_hunt()
        if self.fish_state is not None:
            self._update_fish()
        if self.yarn_active:
            self._update_yarn(dt)
        if self.wand_active:
            self._update_wand(dt)
        self._update_pomodoro()
        if self.perched:
            self._update_perch()
        self._update_hearts()
        self._update_sparkles()
        self._update_paw_prints(now)

        # 扑击状态机独立推进
        if self.pounce_state == "windup" and now >= self.pounce_until:
            self.pounce_state = "pouncing"
            self.pounce_until = now + POUNCE_DURATION
            self.sound.play("pounce")
        elif self.pounce_state == "pouncing" and now >= self.pounce_until:
            self.pounce_state = "idle"
            self.pounce_cooldown_until = now + POUNCE_COOLDOWN

        # 光标互动：注视 + 扑击
        if (
            self.state == "idle"
            and self.phys_state == "ground"
            and self.cursor_in_window
            and self.pomodoro_mode != "focus"
            and not self.fishing_active
            and now >= self.dance_until
            and self.auto_patrol_target_x is None
            and self.butterfly is None
        ):
            win_x = self.root.winfo_x() + self.phys_w // 2
            win_y = self.root.winfo_y() + self.phys_h // 2
            dx = self.cursor_x - win_x
            dy = self.cursor_y - win_y
            dist = math.hypot(dx, dy)
            self.facing = 1 if dx >= 0 else -1
            if (
                not dnd
                and not self.box_active
                and self.pounce_state == "idle"
                and dist < CURSOR_POUNCE_DIST * self.dpi_scale
                and now >= self.pounce_cooldown_until
                and random.random() < POUNCE_CHANCE_PER_TICK
            ):
                self.pounce_state = "windup"
                self.pounce_until = now + POUNCE_WINDUP
                self.behavior_engine.behavior = "sit"

        # 边缘偷看时如果鼠标靠近，就害羞地跳出来打招呼
        if self.edge_peeking and self.cursor_in_window and not dnd:
            self._exit_edge_peek(greet=True)

        # 随机调皮整活（轻推光标 / 假系统提醒 / 边缘偷看）
        if (
            mischief_on
            and self.state == "idle"
            and self.pomodoro_mode != "focus"
            and not self.laser_active
            and not self.mouse_active
            and not self.wand_active
            and not self.yarn_active
            and not self.fishing_active
            and now >= self.dance_until
            and self.butterfly is None
            and self.auto_patrol_target_x is None
            and now - self._mischief_check_at >= MISCHIEF_CHECK_INTERVAL
        ):
            self._mischief_check_at = now
            if random.random() < MISCHIEF_PROB:
                self._do_random_mischief()

        # 趴在闲置鼠标旁打盹（45秒不动鼠标时悄悄靠过来）
        if (
            mischief_on
            and not self.cursor_napping
            and self.state == "idle"
            and self.phys_state == "ground"
            and self.pomodoro_mode != "focus"
            and not any((
                self.laser_active, self.mouse_active, self.wand_active, self.yarn_active,
                self.box_active, self.perched, self.edge_peeking, self.fishing_active,
                now < self.dance_until, self.butterfly is not None, self.auto_patrol_target_x is not None,
            ))
            and (now - self._cursor_idle_since) >= CURSOR_NAP_IDLE
        ):
            self.cursor_napping = True
            try:
                sw, sh = self.root.winfo_screenwidth(), self.root.winfo_screenheight()
                nx = max(0, min(sw - self.phys_w, int(self.cursor_x - self.phys_w * 0.5)))
                ny = max(0, min(sh - self.phys_h, int(self.cursor_y - self.phys_h * 0.62)))
                self.root.geometry(f"+{nx}+{ny}")
                self.behavior_engine.behavior = "sit"
                self.say(random.choice(QUIPS["cursor_nap"]))
            except Exception:
                self.cursor_napping = False

        # 昼夜作息与连续工作提醒（每 5 分钟轻量检查一次）
        if not dnd and self.state == "idle" and not self.say_text and (now - self._care_check_at) >= 300.0:
            self._care_check_at = now
            hours_worked = int((now - self._session_start) // 3600)
            hour = time.localtime(now).tm_hour
            if hours_worked > self._work_care_reminded_h and hours_worked >= 1:
                self._work_care_reminded_h = hours_worked
                self.behavior_engine.behavior = "stretch"
                self.say(random.choice(QUIPS["work_break"]), duration=4.2)
            elif hour >= 23 or hour < 5:
                if random.random() < 0.45:
                    self.say(random.choice(QUIPS["night_owl"]), duration=4.0)
            elif 6 <= hour <= 10 and random.random() < 0.30:
                self.say(random.choice(QUIPS["morning_greet"]), duration=3.6)
            elif 12 <= hour <= 14 and random.random() < 0.30:
                self.say(random.choice(QUIPS["midday_nap"]), duration=3.6)

        # 性格：台词过期 / 心情衰减 / 自言自语 / 孤独
        if self.say_text and now > self.say_until:
            self.say_text = ""
            self._say_action = None
        if self.mood != "normal" and now - self.mood_since > MOOD_DECAY:
            self._set_mood("normal")
        if self.state == "idle" and not dnd:
            if now - self.mutter_check_at >= MUTTER_CHECK_INTERVAL:
                self.mutter_check_at = now
                if not self.say_text and random.random() < MUTTER_PROB:
                    kind = random.choice(("mutter", "stretch", "lookaround"))
                    self.say(random.choice(QUIPS[kind]))
                    self.sound.play("mutter")
            if now - self.lonely_check_at >= LONELY_CHECK_INTERVAL:
                self.lonely_check_at = now
                if not self.say_text and now - self.last_interact > LONELY_AFTER:
                    self._set_mood("lonely")
                    self.say(random.choice(QUIPS["lonely"]))

        display_step, display_progress = self._resolve_strip_display(now)

        # 计算 Q 弹形变进度 & 纸箱状态 & 鱼骨淡出 & 专注眼镜
        squish_p = 0.0
        if self.squish_started_at > 0.0:
            elapsed_sq = now - self.squish_started_at
            if elapsed_sq < SQUISH_DURATION:
                squish_p = elapsed_sq / SQUISH_DURATION
            else:
                self.squish_started_at = 0.0

        box_state: Optional[str] = None
        if self.box_active:
            box_state = "popped" if now < self.box_pop_until else "hiding"

        fishbone_alpha = 0.0
        if now < self.fishbone_until:
            rem_fb = self.fishbone_until - now
            fishbone_alpha = min(1.0, rem_fb / 2.0)

        focus_glasses = (self.pomodoro_mode == "focus" and not self.pomodoro_paused)
        self._update_dance(now)
        self._update_fishing(now)
        self._update_autoplay(dt, now)
        dancing_active = (now < self.dance_until) and self.phys_state == "ground" and box_state is None
        fish_phase = self.fishing_phase if (self.fishing_active and self.phys_state == "ground" and box_state is None) else None

        # 拖拽水平速度平滑阻尼衰减
        if self.phys_state != "dragged":
            self._drag_vx *= 0.80
            if abs(self._drag_vx) < 5.0:
                self._drag_vx = 0.0

        # 抖耳微动作方向切换
        cur_micro = self.behavior_engine.micro_action
        if cur_micro == "ear_twitch" and self._last_micro_action != "ear_twitch":
            self._ear_twitch_side = random.choice((-1, 1))
        elif cur_micro != "ear_twitch":
            self._ear_twitch_side = 0
        self._last_micro_action = cur_micro

        frame_idx = self.behavior_engine.pick_frame_index(self.state, t, len(self.frames))

        # 优先用 30 FPS 分层骨骼引擎渲染（举爪挥手/伸爪拍击仍用专属手绘帧）
        use_rig = self.rig.available and (dancing_active or fish_phase is not None or frame_idx not in (5, 6))
        if use_rig:
            gx, gy = self._compute_gaze_vector()
            rig_gx = -gx if self.facing > 0 else gx
            rig_drag_vx = -self._drag_vx if self.facing > 0 else self._drag_vx
            rig_mood = "happy" if catnip_active else self.mood
            self.rig.step(
                dt=dt,
                t=t,
                target_gaze_x=rig_gx,
                target_gaze_y=gy,
                mood=rig_mood,
                state=self.state,
                phys_state=self.phys_state,
                chasing=self._chasing_this_tick or catnip_active,
                pounce_state=self.pounce_state,
                drag_vx=rig_drag_vx,
                ear_twitch_side=self._ear_twitch_side,
                stretch=(frame_idx == 4),
                dancing=dancing_active,
                fishing_phase=fish_phase,
            )
            if self.state == "sleeping" or frame_idx == 1:
                expr = "blink"
            elif frame_idx == 2:
                expr = "yawn"
            elif frame_idx == 3:
                expr = "lick"
            else:
                expr = "normal"
            cat_frame = self.rig.render(
                t=t,
                expression=expr,
                state=self.state,
                stretch=(frame_idx == 4),
            )
        else:
            cat_frame = self.cat_img if frame_idx is None else self.frames[frame_idx]

        snack_active = self.fish_state is not None
        fish_pos = (int(self.fish_x), int(self.fish_y)) if snack_active else None
        tangled_color = (
            self.yarn_ball.color_rgb
            if (self.yarn_tangled_until > now and self.yarn_ball is not None)
            else None
        )
        tug_lean = self._tug_lean if (self.wand_active and self.wand_state == "tug") else 0.0

        needs_time_anim = (
            use_rig
            or self.state == "done"
            or self.phys_state == "falling"
            or self._chasing_this_tick
            or squish_p > 0.0
            or bool(self.hearts)
            or bool(self.sparkles)
            or tangled_color is not None
            or abs(tug_lean) > 0.02
            or box_state is not None
            or catnip_active
            or fishbone_alpha > 0.01
            or (now < self.dizzy_until)
            or (now < self.mouse_carry_until)
            or dancing_active
            or (fish_phase is not None)
            or (str(self.prefs.get("accessory", "none")) in ("scarf", "santa_hat"))
        )
        animated_time_bucket = int(t * ANIM_FPS) if needs_time_anim else 0
        progress_key = (
            (
                display_progress.get("current"),
                display_progress.get("total"),
                display_progress.get("label"),
            )
            if display_progress
            else None
        )
        say_clickable = bool(self.say_text and getattr(self, "_say_action", None))
        say_source = str(getattr(self, "active_source", "") or "") if self.state != "idle" else ""
        active_agent_count = int(getattr(self, "active_agent_count", 0) or 0)
        render_key = (
            frame_idx,
            self.state,
            self.facing,
            self.phys_state,
            self.pounce_state,
            self.say_text,
            say_clickable,
            say_source,
            active_agent_count,
            display_step,
            progress_key,
            tuple(sorted(self.prefs.items())),
            fish_pos,
            self.current_snack if snack_active else None,
            round(fishbone_alpha, 2),
            focus_glasses,
            catnip_active,
            now < self.dizzy_until,
            now < self.mouse_carry_until,
            tangled_color,
            round(tug_lean, 2),
            box_state,
            dancing_active,
            fish_phase,
            self.fishing_catch,
            animated_time_bucket,
        )
        if render_key == self._last_render_key:
            return
        self._last_render_key = render_key

        frame = composite_frame(
            cat=cat_frame,
            state=self.state,
            t=t,
            step=display_step,
            progress=display_progress,
            prefs=self.prefs,
            say_text=self.say_text,
            phys_state=self.phys_state,
            pounce_state=self.pounce_state,
            facing=self.facing,
            hearts=self.hearts,
            sparkles=self.sparkles,
            fish_image=self.fish_image if (fish_pos is not None and self.current_snack == "fish") else None,
            fish_pos=fish_pos,
            snack_type=self.current_snack,
            fishbone_alpha=fishbone_alpha,
            focus_glasses=focus_glasses,
            catnip_active=catnip_active,
            accessory=str(self.prefs.get("accessory", "none")),
            carried_mouse=self.mouse_carry_img if (now < self.mouse_carry_until) else None,
            dizzy_active=(now < self.dizzy_until),
            squish_progress=squish_p,
            chasing=self._chasing_this_tick,
            box_state=box_state,
            tangled_color=tangled_color,
            tug_lean=tug_lean,
            dancing=dancing_active,
            fishing_phase=fish_phase,
            fishing_catch=self.fishing_catch,
            say_clickable=say_clickable,
            say_source=say_source,
            active_agent_count=active_agent_count,
        )

        if frame.size != (self.phys_w, self.phys_h):
            frame = frame.resize((self.phys_w, self.phys_h), Image.LANCZOS)

        if self.renderer is not None:
            self.renderer.update(to_bgra(frame))
        elif self.label is not None:
            photo = ImageTk.PhotoImage(to_hardcut_rgb(frame))
            self.label.configure(image=photo)
            self.label.image = photo  # type: ignore[attr-defined]

    def _compute_gaze_vector(self) -> tuple[float, float]:
        if self.butterfly is not None and self.butterfly.state == 'flutter':
            try:
                cx = self.root.winfo_x() + self.phys_w * 0.5
                cy = self.root.winfo_y() + self.phys_h * 0.48
                bx = self.butterfly.x + self.butterfly.size * 0.5
                by = self.butterfly.y + self.butterfly.size * 0.5
                dx, dy = bx - cx, by - cy
                dist = max(1.0, math.hypot(dx, dy))
                return (max(-1.0, min(1.0, dx / max(120.0, dist))), max(-1.0, min(1.0, dy / max(120.0, dist))))
            except Exception:
                pass
        """计算归一化的视线目标向量 (gx, gy) ∈ [-1, 1]，优先盯住当前活跃玩具，否则追踪光标。"""
        try:
            wx = self.root.winfo_x()
            wy = self.root.winfo_y()
        except Exception:
            return 0.0, 0.0
        win_cx = wx + self.phys_w / 2.0
        win_cy = wy + self.phys_h / 2.0

        tx, ty = float(self.cursor_x), float(self.cursor_y)
        if self.mouse_active and self.mouse and self.mouse.state not in ("caught", "hiding"):
            tx = self.mouse.x + self.mouse.size / 2.0
            ty = self.mouse.y + self.mouse.size / 2.0
        elif self.wand_active and self.wand_sprite is not None:
            tx, ty = self.wand_sprite.tip_screen_pos
        elif self.laser_active:
            tx = self.laser_target_x
            ty = self.laser_target_y
        elif self.yarn_active and self.yarn_ball is not None:
            tx = self.yarn_ball.cx
            ty = self.yarn_ball.cy

        scale_dist = max(120.0, 260.0 * self.dpi_scale)
        gx = max(-1.0, min(1.0, (tx - win_cx) / scale_dist))
        gy = max(-1.0, min(1.0, (ty - win_cy) / scale_dist))
        return gx, gy

    def _pomodoro_duration(self, mode: str) -> int:
        if mode == "focus":
            mins = int(self.prefs.get("pomodoro_focus_min", POMODORO_FOCUS // 60))
            return max(60, mins * 60)
        mins = int(self.prefs.get("pomodoro_break_min", POMODORO_BREAK // 60))
        return max(60, mins * 60)

    def _resolve_strip_display(self, now: float) -> tuple[str, Optional[dict]]:
        if self.step or self.progress:
            return self.step, self.progress
        if self.pomodoro_mode is not None:
            total = self._pomodoro_duration(self.pomodoro_mode)
            if self.pomodoro_paused:
                rem = max(0, int(math.ceil(self.pomodoro_remaining)))
            else:
                rem = max(0, int(math.ceil(self.pomodoro_end_at - now)))
            elapsed = max(0, total - rem)
            mins, secs = divmod(rem, 60)
            if self.pomodoro_paused:
                label_prefix = "暂停"
            else:
                label_prefix = "专注" if self.pomodoro_mode == "focus" else "休息"
            step_txt = f"{label_prefix} {mins:02d}:{secs:02d}"
            prog = {
                "current": elapsed,
                "total": total,
                "label": f"#{self.pomodoro_cycles + 1}",
            }
            return step_txt, prog
        return "", None

    # ---- 状态轮询与会话探测 ----
    def _poll_status(self) -> None:
        pinned = getattr(self, "_pinned_source", None)
        snap = read_agent_snapshot(pinned_source=pinned)
        if pinned and snap["source"] != pinned:
            self._pinned_source = None
        st, msg, step, prog = snap["state"], snap["msg"], snap["step"], snap["progress"]
        act = snap["action"]
        self.active_source = snap["source"]
        self.active_agent_count = snap["active_count"]
        new_prefs = read_prefs()
        prefs_changed = new_prefs != self.prefs
        if self._boot:
            self._boot = False
            self.state = "idle"
            self.msg = ""
            self.step = ""
            self.progress = None
            self.status_action = None
            self._say_action = None
            self.last_state = "idle"
            self.root.title("小黑 · idle")
            write_status("idle", "", "", None)
            if prefs_changed:
                self.prefs = new_prefs
            self.root.after(300, self._poll_status)
            return

        prev_action = getattr(self, "status_action", None)
        if (
            st != self.state
            or msg != self.msg
            or step != self.step
            or prog != self.progress
            or act != prev_action
        ):
            prev_state = self.state
            prev_msg = self.msg
            self.state, self.msg, self.step, self.progress = st, msg, step, prog
            self.status_action = act
            self.root.title(f"小黑 · {self.state}")
            if st == "done" and prev_state != "done":
                self.sound.play_done_chime()
            if prev_state == "sleeping" and st != "sleeping":
                self.last_interact = time.time()
            # 外部状态桥传入 msg 时同步弹出头顶气泡（忽略内部回落占位文案与重复消息）
            clean_msg = msg.strip() if isinstance(msg, str) else ""
            if clean_msg and (clean_msg != prev_msg or st != prev_state or act != prev_action):
                if not (st == "idle" and clean_msg == "待命"):
                    self.say(clean_msg, duration=8.0 if act else 4.5)
                    self._say_action = act
            self.last_state = st
            self.last_agent_write = time.time()
            self.auto_mode = (st == "idle")

        if prefs_changed:
            old_scale = float(self.prefs.get("pet_scale", 1.0))
            old_hotkeys = bool(self.prefs.get("global_hotkeys", True))
            old_auto_hide = bool(self.prefs.get("auto_hide_fullscreen", True))
            self.prefs = new_prefs
            new_scale = float(self.prefs.get("pet_scale", 1.0))
            if abs(new_scale - old_scale) > 0.01:
                self._set_pet_scale(new_scale)
            if bool(self.prefs.get("global_hotkeys", True)) != old_hotkeys:
                self._sync_global_hotkeys()
            if old_auto_hide and not bool(self.prefs.get("auto_hide_fullscreen", True)):
                if getattr(self, "_fullscreen_hidden", False):
                    self._fullscreen_hidden = False
                    self._apply_visibility()
        self.root.after(300, self._poll_status)

    def _auto_tick(self) -> None:
        now = time.time()
        if now - self.last_agent_write > 15:
            self.auto_mode = True
        if self.auto_mode:
            busy = self.monitor.sample()
            if busy:
                if self.state == "sleeping":
                    write_status("idle", "")
            else:
                if self.state in ("thinking", "running", "waiting"):
                    write_status("idle", "")
        self.root.after(2000, self._auto_tick)

    # ---- 性格与台词 ----
    def _greet(self) -> None:
        if self.greeted:
            return
        self.greeted = True
        last = float(self.stats.get("last_seen", 0) or 0)
        away = time.time() - last if last else 0
        if away > 1800:
            self.say(random.choice(("你回来啦", "可算想起我了", "我等你半天了")))
        else:
            self.say(random.choice(QUIPS["greet"]))
        self.stats["last_seen"] = time.time()
        write_stats(self.stats)

    def say(self, text: str, duration: float = SAY_DURATION, action: Optional[dict] = None) -> None:
        self.say_text = text
        self.say_until = time.time() + duration
        self._say_action = action

    def _set_mood(self, mood: str) -> None:
        if mood != self.mood:
            self.mood = mood
            self.mood_since = time.time()

    def _pick_quip(self, kind: str) -> str:
        if kind == "pat":
            if self.mood == "annoyed":
                key = "pat_annoyed"
            elif self.mood == "happy":
                key = "pat_happy"
            else:
                key = "pat_normal"
        else:
            key = kind
        pool = QUIPS.get(key) or QUIPS.get("mutter") or ["…"]
        return random.choice(pool)

    # ---- 解压整活：Q 弹、纸箱、爪印、轻推光标、边缘偷看 ----
    def _trigger_squish(self) -> None:
        self.squish_started_at = time.time()

    def _spawn_sparkles(self, cx: int, cy: int, count: int = 5) -> None:
        palette = (
            (255, 210, 70),
            (255, 130, 170),
            (120, 215, 255),
            (180, 245, 130),
        )
        now = time.time()
        for _ in range(count):
            if len(self.sparkles) >= SPARKLE_MAX_COUNT:
                self.sparkles.pop(0)
            angle = random.uniform(-math.pi * 0.9, -math.pi * 0.1)
            spd = random.uniform(45, 105)
            self.sparkles.append({
                "x": cx + random.uniform(-12, 12),
                "y": cy + random.uniform(-8, 8),
                "vx": math.cos(angle) * spd,
                "vy": math.sin(angle) * spd,
                "t0": now,
                "size": random.randint(6, 10),
                "color": random.choice(palette),
            })

    def _update_sparkles(self) -> None:
        now = time.time()
        self.sparkles = [s for s in self.sparkles if now - s["t0"] < SPARKLE_LIFETIME]

    def _spawn_paw_print(self, screen_x: int, screen_y: int) -> None:
        if not self.prefs.get("mischief", True) or self.prefs.get("dnd", False):
            return
        now = time.time()
        if now - self._last_paw_print_at < PAW_PRINT_INTERVAL:
            return
        self._last_paw_print_at = now
        while len(self.paw_prints) >= PAW_PRINT_MAX_COUNT:
            old = self.paw_prints.pop(0)
            old.destroy()
        angle = random.uniform(-22, 22)
        p = PawPrintSprite(self.root, screen_x, screen_y, angle=angle, dpi_scale=self.dpi_scale)
        if p.hwnd:
            self.paw_prints.append(p)
        else:
            p.destroy()

    def _update_paw_prints(self, now: float) -> None:
        if not self.paw_prints:
            return
        alive: list[PawPrintSprite] = []
        for p in self.paw_prints:
            if p.tick(now):
                alive.append(p)
            else:
                p.destroy()
        self.paw_prints = alive



    # ---- v14 自主生活 AI（巡逻 / 追蝴蝶 / 自娱日程 / 生物钟 / 防打扰）----
    def _set_autoplay_level(self, level: str) -> None:
        if level not in ("off", "normal", "lively"):
            return
        self._set_pref_value("autoplay_level", level)
        if level == "off":
            self._cancel_autoplay_transient()
            self.say("好的，我乖乖待着不乱跑~")
        elif level == "lively":
            self.auto_next_at = time.time() + 6.0
            self.say("精力旺盛模式开启！本喵自己玩去咯~")
        else:
            self.auto_next_at = time.time() + 14.0
            self.say("自主玩耍：适中模式")

    def _cancel_autoplay_transient(self) -> None:
        self.auto_patrol_target_x = None
        self._auto_box_until = 0.0
        self._auto_peek_until = 0.0
        self._auto_perch_until = 0.0
        self._auto_patrol_until = 0.0
        self._auto_fish_remaining = 0
        self._auto_dance_silent = False
        if self.butterfly is not None:
            try:
                self.butterfly.dispose()
            except Exception:
                pass
            self.butterfly = None

    def _is_user_busy(self, now: float) -> bool:
        if is_foreground_fullscreen():
            return True
        try:
            px, py = self.root.winfo_pointerx(), self.root.winfo_pointery()
            lx, ly, lt = self._last_cursor_sample
            if lt > 0 and now - lt >= 0.12:
                spd = math.hypot(px - lx, py - ly) / max(0.05, now - lt)
                if spd > 1400.0:
                    self._user_busy_until = max(self._user_busy_until, now + 4.0)
                self._last_cursor_sample = (px, py, now)
            elif lt == 0:
                self._last_cursor_sample = (px, py, now)
        except Exception:
            pass
        return now < self._user_busy_until

    def _pick_autoplay_activity(self, hour: int) -> str:
        """按时段生物钟加权挑选自主玩耍活动。"""
        if hour >= 23 or hour < 8:
            # 深夜/清晨安静期：不蹦迪，以轻柔巡逻/钻箱/探头为主
            pool = [("patrol", 35), ("auto_box", 35), ("auto_peek", 30)]
        elif 14 <= hour < 17:
            # 下午慵懒期：爱爬窗口、钻箱子、静静钓鱼
            pool = [
                ("auto_perch", 24), ("auto_box", 22), ("patrol", 18),
                ("auto_peek", 14), ("auto_fish", 14), ("butterfly", 8),
            ]
        else:
            # 白天/傍晚精力期：巡逻、追蝴蝶、钓鱼、即兴搞笑舞轮流玩
            pool = [
                ("patrol", 28), ("butterfly", 24), ("auto_fish", 16),
                ("auto_dance", 14), ("auto_box", 10), ("auto_perch", 8),
            ]
        names = [k for k, _w in pool]
        weights = [w for _k, w in pool]
        return random.choices(names, weights=weights, k=1)[0]

    def _start_auto_patrol(self) -> None:
        try:
            wa = get_work_area()
            if wa is not None:
                left, _top, right, _bot = wa
            else:
                left, right = 0, self.root.winfo_screenwidth()
            cur_x = float(self.root.winfo_x())
            min_x = float(left + 16)
            max_x = float(max(min_x + 40, right - self.phys_w - 16))
            step = random.uniform(140.0, 340.0) * self._effective_scale()
            direction = 1.0 if random.random() < 0.5 else -1.0
            target = cur_x + direction * step
            if target < min_x or target > max_x:
                target = cur_x - direction * step
            target = max(min_x, min(max_x, target))
            if abs(target - cur_x) < 45.0:
                return
            self.auto_patrol_target_x = target
            self._auto_patrol_until = time.time() + 8.0
            if random.random() < 0.45:
                self.say(self._pick_quip("auto_patrol"), duration=2.0)
        except Exception:
            self.auto_patrol_target_x = None

    def _start_auto_butterfly(self, now: float) -> None:
        try:
            wa = get_work_area()
            if wa is not None:
                left, top, right, bot = wa
            else:
                left, top = 0, 0
                right, bot = self.root.winfo_screenwidth(), self.root.winfo_screenheight()
            cur_x = self.root.winfo_x()
            offset = random.choice((-1, 1)) * int(random.uniform(170, 310) * self._effective_scale())
            bx = max(left + 32, min(right - 80, cur_x + offset))
            by = max(top + 80, bot - int(155 * self._effective_scale()))
            self.butterfly = ButterflySprite(self.root, bx, by, dpi_scale=self.dpi_scale)
            self.butterfly_end_at = now + random.uniform(7.5, 10.5)
            self.say(self._pick_quip("butterfly_spot"), duration=2.2)
        except Exception:
            self.butterfly = None

    def _update_autoplay(self, dt: float, now: float) -> None:
        # 1. 自动钻箱 / 自动探头 / 自动栖息到时彻底退出（避免卡死在状态中）
        if self._auto_box_until > 0 and now >= self._auto_box_until:
            self._auto_box_until = 0.0
            if self.box_active:
                self.box_active = False
                self.box_pop_until = 0.0
                self._trigger_squish()
                self._spawn_sparkles(WIN_W // 2, WIN_H // 2 - 18, count=5)
                self.say("钻够了，出来透透气~", duration=2.2)
        if self._auto_peek_until > 0 and now >= self._auto_peek_until:
            self._auto_peek_until = 0.0
            if self.edge_peeking:
                self._exit_edge_peek(greet=False)
        if self._auto_perch_until > 0 and now >= self._auto_perch_until:
            self._auto_perch_until = 0.0
            if self.perched:
                self.perched = False
                self.phys_state = "falling"
                self.phys_vy = -120.0
                self.say("跳下来活动活动~", duration=2.0)

        # 2. 推进自主巡逻小跑
        if self.auto_patrol_target_x is not None:
            if (self._auto_patrol_until > 0 and now >= self._auto_patrol_until) or self.phys_state != "ground" or self.box_active or self.edge_peeking or self.fishing_active:
                self.auto_patrol_target_x = None
            else:
                try:
                    cur_x = float(self.root.winfo_x())
                    cur_y = int(self.root.winfo_y())
                    dx = self.auto_patrol_target_x - cur_x
                    if abs(dx) <= 10.0:
                        self.auto_patrol_target_x = None
                    else:
                        spd = 135.0 * self._effective_scale() * dt
                        step_x = math.copysign(min(abs(dx), spd), dx)
                        self.facing = 1 if dx > 0 else -1
                        self._chasing_this_tick = True
                        self.root.geometry(f"+{int(round(cur_x + step_x))}+{cur_y}")
                except Exception:
                    self.auto_patrol_target_x = None

        # 3. 推进自主追扑小蝴蝶
        if self.butterfly is not None:
            wa = get_work_area()
            if wa is None:
                try:
                    wa = (0, 0, self.root.winfo_screenwidth(), self.root.winfo_screenheight())
                except Exception:
                    wa = (0, 0, 1920, 1040)
            self.butterfly.step(wa, now=now)
            if self.butterfly.state == "escape":
                if self.butterfly.y < wa[1] - 40 or now >= self.butterfly_end_at + 2.0:
                    try:
                        self.butterfly.dispose()
                    except Exception:
                        pass
                    self.butterfly = None
            elif now >= self.butterfly_end_at:
                self.butterfly.state = "escape"
                self.say(self._pick_quip("butterfly_miss"), duration=2.2)
            elif self.phys_state == "ground" and not self.box_active:
                try:
                    cx = self.root.winfo_x() + self.phys_w * 0.5
                    cy = self.root.winfo_y() + self.phys_h * 0.55
                    bx = self.butterfly.x + self.butterfly.size * 0.5
                    by = self.butterfly.y + self.butterfly.size * 0.5
                    dx = bx - cx
                    dist = math.hypot(dx, by - cy)
                    if dist <= 88.0 * self._effective_scale():
                        if random.random() < 0.65:
                            self.butterfly.state = "caught"
                            self.butterfly.dispose()
                            self.butterfly = None
                            self._trigger_squish()
                            self._set_mood("happy")
                            self._spawn_sparkles(WIN_W // 2, WIN_H // 2 - 20, count=8)
                            self.say(self._pick_quip("butterfly_catch"), duration=2.4)
                        else:
                            self.butterfly.state = "escape"
                            self.butterfly_end_at = now
                            self.say(self._pick_quip("butterfly_miss"), duration=2.2)
                    else:
                        spd = 175.0 * self._effective_scale() * dt
                        step_x = math.copysign(min(abs(dx), spd), dx)
                        self.facing = 1 if dx > 0 else -1
                        self._chasing_this_tick = True
                        nx = int(round(self.root.winfo_x() + step_x))
                        nx = max(wa[0] + 8, min(wa[2] - self.phys_w - 8, nx))
                        self.root.geometry(f"+{nx}+{int(self.root.winfo_y())}")
                except Exception:
                    pass

        # 4. 调度下一次自主玩耍
        level = str(self.prefs.get("autoplay_level", "normal"))
        if level == "off" or bool(self.prefs.get("dnd", False)):
            return
        if now < self.auto_next_at:
            return

        # 繁忙/手动玩具/睡眠/特殊状态时延后调度，绝不打断
        manual_busy = (
            self.wand_active or self.yarn_active or self.laser_active or self.mouse_active
            or self.box_active or self.edge_peeking or self.fishing_active or self.perched
            or (now < self.dance_until) or self.fish_state is not None
            or self.auto_patrol_target_x is not None or self.butterfly is not None
            or self.phys_state != "ground" or self.state == "sleeping"
            or (now - self.last_interact < 8.0)
        )
        if manual_busy or self._is_user_busy(now):
            self.auto_next_at = now + 8.0
            return

        hour = time.localtime(now).tm_hour
        lo, hi = AUTOPLAY_INTERVALS.get(level, (26.0, 48.0))
        if hour >= 23 or hour < 8:
            lo, hi = lo * 2.0, hi * 2.0
        self.auto_next_at = now + random.uniform(lo, hi)

        act = self._pick_autoplay_activity(hour)
        if act == "patrol":
            self._start_auto_patrol()
        elif act == "butterfly":
            self._start_auto_butterfly(now)
        elif act == "auto_fish":
            self._toggle_fishing()
            if self.fishing_active:
                self._auto_fish_remaining = random.choice((1, 2))
                self.say(self._pick_quip("auto_fish"), duration=2.4)
        elif act == "auto_dance":
            self._auto_dance_silent = True
            self.dance_until = now + 6.5
            self._last_dance_beat_at = now
            self._set_mood("happy")
            self.say(self._pick_quip("auto_dance"), duration=2.4)
            self._spawn_sparkles(WIN_W // 2, WIN_H // 2 - 20, count=6)
        elif act == "auto_box":
            self._toggle_box()
            if self.box_active:
                self._auto_box_until = now + random.uniform(8.0, 12.0)
        elif act == "auto_peek":
            self._toggle_edge_peek()
            if self.edge_peeking:
                self._auto_peek_until = now + random.uniform(6.0, 8.5)
        elif act == "auto_perch":
            self._do_perch()
            if self.perched:
                self._auto_perch_until = now + random.uniform(15.0, 24.0)
                self.say(self._pick_quip("auto_perch"), duration=2.4)

    # ---- v13 搞笑跳舞 & 桌面钓鱼 ----
    def _toggle_dance(self) -> None:
        now = time.time()
        self.last_interact = now
        if now < self.dance_until:
            self.dance_until = 0.0
            self.say("呼…跳累了歇会儿~")
            return
        if self.box_active:
            self.box_active = False
        if self.edge_peeking:
            self._exit_edge_peek(greet=False)
        if self.fishing_active:
            self._stop_fishing(silent=True)
        self.dance_until = now + DANCE_DURATION
        self._last_dance_beat_at = now
        self._set_mood("happy")
        self.say(self._pick_quip("dance"), duration=3.2)
        self.sound.play("dance")
        self._spawn_sparkles(WIN_W // 2, WIN_H // 2 - 20, count=8)

    def _update_dance(self, now: float) -> None:
        if self.dance_until <= 0.0:
            return
        if now >= self.dance_until:
            was_silent = self._auto_dance_silent
            self.dance_until = 0.0
            self._auto_dance_silent = False
            if not was_silent:
                self.say("谢谢捧场！喵~")
            return
        if now - self._last_dance_beat_at >= 2.1:
            self._last_dance_beat_at = now
            if not self._auto_dance_silent:
                self.sound.play("dance")
            if random.random() < 0.35:
                self._spawn_sparkles(WIN_W // 2, WIN_H // 2 - 26, count=4)

    def _toggle_fishing(self) -> None:
        now = time.time()
        self.last_interact = now
        if self.fishing_active:
            self._stop_fishing(silent=False)
            return
        if self.box_active:
            self.box_active = False
        if self.edge_peeking:
            self._exit_edge_peek(greet=False)
        self.dance_until = 0.0
        # 靠近屏幕右侧边缘时自动朝左甩竿，保证水塘在视野内
        try:
            sw = self.root.winfo_screenwidth()
            wx = self.root.winfo_x()
            self.facing = 1 if (wx + self.phys_w > sw - 40) else -1
        except Exception:
            self.facing = -1
        self.fishing_active = True
        self.fishing_phase = "wait"
        self.fishing_phase_until = now + random.uniform(*FISHING_WAIT_RANGE)
        self.fishing_catch = None
        self._fishing_manual_bonus = 0
        self.say(self._pick_quip("fish_start"), duration=2.6)

    def _stop_fishing(self, silent: bool = False) -> None:
        self.fishing_active = False
        self.fishing_phase = None
        self.fishing_phase_until = 0.0
        self.fishing_catch = None
        self._fishing_manual_bonus = 0
        if not silent:
            self.say("收竿啦！改天再来钓大鱼~")

    def _reel_fishing(self, manual: bool = False) -> None:
        now = time.time()
        self.fishing_phase = "pull"
        self.fishing_phase_until = now + FISHING_PULL_DURATION
        self._fishing_manual_bonus = 1 if manual else 0
        self.sound.play("fish_splash")
        self._trigger_squish()
        self.say("嘿咻！！拉上来啦！" if manual else "呀！快拉住！", duration=1.2)

    def _pick_fishing_catch(self) -> tuple[str, str, int, str]:
        weights = [item[2] for item in FISHING_CATCHES]
        chosen = random.choices(FISHING_CATCHES, weights=weights, k=1)[0]
        return chosen[0], chosen[1], chosen[3], chosen[4]

    def _update_fishing(self, now: float) -> None:
        if not self.fishing_active or self.fishing_phase is None:
            return
        if now < self.fishing_phase_until:
            return
        if self.fishing_phase == "wait":
            self.fishing_phase = "bite"
            self.fishing_phase_until = now + FISHING_BITE_DURATION
            self.sound.play("fish_splash")
            self.say(self._pick_quip("fish_bite"), duration=FISHING_BITE_DURATION)
        elif self.fishing_phase == "bite":
            self._reel_fishing(manual=False)
        elif self.fishing_phase == "pull":
            key, _label, aff, quip = self._pick_fishing_catch()
            self.fishing_catch = key
            self.fishing_phase = "celebrate"
            self.fishing_phase_until = now + FISHING_CELEBRATE_DURATION
            bonus = self._fishing_manual_bonus
            self._fishing_manual_bonus = 0
            self._add_affection(aff + bonus, save=False)
            if key in ("fish", "koi"):
                self.fish_caught += 1
                self.stats["fish_caught"] = self.fish_caught
            catch_stat_key = f"catches_{key}"
            if catch_stat_key in self.stats or key in ("fish", "koi", "slipper", "can"):
                self.stats[catch_stat_key] = int(self.stats.get(catch_stat_key, 0)) + 1
            self.stats["affection"] = self.affection
            write_stats(self.stats)
            if key == "koi":
                self._set_mood("happy")
                self.sound.play_done_chime()
                self._spawn_sparkles(WIN_W // 2, WIN_H // 2 - 22, count=12)
            elif key == "fish":
                self._set_mood("happy")
                self.sound.play("pat_happy")
                self._spawn_sparkles(WIN_W // 2, WIN_H // 2 - 18, count=6)
            else:
                self.sound.play("pat_normal")
            suffix = "（手速+1）" if bonus > 0 else ""
            self.say(f"{quip}{suffix}", duration=2.8)
            self._check_achievements(save=True)
        elif self.fishing_phase == "celebrate":
            self.fishing_catch = None
            if self._auto_fish_remaining > 0:
                self._auto_fish_remaining -= 1
                if self._auto_fish_remaining == 0:
                    self._stop_fishing(silent=True)
                    return
            self.fishing_phase = "wait"
            self.fishing_phase_until = now + random.uniform(*FISHING_WAIT_RANGE)

    def _toggle_box(self) -> None:
        self.box_active = not self.box_active
        self.box_pop_until = 0.0
        self.last_interact = time.time()
        self._trigger_squish()
        if self.box_active:
            self.edge_peeking = False
            self.behavior_engine.behavior = "sit"
            self.say(random.choice(QUIPS["box_enter"]))
            self.sound.play("mutter")
        else:
            self.say("纸箱收起来啦")

    def _pop_from_box(self) -> None:
        """点击纸箱时小黑猛地蹦出来吓你一跳。"""
        now = time.time()
        self.box_pop_until = now + BOX_POP_DURATION
        self._trigger_squish()
        self._spawn_sparkles(WIN_W // 2, WIN_H // 2 - 20, count=7)
        self.sound.play("dblclick")
        self.say(random.choice(QUIPS["box_pop"]))
        self.last_interact = now

    def _trigger_box_ambush(self, now: float) -> None:
        """逗猫棒或老鼠靠近纸箱时，小黑突然从箱子里埋伏窜出。"""
        self.box_active = False
        self.box_pop_until = 0.0
        self.pounce_state = "pouncing"
        self.pounce_until = now + 0.35
        self.behavior_engine.behavior = "paw_swipe"
        self._trigger_squish()
        self._spawn_sparkles(WIN_W // 2, WIN_H // 2 - 20, count=8)
        self.sound.play("pounce")
        self.say(random.choice(QUIPS["box_ambush"]))
        self.last_interact = now

    def _toggle_edge_peek(self) -> None:
        if self.edge_peeking:
            self._exit_edge_peek(greet=False)
            return
        try:
            sw = self.root.winfo_screenwidth()
            sh = self.root.winfo_screenheight()
        except Exception:
            return
        self.perched = False
        self.box_active = False
        self.edge_peeking = True
        side = random.choice(("left", "right"))
        ny = random.randint(max(40, sh // 5), max(60, sh - self.phys_h - 80))
        if side == "left":
            nx = -int(self.phys_w * 0.42)
            self.facing = 1
        else:
            nx = sw - int(self.phys_w * 0.58)
            self.facing = -1
        self.root.geometry(f"+{nx}+{ny}")
        self.say(random.choice(QUIPS["peek"]))
        self.last_interact = time.time()

    def _exit_edge_peek(self, greet: bool = True) -> None:
        self.edge_peeking = False
        try:
            sw = self.root.winfo_screenwidth()
            x = self.root.winfo_x()
            y = self.root.winfo_y()
            nx = max(20, min(x, sw - self.phys_w - 20))
            self.root.geometry(f"+{nx}+{y}")
            if y < self.floor_y - 12:
                self.phys_state = "falling"
                self.phys_vy = -120.0
            write_position(nx, y)
        except Exception:
            pass
        if greet:
            self._trigger_squish()
            self._spawn_sparkles(WIN_W // 2, WIN_H // 2 - 15, count=5)
            self.sound.play("pat_happy")
            self.say("被你发现了！")

    def _nudge_user_cursor(self) -> None:
        dx = random.choice([-1, 1]) * random.randint(35, 65)
        dy = random.randint(-30, 30)
        self.behavior_engine.behavior = "paw_swipe"
        self.behavior_engine.behavior_end = time.time() + 1.0
        self._trigger_squish()
        nudge_cursor(dx, dy)
        self.sound.play("pounce")
        self.say(random.choice(QUIPS["nudge"]))

    def _do_random_mischief(self) -> None:
        action = random.choice(("alert", "nudge", "peek"))
        if action == "nudge":
            win_cx = self.root.winfo_x() + self.phys_w // 2
            win_cy = self.root.winfo_y() + self.phys_h // 2
            if math.hypot(self.cursor_x - win_cx, self.cursor_y - win_cy) < 260 * self.dpi_scale:
                self._nudge_user_cursor()
                return
            action = "alert"
        if action == "peek" and not self.perched and not self.box_active:
            self._toggle_edge_peek()
            if self.edge_peeking:
                self._auto_peek_until = time.time() + random.uniform(7.0, 10.0)
        else:
            self.say(random.choice(QUIPS["fake_alert"]), duration=3.6)
            self.sound.play("mutter")

    # ---- 鼠标与精简分层菜单交互 ----
    def on_press(self, e: tk.Event) -> None:
        self.last_interact = time.time()
        self._cancel_autoplay_transient()
        if self.fishing_active and self.fishing_phase == "bite":
            self._suppress_next_release = True
            self._reel_fishing(manual=True)
            return
        if self.state == "sleeping":
            self._suppress_next_release = True
            write_status("idle", "伸懒腰")
            self.say(self._pick_quip("wake"))
            self.sound.play("wake")
            self._trigger_squish()
            return
        self._drag.update(
            dx=e.x,
            dy=e.y,
            moved=False,
            last_x_root=e.x_root,
            last_y_root=e.y_root,
            last_t=time.time(),
            speed=0.0,
        )
        self.perched = False
        self.edge_peeking = False
        self.fish_state = None
        self.phys_state = "dragged"
        self.phys_vy = 0.0
        self.pounce_state = "idle"

    def on_drag(self, e: tk.Event) -> None:
        self.last_interact = time.time()
        self._drag["moved"] = True
        if self.dance_until > 0:
            self.dance_until = 0.0
        if self.fishing_active:
            self._stop_fishing(silent=True)
        now = time.time()
        if self._drag.get("last_t"):
            dt = now - self._drag["last_t"]
            if dt > 0:
                dx = e.x_root - self._drag["last_x_root"]
                dy = e.y_root - self._drag["last_y_root"]
                self._drag["speed"] = math.hypot(dx, dy) / dt
                self._drag_vx = max(-1200.0, min(1200.0, dx / dt))
                if abs(dx) >= 12:
                    cur_dir = 1 if dx > 0 else -1
                    if self._shake_last_dir and cur_dir != self._shake_last_dir:
                        self._shake_flips = [ft for ft in self._shake_flips if now - ft < 1.2]
                        self._shake_flips.append(now)
                        if len(self._shake_flips) >= 4 and now >= self.dizzy_until:
                            self.dizzy_until = now + DIZZY_DURATION
                            self._shake_flips.clear()
                            self._spawn_sparkles(WIN_W // 2, WIN_H // 2 - 35, count=6)
                            self.sound.play("drag")
                            self.say(random.choice(QUIPS["dizzy"]))
                    self._shake_last_dir = cur_dir
        self._drag["last_x_root"] = e.x_root
        self._drag["last_y_root"] = e.y_root
        self._drag["last_t"] = now
        nx = self.root.winfo_x() + (e.x - self._drag["dx"])
        ny = self.root.winfo_y() + (e.y - self._drag["dy"])
        self.root.geometry(f"+{nx}+{ny}")

    def on_release(self, _e: tk.Event) -> None:
        if getattr(self, "_suppress_next_release", False):
            self._suppress_next_release = False
            return
        self.last_interact = time.time()
        x, y = self.root.winfo_x(), self.root.winfo_y()
        write_position(x, y)
        was_dragged = self._drag.get("moved", False)
        speed = self._drag.get("speed", 0.0)
        self._drag["moved"] = False
        self._drag["speed"] = 0.0
        self._drag["last_t"] = None
        if not was_dragged:
            self.phys_state = "ground"
            rx = getattr(_e, "x", self.phys_w // 2) / max(1, self.phys_w)
            ry = getattr(_e, "y", self.phys_h // 3) / max(1, self.phys_h)
            if self.say_text and getattr(self, "_say_action", None) and ry < 0.40:
                self._execute_say_action()
                return
            if getattr(self, "active_agent_count", 0) > 1 and ry > 0.86:
                self._cycle_agent_source()
                return
            if self.box_active:
                self._pop_from_box()
            else:
                if ry < 0.56:
                    zone = "head"
                elif (self.facing > 0 and rx < 0.34) or (self.facing < 0 and rx > 0.66):
                    zone = "tail"
                else:
                    zone = "belly"
                self._pat(zone=zone)
        elif speed < 500:
            self.phys_state = "ground"
            self.phys_vy = 0.0
            self._trigger_squish()
            self.say(random.choice(["就放这儿吧", "好的", "嗯"]))
        else:
            self.say(self._pick_quip("drag"))
            self.sound.play("drag")
            if y < self.floor_y:
                self.phys_state = "falling"
                self.phys_vy = min(400.0, max(100.0, speed * 0.15))
            else:
                self.phys_state = "ground"
                self._trigger_squish()

    def on_dblclick(self, _e: tk.Event) -> None:
        self.last_interact = time.time()
        if self.box_active:
            self._pop_from_box()
            return
        if self.fishing_active:
            self._stop_fishing(silent=True)
        self.say(self._pick_quip("dblclick"))
        self.sound.play("dblclick")
        self._trigger_squish()
        self._spawn_sparkles(WIN_W // 2, WIN_H // 2 - 20, count=4)
        self.phys_vy = -300.0
        self.phys_state = "falling"

    def on_right(self, e: tk.Event) -> None:
        menu = tk.Menu(self.root, tearoff=0)
        lvl_name = affection_level_name(self.affection)
        menu.add_command(label=f"小黑 · 好感度 {self.affection} ({lvl_name})", state="disabled")
        if self.pomodoro_mode is not None:
            rem = (
                max(0, int(math.ceil(self.pomodoro_remaining)))
                if self.pomodoro_paused
                else max(0, int(math.ceil(self.pomodoro_end_at - time.time())))
            )
            m, s = divmod(rem, 60)
            p_label = "已暂停" if self.pomodoro_paused else ("专注中" if self.pomodoro_mode == "focus" else "休息中")
            menu.add_command(label=f"番茄钟: {p_label} {m:02d}:{s:02d}", state="disabled")

        menu.add_separator()
        menu.add_command(label="⚙ 打开设置面板…", command=self._open_settings)
        menu.add_separator()

        mark = lambda active: "✓ " if active else "   "

        # 玩具子菜单
        toy_menu = tk.Menu(menu, tearoff=0)
        toy_menu.add_command(label=f"{mark(self.wand_active)}逗猫棒", command=self._toggle_wand)
        toy_menu.add_command(label=f"{mark(self.yarn_active)}毛线球（可抛扔）", command=self._toggle_yarn)
        if self.yarn_active and self.yarn_ball is not None:
            toy_menu.add_command(
                label=f"   换毛线球颜色（{self.yarn_ball.color_name}）",
                command=self._cycle_yarn_color,
            )
        toy_menu.add_command(label=f"{mark(self.laser_active)}激光笔", command=self._toggle_laser)
        toy_menu.add_command(label=f"{mark(self.mouse_active)}放只老鼠", command=self._toggle_mouse)
        menu.add_cascade(label="玩具", menu=toy_menu)

        # 喂食子菜单
        feed_menu = tk.Menu(menu, tearoff=0)
        feed_menu.add_command(label="🐟 小鱼干（+5 好感）", command=lambda: self._feed_snack("fish"))
        feed_menu.add_command(label="🍡 猫条（+7 好感）", command=lambda: self._feed_snack("treat"))
        feed_menu.add_command(label="🌿 猫薄荷（上头彩蛋）", command=lambda: self._feed_snack("catnip"))
        menu.add_cascade(label="喂食", menu=feed_menu)

        # 整活子菜单
        fun_menu = tk.Menu(menu, tearoff=0)
        fun_menu.add_command(label=f"{mark(time.time() < self.dance_until)}🕺 搞笑跳舞", command=self._toggle_dance)
        fun_menu.add_command(label=f"{mark(self.fishing_active)}🎣 桌面钓鱼", command=self._toggle_fishing)
        fun_menu.add_separator()
        fun_menu.add_command(label=f"{mark(self.box_active)}快递纸箱（支持埋伏）", command=self._toggle_box)
        fun_menu.add_command(label=f"{mark(self.edge_peeking)}去边缘偷看", command=self._toggle_edge_peek)
        fun_menu.add_command(label="去窗口上栖息", command=self._perch_on_foreground)
        fun_menu.add_command(label="立刻皮一下", command=self._nudge_user_cursor)
        menu.add_cascade(label="整活", menu=fun_menu)

        # 换装子菜单
        acc_menu = tk.Menu(menu, tearoff=0)
        cur_acc = str(self.prefs.get("accessory", "none"))
        for key, label, req in ACCESSORIES:
            if self.affection < req:
                acc_menu.add_command(label=f"🔒 {label}（需好感 {req}）", state="disabled")
            else:
                acc_menu.add_command(
                    label=f"{mark(cur_acc == key)}{label}",
                    command=lambda k=key: self._equip_accessory(k),
                )
        menu.add_cascade(label="换装", menu=acc_menu)

        # 番茄钟子菜单
        pomo_menu = tk.Menu(menu, tearoff=0)
        f_min = int(self.prefs.get("pomodoro_focus_min", 25))
        b_min = int(self.prefs.get("pomodoro_break_min", 5))
        pomo_menu.add_command(
            label=f"{mark(self.pomodoro_mode == 'focus')}开始专注（{f_min}分）",
            command=lambda: self._start_pomodoro("focus"),
        )
        pomo_menu.add_command(
            label=f"{mark(self.pomodoro_mode == 'break')}开始休息（{b_min}分）",
            command=lambda: self._start_pomodoro("break"),
        )
        if self.pomodoro_mode is not None:
            pomo_menu.add_separator()
            pomo_menu.add_command(
                label="继续番茄钟" if self.pomodoro_paused else "暂停番茄钟",
                command=self._toggle_pomodoro_pause,
            )
            pomo_menu.add_command(label="跳过当前阶段", command=self._skip_pomodoro_phase)
            pomo_menu.add_command(label="停止番茄钟", command=self._stop_pomodoro)
        menu.add_cascade(label="番茄钟", menu=pomo_menu)

        menu.add_separator()
        sound_on = bool(self.prefs.get("sound", True))
        dnd_on = bool(self.prefs.get("dnd", False))
        auto_menu = tk.Menu(menu, tearoff=0)
        cur_auto = str(self.prefs.get("autoplay_level", "normal"))
        for lbl, val in AUTOPLAY_LEVEL_CHOICES:
            auto_menu.add_command(
                label=f"{mark(cur_auto == val)}{lbl}",
                command=lambda v=val: self._set_autoplay_level(v),
            )
        menu.add_cascade(label="自主玩耍", menu=auto_menu)
        menu.add_command(label=f"勿扰模式: {'开' if dnd_on else '关'}", command=self._toggle_dnd)
        menu.add_command(label=f"音效: {'开' if sound_on else '关'}", command=self._toggle_sound)
        menu.add_command(label="隐藏小黑 (Ctrl+Alt+H)", command=self._toggle_hide)
        menu.add_command(label="叫醒它", command=self._wake_up)
        menu.add_command(label="重置位置", command=self._reset_position)
        menu.add_separator()
        menu.add_command(label="退出", command=self._quit_app)
        menu.tk_popup(e.x_root, e.y_root)

    def _toggle_sound(self) -> None:
        self.prefs["sound"] = not bool(self.prefs.get("sound", True))
        write_prefs(self.prefs)
        self.say("音效已开启" if self.prefs["sound"] else "已静音")

    def _toggle_dnd(self) -> None:
        self.prefs["dnd"] = not bool(self.prefs.get("dnd", False))
        write_prefs(self.prefs)
        self.say("安静陪你~" if self.prefs["dnd"] else "我又活跃啦！")

    def _toggle_mischief(self) -> None:
        self.prefs["mischief"] = not bool(self.prefs.get("mischief", True))
        write_prefs(self.prefs)
        self.say("整活模式已开！" if self.prefs["mischief"] else "老实乖巧模式")

    def on_mouse_move(self, e: tk.Event) -> None:
        self.cursor_x = e.x_root
        self.cursor_y = e.y_root
        self.cursor_in_window = True

    def on_mouse_leave(self, _e: tk.Event) -> None:
        self.cursor_in_window = False
        self.hover_since = None
        self.behavior_engine.wave_done_this_hover = False

    # ---- 爱心粒子 ----
    def _spawn_heart(self, x: int, y: int) -> None:
        if len(self.hearts) >= HEART_MAX_COUNT:
            self.hearts.pop(0)
        self.hearts.append({
            "x": x + random.uniform(-8, 8),
            "y": y,
            "t0": time.time(),
            "size": 14,
        })

    def _update_hearts(self) -> None:
        now = time.time()
        self.hearts = [h for h in self.hearts if now - h["t0"] < HEART_LIFETIME]

    # ---- 物理与位置 ----
    def _update_physics(self, dt: float) -> None:
        if self.phys_state != "falling":
            return
        now = time.time()
        self.phys_vy = min(TERMINAL_VELOCITY, self.phys_vy + GRAVITY * dt)
        cur_y = self.root.winfo_y()
        new_y = cur_y + int(self.phys_vy * dt)
        if new_y >= self.floor_y:
            new_y = self.floor_y
            self.phys_state = "landing"
            self.phys_landing_until = now + LANDING_DURATION
            self.phys_vy = 0.0
            self._trigger_squish()
            self.sound.play("land")
            self._spawn_paw_print(
                self.root.winfo_x() + self.phys_w // 2,
                new_y + int(self.phys_h * 0.82),
            )
        self.root.geometry(f"+{self.root.winfo_x()}+{new_y}")

    def _wake_up(self) -> None:
        self.last_interact = time.time()
        if self.state == "sleeping":
            write_status("idle", "伸懒腰")
            self.say(self._pick_quip("wake"))
            self.sound.play("wake")
            self._trigger_squish()

    def _reset_position(self) -> None:
        sw = self.root.winfo_screenwidth()
        sh = self.root.winfo_screenheight()
        nx = max(0, sw - self.phys_w - 100)
        ny = max(0, sh - self.phys_h - 120)
        self.root.geometry(f"+{nx}+{ny}")
        write_position(nx, ny)
        self.phys_state = "ground"
        self.phys_vy = 0.0
        self.perched = False
        self.edge_peeking = False

    def _perch_on_foreground(self) -> None:
        self.root.after(200, self._do_perch)

    def _do_perch(self) -> None:
        rect = get_foreground_window_rect()
        if not rect:
            self.say("没找到合适的窗口")
            return
        wx, wy, ww, _wh, hwnd = rect
        sw = self.root.winfo_screenwidth()
        sh = self.root.winfo_screenheight()
        target_x = wx + ww // 2 - self.phys_w // 2 + random.randint(-60, 60)
        target_y = 0 if wy <= 0 else max(0, wy - self.phys_h + 8)
        target_x = max(0, min(sw - self.phys_w, target_x))
        target_y = max(0, min(sh - self.phys_h - 60, target_y))
        self.root.geometry(f"+{target_x}+{target_y}")
        write_position(target_x, target_y)
        now = time.time()
        self.perched = True
        self.edge_peeking = False
        self.perched_hwnd = hwnd
        self.perch_offset_x = target_x - wx
        self.perch_win_w = ww
        self.perch_pace_dir = random.choice((-1, 1))
        self.perch_pace_next_at = now + random.uniform(5.0, 9.0)
        self.perch_pacing_until = 0.0
        self.phys_state = "ground"
        self._trigger_squish()
        self.say(random.choice(["就在这儿歇会儿", "视野不错", "这个位置好"]))
        self.behavior_engine.behavior = "sit"

    def _update_perch(self) -> None:
        if not self.perched:
            return
        now = time.time()
        if now - self.perch_check_at < PERCH_POLL_INTERVAL:
            return
        self.perch_check_at = now
        status, left, top, width = query_perched_window_rect(self.perched_hwnd)
        if status == "gone":
            self.perched = False
            try:
                if self.root.winfo_y() < self.floor_y - 12:
                    self.phys_state = "falling"
                    self.phys_vy = 50.0
            except Exception:
                pass
            return
        if status == "minimized":
            self.perched = False
            self.phys_state = "falling"
            self.phys_vy = 50.0
            return

        if width > 0:
            self.perch_win_w = width
        # 窗口顶边闲逛踱步（安静专注或钻箱子时不乱动）
        max_off = max(12, self.perch_win_w - self.phys_w - 12)
        if (
            self.state == "idle"
            and self.pomodoro_mode != "focus"
            and not self.box_active
            and self.perch_win_w > self.phys_w + 60
        ):
            if now < self.perch_pacing_until:
                step_px = max(1, int(round(1.5 * self.dpi_scale)))
                self.perch_offset_x += self.perch_pace_dir * step_px
                if self.perch_offset_x <= 12:
                    self.perch_offset_x = 12
                    self.perch_pace_dir = 1
                elif self.perch_offset_x >= max_off:
                    self.perch_offset_x = max_off
                    self.perch_pace_dir = -1
                self.facing = self.perch_pace_dir
            elif now >= self.perch_pace_next_at:
                self.perch_pace_dir = random.choice((-1, 1))
                self.perch_pacing_until = now + random.uniform(1.8, 3.2)
                self.perch_pace_next_at = self.perch_pacing_until + random.uniform(6.0, 11.0)

        new_x = left + self.perch_offset_x
        new_y = 0 if top <= 0 else max(0, top - self.phys_h + 8)
        cur_x, cur_y = self.root.winfo_x(), self.root.winfo_y()
        if abs(new_x - cur_x) > 1 or abs(new_y - cur_y) > 1:
            self.root.geometry(f"+{new_x}+{new_y}")

    # ---- 好感度持久化 ----
    def _add_affection(self, amount: int, save: bool = True) -> None:
        old_val = self.affection
        self.affection = max(0, self.affection + amount)
        self.stats["affection"] = self.affection
        if save:
            write_stats(self.stats)
        old_level = affection_level(old_val)
        new_level = affection_level(self.affection)
        if new_level > old_level:
            self._spawn_sparkles(WIN_W // 2, WIN_H // 2 - 25, count=8)
            self.say(f"好感度提升！现在是「{affection_level_name(self.affection)}」")
            self.sound.play("pat_happy")
        if save:
            self._check_achievements(save=True)

    # ---- 玩具系统 ----
    def _toggle_laser(self) -> None:
        self.laser_active = not self.laser_active
        if self.laser_active:
            if self.wand_active:
                self._toggle_wand()
            self.box_active = False
            self.edge_peeking = False
            self.laser_streak = 0
            self.laser_pinned_until = 0.0
            self.laser_dot = LaserDot(self.root)
            self.say("红点！")
            self.last_interact = time.time()
            try:
                px, py = self.root.winfo_pointerxy()
            except Exception:
                px, py = self.cursor_x, self.cursor_y
            self.laser_target_x = float(px or (self.root.winfo_x() + 100))
            self.laser_target_y = float(py or (self.root.winfo_y() + 100))
            if self.laser_dot and self.laser_dot.hwnd:
                self.laser_dot.move(int(self.laser_target_x), int(self.laser_target_y))
        else:
            if self.laser_dot:
                self.laser_dot.destroy()
                self.laser_dot = None
            self.laser_pinned_until = 0.0
            self.laser_streak = 0
            self.say("不玩了")
            self.phys_state = "ground"

    def _spawn_new_mouse(self) -> None:
        sw = self.root.winfo_screenwidth()
        sh = self.root.winfo_screenheight()
        self.mouse = MouseSprite(
            self.root,
            sw,
            sh,
            dpi_scale=self.dpi_scale,
            margin_x=self.phys_w // 3,
            margin_y=self.phys_h // 3,
        )

    def _toggle_mouse(self) -> None:
        self.mouse_active = not self.mouse_active
        if self.mouse_active:
            self.edge_peeking = False
            self._spawn_new_mouse()
            self.say("有老鼠！")
            self.last_interact = time.time()
            self.behavior_engine.behavior = "lookaround"
        else:
            if self.mouse:
                self.mouse.destroy()
                self.mouse = None
            self.say("老鼠跑了")

    def _feed_fish(self) -> None:
        self._feed_snack("fish")

    def _feed_snack(self, snack_type: str = "fish") -> None:
        now = time.time()
        if self.fish_state is not None:
            return
        if snack_type not in SNACK_META:
            snack_type = "fish"
        today = time.strftime("%Y-%m-%d")
        if today != self.last_feed_date:
            self.feeds_today = 0
            self.last_feed_date = today
            self.stats["feeds_today"] = 0
            self.stats["last_feed_date"] = today
            write_stats(self.stats)
        if self.feeds_today >= FEED_DAILY_LIMIT:
            self.say("今天吃够啦~")
            return
        if now < self.full_until:
            self.say("吃不下了…")
            return
        self.current_snack = snack_type
        self.fish_state = "falling"
        self.fish_x = float((WIN_W - FISH_SIZE) // 2)
        self.fish_y = 0.0
        if snack_type == "treat":
            self.say("猫条！快给我！")
        elif snack_type == "catnip":
            self.say("猫薄荷？！吸一口！")
        else:
            self.say("鱼！")
        self.last_interact = now
        self.behavior_engine.behavior = "sit"

    def _update_fish(self) -> None:
        now = time.time()
        if self.fish_state == "falling":
            self.fish_y += FISH_FALL_SPEED
            target_y = WIN_H - FISH_SIZE - 10
            if self.fish_y >= target_y:
                self.fish_y = float(target_y)
                self.fish_state = "eating"
                self.eating_until = now + EAT_DURATION
                self.behavior_engine.behavior = "groom"
        elif self.fish_state == "eating" and now >= self.eating_until:
            snack = self.current_snack
            meta = SNACK_META.get(snack, SNACK_META["fish"])
            aff_gain = int(meta.get("affection", FEED_AFFECTION))
            self.fish_state = None
            self.feeds_today += 1
            self.stats["feeds_today"] = self.feeds_today
            self.stats["last_feed_date"] = self.last_feed_date or time.strftime("%Y-%m-%d")
            self._add_affection(aff_gain, save=True)
            self._trigger_squish()
            self.sound.play("pat_happy")

            if snack == "treat":
                self._set_mood("happy")
                self._spawn_sparkles(WIN_W // 2, WIN_H // 2 - 20, count=7)
                for _ in range(3):
                    self._spawn_heart(WIN_W // 2 + random.randint(-26, 26), WIN_H // 2 - 22)
                self.say(random.choice(QUIPS["treat_eat"]))
            elif snack == "catnip":
                self._set_mood("happy")
                self.catnip_until = now + CATNIP_DURATION
                self._catnip_sparkle_at = now
                self._spawn_sparkles(WIN_W // 2, WIN_H // 2 - 20, count=10)
                for _ in range(2):
                    self._spawn_heart(WIN_W // 2 + random.randint(-24, 24), WIN_H // 2 - 22)
                self.say(random.choice(QUIPS["catnip_high"]), duration=3.5)
            else:
                self.fishbone_until = now + FISHBONE_DURATION
                self._spawn_sparkles(WIN_W // 2, WIN_H // 2 - 20, count=5)
                self.say(random.choice(["好吃！", "还要~", "喵~"]))

            self.behavior_engine.behavior = "sit"
            if self.feeds_today >= FEED_FULL_COUNT:
                self.full_until = now + FEED_FULL_DURATION
            self.last_interact = now

    def _on_yarn_user_throw(self) -> None:
        self.last_interact = time.time()
        self.yarn_tangled_until = 0.0
        self.say(random.choice(["扔好远！我来追！", "球飞啦！", "看我的！"]))
        self.sound.play("mutter")

    def _on_yarn_color_change(self, color_name: str) -> None:
        self.last_interact = time.time()
        self._spawn_sparkles(WIN_W // 2, WIN_H // 2 - 20, count=4)
        self.say(f"换了个{color_name}毛线球！")

    def _cycle_yarn_color(self) -> None:
        if not self.yarn_active or self.yarn_ball is None:
            self._toggle_yarn()
            return
        self.yarn_ball.cycle_color()

    def _toggle_yarn(self) -> None:
        self.yarn_active = not self.yarn_active
        if self.yarn_active:
            self.box_active = False
            self.edge_peeking = False
            self.yarn_rally = 0
            self.yarn_tangled_until = 0.0
            self.yarn_play_until = 0.0
            init_cx = self.root.winfo_x() + self.phys_w * 0.5 + self.facing * 90 * self.dpi_scale
            init_cy = self.root.winfo_y() + self.phys_h * 0.55
            self.yarn_ball = YarnBallSprite(
                self.root,
                init_cx=init_cx,
                init_cy=init_cy,
                dpi_scale=self.dpi_scale,
                on_user_throw=self._on_yarn_user_throw,
                on_color_change=self._on_yarn_color_change,
            )
            self.say("毛线球！快拽起来扔给我~")
            self.last_interact = time.time()
            self.behavior_engine.behavior = "lookaround"
        else:
            if self.yarn_ball is not None:
                self.yarn_ball.destroy()
                self.yarn_ball = None
            self.yarn_rally = 0
            self.yarn_tangled_until = 0.0
            self.say("毛线球收起来啦")

    def _update_yarn(self, dt: float) -> None:
        if not self.yarn_active or self.yarn_ball is None:
            return
        now = time.time()
        if self.perched:
            self.perched = False
        sw = self.root.winfo_screenwidth()
        sh = self.root.winfo_screenheight()
        floor_bottom = min(sh, self.floor_y + self.phys_h)

        self.yarn_ball.step(dt, sw, sh, floor_bottom)

        if self.yarn_tangled_until > 0.0:
            if now < self.yarn_tangled_until:
                if now - self._yarn_tangle_squish_at > 0.65:
                    self._yarn_tangle_squish_at = now
                    self._trigger_squish()
                return
            self.yarn_tangled_until = 0.0
            self._yarn_tangle_cooldown_until = now + 10.0
            self._trigger_squish()
            self._spawn_sparkles(WIN_W // 2, WIN_H // 2 - 15, count=6)
            self.say("呼，终于挣脱啦！")
            return

        if self.phys_state != "ground" or self.state == "sleeping":
            return

        win_cx = self.root.winfo_x() + self.phys_w // 2
        win_cy = self.root.winfo_y() + self.phys_h // 2
        dx = self.yarn_ball.cx - win_cx
        dy = self.yarn_ball.cy - win_cy
        dist = math.hypot(dx, dy)
        if abs(dx) > 6:
            self.facing = 1 if dx >= 0 else -1
        self.behavior_engine.behavior_check_at = now + 4.0

        if self.yarn_ball.dragging:
            self.behavior_engine.behavior = "lookaround"
            return

        catch_dist = max(int(YARN_CATCH_DIST * self.dpi_scale), int(self.phys_w * 0.42))
        if dist > catch_dist:
            ball_spd = math.hypot(self.yarn_ball.vx, self.yarn_ball.vy)
            speed_mul = 1.35 if (self.yarn_ball.thrown_by_user or ball_spd > 200 * self.dpi_scale) else 1.05
            catnip_boost = 1.65 if now < getattr(self, 'catnip_until', 0.0) else 1.0
            speed = CAT_CHASE_SPEED * speed_mul * catnip_boost * self.dpi_scale
            d = max(1.0, dist)
            nx = max(0, min(self.root.winfo_x() + int(dx / d * speed), max(0, sw - self.phys_w)))
            ny = max(0, min(self.root.winfo_y() + int(dy / d * speed), max(0, sh - self.phys_h)))
            self.root.geometry(f"+{nx}+{ny}")
            self.behavior_engine.behavior = "lookaround"
            self._chasing_this_tick = True
            self._spawn_paw_print(nx + self.phys_w // 2, ny + int(self.phys_h * 0.82))
            return

        if now >= self.yarn_play_until:
            self.yarn_play_until = now + random.uniform(0.85, 1.35)
            self.yarn_groom_until = now + 0.55
            self.behavior_engine.behavior = "paw_swipe"
            self.pounce_state = "pouncing"
            self.pounce_until = now + 0.32
            self._trigger_squish()
            self.sound.play("pounce")
            self.last_interact = now

            if self.yarn_ball.thrown_by_user:
                self.yarn_ball.bat_toward(float(self.cursor_x), float(self.cursor_y), power=1.05)
                self.yarn_rally += 1
                if self.yarn_rally > int(self.stats.get("yarn_rally_max", 0)):
                    self.stats["yarn_rally_max"] = self.yarn_rally
                    write_stats(self.stats)
                    self._check_achievements(save=True)
                self._spawn_sparkles(WIN_W // 2, WIN_H // 2 - 18, count=6)
                if self.yarn_rally % 3 == 0:
                    self._add_affection(1, save=True)
                    self._spawn_heart(WIN_W // 2, WIN_H // 2 - 24)
                if self.yarn_rally >= 2:
                    self.say(f"接球回传！来回 {self.yarn_rally} 连击！")
                else:
                    self.say(random.choice(QUIPS["yarn_pass"]))
            else:
                self.yarn_rally = 0
                if (
                    now >= self._yarn_tangle_cooldown_until
                    and random.random() < YARN_TANGLE_CHANCE
                ):
                    self.yarn_tangled_until = now + YARN_TANGLE_DURATION
                    self._yarn_tangle_squish_at = now
                    self._spawn_sparkles(WIN_W // 2, WIN_H // 2 - 20, count=6)
                    self.say(random.choice(QUIPS["yarn_tangle"]))
                    return
                hop_x = self.yarn_ball.cx + self.facing * random.uniform(160, 320) * self.dpi_scale
                hop_y = self.yarn_ball.cy - random.uniform(80, 180) * self.dpi_scale
                self.yarn_ball.bat_toward(hop_x, hop_y, power=0.72)
                if random.random() < 0.4:
                    self.say(random.choice(QUIPS["yarn_kick"]))
        elif now >= self.yarn_groom_until:
            self.behavior_engine.behavior = "lookaround"

    def _toggle_wand(self) -> None:
        self.wand_active = not self.wand_active
        if self.wand_active:
            if self.laser_active:
                self._toggle_laser()
            self.edge_peeking = False
            try:
                px, py = self.root.winfo_pointerxy()
            except Exception:
                px, py = self.cursor_x, self.cursor_y
            self.wand_sprite = WandSprite(
                self.root,
                dpi_scale=self.dpi_scale,
                init_x=float(px or (self.root.winfo_x() + 120)),
                init_y=float(py or (self.root.winfo_y() + 80)),
            )
            self.wand_state = "idle"
            self.wand_tug_start = 0.0
            self.wand_cooldown_until = 0.0
            self.wand_excitement = 0.0
            self.wand_jump_cooldown_until = 0.0
            self._tug_lean = 0.0
            self.say("逗猫棒！晃慢点让我抓呀~")
            self.last_interact = time.time()
            self.behavior_engine.behavior = "lookaround"
        else:
            if self.wand_sprite:
                self.wand_sprite.destroy()
                self.wand_sprite = None
            self.wand_state = "idle"
            self._tug_lean = 0.0
            self.say("逗猫棒收好啦")

    def _update_wand(self, dt: float) -> None:
        if not self.wand_active or not self.wand_sprite:
            return
        now = time.time()
        if self.perched:
            self.perched = False
        sw = self.root.winfo_screenwidth()
        sh = self.root.winfo_screenheight()

        try:
            px, py = self.root.winfo_pointerxy()
        except Exception:
            px, py = self.cursor_x, self.cursor_y

        win_cx = self.root.winfo_x() + self.phys_w // 2
        win_cy = self.root.winfo_y() + self.phys_h // 2

        if self.wand_state == "tug":
            grab_x = win_cx + self.facing * self.phys_w * 0.22
            grab_y = win_cy + self.phys_h * 0.02
            tension = self.wand_sprite.step(
                dt, float(px), float(py), sw, sh, grabbed_pos=(grab_x, grab_y)
            )
            pull_dir = 1.0 if px >= win_cx else -1.0
            self.facing = 1 if pull_dir >= 0 else -1
            self._tug_lean = pull_dir * min(1.0, 0.35 + tension * 0.85)
            self.behavior_engine.behavior = "paw_swipe"
            self.last_interact = now

            pull_dist = math.hypot(px - grab_x, py - grab_y)
            if pull_dist >= WAND_TUG_BREAK_DIST * self.dpi_scale:
                self.wand_state = "idle"
                self._tug_lean = 0.0
                self.wand_cooldown_until = now + 0.95
                self.wand_sprite.spawn_feather_burst(count=7)
                self._trigger_squish()
                self._spawn_sparkles(WIN_W // 2, WIN_H // 2 - 18, count=6)
                self.sound.play("dblclick")
                self.say(random.choice(QUIPS["wand_tug_break"]))
            elif now - self.wand_tug_start >= WAND_TUG_MAX_DURATION:
                self.wand_state = "idle"
                self._tug_lean = 0.0
                self.wand_cooldown_until = now + 1.1
                self._trigger_squish()
                self._spawn_sparkles(WIN_W // 2, WIN_H // 2 - 20, count=7)
                for _ in range(2):
                    self._spawn_heart(WIN_W // 2 + random.randint(-22, 22), WIN_H // 2 - 20)
                self._add_affection(2, save=True)
                self.sound.play("pat_happy")
                self.say(random.choice(QUIPS["wand_tug_win"]))
            return

        self._tug_lean = 0.0
        self.wand_sprite.step(dt, float(px), float(py), sw, sh, grabbed_pos=None)
        tip_x, tip_y = self.wand_sprite.tip_screen_pos

        dx = tip_x - win_cx
        dy = tip_y - win_cy
        dist = math.hypot(dx, dy)
        if abs(dx) > 6:
            self.facing = 1 if dx >= 0 else -1

        # 纸箱埋伏：躲在纸箱里等待逗猫棒羽毛靠近，进入距离瞬间窜出突袭！
        if getattr(self, "box_active", False):
            if dist <= BOX_AMBUSH_DIST * self.dpi_scale:
                self._trigger_box_ambush(now)
            return

        catch_dist = max(int(WAND_CATCH_DIST * self.dpi_scale), int(self.phys_w * 0.42))
        stalk_dist = WAND_STALK_DIST * self.dpi_scale

        if self.wand_sprite.cursor_speed > 90.0 * self.dpi_scale and dist < stalk_dist * 1.4:
            self.wand_excitement = min(1.0, self.wand_excitement + dt * 0.75)
        else:
            self.wand_excitement = max(0.0, self.wand_excitement - dt * 0.25)

        if self.phys_state != "ground" or self.state == "sleeping":
            return

        if (
            now >= self.wand_jump_cooldown_until
            and now >= self.wand_cooldown_until
            and abs(dx) < 120 * self.dpi_scale
            and -210 * self.dpi_scale < dy < -48 * self.dpi_scale
        ):
            self.wand_jump_cooldown_until = now + 1.35
            self.phys_vy = -440.0 * self.dpi_scale
            self.phys_state = "falling"
            self.behavior_engine.behavior = "paw_swipe"
            self.pounce_state = "pouncing"
            self.pounce_until = now + 0.35
            self.sound.play("pounce")
            self.wand_sprite.spawn_feather_burst(count=3)
            self._trigger_squish()
            self.last_interact = now
            return

        if dist <= catch_dist and now >= self.wand_cooldown_until:
            if self.wand_sprite.cursor_speed > WAND_TEASE_SPEED * self.dpi_scale:
                self.wand_cooldown_until = now + 0.65
                self.pounce_state = "pouncing"
                self.pounce_until = now + 0.28
                self.behavior_engine.behavior = "paw_swipe"
                self.wand_sprite.spawn_feather_burst(count=3)
                self.sound.play("pounce")
                self.say(random.choice(QUIPS["wand_teased"]))
                self.last_interact = now
            else:
                self.wand_state = "tug"
                self.wand_tug_start = now
                self.pounce_state = "idle"
                self.behavior_engine.behavior = "paw_swipe"
                self._trigger_squish()
                self._spawn_sparkles(WIN_W // 2, WIN_H // 2 - 18, count=6)
                self.sound.play("pounce")
                self.stats["wand_catches"] = int(self.stats.get("wand_catches", 0)) + 1
                self.say(random.choice(QUIPS["wand_catch"]))
                self._add_affection(1, save=True)
                self.last_interact = now
            return

        if dist > catch_dist:
            if dist < stalk_dist and self.wand_excitement < 0.35 and now >= self.wand_cooldown_until:
                self.behavior_engine.behavior = "sit"
                if now - self._wand_stalk_said_at > 6.5 and not self.say_text:
                    self._wand_stalk_said_at = now
                    self.say(random.choice(QUIPS["wand_stalk"]))
            else:
                d = max(1.0, dist)
                catnip_boost = 1.65 if now < getattr(self, 'catnip_until', 0.0) else 1.0
                speed = CAT_CHASE_SPEED * (1.15 if self.wand_excitement > 0.5 else 0.95) * catnip_boost * self.dpi_scale
                nx = max(0, min(self.root.winfo_x() + int(dx / d * speed), max(0, sw - self.phys_w)))
                ny = max(0, min(self.root.winfo_y() + int(dy / d * speed), max(0, sh - self.phys_h)))
                self.root.geometry(f"+{nx}+{ny}")
                self.behavior_engine.behavior = "lookaround"
                self._chasing_this_tick = True
                self._spawn_paw_print(nx + self.phys_w // 2, ny + int(self.phys_h * 0.82))

    def _update_laser_chase(self) -> None:
        if not self.laser_active or not self.laser_dot:
            return
        if self.perched:
            self.perched = False
        now = time.time()
        sw = self.root.winfo_screenwidth()
        sh = self.root.winfo_screenheight()
        win_cx = self.root.winfo_x() + self.phys_w // 2
        win_cy = self.root.winfo_y() + self.phys_h // 2

        # 红点被猫爪按住的 0.5 秒：红点藏在爪下，松爪瞬间近距离窜逃
        if self.laser_pinned_until > 0.0:
            if now < self.laser_pinned_until:
                self.behavior_engine.behavior = "paw_swipe"
                return
            self.laser_pinned_until = 0.0
            self.laser_dot.set_pinned(False)
            angle = random.uniform(0.0, math.tau)
            jump_d = random.uniform(180.0, 340.0) * self.dpi_scale
            self.laser_target_x = float(max(60, min(sw - 60, win_cx + math.cos(angle) * jump_d)))
            self.laser_target_y = float(max(60, min(sh - 120, win_cy + math.sin(angle) * jump_d)))
            if self.laser_dot.hwnd:
                self.laser_dot.move(int(self.laser_target_x), int(self.laser_target_y))
            return

        try:
            px, py = self.root.winfo_pointerxy()
        except Exception:
            px, py = self.cursor_x, self.cursor_y

        # 更跟手的光标追踪（0.22 系数）+ 轻微手部微颤
        t = now - self.t0
        tremor_x = math.sin(t * 9.3) * 1.6 * self.dpi_scale
        tremor_y = math.cos(t * 7.7) * 1.4 * self.dpi_scale
        self.laser_target_x += (px + tremor_x - self.laser_target_x) * 0.22
        self.laser_target_y += (py + tremor_y - self.laser_target_y) * 0.22

        if now < self.laser_caught_until:
            if self.laser_dot.hwnd:
                self.laser_dot.move(int(self.laser_target_x), int(self.laser_target_y))
            return

        dist = math.hypot(self.laser_target_x - win_cx, self.laser_target_y - win_cy)
        catch_r = max(50 * self.dpi_scale, self.phys_w * 0.36)
        if dist < catch_r:
            self.laser_pinned_until = now + 0.5
            self.laser_caught_until = now + 0.7
            self.laser_streak += 1
            self.stats["laser_catches"] = int(self.stats.get("laser_catches", 0)) + 1
            write_stats(self.stats)
            self._check_achievements(save=True)
            self.laser_dot.set_pinned(True)
            self.pounce_state = "pouncing"
            self.pounce_until = now + 0.35
            self.behavior_engine.behavior = "paw_swipe"
            self._trigger_squish()
            self._spawn_sparkles(WIN_W // 2, WIN_H // 2 - 15, count=6)
            self.sound.play("pounce")
            if self.laser_streak >= 3:
                self.say(f"按住了！红点连抓 {self.laser_streak} 次！")
            else:
                self.say(random.choice(QUIPS["laser_pin"]))
            self.last_interact = now
            return

        catnip_boost = 1.65 if now < getattr(self, 'catnip_until', 0.0) else 1.0
        speed = CAT_CHASE_SPEED * 0.95 * catnip_boost * self.dpi_scale
        dx = self.laser_target_x - win_cx
        dy = self.laser_target_y - win_cy
        d = max(1.0, dist)
        nx = max(0, min(self.root.winfo_x() + int(dx / d * speed), max(0, sw - self.phys_w)))
        ny = max(0, min(self.root.winfo_y() + int(dy / d * speed), max(0, sh - self.phys_h)))
        self.root.geometry(f"+{nx}+{ny}")
        self.facing = 1 if dx >= 0 else -1
        self.behavior_engine.behavior = "lookaround"
        self._chasing_this_tick = True
        self._spawn_paw_print(nx + self.phys_w // 2, ny + int(self.phys_h * 0.82))
        if self.laser_dot.hwnd:
            self.laser_dot.move(int(self.laser_target_x), int(self.laser_target_y))

    def _on_mouse_caught(self, now: float) -> None:
        """统一处理老鼠被抓后的庆祝动画、粒子、好感度与战绩落盘。"""
        if not self.mouse:
            return
        self.mouse.catch()
        self.mouse_caught_until = now + MOUSE_CARRY_DURATION
        self.mouse_carry_until = now + MOUSE_CARRY_DURATION
        self.pounce_state = "idle"
        self.pounce_cooldown_until = now + POUNCE_COOLDOWN
        self._trigger_squish()
        self._spawn_sparkles(WIN_W // 2, WIN_H // 2 - 20, count=8)
        for _ in range(3):
            self._spawn_heart(WIN_W // 2 + random.randint(-28, 28), WIN_H // 2 - 20)
        self.sound.play("pat_happy")
        self.stats["mice_caught"] = int(self.stats.get("mice_caught", 0)) + 1
        total_caught = self.stats["mice_caught"]
        self.say(random.choice([f"抓到了！第{total_caught}只！", "我的猎物！", "喵哈哈！"]))
        self._add_affection(2, save=True)

    def _update_mouse_hunt(self) -> None:
        """桌面老鼠追逐与扑击（支持自动续放 + 纸箱埋伏突袭）。"""
        if not self.mouse_active or not self.mouse:
            return
        if self.perched:
            self.perched = False
        now = time.time()
        sw = self.root.winfo_screenwidth()
        sh = self.root.winfo_screenheight()
        win_cx = self.root.winfo_x() + self.phys_w // 2
        win_cy = self.root.winfo_y() + self.phys_h // 2

        prev_cur = getattr(self, "_mouse_prev_cur", None)
        cur_x = float(getattr(self, "cursor_x", 0))
        cur_y = float(getattr(self, "cursor_y", 0))
        cur_spd = 0.0
        if prev_cur is not None:
            cur_spd = math.hypot(cur_x - prev_cur[0], cur_y - prev_cur[1]) * ANIM_FPS
        self._mouse_prev_cur = (cur_x, cur_y)
        mouse_state = self.mouse.update(
            win_cx, win_cy, sw, sh,
            cursor_x=cur_x, cursor_y=cur_y, cursor_speed=cur_spd,
        )
        if mouse_state == "caught":
            # 抓到老鼠后叼在嘴边走向玩家光标“送礼物炫耀”
            carry_until = getattr(self, "mouse_carry_until", 0.0)
            if now < carry_until:
                tx = float(getattr(self, "cursor_x", win_cx))
                ty = float(getattr(self, "cursor_y", win_cy))
                cdx, cdy = tx - win_cx, ty - win_cy
                cdist = math.hypot(cdx, cdy)
                if cdist > 65.0 * self.dpi_scale:
                    spd = CAT_CHASE_SPEED * 0.85 * self.dpi_scale
                    nx = max(0, min(self.root.winfo_x() + int(cdx / cdist * spd), max(0, sw - self.phys_w)))
                    ny = max(0, min(self.root.winfo_y() + int(cdy / cdist * spd), max(0, sh - self.phys_h)))
                    self.root.geometry(f"+{nx}+{ny}")
                    self.facing = 1 if cdx >= 0 else -1
                elif carry_until - now > 0.9:
                    # 走到主人手边立刻炫耀放下
                    self.mouse_carry_until = now + 0.85
                    self.mouse_caught_until = now + 0.85
                    self._spawn_sparkles(WIN_W // 2, WIN_H // 2 - 18, count=7)
                    self._spawn_heart(WIN_W // 2, WIN_H // 2 - 22)
                    self.say(random.choice(QUIPS["mouse_gift"]))
                return
            if now >= self.mouse_caught_until:
                self.mouse_carry_until = 0.0
                self.mouse.destroy()
                if bool(self.prefs.get("mouse_auto_respawn", True)):
                    self._spawn_new_mouse()
                    self.say(random.choice(QUIPS["mouse_respawn"]))
                    self.behavior_engine.behavior = "lookaround"
                else:
                    self.mouse = None
                    self.mouse_active = False
                    self.behavior_engine.behavior = "sit"
            return
        if mouse_state == "hiding":
            self.behavior_engine.behavior = "lookaround"
            return

        mouse_cx = self.mouse.x + self.mouse.size / 2.0
        mouse_cy = self.mouse.y + self.mouse.size / 2.0
        dist = math.hypot(mouse_cx - win_cx, mouse_cy - win_cy)

        # 纸箱埋伏：老鼠溜到箱子旁时，小黑破箱而出突袭！
        if getattr(self, "box_active", False):
            if dist <= BOX_AMBUSH_DIST * self.dpi_scale:
                self._trigger_box_ambush(now)
            return

        view_dist = CAT_CHASE_VIEW_DIST * self.dpi_scale
        catch_dist = max(int(MOUSE_CATCH_DIST * self.dpi_scale), int(self.phys_w * 0.48))
        catnip_boost = 1.65 if now < getattr(self, 'catnip_until', 0.0) else 1.0
        chase_speed = CAT_CHASE_SPEED * catnip_boost * self.dpi_scale

        if dist >= view_dist or self.phys_state != "ground":
            return

        dx = mouse_cx - win_cx
        dy = mouse_cy - win_cy
        self.facing = 1 if dx >= 0 else -1
        self.behavior_engine.behavior = "lookaround"
        d = max(1.0, dist)

        if dist <= catch_dist * 0.65:
            self._on_mouse_caught(now)
            return

        if dist <= catch_dist and self.pounce_state == "idle" and now >= self.pounce_cooldown_until:
            self.pounce_state = "windup"
            self.pounce_until = now + POUNCE_WINDUP
        elif self.pounce_state == "pouncing":
            sprint_speed = chase_speed * 2.2
            nx = max(0, min(self.root.winfo_x() + int(dx / d * sprint_speed), max(0, sw - self.phys_w)))
            ny = max(0, min(self.root.winfo_y() + int(dy / d * sprint_speed), max(0, sh - self.phys_h)))
            self.root.geometry(f"+{nx}+{ny}")
            dist2 = math.hypot(mouse_cx - (nx + self.phys_w // 2), mouse_cy - (ny + self.phys_h // 2))
            if dist2 <= catch_dist + int(35 * self.dpi_scale):
                self._on_mouse_caught(now)
        elif self.pounce_state == "windup":
            windup_speed = chase_speed * 0.9
            nx = max(0, min(self.root.winfo_x() + int(dx / d * windup_speed), max(0, sw - self.phys_w)))
            ny = max(0, min(self.root.winfo_y() + int(dy / d * windup_speed), max(0, sh - self.phys_h)))
            self.root.geometry(f"+{nx}+{ny}")
            self._chasing_this_tick = True
        else:
            # 老鼠停顿嗅探时，中距离先压低身子悄悄逼近，贴近再暴起突袭
            stalk_mode = (mouse_state == "sniffing" and catch_dist < dist < catch_dist * 2.2)
            step_spd = chase_speed * (0.68 if stalk_mode else 1.0)
            nx = max(0, min(self.root.winfo_x() + int(dx / d * step_spd), max(0, sw - self.phys_w)))
            ny = max(0, min(self.root.winfo_y() + int(dy / d * step_spd), max(0, sh - self.phys_h)))
            self.root.geometry(f"+{nx}+{ny}")
            if stalk_mode:
                self.behavior_engine.behavior = "sit"
            else:
                self._chasing_this_tick = True
                self._spawn_paw_print(nx + self.phys_w // 2, ny + int(self.phys_h * 0.82))

    # ---- 番茄钟（自定义时长 / 暂停继续 / 跳过 / 专注眼镜） ----
    def _start_pomodoro(self, mode: str) -> None:
        now = time.time()
        self.pomodoro_mode = mode
        self.pomodoro_paused = False
        self.pomodoro_remaining = 0.0
        dur = self._pomodoro_duration(mode)
        self.pomodoro_end_at = now + dur
        if mode == "focus":
            self.say(f"专注 {dur // 60} 分钟开始！戴上眼镜陪你~")
            self.behavior_engine.behavior = "sit"
        else:
            self.say(f"休息 {dur // 60} 分钟~")
        self.last_interact = now
        self.sound.play("pat_happy")

    def _toggle_pomodoro_pause(self) -> None:
        if self.pomodoro_mode is None:
            return
        now = time.time()
        if not self.pomodoro_paused:
            self.pomodoro_remaining = max(0.0, self.pomodoro_end_at - now)
            self.pomodoro_paused = True
            self.say("番茄钟已暂停")
        else:
            self.pomodoro_end_at = now + self.pomodoro_remaining
            self.pomodoro_paused = False
            self.say("继续专注！" if self.pomodoro_mode == "focus" else "继续休息~")
        self.last_interact = now

    def _skip_pomodoro_phase(self) -> None:
        if self.pomodoro_mode is None:
            return
        self.pomodoro_paused = False
        self.pomodoro_remaining = 0.0
        self.pomodoro_end_at = time.time() - 0.1
        self._update_pomodoro()

    def _stop_pomodoro(self) -> None:
        self.pomodoro_mode = None
        self.pomodoro_end_at = 0.0
        self.pomodoro_paused = False
        self.pomodoro_remaining = 0.0
        self.say("番茄钟停止")

    def _update_pomodoro(self) -> None:
        if self.pomodoro_mode is None or self.pomodoro_paused:
            return
        now = time.time()
        if now < self.pomodoro_end_at:
            return
        if self.pomodoro_mode == "focus":
            break_dur = self._pomodoro_duration("break")
            self.pomodoro_mode = "break"
            self.pomodoro_end_at = now + break_dur
            self.pomodoro_cycles += 1
            self.stats["pomodoro_cycles"] = self.pomodoro_cycles
            write_stats(self.stats)
            self._trigger_squish()
            self._spawn_sparkles(WIN_W // 2, WIN_H // 2 - 20, count=8)
            self.say(f"专注完成！第{self.pomodoro_cycles}个，休息{break_dur // 60}分钟~")
            self._check_achievements(save=True)
            self.sound.play("pat_happy")
            for _ in range(3):
                self._spawn_heart(WIN_W // 2 + random.randint(-30, 30), WIN_H // 2)
            self.phys_state = "ground"
        else:
            focus_dur = self._pomodoro_duration("focus")
            self.pomodoro_mode = "focus"
            self.pomodoro_end_at = now + focus_dur
            self.say("休息结束，继续加油！")
            self.behavior_engine.behavior = "sit"
        self.last_interact = now

    # ---- 抚摸（含 Q 弹解压连击反馈）----
    def _pat(self, zone: str = "head") -> None:
        now = time.time()
        self._trigger_squish()

        if now - self._last_pat_at <= COMBO_WINDOW:
            self.pat_combo += 1
        else:
            self.pat_combo = 1
        self._last_pat_at = now
        if self.pat_combo > int(self.stats.get("max_combo", 0)):
            self.stats["max_combo"] = self.pat_combo

        self.pat_times = [t for t in self.pat_times if now - t < PAT_ANNOY_WINDOW]
        self.pat_times.append(now)

        self.stats["total_pats"] = int(self.stats.get("total_pats", 0)) + 1
        self.stats["last_seen"] = now

        if len(self.pat_times) >= PAT_ANNOY_COUNT:
            self._set_mood("annoyed")
            self.pat_times = []
            self._add_affection(-1, save=False)
        elif len(self.pat_times) >= 3 and self.mood != "annoyed":
            self._set_mood("happy")
            self._add_affection(2, save=False)
        else:
            self._add_affection(1, save=False)

        write_stats(self.stats)
        ach_unlocked = self._check_achievements(save=True)

        if self.mood == "annoyed":
            sound_key = "pat_annoyed"
        elif self.mood == "happy":
            sound_key = "pat_happy"
        else:
            sound_key = "pat_normal"
        self.sound.play(sound_key)

        cat_cx = WIN_W // 2
        cat_cy = WIN_H // 2 - 30
        num_hearts = 2 if self.mood == "happy" else 1
        for _ in range(num_hearts):
            self._spawn_heart(cat_cx + random.randint(-20, 20), cat_cy)

        if self.pat_combo >= 3:
            self._spawn_sparkles(cat_cx, cat_cy, count=min(8, self.pat_combo))

        n = self.stats["total_pats"]
        if self.pat_combo in (5, 10, 20):
            if not ach_unlocked:
                self.say(f"解压连击 x{self.pat_combo}！Q弹！")
            return
        if n and n % 25 == 0:
            if not ach_unlocked:
                self.say(f"都被摸 {n} 次了")
            return
        if zone == "tail":
            self._set_mood("annoyed")
            self.sound.play("pat_annoyed")
            self.say(random.choice(QUIPS["pat_tail"]))
            return
        if zone == "belly":
            self.behavior_engine.behavior = "paw_swipe"
            self.behavior_engine.behavior_end = now + 0.9
            self.say(random.choice(QUIPS["pat_belly"]))
            if bool(self.prefs.get("mischief", True)) and not bool(self.prefs.get("dnd", False)) and random.random() < 0.45:
                nudge_cursor(random.choice((-1, 1)) * random.randint(28, 52), random.randint(-22, 22))
            return
        if zone == "head" and self.mood == "happy":
            if not ach_unlocked:
                self.say(random.choice(QUIPS["pat_head"]))
            return
        if not ach_unlocked:
            self.say(self._pick_quip("pat"))

    # ---- 退出清理 ----
    def _quit_app(self) -> None:
        panel = getattr(self, "settings_panel", None)
        if panel is not None:
            try:
                panel.close()
            except Exception:
                pass
        hk = getattr(self, "hotkey_manager", None)
        if hk is not None:
            try:
                hk.dispose()
            except Exception:
                pass
            self.hotkey_manager = None
        tray = getattr(self, "tray_icon", None)
        if tray is not None:
            try:
                tray.dispose()
            except Exception:
                pass
            self.tray_icon = None
        for toy_attr in ("laser_dot", "mouse", "wand_sprite", "yarn_ball"):
            toy = getattr(self, toy_attr, None)
            if toy is not None:
                try:
                    toy.destroy()
                except Exception:
                    pass
                setattr(self, toy_attr, None)
        for p in self.paw_prints:
            try:
                p.destroy()
            except Exception:
                pass
        self.paw_prints.clear()
        if self.renderer is not None:
            try:
                self.renderer.dispose()
            except Exception:
                pass
            self.renderer = None
        if self._instance_lock is not None:
            self._instance_lock.release()
        try:
            self.root.destroy()
        except Exception:
            pass
