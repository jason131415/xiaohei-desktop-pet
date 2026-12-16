"""v5 无缝 5 姿态 + 4 帧真实奔跑步态引擎（CatRig）：
- 零颈部割裂：坐姿使用完整未切割整体图 + 眼眶内动态瞳孔追踪 + 自然 4 阶段半眯眨眼 + 6 段柔韧波浪尾
- 4 帧真实四脚奔跑循环（腾空伸展 -> 前爪落地 -> 收腹团身 -> 后腿蹬地起跳）
- 拎颈悬空垂爪（以后颈为支点随拖拽速度做物理钟摆摆荡）
- 团身趴睡（深呼吸起伏）与弓背伸大懒腰
"""
from __future__ import annotations

import json
import math
import os
import random
from typing import Optional

from PIL import Image, ImageDraw

from .config import CAT_SIZE, RIG_DIR


def _lerp(a: float, b: float, k: float) -> float:
    return a + (b - a) * max(0.0, min(1.0, k))


def _clamp(v: float, lo: float, hi: float) -> float:
    return lo if v < lo else (hi if v > hi else v)


class CatRig:
    """将无缝坐姿图层与 4 套真实独立多姿态（含 4 帧奔跑步态）按实时物理与表情参数合成为精灵帧。"""

    def __init__(self, size: int = CAT_SIZE) -> None:
        self.size = size
        self.available = False

        # 无缝坐姿与尾巴层
        self.sit_whole: Optional[Image.Image] = None
        self.sit_blink: Optional[Image.Image] = None
        self.sit_yawn: Optional[Image.Image] = None
        self.tail: Optional[Image.Image] = None
        self.tail_bbox = (int(size * 0.64), int(size * 0.69), int(size * 0.79), int(size * 0.85))
        self.eyes: list[dict] = []

        # 独立多姿态原画
        self.run_frames: list[Image.Image] = []
        self.pose_sleep: Optional[Image.Image] = None
        self.pose_dangle: Optional[Image.Image] = None
        self.pose_stretch: Optional[Image.Image] = None
        self.dance_frames: list[Image.Image] = []
        self.pose_fish_wait: Optional[Image.Image] = None
        self.pose_fish_pull: Optional[Image.Image] = None

        # 实时动力学状态
        self.gaze_x = 0.0
        self.gaze_y = 0.0
        self.head_tilt = 0.0
        self.tail_phase = 0.0
        self.tail_amp = 1.0
        self.tail_angle = 0.0
        self.dangle_angle = 0.0
        self.run_cycle = 0.0
        self.dance_cycle = 0.0

        # 姿态权重（用于平滑状态判断与测试）
        self.dangle_blend = 0.0
        self.run_blend = 0.0
        self.sleep_blend = 0.0
        self.stretch_blend = 0.0
        self.dance_blend = 0.0
        self.fishing_phase: Optional[str] = None

        # 自然随机 4 阶段眨眼状态机
        self.blink_amount = 0.0
        self._blink_timer = 0.0
        self._blink_active = False
        self._blink_duration = 0.22
        self._next_blink_in = random.uniform(2.2, 4.8)
        self._double_blink_queued = False

        self._load()

    def _load_scaled(self, name: str) -> Optional[Image.Image]:
        p = os.path.join(RIG_DIR, name)
        if not os.path.isfile(p):
            return None
        im = Image.open(p).convert("RGBA")
        if im.size != (self.size, self.size):
            im = im.resize((self.size, self.size), Image.LANCZOS)
        return im

    def _load(self) -> None:
        meta_path = os.path.join(RIG_DIR, "rig_meta.json")
        if not os.path.isfile(meta_path):
            return
        try:
            with open(meta_path, "r", encoding="utf-8") as f:
                meta = json.load(f)
            orig_w = float(meta.get("canvas_size", [320, 320])[0])
            scale = self.size / max(1.0, orig_w)

            self.sit_whole = self._load_scaled("sit_whole.png")
            self.tail = self._load_scaled("tail.png")
            if self.sit_whole is None or self.tail is None:
                return

            self.sit_blink = self._load_scaled("sit_blink.png") or self.sit_whole
            self.sit_yawn = self._load_scaled("sit_yawn.png") or self.sit_whole

            self.run_frames = []
            for i in range(4):
                rf = self._load_scaled(f"pose_run_{i}.png")
                if rf is not None:
                    self.run_frames.append(rf)
            if not self.run_frames:
                rf0 = self._load_scaled("pose_run.png")
                if rf0 is not None:
                    self.run_frames.append(rf0)

            self.pose_sleep = self._load_scaled("pose_sleep.png")
            self.pose_dangle = self._load_scaled("pose_dangle.png")
            self.pose_stretch = self._load_scaled("pose_stretch.png")
            self.dance_frames = []
            for i in range(4):
                df = self._load_scaled(f"pose_dance_{i}.png")
                if df is not None:
                    self.dance_frames.append(df)
            self.pose_fish_wait = self._load_scaled("pose_fish_wait.png")
            self.pose_fish_pull = self._load_scaled("pose_fish_pull.png")

            t_box = self.tail.getbbox()
            if t_box:
                self.tail_bbox = t_box

            self.eyes = []
            for e in meta.get("eyes", []):
                self.eyes.append({
                    "cx": e["cx"] * scale,
                    "cy": e["cy"] * scale,
                    "rx": e["rx"] * scale,
                    "ry": e["ry"] * scale,
                })
            self.available = True
        except Exception:
            self.available = False

    def _step_blink(self, dt: float, state: str, mood: str) -> None:
        if state == "sleeping":
            self.blink_amount = _lerp(self.blink_amount, 1.0, min(1.0, dt * 10.0))
            return
        if self._blink_active:
            self._blink_timer += dt
            p = self._blink_timer / max(0.05, self._blink_duration)
            if p >= 1.0:
                self._blink_active = False
                self._blink_timer = 0.0
                self.blink_amount = 0.0
                if self._double_blink_queued:
                    self._double_blink_queued = False
                    self._next_blink_in = 0.14
                else:
                    self._next_blink_in = random.uniform(2.6, 5.8)
            elif p < 0.38:
                self.blink_amount = p / 0.38
            elif p < 0.58:
                self.blink_amount = 1.0
            else:
                self.blink_amount = max(0.0, 1.0 - (p - 0.58) / 0.42)
        else:
            self._next_blink_in -= dt
            target_droop = 0.26 if mood == "sleepy" else 0.0
            self.blink_amount = _lerp(self.blink_amount, target_droop, min(1.0, dt * 8.0))
            if self._next_blink_in <= 0.0:
                self._blink_active = True
                self._blink_timer = 0.0
                self._blink_duration = random.uniform(0.19, 0.26)
                self._double_blink_queued = random.random() < 0.24

    def step(
        self,
        dt: float,
        t: float,
        target_gaze_x: float,
        target_gaze_y: float,
        mood: str = "normal",
        state: str = "idle",
        phys_state: str = "ground",
        chasing: bool = False,
        pounce_state: str = "idle",
        drag_vx: float = 0.0,
        ear_twitch_side: int = 0,
        stretch: bool = False,
        dancing: bool = False,
        fishing_phase: Optional[str] = None,
    ) -> None:
        del ear_twitch_side  # 保留参数兼容旧调用方
        k_fast = min(1.0, dt * 14.0)
        k_med = min(1.0, dt * 9.0)
        k_pose = min(1.0, dt * 10.0)

        is_dangle = phys_state in ("dragged", "falling")
        is_running = chasing or pounce_state == "pouncing"
        is_sleeping = state == "sleeping" and not is_dangle

        self.dangle_blend = _lerp(self.dangle_blend, 1.0 if is_dangle else 0.0, k_pose)
        self.run_blend = _lerp(self.run_blend, 1.0 if is_running else 0.0, k_pose)
        self.sleep_blend = _lerp(self.sleep_blend, 1.0 if is_sleeping else 0.0, k_pose)
        self.stretch_blend = _lerp(self.stretch_blend, 1.0 if stretch else 0.0, k_pose)
        self.dance_blend = _lerp(self.dance_blend, 1.0 if (dancing and not is_dangle) else 0.0, min(1.0, dt * 16.0))
        self.fishing_phase = fishing_phase if not is_dangle else None
        if dancing and self.dance_frames:
            self.dance_cycle = (self.dance_cycle + dt * 5.2) % 8.0

        # 奔跑 4 帧步态循环推进（~10.5 FPS 步频，四腿交替蹬地与收腹）
        if is_running and self.run_frames:
            stride_fps = 12.0 if pounce_state == "pouncing" else 10.0
            self.run_cycle = (self.run_cycle + dt * stride_fps) % len(self.run_frames)

        # 拎颈悬空钟摆倾角
        if phys_state == "dragged":
            target_ang = _clamp(-drag_vx * 0.024, -24.0, 24.0)
        else:
            target_ang = 0.0
        self.dangle_angle = _lerp(self.dangle_angle, target_ang, k_med)
        self.head_tilt = self.dangle_angle if is_dangle else _lerp(
            self.head_tilt, -_clamp(target_gaze_x, -1.0, 1.0) * 3.0, k_med
        )

        # 视线追踪
        gx = _clamp(target_gaze_x, -1.0, 1.0)
        gy = _clamp(target_gaze_y, -1.0, 1.0)
        self.gaze_x = _lerp(self.gaze_x, gx, k_fast)
        self.gaze_y = _lerp(self.gaze_y, gy, k_fast)

        # 坐姿柔韧波浪尾
        tail_freq = 6.8 if mood == "happy" else (9.0 if mood == "annoyed" else 3.0)
        target_amp = 1.35 if mood in ("happy", "annoyed") else 1.0
        self.tail_phase += dt * tail_freq
        self.tail_amp = _lerp(self.tail_amp, target_amp, k_med)
        self.tail_angle = math.sin(self.tail_phase) * 10.0 * self.tail_amp

        self._step_blink(dt, state, mood)

    def _warp_tail_mesh(self) -> Image.Image:
        assert self.tail is not None
        s = self.size
        x0, y0, x1, y1 = self.tail_bbox
        rx0 = max(0, x0 - 2)
        rx1 = min(s, x1 + 12)
        ry0 = max(0, y0 - 22)
        ry1 = min(s, y1 + 22)

        segs = 6
        seg_w = (rx1 - rx0) / float(segs)
        tail_w = max(1.0, float(x1 - x0))
        mesh = []
        for i in range(segs):
            bx0 = int(round(rx0 + i * seg_w))
            bx1 = int(round(rx0 + (i + 1) * seg_w))
            if bx1 <= bx0:
                continue
            u0 = _clamp((bx0 - x0) / tail_w, 0.0, 1.0)
            u1 = _clamp((bx1 - x0) / tail_w, 0.0, 1.0)
            dy0 = math.sin(self.tail_phase - u0 * 2.3) * (8.5 * self.tail_amp) * (u0 ** 1.45)
            dy1 = math.sin(self.tail_phase - u1 * 2.3) * (8.5 * self.tail_amp) * (u1 ** 1.45)
            src_quad = (
                bx0, ry0 - dy0,
                bx0, ry1 - dy0,
                bx1, ry1 - dy1,
                bx1, ry0 - dy1,
            )
            mesh.append(((bx0, ry0, bx1, ry1), src_quad))
        return self.tail.transform((s, s), Image.MESH, mesh, resample=Image.BILINEAR)

    def _draw_sit_eyes(self, base_img: Image.Image) -> Image.Image:
        """在未切割坐姿整图的眼眶内绘制动态追踪瞳孔与严格裁剪的半眯眼睑。"""
        out = base_img.copy()
        d = ImageDraw.Draw(out)
        for eye in self.eyes:
            cx, cy = eye["cx"], eye["cy"]
            rx, ry = eye["rx"], eye["ry"]
            px = cx + self.gaze_x * (rx * 0.36)
            py = cy + self.gaze_y * (ry * 0.30)
            pr_x = max(2.2, rx * 0.44)
            pr_y = max(2.8, ry * 0.54)

            d.ellipse([px - pr_x, py - pr_y, px + pr_x, py + pr_y], fill=(22, 18, 20, 255))
            hx = px - pr_x * 0.40
            hy = py - pr_y * 0.40
            hr = max(1.2, pr_x * 0.36)
            d.ellipse([hx - hr, hy - hr, hx + hr, hy + hr], fill=(255, 255, 255, 245))
            hx2 = px + pr_x * 0.30
            hy2 = py + pr_y * 0.30
            hr2 = max(0.8, pr_x * 0.17)
            d.ellipse([hx2 - hr2, hy2 - hr2, hx2 + hr2, hy2 + hr2], fill=(255, 248, 220, 185))

            if self.blink_amount > 0.08:
                lid_frac = _clamp(self.blink_amount, 0.0, 0.92)
                lid_y = (cy - ry) + (2.0 * ry) * lid_frac
                eye_mask = Image.new("L", out.size, 0)
                ImageDraw.Draw(eye_mask).ellipse(
                    [cx - rx - 0.5, cy - ry - 0.5, cx + rx + 0.5, cy + ry + 0.5], fill=255
                )
                lid_layer = Image.new("RGBA", out.size, (0, 0, 0, 0))
                ld = ImageDraw.Draw(lid_layer)
                ld.rectangle([cx - rx - 2.0, cy - ry - 2.0, cx + rx + 2.0, lid_y], fill=(64, 62, 68, 255))
                ld.arc(
                    [cx - rx - 1.0, lid_y - ry * 0.45, cx + rx + 1.0, lid_y + ry * 0.45],
                    start=10, end=170, fill=(28, 26, 30, 255), width=2,
                )
                out.paste(lid_layer, (0, 0), Image.composite(eye_mask, Image.new("L", out.size, 0), lid_layer.split()[3]))
                d = ImageDraw.Draw(out)
        return out

    def _apply_grounded_breath(self, img: Image.Image, sx: float, sy: float) -> Image.Image:
        s = self.size
        nw = max(20, int(round(s * sx)))
        nh = max(20, int(round(s * sy)))
        if nw == s and nh == s:
            return img
        resized = img.resize((nw, nh), Image.BILINEAR)
        out = Image.new("RGBA", (s, s), (0, 0, 0, 0))
        foot_y = int(round(s * 0.89))
        ox = (s - nw) // 2
        oy = int(round(foot_y - foot_y * (nh / float(s))))
        out.alpha_composite(resized, (ox, oy))
        return out

    def render(
        self,
        t: float,
        expression: str = "normal",
        state: str = "idle",
        stretch: bool = False,
    ) -> Image.Image:
        s = self.size
        if not self.available or self.sit_whole is None or self.tail is None:
            return Image.new("RGBA", (s, s), (0, 0, 0, 0))

        # 1. 拎颈悬空垂爪姿态（以后颈处为支点做钟摆摆荡）
        if self.dangle_blend >= 0.45 and self.pose_dangle is not None:
            if abs(self.dangle_angle) > 0.4:
                return self.pose_dangle.rotate(
                    -self.dangle_angle,
                    resample=Image.BICUBIC,
                    center=(s * 0.5, s * 0.18),
                    expand=False,
                )
            return self.pose_dangle

        # 1.5 搞笑跳舞循环（左右扭摆 -> 骚气深蹲 -> 迪斯科指天 -> 开心大字跳）
        if self.dance_blend >= 0.45 and self.dance_frames:
            choreo = (0, 1, 2, 1, 0, 3, 2, 3)
            step_idx = int(self.dance_cycle) % len(choreo)
            frame_i = choreo[step_idx] % len(self.dance_frames)
            base_im = self.dance_frames[frame_i]
            # 交替节拍偶尔左右镜像，让搞笑舞步更有魔性
            if step_idx in (4, 6):
                base_im = base_im.transpose(Image.FLIP_LEFT_RIGHT)
            beat = abs(math.sin(t * 9.5))
            return self._apply_grounded_breath(base_im, 1.0 + beat * 0.055, 1.0 - beat * 0.05)

        # 1.6 持竿钓鱼姿态（等鱼微呼吸 / 咬钩抖动 / 提竿用力后仰）
        if self.fishing_phase is not None and self.pose_fish_wait is not None:
            if self.fishing_phase == "pull" and self.pose_fish_pull is not None:
                tug = math.sin(t * 28.0) * 0.03
                return self._apply_grounded_breath(self.pose_fish_pull, 1.0 + tug, 1.0 - tug)
            phase = t * (6.0 if self.fishing_phase == "bite" else 2.2)
            breath = math.sin(phase)
            amp = 0.028 if self.fishing_phase == "bite" else 0.016
            return self._apply_grounded_breath(self.pose_fish_wait, 1.0 + breath * amp, 1.0 - breath * amp)

        # 2. 4 帧真实四脚奔跑循环
        if self.run_blend >= 0.45 and self.run_frames:
            idx = int(self.run_cycle) % len(self.run_frames)
            return self.run_frames[idx]

        # 3. 团身趴睡姿态（柔和深呼吸起伏）
        if (state == "sleeping" or self.sleep_blend >= 0.5) and self.pose_sleep is not None:
            phase = t * 1.45
            breath = math.sin(phase) + 0.22 * math.sin(2.0 * phase)
            return self._apply_grounded_breath(self.pose_sleep, 1.0 + breath * 0.025, 1.0 - breath * 0.032)

        # 4. 弓背伸大懒腰姿态
        if (stretch or self.stretch_blend >= 0.5) and self.pose_stretch is not None:
            arch = math.sin(t * 2.6)
            return self._apply_grounded_breath(self.pose_stretch, 1.0 + arch * 0.025, 1.0 - arch * 0.02)

        # 5. 无缝正坐姿态：臀后柔韧波浪尾 + 完整未切割坐姿 + 眼眶内动态瞳孔与自然眨眼
        canvas = Image.new("RGBA", (s, s), (0, 0, 0, 0))
        canvas.alpha_composite(self._warp_tail_mesh(), (0, 0))

        if expression == "yawn" and self.sit_yawn is not None:
            body_layer = self.sit_yawn
        elif (expression == "blink" or self.blink_amount >= 0.85) and self.sit_blink is not None:
            body_layer = self.sit_blink
        else:
            body_layer = self._draw_sit_eyes(self.sit_whole)

        phase = t * 2.25
        breath = math.sin(phase) + 0.22 * math.sin(2.0 * phase)
        canvas.alpha_composite(body_layer, (0, 0))
        return self._apply_grounded_breath(canvas, 1.0 + breath * 0.018, 1.0 - breath * 0.024)
