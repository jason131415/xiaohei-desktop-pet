"""独立分层玩具窗口：激光点、物理绳摆逗猫棒、全桌面物理毛线球、DPI 感知老鼠与鼠标穿透猫爪印。"""
from __future__ import annotations

import math
import os
import random
import time
import tkinter as tk
from typing import Callable, Optional

from PIL import Image, ImageDraw

from .config import (
    FRAMES_DIR,
    MOUSE_DIRECTION_CHANGE,
    MOUSE_FLEE_DIST,
    MOUSE_FLEE_SPEED,
    MOUSE_HIDE_CHANCE,
    MOUSE_HIDE_DURATION,
    MOUSE_QUIPS,
    MOUSE_ROAM_SPEED,
    BUTTERFLY_SIZE,
    MOUSE_SIZE,
    PAW_PRINT_LIFETIME,
    PAW_PRINT_SIZE,
    WAND_CANVAS_SIZE,
    WAND_ROD_LEN,
    WAND_STRING_LEN,
    WAND_TUG_BREAK_DIST,
    YARN_AIR_DRAG,
    YARN_BALL_SIZE,
    YARN_BOUNCE,
    YARN_CANVAS_SIZE,
    YARN_COLORS,
    YARN_FLOOR_FRICTION,
    YARN_GRAVITY,
    YARN_MAX_SPEED,
    YARN_TAIL_NODES,
)
from .renderer import get_font, pick_cjk_font_path, to_bgra
from .win32_platform import (
    LayeredRenderer,
    destroy_window,
    get_toplevel_hwnd,
    move_topmost_window,
    show_window,
)


class LayeredToyWindow:
    """使用 tk.Toplevel + LayeredRenderer 的独立透明玩具窗口基类。"""

    def __init__(
        self,
        master: tk.Misc,
        size: int,
        x: int = 0,
        y: int = 0,
        click_through: bool = False,
    ) -> None:
        self.master = master
        self.size = size
        self.click_through = click_through
        self.hwnd = 0
        self.renderer: Optional[LayeredRenderer] = None
        self._win: Optional[tk.Toplevel] = None
        self._init_window(x, y)

    def _init_window(self, x: int, y: int) -> None:
        try:
            win = tk.Toplevel(self.master)
            win.overrideredirect(True)
            win.attributes("-topmost", True)
            win.geometry(f"{self.size}x{self.size}+{int(x)}+{int(y)}")
            win.withdraw()
            win.update_idletasks()
            hwnd = get_toplevel_hwnd(int(win.winfo_id()))
            r = LayeredRenderer(hwnd, self.size, self.size, click_through=self.click_through)
            if r.ok:
                self._win = win
                self.hwnd = hwnd
                self.renderer = r
                self._render_initial()
                win.deiconify()
            else:
                r.dispose()
                win.destroy()
        except Exception:
            self.hwnd = 0
            self.renderer = None
            self._win = None

    def _render_initial(self) -> None:
        pass

    def move(self, x: int, y: int) -> None:
        move_topmost_window(self.hwnd, int(x), int(y))

    def set_visible(self, visible: bool) -> None:
        show_window(self.hwnd, visible)

    def destroy(self) -> None:
        try:
            if self.renderer:
                self.renderer.dispose()
        except Exception:
            pass
        try:
            if self._win is not None:
                self._win.destroy()
            elif self.hwnd:
                destroy_window(self.hwnd)
        except Exception:
            pass
        self.hwnd = 0
        self.renderer = None
        self._win = None


class LaserDot(LayeredToyWindow):
    """22x22 红色发光点，支持轻微闪烁与被猫爪压灭效果。"""

    def __init__(self, master: tk.Misc) -> None:
        self._pinned = False
        super().__init__(master, size=22, click_through=True)

    def _draw_dot(self, brightness: float = 1.0) -> None:
        if not self.renderer:
            return
        img = Image.new("RGBA", (self.size, self.size), (0, 0, 0, 0))
        if not self._pinned:
            d = ImageDraw.Draw(img)
            cx, cy = self.size // 2, self.size // 2
            for r in range(9, 2, -1):
                alpha = int(75 * (1 - r / 10) * brightness)
                d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=(255, 20, 20, max(0, min(255, alpha))))
            d.ellipse([cx - 3, cy - 3, cx + 3, cy + 3], fill=(255, 85, 85, 255))
            d.ellipse([cx - 1, cy - 1, cx + 1, cy + 1], fill=(255, 235, 235, 240))
        self.renderer.update(to_bgra(img))

    def _render_initial(self) -> None:
        self._draw_dot(1.0)

    def set_pinned(self, pinned: bool) -> None:
        if pinned != self._pinned:
            self._pinned = pinned
            self._draw_dot(1.0)


class WandSprite(LayeredToyWindow):
    """物理弹簧绳摆羽毛逗猫棒：支持实时甩动惯性、飘落羽毛粒子与拔河绷紧效果。"""

    def __init__(
        self,
        master: tk.Misc,
        dpi_scale: float = 1.0,
        init_x: float = 400.0,
        init_y: float = 300.0,
    ) -> None:
        self.dpi_scale = max(1.0, dpi_scale)
        phys_size = max(180, int(round(WAND_CANVAS_SIZE * self.dpi_scale)))
        self.rod_len = WAND_ROD_LEN * self.dpi_scale
        self.string_len = WAND_STRING_LEN * self.dpi_scale

        self.handle_x = float(init_x)
        self.handle_y = float(init_y)
        self.rod_x = self.handle_x - self.rod_len * 0.72
        self.rod_y = self.handle_y - self.rod_len * 0.68
        self.tip_x = self.rod_x
        self.tip_y = self.rod_y + self.string_len
        self.tip_vx = 0.0
        self.tip_vy = 0.0

        self.cursor_vx = 0.0
        self.cursor_vy = 0.0
        self.cursor_speed = 0.0
        self.tension = 0.0
        self.grabbed = False
        self.feathers: list[dict] = []
        self._win_x = int(self.handle_x - phys_size // 2)
        self._win_y = int(self.handle_y - phys_size // 2)
        self._phase = 0.0

        super().__init__(
            master,
            size=phys_size,
            x=self._win_x,
            y=self._win_y,
            click_through=True,
        )

    @property
    def tip_screen_pos(self) -> tuple[float, float]:
        return self.tip_x, self.tip_y

    def spawn_feather_burst(self, count: int = 6) -> None:
        """在羽毛尾端爆出一小团飘落羽毛粒子（拔河挣脱或猛甩时触发）。"""
        palette = (
            (255, 118, 148),
            (255, 198, 86),
            (116, 214, 194),
            (255, 240, 224),
        )
        now = time.time()
        for _ in range(count):
            if len(self.feathers) >= 18:
                self.feathers.pop(0)
            angle = random.uniform(0, math.pi * 2)
            spd = random.uniform(35, 115) * self.dpi_scale
            self.feathers.append({
                "x": self.tip_x + random.uniform(-8, 8) * self.dpi_scale,
                "y": self.tip_y + random.uniform(-8, 8) * self.dpi_scale,
                "vx": math.cos(angle) * spd,
                "vy": math.sin(angle) * spd - 35.0 * self.dpi_scale,
                "rot": random.uniform(0, 360),
                "vrot": random.uniform(-220, 220),
                "t0": now,
                "life": random.uniform(0.65, 1.1),
                "color": random.choice(palette),
            })

    def step(
        self,
        dt: float,
        cursor_x: float,
        cursor_y: float,
        screen_w: int,
        screen_h: int,
        grabbed_pos: Optional[tuple[float, float]] = None,
    ) -> float:
        """推进一帧弹簧绳摆物理，返回当前绳子张力（0..1+）。"""
        dt = max(1e-3, min(0.05, dt))
        self._phase += dt
        now = time.time()

        # 计算光标瞬时速度（用于甩动倾斜、戏耍判定和掉毛）
        raw_vx = (cursor_x - self.handle_x) / dt
        raw_vy = (cursor_y - self.handle_y) / dt
        self.cursor_vx = self.cursor_vx * 0.55 + raw_vx * 0.45
        self.cursor_vy = self.cursor_vy * 0.55 + raw_vy * 0.45
        self.cursor_speed = math.hypot(self.cursor_vx, self.cursor_vy)

        self.handle_x = float(cursor_x)
        self.handle_y = float(cursor_y)

        # 短杆随横向速度微微倾摆，增强握持手感
        tilt_bias = max(-0.45, min(0.45, -self.cursor_vx / (1400.0 * self.dpi_scale)))
        rod_angle = -math.pi * 0.72 + tilt_bias
        self.rod_x = self.handle_x + math.cos(rod_angle) * self.rod_len
        self.rod_y = self.handle_y + math.sin(rod_angle) * self.rod_len

        if grabbed_pos is not None:
            self.grabbed = True
            gx, gy = grabbed_pos
            # 拔河时羽毛端随拉力轻微抖动
            dx = gx - self.rod_x
            dy = gy - self.rod_y
            dist = math.hypot(dx, dy)
            break_dist = max(1.0, WAND_TUG_BREAK_DIST * self.dpi_scale)
            self.tension = max(0.0, (dist - self.string_len * 0.75) / break_dist)
            jitter = min(4.0, self.tension * 4.5) * self.dpi_scale
            self.tip_x = gx + math.sin(self._phase * 48.0) * jitter
            self.tip_y = gy + math.cos(self._phase * 42.0) * jitter * 0.6
            self.tip_vx = 0.0
            self.tip_vy = 0.0
        else:
            self.grabbed = False
            # 重力 + 弹性绳拉力 + 空气阻尼
            gravity = 1050.0 * self.dpi_scale
            self.tip_vy += gravity * dt

            dx = self.tip_x - self.rod_x
            dy = self.tip_y - self.rod_y
            dist = math.hypot(dx, dy)
            if dist > 1e-3:
                if dist > self.string_len:
                    stretch = dist - self.string_len
                    # 较硬的拉绳弹簧，甩动时产生清晰鞭梢反馈
                    k = 28.0
                    self.tip_vx -= (dx / dist) * stretch * k * dt * 10.0
                    self.tip_vy -= (dy / dist) * stretch * k * dt * 10.0
                    self.tension = min(1.0, stretch / max(1.0, self.string_len * 0.55))
                else:
                    self.tension = 0.0
            else:
                self.tension = 0.0

            damping = math.pow(0.14, dt)
            self.tip_vx *= damping
            self.tip_vy *= damping

            self.tip_x += self.tip_vx * dt
            self.tip_y += self.tip_vy * dt

            # 限制最大伸长，防止甩出画布外
            max_len = self.string_len * 1.38
            dx2 = self.tip_x - self.rod_x
            dy2 = self.tip_y - self.rod_y
            d2 = math.hypot(dx2, dy2)
            if d2 > max_len:
                scale = max_len / d2
                self.tip_x = self.rod_x + dx2 * scale
                self.tip_y = self.rod_y + dy2 * scale
                # 消除向外的径向速度
                nx, ny = dx2 / d2, dy2 / d2
                radial = self.tip_vx * nx + self.tip_vy * ny
                if radial > 0:
                    self.tip_vx -= radial * nx * 1.25
                    self.tip_vy -= radial * ny * 1.25

            # 快速甩动时飘落小羽毛
            if self.cursor_speed > 760.0 * self.dpi_scale and random.random() < 0.25:
                self.spawn_feather_burst(count=1)

        # 更新飘落羽毛粒子
        alive_feathers: list[dict] = []
        for f in self.feathers:
            age = now - f["t0"]
            if age < f["life"]:
                f["vy"] += 110.0 * self.dpi_scale * dt
                f["vx"] *= 0.96
                f["x"] += (f["vx"] + math.sin(age * 9.0 + f["rot"]) * 18.0 * self.dpi_scale) * dt
                f["y"] += f["vy"] * dt
                f["rot"] += f["vrot"] * dt
                alive_feathers.append(f)
        self.feathers = alive_feathers

        # 窗口居中于手柄与羽毛端中点，确保两者都在透明画布内
        mid_x = (self.handle_x + self.tip_x) * 0.5
        mid_y = (self.handle_y + self.tip_y) * 0.5
        wx = int(round(mid_x - self.size * 0.5))
        wy = int(round(mid_y - self.size * 0.5))
        wx = max(-self.size // 3, min(wx, screen_w - self.size * 2 // 3))
        wy = max(-self.size // 3, min(wy, screen_h - self.size * 2 // 3))
        self._win_x, self._win_y = wx, wy
        self.move(wx, wy)
        self._draw()
        return self.tension

    def _render_initial(self) -> None:
        self._draw()

    def render_frame(self) -> Image.Image:
        """渲染当前逗猫棒帧（透明 RGBA），可用于分层窗口推送或离线预览测试。"""
        s = self.size
        sc = self.dpi_scale
        img = Image.new("RGBA", (s, s), (0, 0, 0, 0))
        d = ImageDraw.Draw(img)

        def to_local(sx: float, sy: float) -> tuple[float, float]:
            return sx - self._win_x, sy - self._win_y

        hx, hy = to_local(self.handle_x, self.handle_y)
        rx, ry = to_local(self.rod_x, self.rod_y)
        tx, ty = to_local(self.tip_x, self.tip_y)

        # 1. 绘制弹性细线（松弛时下垂弯曲，拔河/绷紧时拉直发亮）
        slack = max(0.0, 1.0 - self.tension * 1.4)
        ctrl_x = (rx + tx) * 0.5
        ctrl_y = (ry + ty) * 0.5 + (24.0 * sc * slack)
        pts: list[tuple[float, float]] = []
        steps = 12
        for i in range(steps + 1):
            u = i / steps
            inv = 1.0 - u
            px = inv * inv * rx + 2 * inv * u * ctrl_x + u * u * tx
            py = inv * inv * ry + 2 * inv * u * ctrl_y + u * u * ty
            pts.append((px, py))
        line_color = (245, 195, 110, 235) if self.tension > 0.35 else (235, 228, 215, 220)
        line_w = max(2, int(round(2.0 * sc)))
        d.line(pts, fill=(95, 78, 62, 170), width=line_w + 1)
        d.line(pts, fill=line_color, width=line_w)

        # 2. 绘制木质手柄 + 粉色防滑握把 + 金属小环
        rod_w = max(4, int(round(5.0 * sc)))
        d.line([(hx, hy), (rx, ry)], fill=(120, 74, 38, 255), width=rod_w + 2)
        d.line([(hx, hy), (rx, ry)], fill=(208, 148, 86, 255), width=rod_w)
        # 握把尾端粉色缠带
        gx = hx + (rx - hx) * 0.38
        gy = hy + (ry - hy) * 0.38
        d.line([(hx, hy), (gx, gy)], fill=(238, 122, 146, 255), width=rod_w + 1)
        # 杆尖金属环
        ring_r = max(3, int(round(3.5 * sc)))
        d.ellipse([rx - ring_r, ry - ring_r, rx + ring_r, ry + ring_r], fill=(242, 205, 92, 255), outline=(120, 88, 30, 255))

        # 3. 绘制彩色羽毛簇 + 小金铃铛（沿绳子切线方向自然摆动）
        ang = math.atan2(ty - ctrl_y, tx - ctrl_x)
        plumes = (
            (-0.42, 26.0, 7.5, (255, 112, 146, 245), (255, 178, 198, 230)),
            (0.0,   31.0, 8.5, (255, 194, 72, 248),  (255, 234, 152, 235)),
            (0.42,  25.0, 7.2, (98, 208, 186, 245),  (178, 242, 228, 230)),
        )
        for da, length, width, fill_c, hi_c in plumes:
            a = ang + da
            L = length * sc
            W = width * sc
            ca, sa = math.cos(a), math.sin(a)
            nx, ny = -sa, ca
            p0 = (tx, ty)
            p1 = (tx + ca * L * 0.45 + nx * W, ty + sa * L * 0.45 + ny * W)
            p2 = (tx + ca * L, ty + sa * L)
            p3 = (tx + ca * L * 0.45 - nx * W, ty + sa * L * 0.45 - ny * W)
            d.polygon([p0, p1, p2, p3], fill=fill_c, outline=(72, 52, 58, 160))
            # 羽轴高光
            d.line([p0, (tx + ca * L * 0.85, ty + sa * L * 0.85)], fill=hi_c, width=max(1, int(round(1.4 * sc))))

        # 小铃铛
        bell_r = max(4, int(round(5.0 * sc)))
        d.ellipse(
            [tx - bell_r, ty - bell_r, tx + bell_r, ty + bell_r],
            fill=(252, 206, 68, 255),
            outline=(146, 98, 24, 255),
            width=max(1, int(round(1.5 * sc))),
        )
        d.ellipse(
            [tx - bell_r * 0.45, ty - bell_r * 0.55, tx, ty - bell_r * 0.1],
            fill=(255, 248, 210, 230),
        )

        # 4. 绘制飘落的小羽毛粒子
        now = time.time()
        for f in self.feathers:
            age = now - f["t0"]
            ratio = max(0.0, 1.0 - age / max(0.1, f["life"]))
            alpha = int(230 * ratio)
            fx, fy = to_local(f["x"], f["y"])
            if fx < -16 or fx > s + 16 or fy < -16 or fy > s + 16:
                continue
            rad = math.radians(f["rot"])
            fl = 8.0 * sc
            fw = 3.2 * sc
            ca, sa = math.cos(rad), math.sin(rad)
            nx, ny = -sa, ca
            rgb = f["color"]
            d.polygon(
                [
                    (fx - ca * fl, fy - sa * fl),
                    (fx + nx * fw, fy + ny * fw),
                    (fx + ca * fl, fy + sa * fl),
                    (fx - nx * fw, fy - ny * fw),
                ],
                fill=(rgb[0], rgb[1], rgb[2], alpha),
            )

        return img

    def _draw(self) -> None:
        if not self.renderer:
            return
        self.renderer.update(to_bgra(self.render_frame()))


class YarnBallSprite(LayeredToyWindow):
    """全桌面可拖拽、可抛掷的物理毛线球：带柔体毛线拖尾、四色切换与猫爪回传支持。"""

    def __init__(
        self,
        master: tk.Misc,
        init_cx: float,
        init_cy: float,
        dpi_scale: float = 1.0,
        on_user_throw: Optional[Callable[[], None]] = None,
        on_color_change: Optional[Callable[[str], None]] = None,
    ) -> None:
        self.dpi_scale = max(1.0, dpi_scale)
        phys_size = max(120, int(round(YARN_CANVAS_SIZE * self.dpi_scale)))
        self.ball_size = max(36, int(round(YARN_BALL_SIZE * self.dpi_scale)))
        self.radius = self.ball_size * 0.5

        self.cx = float(init_cx)
        self.cy = float(init_cy)
        self.vx = random.choice([-1, 1]) * random.uniform(140.0, 240.0) * self.dpi_scale
        self.vy = -180.0 * self.dpi_scale
        self.rot = 0.0

        self.color_idx = 0
        self.dragging = False
        self.thrown_by_user = False
        self.last_throw_at = 0.0
        self._on_user_throw = on_user_throw
        self._on_color_change = on_color_change

        self._drag_off_x = 0.0
        self._drag_off_y = 0.0
        self._drag_last_x = 0.0
        self._drag_last_y = 0.0
        self._drag_last_t = 0.0
        self._drag_vx = 0.0
        self._drag_vy = 0.0

        # 柔体毛线拖尾节点（屏幕坐标）
        seg = 5.5 * self.dpi_scale
        self.tail: list[tuple[float, float]] = [
            (self.cx - i * seg, self.cy + self.radius * 0.4)
            for i in range(YARN_TAIL_NODES)
        ]

        super().__init__(
            master,
            size=phys_size,
            x=int(self.cx - phys_size // 2),
            y=int(self.cy - phys_size // 2),
            click_through=False,
        )
        self._bind_events()

    @property
    def color_spec(self) -> tuple[str, tuple[int, int, int], tuple[int, int, int], tuple[int, int, int]]:
        return YARN_COLORS[self.color_idx % len(YARN_COLORS)]

    @property
    def color_rgb(self) -> tuple[int, int, int]:
        return self.color_spec[1]

    @property
    def color_name(self) -> str:
        return self.color_spec[0]

    def cycle_color(self) -> str:
        self.color_idx = (self.color_idx + 1) % len(YARN_COLORS)
        self._draw()
        if self._on_color_change is not None:
            self._on_color_change(self.color_name)
        return self.color_name

    def _bind_events(self) -> None:
        if self._win is None:
            return
        self._win.bind("<Button-1>", self._on_press)
        self._win.bind("<B1-Motion>", self._on_drag)
        self._win.bind("<ButtonRelease-1>", self._on_release)
        self._win.bind("<Double-Button-1>", self._on_dblclick)
        self._win.bind("<Button-3>", self._on_dblclick)

    def _on_press(self, e: tk.Event) -> None:
        self.dragging = True
        self.thrown_by_user = False
        self.vx = 0.0
        self.vy = 0.0
        self._drag_off_x = self.cx - e.x_root
        self._drag_off_y = self.cy - e.y_root
        self._drag_last_x = float(e.x_root)
        self._drag_last_y = float(e.y_root)
        self._drag_last_t = time.time()
        self._drag_vx = 0.0
        self._drag_vy = 0.0

    def _on_drag(self, e: tk.Event) -> None:
        if not self.dragging:
            return
        now = time.time()
        dt = max(1e-3, now - self._drag_last_t)
        vx = (e.x_root - self._drag_last_x) / dt
        vy = (e.y_root - self._drag_last_y) / dt
        self._drag_vx = self._drag_vx * 0.45 + vx * 0.55
        self._drag_vy = self._drag_vy * 0.45 + vy * 0.55
        self._drag_last_x = float(e.x_root)
        self._drag_last_y = float(e.y_root)
        self._drag_last_t = now
        self.cx = float(e.x_root) + self._drag_off_x
        self.cy = float(e.y_root) + self._drag_off_y

    def _on_release(self, _e: tk.Event) -> None:
        if not self.dragging:
            return
        self.dragging = False
        max_spd = YARN_MAX_SPEED * self.dpi_scale
        spd = math.hypot(self._drag_vx, self._drag_vy)
        if spd > max_spd:
            scale = max_spd / spd
            self.vx = self._drag_vx * scale
            self.vy = self._drag_vy * scale
        else:
            self.vx = self._drag_vx
            self.vy = self._drag_vy

        if spd > 180.0 * self.dpi_scale:
            self.thrown_by_user = True
            self.last_throw_at = time.time()
            if self._on_user_throw is not None:
                self._on_user_throw()

    def _on_dblclick(self, _e: tk.Event) -> None:
        self.dragging = False
        self.cycle_color()

    def bat_toward(self, target_x: float, target_y: float, power: float = 1.0) -> None:
        """由小黑一爪拍出：带抛物线弧度飞向目标点（例如玩家光标）。"""
        dx = target_x - self.cx
        dy = target_y - self.cy
        dist = max(1.0, math.hypot(dx, dy))
        base_spd = max(360.0, min(860.0, dist * 1.35)) * self.dpi_scale * power
        self.vx = (dx / dist) * base_spd + random.uniform(-45, 45) * self.dpi_scale
        self.vy = min(-260.0 * self.dpi_scale, (dy / dist) * base_spd * 0.55 - 240.0 * self.dpi_scale)
        self.thrown_by_user = False

    def _update_tail(self, dt: float) -> None:
        seg_len = 5.5 * self.dpi_scale
        # 锚点附着在球底后侧，随旋转微微摆动
        ang = math.radians(self.rot)
        anchor_x = self.cx + math.cos(ang) * self.radius * 0.65
        anchor_y = self.cy + self.radius * 0.48 + math.sin(ang) * self.radius * 0.25
        self.tail[0] = (anchor_x, anchor_y)
        for i in range(1, len(self.tail)):
            px, py = self.tail[i - 1]
            cx, cy = self.tail[i]
            # 轻微重力垂坠
            cy += 95.0 * self.dpi_scale * dt
            dx = cx - px
            dy = cy - py
            d = math.hypot(dx, dy)
            if d > 1e-3:
                nx = px + (dx / d) * seg_len
                ny = py + (dy / d) * seg_len
                self.tail[i] = (nx, ny)

    def step(self, dt: float, screen_w: int, screen_h: int, floor_bottom: int) -> None:
        """推进一帧全桌面物理，更新位置、旋转与柔体拖尾。"""
        dt = max(1e-3, min(0.05, dt))
        min_x = self.radius + 4.0
        max_x = max(min_x + 1.0, screen_w - self.radius - 4.0)
        min_y = self.radius + 4.0
        max_y = max(min_y + 1.0, floor_bottom - self.radius)

        if not self.dragging:
            self.vy += YARN_GRAVITY * self.dpi_scale * dt
            self.vx *= YARN_AIR_DRAG
            self.vy *= YARN_AIR_DRAG

            self.cx += self.vx * dt
            self.cy += self.vy * dt

            if self.cx < min_x:
                self.cx = min_x
                self.vx = abs(self.vx) * YARN_BOUNCE
            elif self.cx > max_x:
                self.cx = max_x
                self.vx = -abs(self.vx) * YARN_BOUNCE

            if self.cy < min_y:
                self.cy = min_y
                self.vy = abs(self.vy) * YARN_BOUNCE
            elif self.cy >= max_y:
                self.cy = max_y
                if abs(self.vy) > 55.0 * self.dpi_scale:
                    self.vy = -abs(self.vy) * YARN_BOUNCE
                else:
                    self.vy = 0.0
                self.vx *= YARN_FLOOR_FRICTION
                if abs(self.vx) < 12.0 * self.dpi_scale:
                    self.vx = 0.0

            # 无滑滚动角速度
            self.rot = (self.rot + (self.vx * dt) / max(1.0, self.radius) * (180.0 / math.pi)) % 360.0
        else:
            self.cx = max(min_x, min(max_x, self.cx))
            self.cy = max(min_y, min(max_y, self.cy))

        self._update_tail(dt)
        wx = int(round(self.cx - self.size * 0.5))
        wy = int(round(self.cy - self.size * 0.5))
        self.move(wx, wy)
        self._draw()

    def _render_initial(self) -> None:
        self._draw()

    def render_frame(self) -> Image.Image:
        """渲染当前毛线球 + 动态毛线拖尾帧（透明 RGBA）。"""
        s = self.size
        sc = self.dpi_scale
        img = Image.new("RGBA", (s, s), (0, 0, 0, 0))
        d = ImageDraw.Draw(img)

        _name, main_rgb, dark_rgb, light_rgb = self.color_spec
        half = s * 0.5
        r = self.radius

        # 1. 绘制动态柔体毛线拖尾
        tail_pts = [(tx - self.cx + half, ty - self.cy + half) for (tx, ty) in self.tail]
        if len(tail_pts) >= 2:
            tw = max(2, int(round(3.2 * sc)))
            d.line(tail_pts, fill=(dark_rgb[0], dark_rgb[1], dark_rgb[2], 210), width=tw + 2, joint="curve")
            d.line(tail_pts, fill=(main_rgb[0], main_rgb[1], main_rgb[2], 245), width=tw, joint="curve")

        # 2. 柔和投影
        sh_y = half + r * 0.78
        d.ellipse(
            [half - r * 0.78, sh_y - r * 0.22, half + r * 0.78, sh_y + r * 0.28],
            fill=(25, 22, 28, 65),
        )

        # 3. 毛线球本体（独立小画布旋转，让交叉纹理真实跟随滚动）
        bs = int(math.ceil(self.ball_size + 6))
        ball = Image.new("RGBA", (bs, bs), (0, 0, 0, 0))
        bd = ImageDraw.Draw(ball)
        bc = bs * 0.5
        br = r - 1.0
        bd.ellipse(
            [bc - br, bc - br, bc + br, bc + br],
            fill=(main_rgb[0], main_rgb[1], main_rgb[2], 255),
            outline=(dark_rgb[0], dark_rgb[1], dark_rgb[2], 255),
            width=max(2, int(round(2.0 * sc))),
        )
        # 交叉缠绕的毛线弧纹
        strand_w = max(2, int(round(2.4 * sc)))
        arc_specs = (
            (-0.75, -0.55, 0.95, 0.45, 18, 165, dark_rgb, 215),
            (-0.90, -0.15, 0.85, 0.85, 15, 160, dark_rgb, 195),
            (-0.55, -0.90, 0.65, 0.90, 210, 345, light_rgb, 200),
            (-0.85, -0.75, 0.55, 0.65, 240, 35, light_rgb, 185),
            (-0.35, -0.85, 0.95, 0.75, 120, 255, dark_rgb, 185),
        )
        for ax0, ay0, ax1, ay1, st, ed, rgb, alpha in arc_specs:
            bd.arc(
                [bc + br * ax0, bc + br * ay0, bc + br * ax1, bc + br * ay1],
                start=st,
                end=ed,
                fill=(rgb[0], rgb[1], rgb[2], alpha),
                width=strand_w,
            )

        rotated = ball.rotate(-self.rot, resample=Image.BICUBIC, expand=False)
        px = int(round(half - bs * 0.5))
        py = int(round(half - bs * 0.5))
        img.alpha_composite(rotated, (px, py))

        # 4. 固定光源左上角高光点（不随球体自转，立体感更强）
        d.ellipse(
            [half - r * 0.52, half - r * 0.56, half - r * 0.14, half - r * 0.22],
            fill=(light_rgb[0], light_rgb[1], light_rgb[2], 140),
        )
        return img

    def _draw(self) -> None:
        if not self.renderer:
            return
        self.renderer.update(to_bgra(self.render_frame()))


class PawPrintSprite(LayeredToyWindow):
    """半透明小黑猫梅花爪印（鼠标完全穿透，到时间自动淡出销毁）。"""

    def __init__(
        self,
        master: tk.Misc,
        x: int,
        y: int,
        angle: float = 0.0,
        dpi_scale: float = 1.0,
    ) -> None:
        self.created_at = time.time()
        self.angle = angle
        size = max(24, int(round(PAW_PRINT_SIZE * dpi_scale)))
        super().__init__(master, size=size, x=x - size // 2, y=y - size // 2, click_through=True)

    def _render_initial(self) -> None:
        self._draw_alpha(150)

    def _draw_alpha(self, alpha: int) -> None:
        if not self.renderer:
            return
        s = self.size
        img = Image.new("RGBA", (s, s), (0, 0, 0, 0))
        d = ImageDraw.Draw(img)
        color = (35, 32, 36, max(0, min(255, alpha)))
        # 主肉垫
        d.ellipse([int(s * 0.28), int(s * 0.48), int(s * 0.72), int(s * 0.84)], fill=color)
        # 四个小脚趾垫
        toes = (
            (0.16, 0.34, 0.32, 0.52),
            (0.32, 0.18, 0.48, 0.38),
            (0.52, 0.18, 0.68, 0.38),
            (0.68, 0.34, 0.84, 0.52),
        )
        for x0, y0, x1, y1 in toes:
            d.ellipse([int(s * x0), int(s * y0), int(s * x1), int(s * y1)], fill=color)
        if self.angle:
            img = img.rotate(self.angle, resample=Image.BICUBIC, expand=False)
        self.renderer.update(to_bgra(img))

    def tick(self, now: float) -> bool:
        """更新淡出；过期返回 False 提示外部销毁。"""
        age = now - self.created_at
        if age >= PAW_PRINT_LIFETIME:
            return False
        if age > PAW_PRINT_LIFETIME * 0.5:
            ratio = 1.0 - (age - PAW_PRINT_LIFETIME * 0.5) / (PAW_PRINT_LIFETIME * 0.5)
            self._draw_alpha(int(150 * max(0.0, ratio)))
        return True


class MouseSprite(LayeredToyWindow):
    """v8 活体小老鼠：5 状态真实啮齿类 AI（闲逛/嗅探/疾跑/受惊起跳/Z字逃窜/钻洞探头）+ 30 FPS 动态甩尾、弹跳步态、尘土粒子与光标驱赶。"""

    def __init__(
        self,
        master: tk.Misc,
        screen_w: int,
        screen_h: int,
        dpi_scale: float = 1.0,
        margin_x: int = 40,
        margin_y: int = 40,
    ) -> None:
        self.dpi_scale = max(1.0, dpi_scale)
        self.margin_x = max(20, margin_x)
        self.margin_y = max(20, margin_y)
        self.state = "roaming"
        phys_size = max(96, int(round(120 * self.dpi_scale)))
        self._sprite_size = max(50, int(round(66 * self.dpi_scale)))

        min_x = min(self.margin_x, max(10, screen_w // 4))
        max_x = max(min_x + 1, screen_w - phys_size - min_x)
        min_y = min(self.margin_y, max(10, screen_h // 4))
        max_y = max(min_y + 1, screen_h - phys_size - min_y)

        self.x = float(random.randint(min_x, max_x))
        self.y = float(random.randint(min_y, max_y))
        roam_spd = MOUSE_ROAM_SPEED * self.dpi_scale
        self.vx = random.choice([-1, 1]) * roam_spd
        self.vy = random.choice([-1, 1]) * roam_spd * 0.35
        self.facing = 1 if self.vx >= 0 else -1
        self.hide_until = 0.0

        self._sit_img = self._load_variant("mouse_sit_notail.png", self._sprite_size)
        self._run_frames = [self._load_variant(f"mouse_run_{i}.png", self._sprite_size) for i in range(4)]
        self._run_img = self._run_frames[0]
        self._image = self._sit_img  # 兼容旧引用

        self._ensure_anim_fields()
        super().__init__(master, size=phys_size, x=int(self.x), y=int(self.y), click_through=True)

    def _ensure_anim_fields(self) -> None:
        """懒初始化 v8 动画与状态机字段，兼容 object.__new__ 单元测试构造。"""
        now = time.time()
        if not hasattr(self, "_sprite_size"):
            self._sprite_size = max(44, int(round(56 * getattr(self, "dpi_scale", 1.0))))
        if not hasattr(self, "_sit_img"):
            self._sit_img = getattr(self, "_image", None) or self._load_variant("mouse_sit_notail.png", self._sprite_size)
        if not hasattr(self, "_run_frames"):
            self._run_frames = [self._load_variant(f"mouse_run_{i}.png", self._sprite_size) for i in range(4)]
        if not hasattr(self, "_run_img"):
            self._run_img = self._run_frames[0]
        if not hasattr(self, "_run_frame_phase"):
            self._run_frame_phase = 0.0
        if not hasattr(self, "_phase"):
            self._phase = random.uniform(0.0, 6.28)
        if not hasattr(self, "_stride_phase"):
            self._stride_phase = 0.0
        if not hasattr(self, "_state_until"):
            self._state_until = now + random.uniform(1.2, 2.4)
        if not hasattr(self, "_startle_until"):
            self._startle_until = 0.0
        if not hasattr(self, "_glance_at"):
            self._glance_at = now + 0.45
        if not hasattr(self, "_zigzag_dir"):
            self._zigzag_dir = random.choice((-1, 1))
        if not hasattr(self, "_zigzag_next_at"):
            self._zigzag_next_at = now + 0.3
        if not hasattr(self, "_dust"):
            self._dust: list[dict] = []
        if not hasattr(self, "_last_dust_at"):
            self._last_dust_at = 0.0
        if not hasattr(self, "_last_update_t"):
            self._last_update_t = now
        if not hasattr(self, "_hide_started_at"):
            self._hide_started_at = 0.0
        if not hasattr(self, "_bubble_text"):
            self._bubble_text = ""
        if not hasattr(self, "_bubble_mode"):
            self._bubble_mode = "symbol"  # "text" | "symbol"
        if not hasattr(self, "_bubble_symbol"):
            self._bubble_symbol = "!!"
        if not hasattr(self, "_bubble_until"):
            self._bubble_until = 0.0
        if not hasattr(self, "_cornered"):
            self._cornered = False

    def _load_variant(self, filename: str, target_size: int) -> Image.Image:
        for name in (filename, "mouse.png"):
            path = os.path.join(FRAMES_DIR, name)
            if os.path.exists(path):
                img = Image.open(path).convert("RGBA")
                if img.size != (target_size, target_size):
                    img = img.resize((target_size, target_size), Image.LANCZOS)
                return img
        img = Image.new("RGBA", (target_size, target_size), (0, 0, 0, 0))
        d = ImageDraw.Draw(img)
        d.ellipse(
            [int(target_size * 0.12), int(target_size * 0.30), int(target_size * 0.88), int(target_size * 0.82)],
            fill=(120, 120, 120, 255),
        )
        d.ellipse(
            [int(target_size * 0.62), int(target_size * 0.18), int(target_size * 0.94), int(target_size * 0.50)],
            fill=(140, 140, 140, 255),
        )
        return img

    def _render_initial(self) -> None:
        self._draw()

    def _trigger_callout(self, kind: str, now: float, force_text: bool = False) -> None:
        pool = MOUSE_QUIPS.get(kind) or MOUSE_QUIPS["fleeing"]
        use_text = force_text or (random.random() < 0.65)
        if use_text:
            self._bubble_mode = "text"
            self._bubble_text = random.choice(pool)
        else:
            self._bubble_mode = "symbol"
            self._bubble_symbol = random.choice(("!!", "@_@", "?!", "QAQ"))
            self._bubble_text = ""
        self._bubble_until = now + random.uniform(1.0, 1.8)

    def _spawn_dust(self, count: int = 2, now: Optional[float] = None) -> None:
        if now is None:
            now = time.time()
        sc = self.dpi_scale
        cx = self.size * 0.5
        cy = self.size * 0.72
        back_dir = -self.facing
        for _ in range(count):
            if len(self._dust) >= 12:
                self._dust.pop(0)
            self._dust.append({
                "x": cx + back_dir * random.uniform(6, 16) * sc,
                "y": cy + random.uniform(-4, 3) * sc,
                "vx": back_dir * random.uniform(18, 45) * sc,
                "vy": -random.uniform(10, 28) * sc,
                "r": random.uniform(3.0, 5.5) * sc,
                "t0": now,
                "life": random.uniform(0.28, 0.48),
            })

    def _draw_tail(
        self,
        d: ImageDraw.ImageDraw,
        base_x: float,
        base_y: float,
        back_dir: int,
        sc: float,
    ) -> None:
        """程序化绘制柔体粉色老鼠尾巴（按状态切换摇摆频率与弧度）。"""
        pts = []
        segs = 7
        if self.state == "fleeing":
            tail_len = 22.0 * sc
            freq = 26.0
            amp = 3.2 * sc
            lift = -1.5 * sc
        elif self.state in ("darting", "roaming"):
            tail_len = 20.0 * sc
            freq = 13.0
            amp = 4.2 * sc
            lift = -3.5 * sc
        else:
            # sniffing / startled：尾尖轻翘慢摆
            tail_len = 18.0 * sc
            freq = 4.2
            amp = 3.8 * sc
            lift = -11.0 * sc

        for i in range(segs):
            u = i / (segs - 1)
            px = base_x + back_dir * (tail_len * u)
            wave = math.sin(self._phase * freq - u * 2.6) * amp * u
            curl_y = lift * (u * u)
            py = base_y + curl_y + wave
            pts.append((px, py))

        w_out = max(2, int(round(3.6 * sc)))
        w_in = max(1, int(round(2.0 * sc)))
        d.line(pts, fill=(142, 92, 88, 235), width=w_out, joint="curve")
        d.line(pts, fill=(230, 168, 160, 250), width=w_in, joint="curve")

    def render_frame(self, now: Optional[float] = None) -> Image.Image:
        """渲染当前帧 30 FPS 活体老鼠（含动态尾巴、弹性步态、尘土、鼠洞与受惊特效）。"""
        self._ensure_anim_fields()
        if now is None:
            now = time.time()
        sc = self.dpi_scale
        s = self.size
        canvas = Image.new("RGBA", (s, s), (0, 0, 0, 0))
        d = ImageDraw.Draw(canvas)

        # 钻洞躲藏状态：画迷你暗色鼠洞，结束前 0.65 秒偷偷探出小脑袋张望
        if self.state == "hiding":
            rem = max(0.0, self.hide_until - now)
            hole_w = int(round(34 * sc))
            hole_h = int(round(16 * sc))
            hx0 = (s - hole_w) // 2
            hy0 = int(round(s * 0.72))
            d.ellipse(
                [hx0, hy0, hx0 + hole_w, hy0 + hole_h],
                fill=(42, 36, 38, 225),
                outline=(88, 78, 74, 210),
                width=max(1, int(round(1.5 * sc))),
            )
            if rem < 0.65 and self._sit_img is not None:
                peek_p = min(1.0, (0.65 - rem) / 0.35)
                base_spr = self._sit_img.transpose(Image.FLIP_LEFT_RIGHT) if self.facing > 0 else self._sit_img
                head_crop = base_spr.crop((0, 0, base_spr.width, int(base_spr.height * 0.56)))
                pw = max(14, int(round(head_crop.width * 0.72)))
                ph = max(10, int(round(head_crop.height * 0.72)))
                head_small = head_crop.resize((pw, ph), Image.LANCZOS)
                px = (s - pw) // 2
                py = hy0 - int(round(ph * 0.72 * peek_p)) + int(round(4 * sc))
                canvas.alpha_composite(head_small, (px, py))
            return canvas

        # 尘土粒子（画在鼠身下方）
        alive_dust = []
        for p in self._dust:
            age = now - p["t0"]
            if age >= p["life"]:
                continue
            alive_dust.append(p)
            prog = age / p["life"]
            dx = p["x"] + p["vx"] * age
            dy = p["y"] + p["vy"] * age
            r = p["r"] * (0.65 + 0.7 * prog)
            alpha = int(165 * (1.0 - prog))
            d.ellipse([dx - r, dy - r, dx + r, dy + r], fill=(215, 210, 202, max(0, alpha)))
        self._dust = alive_dust

        # 选姿态精灵：停顿嗅探/受惊用坐姿，移动/冲刺/逃跑播放 4 帧真实四足奔跑步态
        running = self.state in ("roaming", "darting", "fleeing")
        if running and self._run_frames:
            frame_idx = int(self._run_frame_phase) % len(self._run_frames)
            base_img = self._run_frames[frame_idx]
        else:
            base_img = self._sit_img or self._image
        if base_img is None:
            return canvas
        spr = base_img.transpose(Image.FLIP_LEFT_RIGHT) if self.facing > 0 else base_img

        # 坐姿呼吸 / 受惊垂直起跳 / 奔跑轻度速度倾角（保留真实四足腿部轮廓不挤压失真）
        sx, sy = 1.0, 1.0
        hop_y = 0.0
        tilt = 0.0
        if self.state == "startled":
            rem = max(0.0, self._startle_until - now)
            p = 1.0 - min(1.0, rem / 0.22)
            hop_y = -math.sin(p * math.pi) * 12.0 * sc
            sx, sy = 0.88, 1.15
        elif self.state == "sniffing":
            breath = math.sin(self._phase * 4.5)
            sx = 1.0 - 0.025 * breath
            sy = 1.0 + 0.035 * breath
        elif running:
            hop_y = -abs(math.sin(self._stride_phase)) * (2.5 if self.state == "fleeing" else 1.2) * sc
            tilt = max(-10.0, min(10.0, -self.vy * 1.1 * self.facing))

        nw = max(16, int(round(spr.width * sx)))
        nh = max(16, int(round(spr.height * sy)))
        if (nw, nh) != spr.size:
            spr = spr.resize((nw, nh), Image.LANCZOS)
        if abs(tilt) > 1.0:
            spr = spr.rotate(tilt, resample=Image.BICUBIC, expand=False)

        # 锚定在画布中下部（给头顶感叹号和身后甩尾留空间）
        ox = (s - spr.width) // 2 + int(round(self.facing * 4 * sc))
        oy = int(round(s * 0.84)) - spr.height + int(round(hop_y))

        # 尾巴附着在臀部后缘（先画尾巴再叠鼠身，衔接自然）
        back_dir = -self.facing
        if running:
            tail_bx = ox + (int(round(spr.width * 0.22)) if self.facing > 0 else int(round(spr.width * 0.78)))
            tail_by = oy + int(round(spr.height * 0.68))
        else:
            tail_bx = ox + (int(round(spr.width * 0.30)) if self.facing > 0 else int(round(spr.width * 0.70)))
            tail_by = oy + int(round(spr.height * 0.73))
        self._draw_tail(d, tail_bx, tail_by, back_dir, sc)

        # 高速奔跑身后速度线（干脆利落不显脏）
        if self.state in ("darting", "fleeing"):
            line_col = (165, 162, 158, 135)
            lw = max(1, int(round(1.5 * sc)))
            sx0 = tail_bx + back_dir * int(round(4 * sc))
            for idx, dy_off in enumerate((-10, -3)):
                ly = oy + int(round(spr.height * 0.62)) + int(round(dy_off * sc))
                ll = int(round((11 - idx * 3) * sc))
                d.line([(sx0, ly), (sx0 + back_dir * ll, ly)], fill=line_col, width=lw)

        canvas.alpha_composite(spr, (ox, oy))

        # 戏精情绪气泡（文字气泡 60% + 漫画符号 40% + 惊慌微抖 + 飞溅蓝汗）
        show_callout = (
            self.state in ("startled", "fleeing")
            or (self._bubble_text and now < self._bubble_until)
        )
        if show_callout:
            cx = s // 2 + int(round(math.sin(self._phase * 36.0) * 1.5 * sc))
            base_y = max(4, oy - int(round(24 * sc)))
            if self._bubble_mode == "text" and self._bubble_text:
                font = get_font(pick_cjk_font_path(), max(10, int(round(11 * sc))))
                try:
                    tw = int(d.textlength(self._bubble_text, font=font))
                except Exception:
                    tw = int(len(self._bubble_text) * 10 * sc)
                pad_x = max(5, int(round(6 * sc)))
                pad_y = max(3, int(round(3 * sc)))
                bw = min(s - 6, tw + pad_x * 2)
                bh = max(15, int(round(16 * sc)))
                x0 = max(2, min(s - bw - 2, cx - bw // 2))
                y0 = max(2, base_y)
                x1, y1 = x0 + bw, y0 + bh
                border_col = (224, 58, 58, 250) if self.state in ("startled", "fleeing") else (85, 85, 95, 235)
                d.polygon(
                    [(cx - int(3 * sc), y1 - 1), (cx + int(3 * sc), y1 - 1), (cx, y1 + int(5 * sc))],
                    fill=(255, 252, 245, 245), outline=border_col,
                )
                d.rounded_rectangle(
                    [x0, y0, x1, y1], radius=max(5, int(round(6 * sc))),
                    fill=(255, 252, 245, 245), outline=border_col, width=max(1, int(round(1.5 * sc))),
                )
                d.text(((x0 + x1) / 2.0, (y0 + y1) / 2.0), self._bubble_text, fill=(45, 38, 38, 255), font=font, anchor="mm")
            else:
                # 漫画符号轮换：!! / @_@ / 三滴蓝汗
                sym = self._bubble_symbol
                font = get_font(pick_cjk_font_path(), max(11, int(round(12 * sc))))
                r = max(8, int(round(10 * sc)))
                by = max(2, base_y)
                d.rounded_rectangle(
                    [cx - r - int(4 * sc), by, cx + r + int(4 * sc), by + r * 2 - int(2 * sc)],
                    radius=max(6, int(round(7 * sc))),
                    fill=(255, 248, 240, 245), outline=(225, 58, 58, 255), width=max(1, int(round(1.5 * sc))),
                )
                d.text((cx, by + r - int(1 * sc)), sym, fill=(220, 42, 42, 255), font=font, anchor="mm")
            # 逃跑/受惊附加三滴侧飞蓝汗
            if self.state in ("startled", "fleeing"):
                for k in range(2):
                    sx = cx - self.facing * int(round((18 + k * 7) * sc))
                    sy = base_y + int(round((5 + k * 5) * sc)) + int(round(math.sin(self._phase * 20.0 + k) * 2 * sc))
                    sr = max(2, int(round((2.6 - k * 0.5) * sc)))
                    d.ellipse([sx - sr, sy - sr, sx + sr, sy + sr], fill=(105, 192, 255, 230))

        return canvas

    def _draw(self, now: Optional[float] = None) -> None:
        if not self.renderer:
            return
        self.renderer.update(to_bgra(self.render_frame(now=now)))

    def update(
        self,
        cat_cx: int,
        cat_cy: int,
        screen_w: int,
        screen_h: int,
        cursor_x: Optional[float] = None,
        cursor_y: Optional[float] = None,
        cursor_speed: float = 0.0,
    ) -> str:
        self._ensure_anim_fields()
        now = time.time()
        dt = max(1.0 / 60.0, min(0.08, now - self._last_update_t))
        self._last_update_t = now
        self._phase += dt

        min_x = min(self.margin_x, max(10, screen_w // 4))
        max_x = max(min_x + 1, screen_w - self.size - min_x)
        min_y = min(self.margin_y, max(10, screen_h // 4))
        max_y = max(min_y + 1, screen_h - self.size - min_y)

        if self.state == "caught":
            return self.state

        if self.state == "hiding":
            if now >= self.hide_until:
                self.x = float(random.randint(min_x, max_x))
                self.y = float(random.randint(min_y, max_y))
                self.state = "darting"
                self._state_until = now + random.uniform(0.5, 0.9)
                angle = random.uniform(0, math.tau)
                spd = MOUSE_ROAM_SPEED * 1.5 * self.dpi_scale
                self.vx = math.cos(angle) * spd
                self.vy = math.sin(angle) * spd * 0.55
                self.facing = 1 if self.vx >= 0 else -1
                self._spawn_dust(count=3, now=now)
                self._trigger_callout("peek", now, force_text=True)
                self.set_visible(True)
                self.move(int(self.x), int(self.y))
                self._draw(now=now)
            else:
                self._draw(now=now)
            return self.state

        mouse_cx = self.x + self.size / 2.0
        mouse_cy = self.y + self.size / 2.0
        flee_dist = MOUSE_FLEE_DIST * self.dpi_scale
        flee_spd = MOUSE_FLEE_SPEED * self.dpi_scale
        roam_spd = MOUSE_ROAM_SPEED * self.dpi_scale

        # 威胁判定：优先躲猫，其次怕玩家快速扫过的鼠标光标（方便“赶鼠喂猫”）
        cat_dist = math.hypot(mouse_cx - cat_cx, mouse_cy - cat_cy)
        threat_x: Optional[float] = None
        threat_y: Optional[float] = None
        if cat_dist < flee_dist:
            threat_x, threat_y = float(cat_cx), float(cat_cy)
        elif cursor_x is not None and cursor_y is not None:
            cur_dist = math.hypot(mouse_cx - cursor_x, mouse_cy - cursor_y)
            if cur_dist < 135.0 * self.dpi_scale and cursor_speed > 180.0 * self.dpi_scale:
                threat_x, threat_y = float(cursor_x), float(cursor_y)

        if threat_x is not None and threat_y is not None:
            # 从悠闲状态刚发现威胁 -> 先受惊起跳 0.22 秒再狂奔
            if self.state not in ("fleeing", "startled"):
                self.state = "startled"
                self._startle_until = now + 0.22
                self.vx *= 0.2
                self.vy *= 0.2
                self.facing = 1 if mouse_cx >= threat_x else -1
                self._spawn_dust(count=3, now=now)
                self._trigger_callout("startled", now)
            elif self.state == "startled" and now >= self._startle_until:
                self.state = "fleeing"
                self._zigzag_next_at = now + random.uniform(0.24, 0.42)
                self._spawn_dust(count=3, now=now)

            if self.state == "fleeing":
                dx = mouse_cx - threat_x
                dy = mouse_cy - threat_y
                base_angle = math.atan2(dy, dx)
                self._cornered = (cat_dist < 115.0 * self.dpi_scale)
                if now >= self._bubble_until:
                    self._trigger_callout("cornered" if self._cornered else "fleeing", now)
                if now >= self._zigzag_next_at:
                    self._zigzag_dir *= -1
                    self._zigzag_next_at = now + random.uniform(0.24, 0.44)
                    self._spawn_dust(count=2, now=now)
                # Z 字蛇皮走位：叠加左右偏转角，靠近墙边时提前向屏幕中心弯曲防卡角
                zig = self._zigzag_dir * random.uniform(0.32, 0.52)
                edge_pad = 90.0 * self.dpi_scale
                if self.x < min_x + edge_pad or self.x > max_x - edge_pad or self.y < min_y + edge_pad or self.y > max_y - edge_pad:
                    center_angle = math.atan2(screen_h * 0.5 - mouse_cy, screen_w * 0.5 - mouse_cx)
                    diff = math.atan2(math.sin(center_angle - base_angle), math.cos(center_angle - base_angle))
                    base_angle += diff * 0.48
                flee_angle = base_angle + zig * 0.65
                self.vx = math.cos(flee_angle) * flee_spd
                self.vy = math.sin(flee_angle) * flee_spd * 0.68
        else:
            # 安全状态：在 sniffing（停顿嗅探）/ darting（短距冲刺）/ roaming（漫步）间切换
            if self.state in ("fleeing", "startled"):
                self.state = "sniffing"
                self._state_until = now + random.uniform(0.6, 1.1)
                self._glance_at = now + 0.35
                self.vx = 0.0
                self.vy = 0.0
            elif now >= self._state_until:
                r = random.random()
                if self.state == "sniffing":
                    # 嗅探完大概率突然窜出去，小概率钻洞
                    if r < 0.12:
                        self.state = "hiding"
                        self._hide_started_at = now
                        self.hide_until = now + MOUSE_HIDE_DURATION
                        self._draw(now=now)
                        return self.state
                    self.state = "darting" if r < 0.68 else "roaming"
                    self._state_until = now + (random.uniform(0.45, 0.9) if self.state == "darting" else random.uniform(1.3, 2.5))
                    angle = random.uniform(0, math.tau)
                    spd = roam_spd * (1.65 if self.state == "darting" else 1.0)
                    self.vx = math.cos(angle) * spd
                    self.vy = math.sin(angle) * spd * 0.55
                    if self.state == "darting":
                        self._spawn_dust(count=2, now=now)
                elif self.state == "darting":
                    # 短距疾跑后急刹嗅探
                    self.state = "sniffing"
                    self._state_until = now + random.uniform(0.65, 1.35)
                    self._glance_at = now + random.uniform(0.25, 0.45)
                    self.vx = 0.0
                    self.vy = 0.0
                    self._spawn_dust(count=2, now=now)
                else:
                    # roaming -> 停顿嗅探或换方向继续溜达
                    if r < 0.52:
                        self.state = "sniffing"
                        self._state_until = now + random.uniform(0.6, 1.3)
                        self._glance_at = now + random.uniform(0.25, 0.45)
                        self.vx = 0.0
                        self.vy = 0.0
                    elif r < 0.60:
                        self.state = "hiding"
                        self._hide_started_at = now
                        self.hide_until = now + MOUSE_HIDE_DURATION
                        self._draw(now=now)
                        return self.state
                    else:
                        self.state = "roaming"
                        self._state_until = now + random.uniform(1.1, 2.2)
                        angle = random.uniform(0, math.tau)
                        self.vx = math.cos(angle) * roam_spd
                        self.vy = math.sin(angle) * roam_spd * 0.5

            if self.state == "sniffing":
                # 原地偶尔左右回头张望
                if now >= self._glance_at:
                    self.facing *= -1
                    self._glance_at = now + random.uniform(0.32, 0.58)
            elif self.state == "roaming" and random.random() < MOUSE_DIRECTION_CHANGE:
                angle = math.atan2(self.vy, self.vx) + random.uniform(-0.7, 0.7)
                self.vx = math.cos(angle) * roam_spd
                self.vy = math.sin(angle) * roam_spd * 0.55

        # 推进位置与步态相位
        if self.state not in ("sniffing", "startled"):
            self.x += self.vx
            self.y += self.vy
            spd_now = math.hypot(self.vx, self.vy)
            self._stride_phase += dt * max(8.0, min(28.0, spd_now * 2.6 / max(1.0, self.dpi_scale)))
            fps_rate = 16.0 if self.state == "fleeing" else (12.0 if self.state == "darting" else 7.5)
            self._run_frame_phase = (self._run_frame_phase + dt * fps_rate) % 4.0
            if self.state == "fleeing" and now - self._last_dust_at > 0.18:
                self._last_dust_at = now
                self._spawn_dust(count=1, now=now)

            # 边界回弹并带切向折返，防止死角贴墙
            if self.x < min_x:
                self.x = float(min_x)
                self.vx = abs(self.vx)
                self.vy += random.choice([-1, 1]) * roam_spd * 0.5
            elif self.x > max_x:
                self.x = float(max_x)
                self.vx = -abs(self.vx)
                self.vy += random.choice([-1, 1]) * roam_spd * 0.5

            if self.y < min_y:
                self.y = float(min_y)
                self.vy = abs(self.vy)
                self.vx += random.choice([-1, 1]) * roam_spd * 0.5
            elif self.y > max_y:
                self.y = float(max_y)
                self.vy = -abs(self.vy)
                self.vx += random.choice([-1, 1]) * roam_spd * 0.5

            if abs(self.vx) > 0.2:
                self.facing = 1 if self.vx >= 0 else -1

        self._draw(now=now)
        self.move(int(self.x), int(self.y))
        return self.state

    def catch(self) -> None:
        self.state = "caught"
        self.set_visible(False)


class ButterflySprite(LayeredToyWindow):
    """v14 自主玩耍：桌面发光小蝴蝶（穿透点击），在任务栏附近轻盈飞舞供小黑自主追扑。"""

    def __init__(self, master: tk.Misc, start_x: int, start_y: int, dpi_scale: float = 1.0) -> None:
        self.dpi_scale = max(1.0, float(dpi_scale))
        size = max(36, int(round(BUTTERFLY_SIZE * self.dpi_scale)))
        self.x = float(start_x)
        self.y = float(start_y)
        self.base_y = float(start_y)
        self.vx = random.choice((-1.0, 1.0)) * 2.0 * self.dpi_scale
        self.vy = 0.0
        self.phase = random.uniform(0.0, math.tau)
        self.state = "flutter"  # flutter / escape / caught
        self.color = random.choice((
            (255, 214, 92),   # 暖金蝶
            (112, 214, 255),  # 浅蓝蝶
            (255, 146, 206),  # 樱粉蝶
        ))
        self.created_at = time.time()
        super().__init__(master, size, start_x, start_y, click_through=True)

    def _render_initial(self) -> None:
        self._draw(self.created_at)

    def dispose(self) -> None:
        self.destroy()

    def render_frame(self, now: Optional[float] = None) -> Image.Image:
        t = time.time() if now is None else now
        s = self.size
        img = Image.new("RGBA", (s, s), (0, 0, 0, 0))
        d = ImageDraw.Draw(img)
        cx, cy = s * 0.5, s * 0.5
        flap = 0.25 + 0.75 * abs(math.sin((t - self.created_at) * 18.0 + self.phase))
        r, g, b = self.color

        # 柔和发光光晕
        glow_r = s * 0.34
        d.ellipse([cx - glow_r, cy - glow_r, cx + glow_r, cy + glow_r], fill=(r, g, b, 52))

        # 左右双翼（随扇动周期缩放宽度）
        wx = s * 0.28 * flap
        wy_top = s * 0.22
        wy_bot = s * 0.14
        d.ellipse([cx - wx - 2, cy - wy_top, cx + 1, cy + 2], fill=(r, g, b, 235), outline=(255, 255, 255, 210), width=1)
        d.ellipse([cx - 1, cy - wy_top, cx + wx + 2, cy + 2], fill=(r, g, b, 235), outline=(255, 255, 255, 210), width=1)
        d.ellipse([cx - wx * 0.78 - 1, cy - 1, cx + 1, cy + wy_bot], fill=(r, g, b, 200))
        d.ellipse([cx - 1, cy - 1, cx + wx * 0.78 + 1, cy + wy_bot], fill=(r, g, b, 200))
        d.ellipse([cx - 2, cy - 6, cx + 2, cy + 7], fill=(58, 46, 52, 240))
        d.line([(cx - 1, cy - 5), (cx - 4, cy - 10)], fill=(70, 56, 62, 220), width=1)
        d.line([(cx + 1, cy - 5), (cx + 4, cy - 10)], fill=(70, 56, 62, 220), width=1)
        return img

    def _draw(self, now: Optional[float] = None) -> None:
        if self.renderer is not None:
            self.renderer.update(to_bgra(self.render_frame(now)))

    def step(self, work_area: tuple[int, int, int, int], now: Optional[float] = None) -> str:
        t = time.time() if now is None else now
        left, top, right, bottom = work_area
        if self.state == "caught":
            return self.state
        if self.state == "escape":
            self.x += self.vx * 1.4
            self.y -= 4.2 * self.dpi_scale
        else:
            self.x += self.vx
            self.y = self.base_y + math.sin((t - self.created_at) * 5.2 + self.phase) * (18.0 * self.dpi_scale)
            min_x = left + 24
            max_x = max(min_x + 40, right - self.size - 24)
            if self.x < min_x:
                self.x = float(min_x)
                self.vx = abs(self.vx)
            elif self.x > max_x:
                self.x = float(max_x)
                self.vx = -abs(self.vx)
            if random.random() < 0.02:
                self.vx *= -1.0
        self._draw(t)
        self.move(int(self.x), int(self.y))
        return self.state
