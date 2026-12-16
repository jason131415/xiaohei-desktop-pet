"""独立轻量「设置与控制面板」窗口（原生 tkinter，无需反复右键）。"""
from __future__ import annotations

import os
import tkinter as tk
from typing import TYPE_CHECKING, Optional

from .behavior import affection_level, affection_level_name
from .config import ACCESSORIES, APP_ICON, AUTOPLAY_LEVEL_CHOICES, PET_SCALE_CHOICES
from .win32_platform import IS_WINDOWS, get_autostart_enabled, set_autostart_enabled

if TYPE_CHECKING:
    from .app import PetApp


class SettingsPanel:
    """分组卡片式设置与快捷互动面板，支持实时修改偏好、猫体缩放、番茄钟与开机自启。"""

    def __init__(self, app: "PetApp") -> None:
        self.app = app
        self.win: Optional[tk.Toplevel] = None
        self._vars: dict[str, tk.Variable] = {}
        self._stats_label: Optional[tk.Label] = None
        self._aff_label: Optional[tk.Label] = None
        self._pomo_label: Optional[tk.Label] = None
        self._acc_buttons: dict[str, tk.Button] = {}

    def open(self) -> None:
        if self.win is not None:
            try:
                if self.win.winfo_exists():
                    self.refresh()
                    self.win.deiconify()
                    self.win.lift()
                    self.win.focus_force()
                    return
            except Exception:
                self.win = None
        self._build()

    def close(self) -> None:
        if self.win is not None:
            try:
                self.win.destroy()
            except Exception:
                pass
            self.win = None

    def _build(self) -> None:
        bg = "#F5F6F8"
        card_bg = "#FFFFFF"
        fg = "#22242A"
        muted = "#666B76"
        accent = "#3B82F6"
        font_family = "Microsoft YaHei UI" if IS_WINDOWS else "Sans"

        win = tk.Toplevel(self.app.root)
        win.title("小黑桌面宠物 · 控制面板")
        if IS_WINDOWS and os.path.isfile(APP_ICON):
            try:
                win.iconbitmap(APP_ICON)
            except Exception:
                pass
        win.configure(bg=bg)
        win.attributes("-topmost", True)
        win.resizable(False, False)
        win.protocol("WM_DELETE_WINDOW", self.close)
        self.win = win

        outer = tk.Frame(win, bg=bg, padx=14, pady=12)
        outer.pack(fill="both", expand=True)

        def make_card(title: str) -> tk.Frame:
            box = tk.Frame(outer, bg=card_bg, highlightbackground="#E4E7EE", highlightthickness=1, padx=12, pady=9)
            box.pack(fill="x", pady=(0, 9))
            tk.Label(box, text=title, bg=card_bg, fg=fg, font=(font_family, 10, "bold")).pack(anchor="w", pady=(0, 6))
            return box

        # 1. 成长档案
        c_stats = make_card("🐱 成长档案")
        self._aff_label = tk.Label(c_stats, text="", bg=card_bg, fg=accent, font=(font_family, 9, "bold"))
        self._aff_label.pack(anchor="w")
        self._stats_label = tk.Label(c_stats, text="", bg=card_bg, fg=muted, font=(font_family, 9), justify="left")
        self._stats_label.pack(anchor="w", pady=(2, 0))

        # 2. 快捷互动 & 喂食
        c_play = make_card("🎮 快捷互动与喂食")
        row1 = tk.Frame(c_play, bg=card_bg)
        row1.pack(fill="x", pady=(0, 5))
        for text, cmd in (
            ("逗猫棒", self.app._toggle_wand),
            ("毛线球", self.app._toggle_yarn),
            ("换球色", self.app._cycle_yarn_color),
            ("激光笔", self.app._toggle_laser),
            ("放老鼠", self.app._toggle_mouse),
        ):
            tk.Button(
                row1, text=text, command=cmd, bg="#EEF2FF", fg=fg, relief="flat",
                padx=8, pady=3, font=(font_family, 9), cursor="hand2"
            ).pack(side="left", padx=(0, 5))

        row2 = tk.Frame(c_play, bg=card_bg)
        row2.pack(fill="x", pady=(0, 5))
        for text, cmd in (
            ("🕺 搞笑跳舞", self.app._toggle_dance),
            ("🎣 桌面钓鱼", self.app._toggle_fishing),
            ("快递纸箱", self.app._toggle_box),
            ("边缘偷看", self.app._toggle_edge_peek),
            ("窗口栖息", self.app._perch_on_foreground),
            ("立刻皮一下", self.app._nudge_user_cursor),
        ):
            tk.Button(
                row2, text=text, command=cmd, bg="#F3F4F6", fg=fg, relief="flat",
                padx=8, pady=3, font=(font_family, 9), cursor="hand2"
            ).pack(side="left", padx=(0, 5))

        row3 = tk.Frame(c_play, bg=card_bg)
        row3.pack(fill="x")
        tk.Label(row3, text="喂食：", bg=card_bg, fg=muted, font=(font_family, 9)).pack(side="left")
        for text, snack in (("🐟 小鱼干", "fish"), ("🍡 猫条", "treat"), ("🌿 猫薄荷", "catnip")):
            tk.Button(
                row3, text=text, command=lambda s=snack: self.app._feed_snack(s),
                bg="#FEF3C7", fg=fg, relief="flat", padx=8, pady=3, font=(font_family, 9), cursor="hand2"
            ).pack(side="left", padx=(0, 6))

        # 3. 番茄钟
        c_pomo = make_card("🍅 番茄钟")
        self._pomo_label = tk.Label(c_pomo, text="", bg=card_bg, fg=muted, font=(font_family, 9))
        self._pomo_label.pack(anchor="w", pady=(0, 5))

        p_dur = tk.Frame(c_pomo, bg=card_bg)
        p_dur.pack(fill="x", pady=(0, 5))
        tk.Label(p_dur, text="专注时长：", bg=card_bg, fg=muted, font=(font_family, 9)).pack(side="left")
        for mins in (15, 25, 45):
            tk.Button(
                p_dur, text=f"{mins}分", command=lambda m=mins: self._set_pomo_minutes("pomodoro_focus_min", m),
                bg="#F3F4F6", fg=fg, relief="flat", padx=7, pady=2, font=(font_family, 9), cursor="hand2"
            ).pack(side="left", padx=(0, 4))
        tk.Label(p_dur, text="  休息：", bg=card_bg, fg=muted, font=(font_family, 9)).pack(side="left")
        for mins in (5, 10):
            tk.Button(
                p_dur, text=f"{mins}分", command=lambda m=mins: self._set_pomo_minutes("pomodoro_break_min", m),
                bg="#F3F4F6", fg=fg, relief="flat", padx=7, pady=2, font=(font_family, 9), cursor="hand2"
            ).pack(side="left", padx=(0, 4))

        p_act = tk.Frame(c_pomo, bg=card_bg)
        p_act.pack(fill="x")
        for text, cmd in (
            ("开始专注", lambda: self.app._start_pomodoro("focus")),
            ("开始休息", lambda: self.app._start_pomodoro("break")),
            ("暂停/继续", self.app._toggle_pomodoro_pause),
            ("跳过阶段", self.app._skip_pomodoro_phase),
            ("停止", self.app._stop_pomodoro),
        ):
            tk.Button(
                p_act, text=text, command=lambda c=cmd: (c(), self.refresh()),
                bg="#ECFDF5" if "专注" in text else "#F3F4F6", fg=fg, relief="flat",
                padx=7, pady=3, font=(font_family, 9), cursor="hand2"
            ).pack(side="left", padx=(0, 5))


        # 3.5 头饰换装（好感度解锁）
        c_acc = make_card("🎀 头饰换装（好感度解锁）")
        acc_grid = tk.Frame(c_acc, bg=card_bg)
        acc_grid.pack(fill="x")
        self._acc_buttons = {}
        for idx, (key, label, req) in enumerate(ACCESSORIES):
            btn = tk.Button(
                acc_grid,
                text=label,
                command=lambda k=key: (self.app._equip_accessory(k), self.refresh()),
                bg="#F3F4F6", fg=fg, relief="flat", padx=7, pady=3,
                font=(font_family, 9), cursor="hand2",
            )
            btn.grid(row=idx // 3, column=idx % 3, sticky="ew", padx=(0, 5), pady=(0, 4))
            self._acc_buttons[key] = btn

        # 4. 外观与开关设置
        c_cfg = make_card("⚙ 外观与行为设置")
        size_row = tk.Frame(c_cfg, bg=card_bg)
        size_row.pack(fill="x", pady=(0, 6))
        tk.Label(size_row, text="猫体大小：", bg=card_bg, fg=muted, font=(font_family, 9)).pack(side="left")
        scale_var = tk.DoubleVar(value=float(self.app.prefs.get("pet_scale", 1.0)))
        self._vars["pet_scale"] = scale_var
        for label, val in PET_SCALE_CHOICES:
            tk.Radiobutton(
                size_row, text=label, value=val, variable=scale_var,
                command=lambda v=val: self.app._set_pet_scale(v),
                bg=card_bg, fg=fg, activebackground=card_bg, font=(font_family, 9)
            ).pack(side="left", padx=(0, 8))


        auto_row = tk.Frame(c_cfg, bg=card_bg)
        auto_row.pack(fill="x", pady=(0, 6))
        tk.Label(auto_row, text="自主玩耍：", bg=card_bg, fg=muted, font=(font_family, 9)).pack(side="left")
        ap_var = tk.StringVar(value=str(self.app.prefs.get("autoplay_level", "normal")))
        self._vars["autoplay_level"] = ap_var
        for label, val in AUTOPLAY_LEVEL_CHOICES:
            tk.Radiobutton(
                auto_row, text=label, value=val, variable=ap_var,
                command=lambda v=val: self.app._set_autoplay_level(v),
                bg=card_bg, fg=fg, activebackground=card_bg, font=(font_family, 9)
            ).pack(side="left", padx=(0, 6))

        toggles = (
            ("sound", "开启音效"),
            ("dnd", "勿扰模式"),
            ("mischief", "调皮整活"),
            ("mouse_auto_respawn", "抓完老鼠自动续放"),
            ("show_strip", "显示底部状态带"),
            ("show_step_text", "显示步骤文字"),
            ("show_progress_bar", "显示进度条"),
            ("compact", "底带紧凑模式"),
        )
        grid = tk.Frame(c_cfg, bg=card_bg)
        grid.pack(fill="x")
        for idx, (key, label) in enumerate(toggles):
            var = tk.BooleanVar(value=bool(self.app.prefs.get(key, False)))
            self._vars[key] = var
            cb = tk.Checkbutton(
                grid, text=label, variable=var,
                command=lambda k=key, v=var: self.app._set_pref_value(k, bool(v.get())),
                bg=card_bg, fg=fg, activebackground=card_bg, font=(font_family, 9), anchor="w"
            )
            cb.grid(row=idx // 2, column=idx % 2, sticky="w", padx=(0, 14), pady=1)

        # 开机自启（Windows 生效）
        auto_var = tk.BooleanVar(value=get_autostart_enabled())
        self._vars["autostart"] = auto_var
        auto_cb = tk.Checkbutton(
            c_cfg,
            text="开机自动启动小黑（Windows）",
            variable=auto_var,
            command=lambda: self._on_toggle_autostart(auto_var),
            bg=card_bg, fg=fg, activebackground=card_bg, font=(font_family, 9), anchor="w",
            state="normal" if IS_WINDOWS else "disabled",
        )
        auto_cb.pack(anchor="w", pady=(4, 0))

        # 底部操作行
        footer = tk.Frame(outer, bg=bg)
        footer.pack(fill="x")
        tk.Button(
            footer, text="重置位置", command=self.app._reset_position,
            bg="#E5E7EB", fg=fg, relief="flat", padx=10, pady=4, font=(font_family, 9)
        ).pack(side="left")
        tk.Button(
            footer, text="叫醒小黑", command=self.app._wake_up,
            bg="#E5E7EB", fg=fg, relief="flat", padx=10, pady=4, font=(font_family, 9)
        ).pack(side="left", padx=(6, 0))
        tk.Button(
            footer, text="关闭面板", command=self.close,
            bg=accent, fg="#FFFFFF", relief="flat", padx=12, pady=4, font=(font_family, 9)
        ).pack(side="right")

        self.refresh()

    def _set_pomo_minutes(self, key: str, mins: int) -> None:
        self.app._set_pref_value(key, int(mins))
        self.refresh()

    def _on_toggle_autostart(self, var: tk.BooleanVar) -> None:
        ok = set_autostart_enabled(bool(var.get()))
        var.set(ok)
        self.app.say("已开启开机自启！" if ok else "已关闭开机自启")

    def refresh(self) -> None:
        if self.win is None:
            return
        try:
            if not self.win.winfo_exists():
                return
        except Exception:
            return

        aff = self.app.affection
        lvl = affection_level(aff)
        lvl_name = affection_level_name(aff)
        if self._aff_label is not None:
            self._aff_label.configure(text=f"好感度：{aff}（Lv.{lvl} {lvl_name}）")
        if self._stats_label is not None:
            st = self.app.stats
            self._stats_label.configure(
                text=(
                    f"抓鼠 {int(st.get('mice_caught', 0))} 只 · 钓鱼 {int(st.get('fish_caught', 0))} 条 · 逗猫 {int(st.get('wand_catches', 0))} 次 · "
                    f"传球最高 {int(st.get('yarn_rally_max', 0))} 连击 · 激光 {int(st.get('laser_catches', 0))} 次\n"
                    f"摸头最高 {int(st.get('max_combo', 0))} 连击 · 完成番茄钟 {int(st.get('pomodoro_cycles', 0))} 个"
                )
            )
        if self._pomo_label is not None:
            f_min = int(self.app.prefs.get("pomodoro_focus_min", 25))
            b_min = int(self.app.prefs.get("pomodoro_break_min", 5))
            mode = self.app.pomodoro_mode
            if mode is None:
                status = "未运行"
            elif self.app.pomodoro_paused:
                status = f"{'专注' if mode == 'focus' else '休息'}已暂停"
            else:
                status = f"{'专注中' if mode == 'focus' else '休息中'}"
            self._pomo_label.configure(text=f"当前状态：{status}（设定 {f_min}分专注 / {b_min}分休息）")


        cur_acc = str(self.app.prefs.get("accessory", "none"))
        for key, label, req in ACCESSORIES:
            btn = self._acc_buttons.get(key)
            if btn is None:
                continue
            unlocked = (self.app.affection >= req)
            if not unlocked:
                btn.configure(text=f"🔒 {label} ({req})", bg="#F3F4F6", fg="#9CA3AF")
            elif cur_acc == key:
                btn.configure(text=f"✓ {label}", bg="#DBEAFE", fg="#1D4ED8")
            else:
                btn.configure(text=label, bg="#F3F4F6", fg="#22242A")

        for k, var in self._vars.items():
            if k == "autostart":
                continue
            if k in self.app.prefs:
                try:
                    var.set(self.app.prefs[k])
                except Exception:
                    pass
