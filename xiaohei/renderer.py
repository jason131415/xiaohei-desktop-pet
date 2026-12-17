"""精灵加载、字体缓存、画布合成（含Q弹形变/奔跑弹跳/快递纸箱/毛线缠绕/拔河后仰/星星粒子）、气泡与状态带。"""
from __future__ import annotations

from functools import lru_cache
import math
import os
import time
from typing import Optional

from PIL import Image, ImageChops, ImageDraw, ImageFont

from .agent_bridge import source_badge
from .config import (
    CAT_SIZE,
    CJK_FONT_CANDIDATES,
    DEFAULT_PREFS,
    FRAMES_DIR,
    HEART_END_SIZE,
    HEART_LIFETIME,
    HEART_RISE_SPEED,
    HEART_START_SIZE,
    HEART_SWAY_AMP,
    IDLE_FRAME_FILES,
    SPARKLE_LIFETIME,
    SPRITE_PNG,
    WIN_FONT,
    WIN_H,
    WIN_W,
)


@lru_cache(maxsize=1)
def pick_cjk_font_path() -> str:
    for p in CJK_FONT_CANDIDATES:
        if os.path.exists(p):
            return p
    return WIN_FONT


@lru_cache(maxsize=16)
def get_font(path: str, size: int) -> ImageFont.ImageFont:
    try:
        return ImageFont.truetype(path, size)
    except Exception:
        return ImageFont.load_default()


def load_sprite() -> Image.Image:
    sit_path = os.path.join(FRAMES_DIR, "frame_0_sit.png")
    if os.path.isfile(sit_path):
        img = Image.open(sit_path).convert("RGBA")
    else:
        img = Image.open(SPRITE_PNG).convert("RGBA")
    img.thumbnail((CAT_SIZE, CAT_SIZE), Image.LANCZOS)
    return img


def load_idle_frames() -> list[Image.Image]:
    fallback = load_sprite()
    frames: list[Image.Image] = []
    for fname in IDLE_FRAME_FILES:
        path = os.path.join(FRAMES_DIR, fname)
        if os.path.isfile(path):
            im = Image.open(path).convert("RGBA")
            im.thumbnail((CAT_SIZE, CAT_SIZE), Image.LANCZOS)
            frames.append(im)
        else:
            frames.append(fallback.copy())
    return frames


def compute_squish_scale(progress: float) -> tuple[float, float]:
    """根据 0..1 进度返回 Q 弹压扁回弹的 (scale_x, scale_y)。"""
    if progress <= 0.0 or progress >= 1.0:
        return 1.0, 1.0
    # 阻尼正弦：先压扁变宽，再轻微拉高回弹，最后回归 1.0
    damping = math.exp(-3.5 * progress)
    wave = math.sin(progress * math.pi * 2.2) * damping
    sx = 1.0 + 0.22 * wave
    sy = 1.0 - 0.18 * wave
    return max(0.75, sx), max(0.72, sy)


def draw_cardboard_box(canvas: Image.Image, y_offset: int = 0, t: float = 0.0) -> None:
    """绘制前景牛皮纸快递箱（偶发微微晃动，箱侧露出一截摇摆的小黑尾巴）。"""
    d = ImageDraw.Draw(canvas)
    wobble = int(round(math.sin(t * 2.2) * 1.5)) if int(t) % 5 == 0 else 0
    x0, x1 = 42 + wobble, WIN_W - 42 + wobble
    y0, y1 = 118 + y_offset, WIN_H - 20 + y_offset
    outline = (92, 62, 36, 255)
    body = (204, 158, 102, 255)
    flap = (182, 134, 80, 255)
    tape = (232, 212, 174, 235)

    # 箱子右侧露出的摇摆小黑猫尾巴
    wag = math.sin(t * 4.5) * 9.0
    tail_pts = [
        (x1 - 2, y1 - 24),
        (x1 + 14, y1 - 30 + wag * 0.4),
        (x1 + 24, y1 - 44 + wag),
    ]
    d.line(tail_pts, fill=(32, 31, 30, 255), width=11, joint="curve")
    d.line(tail_pts, fill=(62, 61, 59, 255), width=7, joint="curve")
    tx, ty = tail_pts[-1]
    d.ellipse([tx - 4, ty - 4, tx + 4, ty + 4], fill=(62, 61, 59, 255), outline=(32, 31, 30, 255))

    # 两侧掀开的纸箱盖
    d.polygon([(x0, y0), (x0 - 14, y0 + 16), (x0, y0 + 26)], fill=flap, outline=outline)
    d.polygon([(x1, y0), (x1 + 14, y0 + 16), (x1, y0 + 26)], fill=flap, outline=outline)
    # 纸箱正面
    d.rounded_rectangle([x0, y0, x1, y1], radius=6, fill=body, outline=outline, width=2)
    # 中央胶带
    mid_x = (x0 + x1) // 2
    d.rectangle([mid_x - 10, y0 + 2, mid_x + 10, y0 + 22], fill=tape)
    # 快递标签小贴纸
    d.rounded_rectangle([x0 + 12, y0 + 28, x0 + 58, y0 + 54], radius=3, fill=(248, 244, 234, 255), outline=outline, width=1)
    font = get_font(pick_cjk_font_path(), 12)
    d.text((x0 + 17, y0 + 32), "易碎猫", fill=(150, 52, 42, 255), font=font)


def draw_focus_glasses(canvas: Image.Image, oy: int = 0) -> None:
    """番茄钟专注模式：给小黑戴上一副半透明圆框金边小眼镜（真 alpha 合成不遮挡眼睛）。"""
    overlay = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(overlay)
    cx = WIN_W // 2
    eye_y = WIN_H // 2 - 11 + oy
    r = 11
    lx = cx - 15
    rx = cx + 15
    lens_fill = (215, 238, 255, 52)
    frame_col = (224, 178, 72, 248)
    glare_col = (255, 255, 255, 165)
    d.ellipse([lx - r, eye_y - r, lx + r, eye_y + r], fill=lens_fill, outline=frame_col, width=2)
    d.ellipse([rx - r, eye_y - r, rx + r, eye_y + r], fill=lens_fill, outline=frame_col, width=2)
    d.line([(lx - 5, eye_y - 6), (lx - 1, eye_y - 3)], fill=glare_col, width=2)
    d.line([(rx - 5, eye_y - 6), (rx - 1, eye_y - 3)], fill=glare_col, width=2)
    d.line([(lx + r, eye_y), (rx - r, eye_y)], fill=frame_col, width=2)
    d.line([(lx - r, eye_y - 1), (lx - r - 6, eye_y - 3)], fill=frame_col, width=2)
    d.line([(rx + r, eye_y - 1), (rx + r + 6, eye_y - 3)], fill=frame_col, width=2)
    canvas.alpha_composite(overlay)



def draw_snack_item(canvas: Image.Image, snack_type: str, pos: tuple[int, int]) -> None:
    """绘制猫条或猫薄荷（小鱼干继续使用 fish.png）。"""
    d = ImageDraw.Draw(canvas)
    x, y = pos
    if snack_type == "treat":
        # 粉色奶油猫条包装袋
        d.rounded_rectangle([x + 12, y + 26, x + 68, y + 54], radius=8, fill=(255, 168, 186, 255), outline=(140, 62, 78, 255), width=2)
        d.rounded_rectangle([x + 22, y + 32, x + 58, y + 48], radius=4, fill=(255, 242, 224, 240))
        d.ellipse([x + 62, y + 34, x + 74, y + 46], fill=(246, 206, 146, 255), outline=(168, 118, 62, 255), width=1)
    elif snack_type == "catnip":
        # 翠绿猫薄荷嫩叶
        cx, cy = x + 40, y + 42
        d.line([(cx, cy + 20), (cx, cy - 10)], fill=(52, 138, 68, 255), width=3)
        d.ellipse([cx - 22, cy - 16, cx + 2, cy + 4], fill=(92, 206, 112, 255), outline=(42, 122, 56, 255), width=2)
        d.ellipse([cx - 2, cy - 22, cx + 22, cy - 2], fill=(116, 224, 134, 255), outline=(42, 122, 56, 255), width=2)
        d.ellipse([cx - 10, cy - 28, cx + 10, cy - 8], fill=(142, 238, 156, 255), outline=(42, 122, 56, 255), width=2)


def draw_fishbone(canvas: Image.Image, alpha_ratio: float) -> None:
    """吃完小鱼干后留下的小鱼骨头（逐渐淡出）。"""
    a = max(0, min(255, int(235 * alpha_ratio)))
    if a <= 5:
        return
    d = ImageDraw.Draw(canvas)
    bone = (242, 238, 228, a)
    outline = (115, 108, 98, a)
    y = WIN_H - 36
    # 主骨
    d.line([(86, y), (132, y)], fill=outline, width=5)
    d.line([(86, y), (132, y)], fill=bone, width=3)
    # 鱼头三角与尾叉
    d.polygon([(78, y), (89, y - 7), (89, y + 7)], fill=bone, outline=outline)
    d.line([(132, y), (141, y - 6)], fill=outline, width=3)
    d.line([(132, y), (141, y + 6)], fill=outline, width=3)
    # 三根鱼刺
    for bx in (98, 109, 120):
        d.line([(bx, y - 6), (bx, y + 6)], fill=outline, width=2)


def draw_yarn_tangle(canvas: Image.Image, color_rgb: tuple[int, int, int], t: float) -> None:
    """绘制被毛线缠住的彩蛋效果：几圈绕在猫头与身体上的彩色毛线 + 晃动的线头。"""
    d = ImageDraw.Draw(canvas)
    r, g, b = color_rgb
    dark = (max(0, r - 60), max(0, g - 60), max(0, b - 60), 230)
    main = (r, g, b, 240)
    wiggle = math.sin(t * 11.0) * 3.0

    # 头顶歪斜毛线圈（紧贴猫耳与头顶）
    d.arc([78 + wiggle * 0.7, 78, 142 + wiggle * 0.7, 114], start=195, end=350, fill=dark, width=5)
    d.arc([78 + wiggle * 0.7, 78, 142 + wiggle * 0.7, 114], start=195, end=350, fill=main, width=3)
    # 身体斜绕毛线圈（紧贴胸腹）
    d.arc([68 - wiggle * 0.5, 122, 152 - wiggle * 0.5, 174], start=12, end=172, fill=dark, width=5)
    d.arc([68 - wiggle * 0.5, 122, 152 - wiggle * 0.5, 174], start=12, end=172, fill=main, width=3)
    d.arc([74 + wiggle * 0.4, 110, 146 + wiggle * 0.4, 160], start=20, end=160, fill=main, width=3)
    # 垂下来一截晃动的松散线头
    tail_pts = [
        (142 + wiggle * 0.4, 142),
        (154 + wiggle * 0.9, 154),
        (158 + wiggle * 1.3, 168),
        (152 + wiggle * 1.6, 180),
    ]
    d.line(tail_pts, fill=dark, width=5, joint="curve")
    d.line(tail_pts, fill=main, width=3, joint="curve")



def draw_accessory(canvas: Image.Image, accessory: str, oy: int = 0, t: float = 0.0) -> None:
    """绘制好感度解锁的小头饰/配饰（真 alpha 透明叠加）。"""
    if not accessory or accessory == "none":
        return
    overlay = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(overlay)
    cx = WIN_W // 2

    if accessory == "bowtie":
        by = WIN_H // 2 + 23 + oy
        col = (224, 52, 68, 248)
        out = (128, 22, 34, 250)
        d.polygon([(cx, by), (cx - 15, by - 7), (cx - 15, by + 7)], fill=col, outline=out)
        d.polygon([(cx, by), (cx + 15, by - 7), (cx + 15, by + 7)], fill=col, outline=out)
        d.ellipse([cx - 4, by - 4, cx + 4, by + 4], fill=(248, 206, 86, 255), outline=out, width=1)
    elif accessory == "scarf":
        sy = WIN_H // 2 + 18 + oy
        col = (238, 122, 48, 245)
        stripe = (255, 226, 168, 235)
        out = (146, 62, 18, 245)
        d.rounded_rectangle([cx - 26, sy - 5, cx + 26, sy + 7], radius=5, fill=col, outline=out, width=2)
        d.line([(cx - 18, sy + 1), (cx + 18, sy + 1)], fill=stripe, width=2)
        sway = int(round(math.sin(t * 3.5) * 2.5))
        d.polygon(
            [(cx + 8, sy + 5), (cx + 21, sy + 5), (cx + 23 + sway, sy + 26), (cx + 11 + sway, sy + 26)],
            fill=col, outline=out,
        )
        d.line([(cx + 12 + sway // 2, sy + 21), (cx + 21 + sway // 2, sy + 21)], fill=stripe, width=2)
    elif accessory == "sunglasses":
        eye_y = WIN_H // 2 - 11 + oy
        lx, rx = cx - 15, cx + 15
        lens = (26, 30, 38, 225)
        frame = (18, 20, 24, 255)
        glare = (255, 255, 255, 195)
        d.rounded_rectangle([lx - 12, eye_y - 9, lx + 12, eye_y + 9], radius=5, fill=lens, outline=frame, width=2)
        d.rounded_rectangle([rx - 12, eye_y - 9, rx + 12, eye_y + 9], radius=5, fill=lens, outline=frame, width=2)
        d.line([(lx + 12, eye_y - 2), (rx - 12, eye_y - 2)], fill=frame, width=3)
        d.line([(lx - 12, eye_y - 3), (lx - 19, eye_y - 5)], fill=frame, width=2)
        d.line([(rx + 12, eye_y - 3), (rx + 19, eye_y - 5)], fill=frame, width=2)
        d.line([(lx - 7, eye_y - 5), (lx - 1, eye_y + 1)], fill=glare, width=2)
        d.line([(rx - 7, eye_y - 5), (rx - 1, eye_y + 1)], fill=glare, width=2)
    elif accessory == "straw_hat":
        hy = WIN_H // 2 - 43 + oy
        straw = (242, 206, 118, 250)
        straw_dark = (176, 132, 52, 250)
        ribbon = (218, 58, 66, 250)
        d.ellipse([cx - 34, hy - 3, cx + 34, hy + 13], fill=straw, outline=straw_dark, width=2)
        d.pieslice([cx - 21, hy - 20, cx + 21, hy + 12], start=180, end=360, fill=straw, outline=straw_dark, width=2)
        d.rectangle([cx - 20, hy - 3, cx + 20, hy + 3], fill=ribbon)
    elif accessory == "santa_hat":
        hy = WIN_H // 2 - 42 + oy
        red = (216, 42, 52, 252)
        red_out = (132, 18, 26, 250)
        white = (252, 250, 248, 255)
        w_out = (186, 182, 178, 235)
        bob = int(round(math.sin(t * 4.2) * 2.0))
        d.polygon(
            [(cx - 22, hy + 2), (cx - 6, hy - 20), (cx + 10, hy - 24), (cx + 28, hy - 14 + bob), (cx + 15, hy - 8), (cx + 22, hy + 2)],
            fill=red, outline=red_out,
        )
        d.rounded_rectangle([cx - 25, hy - 1, cx + 25, hy + 10], radius=5, fill=white, outline=w_out, width=1)
        d.ellipse([cx + 23, hy - 19 + bob, cx + 35, hy - 7 + bob], fill=white, outline=w_out, width=1)

    canvas.alpha_composite(overlay)


def draw_carried_mouse(
    canvas: Image.Image,
    mouse_img: Image.Image,
    facing: int,
    oy: int = 0,
    t: float = 0.0,
) -> None:
    """小黑抓到老鼠后叼在嘴边炫耀送给主人的视觉效果。"""
    mini = mouse_img.resize((42, 42), Image.LANCZOS)
    if facing < 0:
        mini = mini.transpose(Image.FLIP_LEFT_RIGHT)
    sway = math.sin(t * 9.5) * 8.0
    mini = mini.rotate(sway, resample=Image.BICUBIC, expand=False)
    cx = WIN_W // 2 + (8 if facing > 0 else -8)
    cy = WIN_H // 2 + 6 + oy
    canvas.alpha_composite(mini, (cx - 21, cy - 16))


def draw_dizzy_effect(canvas: Image.Image, oy: int = 0, t: float = 0.0) -> None:
    """被拎起来回晃晕后，头顶旋转的金星与晕眩光圈。"""
    overlay = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(overlay)
    cx = WIN_W // 2
    cy = WIN_H // 2 - 52 + oy
    d.ellipse([cx - 28, cy - 8, cx + 28, cy + 8], outline=(255, 215, 95, 195), width=2)
    for i in range(3):
        ang = t * 5.2 + i * (math.tau / 3.0)
        sx = cx + math.cos(ang) * 28.0
        sy = cy + math.sin(ang) * 8.0
        r = 5.5 if math.sin(ang) >= 0 else 4.0
        col = (255, 224, 82, 245) if i % 2 == 0 else (130, 212, 255, 240)
        pts = [
            (sx, sy - r), (sx + r * 0.35, sy - r * 0.35),
            (sx + r, sy), (sx + r * 0.35, sy + r * 0.35),
            (sx, sy + r), (sx - r * 0.35, sy + r * 0.35),
            (sx - r, sy), (sx - r * 0.35, sy - r * 0.35),
        ]
        d.polygon(pts, fill=col)
    canvas.alpha_composite(overlay)




def _draw_music_note(
    d: ImageDraw.ImageDraw,
    x: float,
    y: float,
    color: tuple[int, int, int, int],
    double: bool = False,
    scale: float = 1.0,
) -> None:
    """绘制矢量音符（♪ 或 ♫），不依赖系统字体字形。"""
    r = 3.2 * scale
    stem = 11.5 * scale
    if not double:
        d.ellipse([x - r, y - r * 0.78, x + r, y + r * 0.78], fill=color)
        sx = x + r * 0.75
        d.line([(sx, y), (sx, y - stem)], fill=color, width=max(1, int(round(1.8 * scale))))
        d.line([(sx, y - stem), (sx + 5.0 * scale, y - stem + 3.2 * scale)], fill=color, width=max(1, int(round(2.0 * scale))))
    else:
        dx = 7.5 * scale
        d.ellipse([x - r, y - r * 0.75, x + r, y + r * 0.75], fill=color)
        d.ellipse([x + dx - r, y - 1.5 * scale - r * 0.75, x + dx + r, y - 1.5 * scale + r * 0.75], fill=color)
        sx1, sx2 = x + r * 0.7, x + dx + r * 0.7
        d.line([(sx1, y), (sx1, y - stem)], fill=color, width=max(1, int(round(1.7 * scale))))
        d.line([(sx2, y - 1.5 * scale), (sx2, y - stem - 1.5 * scale)], fill=color, width=max(1, int(round(1.7 * scale))))
        d.line([(sx1, y - stem), (sx2, y - stem - 1.5 * scale)], fill=color, width=max(2, int(round(2.4 * scale))))


def draw_dance_effects(canvas: Image.Image, oy: int = 0, t: float = 0.0) -> None:
    """v13 搞笑跳舞特效：彩色飘浮音符 + 节拍舞台闪星 + 律动地面阴影光环。"""
    overlay = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(overlay)

    # 底部柔和迪斯科彩虹地板光环（随节拍缩放）
    beat = abs(math.sin(t * 9.5))
    halo_colors = [
        (255, 110, 175, 58),
        (95, 205, 255, 58),
        (255, 210, 80, 58),
        (165, 125, 255, 58),
    ]
    hc = halo_colors[int(t * 4.0) % len(halo_colors)]
    rx = 46 + int(beat * 12)
    ry = 11 + int(beat * 3)
    d.ellipse([WIN_W // 2 - rx, 182 - ry, WIN_W // 2 + rx, 182 + ry], fill=hc)

    # 4 个循环飘浮上升的彩色音符
    note_specs = (
        (0.0,  -62, (255, 92, 148), False),
        (0.27,  58, (64, 188, 255), True),
        (0.54, -48, (255, 196, 48), True),
        (0.79,  48, (158, 116, 255), False),
    )
    for phase_off, x_off, rgb, is_dbl in note_specs:
        p = (t * 0.72 + phase_off) % 1.0
        nx = WIN_W // 2 + x_off + math.sin(p * math.pi * 2.5 + phase_off * 6.0) * 8.0
        ny = 128 + oy - p * 74.0
        alpha = int(255 * math.sin(p * math.pi))
        if alpha > 12:
            _draw_music_note(d, nx, ny, (rgb[0], rgb[1], rgb[2], alpha), double=is_dbl, scale=0.95 + 0.15 * beat)

    # 3 颗节拍小闪星
    for i in range(3):
        ang = t * 3.8 + i * (math.pi * 2.0 / 3.0)
        sx = WIN_W // 2 + math.cos(ang) * 64.0
        sy = 96 + oy + math.sin(ang * 1.4) * 26.0
        sr = 3.5 + 2.2 * abs(math.sin(t * 9.5 + i))
        sc = (255, 232, 110, 220) if i % 2 == 0 else (255, 155, 210, 210)
        d.line([(sx - sr, sy), (sx + sr, sy)], fill=sc, width=2)
        d.line([(sx, sy - sr), (sx, sy + sr)], fill=sc, width=2)

    canvas.alpha_composite(overlay)


def _draw_fishing_catch_icon(
    d: ImageDraw.ImageDraw,
    catch_key: str,
    x: float,
    y: float,
    t: float,
) -> None:
    """在鱼钩上方绘制钓上来的战利品（小鱼干 / 金锦鲤 / 破拖鞋 / 空易拉罐）。"""
    if catch_key == "koi":
        # 稀有金锦鲤（亮金橙色 + 白色斑点 + 金光闪烁）
        d.ellipse([x - 14, y - 7, x + 11, y + 7], fill=(255, 178, 36, 255), outline=(185, 92, 12, 255), width=2)
        d.polygon([(x + 9, y), (x + 19, y - 8), (x + 17, y), (x + 19, y + 8)], fill=(255, 206, 72, 255), outline=(185, 92, 12, 255))
        d.ellipse([x - 4, y - 4, x + 2, y + 1], fill=(255, 244, 214, 240))
        d.ellipse([x - 10, y - 3, x - 7, y], fill=(32, 26, 22, 255))
        # 金色闪光十字
        sr = 4.5 + 1.5 * abs(math.sin(t * 12.0))
        for gx, gy in ((x - 14, y - 11), (x + 14, y - 10)):
            d.line([(gx - sr, gy), (gx + sr, gy)], fill=(255, 235, 110, 240), width=2)
            d.line([(gx, gy - sr), (gx, gy + sr)], fill=(255, 235, 110, 240), width=2)
    elif catch_key == "slipper":
        # 神秘蓝白破拖鞋（搞笑整活）
        d.rounded_rectangle([x - 13, y - 6, x + 13, y + 6], radius=5, fill=(92, 152, 222, 255), outline=(42, 74, 122, 255), width=2)
        d.arc([x - 7, y - 10, x + 7, y + 4], start=180, end=360, fill=(242, 246, 252, 255), width=4)
        d.line([(x + 5, y - 4), (x + 10, y + 3)], fill=(54, 86, 130, 220), width=1)
    elif catch_key == "can":
        # 空易拉罐
        d.rounded_rectangle([x - 7, y - 10, x + 7, y + 10], radius=3, fill=(208, 216, 226, 255), outline=(92, 102, 116, 255), width=2)
        d.rectangle([x - 6, y - 4, x + 6, y + 3], fill=(224, 82, 76, 240))
        d.ellipse([x - 5, y - 11, x + 5, y - 8], fill=(238, 242, 248, 255), outline=(110, 118, 130, 255), width=1)
    else:
        # 肥美蓝银小鱼
        d.ellipse([x - 12, y - 6, x + 10, y + 6], fill=(116, 186, 236, 255), outline=(48, 96, 146, 255), width=2)
        d.polygon([(x + 8, y), (x + 16, y - 6), (x + 16, y + 6)], fill=(142, 204, 246, 255), outline=(48, 96, 146, 255))
        d.ellipse([x - 8, y - 2, x - 5, y + 1], fill=(24, 30, 38, 255))


def draw_fishing_scene(
    canvas: Image.Image,
    fishing_phase: str,
    fishing_catch: Optional[str],
    facing: int,
    cx: int,
    cy: int,
    cat_w: int,
    cat_h: int,
    t: float,
) -> None:
    """v13 桌面钓鱼动态前景：任务栏水波涟漪 + 精准锚定鱼竿尖的鱼线 + 红白浮漂 + 水花 + 钓获物。"""
    overlay = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(overlay)

    # 精准映射 320x320 原图上的竹竿尖端像素坐标
    if fishing_phase == "pull":
        raw_x, raw_y = 275.0, 54.0
    else:
        raw_x, raw_y = 293.0, 92.0

    scale_x = cat_w / 320.0
    scale_y = cat_h / 320.0
    # facing > 0 时猫水平翻转（朝左），facing <= 0 时保持原图（朝右）
    if facing > 0:
        tip_x = cx + (320.0 - raw_x) * scale_x
        pond_x = max(24.0, tip_x - 16.0)
        dir_sign = -1.0
    else:
        tip_x = cx + raw_x * scale_x
        pond_x = min(WIN_W - 24.0, tip_x + 16.0)
        dir_sign = 1.0
    tip_y = cy + raw_y * scale_y
    pond_y = 186.0

    # 1. 水波涟漪（底部任务栏边缘一汪半透明小水塘）
    d.ellipse(
        [pond_x - 24, pond_y - 7, pond_x + 24, pond_y + 7],
        fill=(128, 204, 248, 120),
        outline=(225, 246, 255, 190),
        width=1,
    )
    rip_speed = 1.6 if fishing_phase == "bite" else 0.7
    for ring_i in range(2):
        rp = (t * rip_speed + ring_i * 0.5) % 1.0
        rrx = 6 + rp * 20
        rry = 2 + rp * 6
        ralpha = int(195 * (1.0 - rp))
        d.ellipse(
            [pond_x - rrx, pond_y - rry, pond_x + rrx, pond_y + rry],
            outline=(235, 250, 255, ralpha),
            width=1,
        )

    # 2. 浮漂位置与状态
    if fishing_phase == "wait":
        bob_x = pond_x + math.sin(t * 2.4) * 2.5
        bob_y = pond_y - 2.0 + math.sin(t * 3.6) * 2.4
    elif fishing_phase == "bite":
        bob_x = pond_x + math.sin(t * 34.0) * 3.5
        bob_y = pond_y + 2.5 + abs(math.sin(t * 16.0)) * 3.0
    elif fishing_phase == "pull":
        bob_x = pond_x - dir_sign * 4.0 + math.sin(t * 38.0) * 2.0
        bob_y = pond_y - 26.0 - abs(math.sin(t * 12.0)) * 8.0
    else:  # celebrate
        bob_x = tip_x + dir_sign * 6.0
        bob_y = tip_y + 38.0 + math.sin(t * 6.0) * 4.0

    # 3. 鱼线（二次贝塞尔曲线：等待时轻垂，咬钩/拉竿时绷直微抖）
    mid_x = (tip_x + bob_x) * 0.5 + (dir_sign * 5.0 if fishing_phase == "wait" else math.sin(t * 40.0) * 1.6)
    mid_y = (tip_y + bob_y) * 0.5 + (10.0 if fishing_phase == "wait" else 1.5)
    pts = []
    steps = 12
    for i in range(steps + 1):
        u = i / float(steps)
        px = (1 - u) ** 2 * tip_x + 2 * (1 - u) * u * mid_x + u ** 2 * bob_x
        py = (1 - u) ** 2 * tip_y + 2 * (1 - u) * u * mid_y + u ** 2 * bob_y
        pts.append((px, py))
    line_col = (245, 250, 255, 225) if fishing_phase in ("bite", "pull") else (220, 232, 242, 195)
    d.line(pts, fill=line_col, width=1)

    # 4. 红白浮漂 / 飞溅水花 / 钓获物
    if fishing_phase in ("wait", "bite"):
        # 红白浮漂
        d.ellipse([bob_x - 3.5, bob_y - 5.5, bob_x + 3.5, bob_y + 1.5], fill=(238, 66, 62, 255), outline=(92, 24, 24, 230), width=1)
        d.ellipse([bob_x - 3.2, bob_y - 0.5, bob_x + 3.2, bob_y + 4.5], fill=(250, 250, 252, 255), outline=(120, 128, 138, 220), width=1)

    if fishing_phase == "bite":
        # 四溅水花水滴
        for di in range(5):
            ang = -math.pi * 0.15 - di * (math.pi * 0.7 / 4.0)
            dist = 7.0 + ((t * 28.0 + di * 3.0) % 11.0)
            dx = pond_x + math.cos(ang) * dist
            dy = pond_y + math.sin(ang) * dist * 1.15
            d.ellipse([dx - 2, dy - 2, dx + 2, dy + 2], fill=(225, 246, 255, 235))
        # 醒目红黄感叹号提示
        ax, ay = pond_x, pond_y - 26.0 - abs(math.sin(t * 14.0)) * 5.0
        d.ellipse([ax - 8, ay - 8, ax + 8, ay + 8], fill=(255, 78, 68, 245), outline=(255, 244, 180, 255), width=2)
        d.line([(ax, ay - 4), (ax, ay + 1)], fill=(255, 255, 255, 255), width=2)
        d.ellipse([ax - 1.2, ay + 3, ax + 1.2, ay + 5.2], fill=(255, 255, 255, 255))
    elif fishing_phase == "pull":
        # 水花飞溅 + 鱼线末端的亮银水珠
        for di in range(4):
            dx = pond_x + (di - 1.5) * 6.0
            dy = pond_y - 4.0 - abs(math.sin(t * 18.0 + di)) * 12.0
            d.ellipse([dx - 2, dy - 2, dx + 2, dy + 2], fill=(220, 244, 255, 230))
        d.ellipse([bob_x - 3, bob_y - 3, bob_x + 3, bob_y + 3], fill=(255, 244, 168, 230))
    elif fishing_phase == "celebrate":
        _draw_fishing_catch_icon(d, fishing_catch or "fish", bob_x, bob_y, t)

    canvas.alpha_composite(overlay)


def composite_frame(
    cat: Image.Image,
    state: str,
    t: float,
    step: str = "",
    progress: Optional[dict] = None,
    prefs: Optional[dict] = None,
    say_text: str = "",
    phys_state: str = "ground",
    pounce_state: str = "idle",
    facing: int = 1,
    hearts: Optional[list] = None,
    sparkles: Optional[list] = None,
    fish_image: Optional[Image.Image] = None,
    fish_pos: Optional[tuple[int, int]] = None,
    yarn_image: Optional[Image.Image] = None,
    yarn_pos: Optional[tuple[int, int]] = None,
    yarn_rot: float = 0.0,
    squish_progress: float = 0.0,
    chasing: bool = False,
    box_state: Optional[str] = None,  # None / "hiding" / "popped"
    tangled_color: Optional[tuple[int, int, int]] = None,
    tug_lean: float = 0.0,
    focus_glasses: bool = False,
    snack_type: Optional[str] = None,
    fishbone_alpha: float = 0.0,
    catnip_active: bool = False,
    accessory: str = "none",
    carried_mouse: Optional[Image.Image] = None,
    dizzy_active: bool = False,
    dancing: bool = False,
    fishing_phase: Optional[str] = None,
    fishing_catch: Optional[str] = None,
    say_clickable: bool = False,
    say_source: str = "",
    active_agent_count: int = 0,
) -> Image.Image:
    """合成一帧逻辑尺寸 RGBA 画布（保留真 alpha 供分层窗口使用）。"""
    canvas = Image.new("RGBA", (WIN_W, WIN_H), (0, 0, 0, 0))

    ox, oy = 0, 0
    if state == "sleeping":
        oy = 6
    elif state == "done":
        phase = (t % 3.0) / 3.0
        if phase < 0.32:
            oy = -int(round(20 * math.sin(phase / 0.32 * math.pi)))

    if phys_state == "dragged":
        oy += 8
    elif phys_state == "falling":
        oy += int(math.sin(t * 12) * 2)
    elif phys_state == "landing":
        oy += 6

    if pounce_state == "windup":
        oy += 10
    elif pounce_state == "pouncing":
        ox += facing * 20

    # 拔河时的后仰角力与轻微震动
    tilt_deg = 0.0
    if abs(tug_lean) > 0.02:
        shake = math.sin(t * 42.0) * 2.0 * min(1.0, abs(tug_lean))
        ox += int(round(-tug_lean * 8.0 + shake))
        oy += 3
        tilt_deg = max(-14.0, min(14.0, tug_lean * 12.0))
    elif dancing:
        # v13 搞笑跳舞：魔性节拍弹跳 + 左右摇摆
        tilt_deg = math.sin(t * 9.5) * 9.5
        oy -= int(abs(math.sin(t * 9.5)) * 10.0)
    elif fishing_phase is not None:
        # v13 持竿钓鱼：给鱼竿前方留出宽敞水塘空间
        ox += 14 if facing > 0 else -14
        if fishing_phase == 'pull':
            ox += int(round(math.sin(t * 36.0) * 2.0))
    elif catnip_active:
        # 猫薄荷上头时欢快左右摇晃+小蹦跳
        tilt_deg = math.sin(t * 11.0) * 11.0
        oy -= int(abs(math.sin(t * 8.5)) * 7.0)

    # 纸箱模式：躲在箱子里下沉，只露脑袋和眼睛；蹦出时向上跃起
    if box_state == "hiding":
        oy += 22
    elif box_state == "popped":
        oy -= 16

    cat_to_draw = cat.transpose(Image.FLIP_LEFT_RIGHT) if facing > 0 else cat

    # 缩放（扑击 + Q 弹捏猫形变）
    sx, sy = 1.0, 1.0
    if pounce_state == "windup":
        sx *= 1.10
        sy *= 0.85
    elif pounce_state == "pouncing":
        sx *= 1.22
        sy *= 0.92
    if 0.0 < squish_progress < 1.0:
        qx, qy = compute_squish_scale(squish_progress)
        sx *= qx
        sy *= qy

    if abs(sx - 1.0) > 0.01 or abs(sy - 1.0) > 0.01:
        cw, ch = cat_to_draw.size
        nw = max(20, int(round(cw * sx)))
        nh = max(20, int(round(ch * sy)))
        cat_to_draw = cat_to_draw.resize((nw, nh), Image.LANCZOS)
        # 底部锚点固定：压扁时向下贴地而不是向中心漂浮
        oy += (ch - nh) // 2

    if abs(tilt_deg) > 0.5:
        cat_to_draw = cat_to_draw.rotate(tilt_deg, resample=Image.BICUBIC, expand=False)

    cx = (WIN_W - cat_to_draw.width) // 2 + ox
    cy = (WIN_H - cat_to_draw.height) // 2 + 12 + oy
    canvas.alpha_composite(cat_to_draw, (cx, cy))

    # 被毛线缠住彩蛋画在猫身前
    if tangled_color is not None:
        draw_yarn_tangle(canvas, tangled_color, t)

    if box_state is None and state != "sleeping" and not chasing and not dancing and fishing_phase is None:
        if accessory and accessory != "none":
            draw_accessory(canvas, accessory, oy=oy, t=t)
        if focus_glasses and state == "idle" and phys_state == "ground" and accessory != "sunglasses":
            draw_focus_glasses(canvas, oy=oy)

    if carried_mouse is not None and box_state is None:
        draw_carried_mouse(canvas, carried_mouse, facing=facing, oy=oy, t=t)

    if dizzy_active:
        draw_dizzy_effect(canvas, oy=oy, t=t)

    if dancing and box_state is None:
        draw_dance_effects(canvas, oy=oy, t=t)

    if fishing_phase is not None and box_state is None:
        draw_fishing_scene(
            canvas, fishing_phase, fishing_catch, facing,
            cx, cy, cat_to_draw.width, cat_to_draw.height, t,
        )

    # 纸箱画在猫身前，形成钻箱子露头的效果
    if box_state is not None:
        draw_cardboard_box(canvas, t=t)

    if say_text:
        draw_say_bubble(canvas, say_text, clickable=say_clickable, state=state, source=say_source)

    draw_status_strip(canvas, step, progress, prefs, active_count=active_agent_count)

    if fishbone_alpha > 0.01:
        draw_fishbone(canvas, fishbone_alpha)

    if fish_pos is not None:
        if snack_type in ("treat", "catnip"):
            draw_snack_item(canvas, snack_type, fish_pos)
        elif fish_image is not None:
            canvas.alpha_composite(fish_image, fish_pos)

    if yarn_image is not None and yarn_pos is not None:
        yarn_rotated = yarn_image.rotate(yarn_rot % 360, resample=Image.BICUBIC, expand=False)
        canvas.alpha_composite(yarn_rotated, yarn_pos)

    if sparkles:
        draw_sparkles(canvas, sparkles)

    if hearts:
        draw_hearts(canvas, hearts)

    return canvas


def draw_status_strip(
    canvas: Image.Image,
    step: str,
    progress: Optional[dict],
    prefs: Optional[dict],
    active_count: int = 0,
) -> None:
    if prefs is None:
        prefs = DEFAULT_PREFS
    if not prefs.get("show_strip", True):
        return
    if not step and not progress and active_count <= 1:
        return

    compact = prefs.get("compact", False)
    show_text = prefs.get("show_step_text", True) and not compact
    show_bar = prefs.get("show_progress_bar", True)
    show_count = prefs.get("show_count", True)
    if not (show_text or show_bar or show_count):
        return

    d = ImageDraw.Draw(canvas)
    text_color = (60, 60, 60, 255)
    font = get_font(pick_cjk_font_path(), 13)

    pad_x = 8
    bar_h = 4
    bar_w = WIN_W - 2 * pad_x
    strip_top = WIN_H - 22

    def _measure(s: str) -> float:
        try:
            return float(d.textlength(s, font=font))
        except AttributeError:
            return float(len(s) * 7)

    def _fit_text(s: str, max_w: float) -> str:
        if _measure(s) <= max_w:
            return s
        ell = "…"
        ell_w = _measure(ell)
        out = ""
        for ch in s:
            if _measure(out + ch) + ell_w > max_w:
                break
            out += ch
        return (out + ell) if out else ell

    right_txt = ""
    if progress and show_count and progress.get("show_count", True):
        cur = progress.get("current", 0)
        total = progress.get("total", 1)
        right_txt = progress.get("label") or f"{cur}/{total}"
    if active_count > 1:
        badge_txt = f"{active_count}任务"
        right_txt = f"{right_txt}·{badge_txt}" if right_txt else badge_txt
    right_w = _measure(right_txt) if right_txt else 0.0

    has_step = bool(show_text and step)
    if has_step:
        if right_txt:
            max_step_w = max(24.0, bar_w - right_w - 6.0)
            text = _fit_text(step, max_step_w)
            tx = pad_x
        else:
            text = _fit_text(step, float(bar_w))
            tx = max(pad_x, int((WIN_W - _measure(text)) / 2))
        d.text((tx, strip_top - 2), text, fill=text_color, font=font)

    if progress and show_bar:
        total = max(1, int(progress.get("total", 1)))
        cur = max(0, min(int(progress.get("current", 0)), total))
        ratio = cur / total
        bar_y = WIN_H - 7
        d.rounded_rectangle(
            [pad_x, bar_y, pad_x + bar_w, bar_y + bar_h],
            radius=2,
            fill=(220, 220, 220, 255),
        )
        fill_w = max(2, int(bar_w * ratio)) if ratio > 0 else 0
        if fill_w > 2:
            d.rounded_rectangle(
                [pad_x, bar_y, pad_x + fill_w, bar_y + bar_h],
                radius=2,
                fill=(80, 80, 80, 255),
            )

    if right_txt:
        col = (59, 130, 246, 255) if active_count > 1 else text_color
        rx = (WIN_W - pad_x - right_w) if has_step else max(pad_x, int((WIN_W - right_w) / 2))
        d.text((rx, strip_top - 2), right_txt, fill=col, font=font)


def draw_say_bubble(
    canvas: Image.Image,
    text: str,
    clickable: bool = False,
    state: str = "idle",
    source: str = "",
) -> None:
    if not text:
        return
    d = ImageDraw.Draw(canvas)
    font = get_font(pick_cjk_font_path(), 14)

    max_text_w = WIN_W - 46
    lines: list[str] = []
    cur = ""
    for ch in text:
        test = cur + ch
        try:
            w = d.textlength(test, font=font)
        except AttributeError:
            w = len(test) * 14
        if w > max_text_w and cur:
            lines.append(cur)
            cur = ch
        else:
            cur = test
    if cur:
        lines.append(cur)
    lines = lines[:3]

    try:
        bbox = font.getbbox("喵")
        line_h = (bbox[3] - bbox[1]) + 5
    except Exception:
        line_h = 19

    text_w = 0.0
    for ln in lines:
        try:
            text_w = max(text_w, d.textlength(ln, font=font))
        except AttributeError:
            text_w = max(text_w, len(ln) * 14)

    pad = 10
    bw = int(text_w) + pad * 2
    bh = line_h * len(lines) + pad * 2 - 6
    x0 = max(6, (WIN_W - bw) // 2)
    y0 = 8
    x1 = min(WIN_W - 6, x0 + bw)
    y1 = y0 + bh

    if state == "waiting":
        border_col = (245, 158, 11, 255)
    elif state == "failed":
        border_col = (239, 68, 68, 255)
    elif state == "done" and (clickable or source):
        border_col = (16, 185, 129, 255)
    elif clickable:
        border_col = (59, 130, 246, 255)
    else:
        border_col = (40, 40, 40, 255)
    tail_x = x0 + max(10, bw // 3)
    d.polygon(
        [(tail_x, y1 - 2), (tail_x + 12, y1 + 11), (tail_x + 22, y1 - 2)],
        fill=(255, 255, 255, 255),
        outline=border_col,
    )
    d.rounded_rectangle(
        [x0, y0, x1, y1],
        radius=10,
        fill=(255, 255, 255, 255),
        outline=border_col,
        width=2,
    )

    ty = y0 + pad - 3
    for ln in lines:
        d.text((x0 + pad, ty), ln, fill=(45, 45, 45, 255), font=font)
        ty += line_h

    badge = source_badge(source) if source else ""
    if badge:
        bfont = get_font(pick_cjk_font_path(), 9)
        try:
            btw = int(d.textlength(badge, font=bfont))
        except Exception:
            btw = len(badge) * 6
        px0 = max(4, x0 - 2)
        py0 = max(2, y0 - 6)
        px1 = px0 + btw + 8
        py1 = py0 + 13
        pill_fill = border_col if border_col != (40, 40, 40, 255) else (59, 130, 246, 255)
        d.rounded_rectangle([px0, py0, px1, py1], radius=5, fill=pill_fill, outline=(255, 255, 255, 255), width=1)
        d.text((px0 + 4, py0 + 1), badge, fill=(255, 255, 255, 255), font=bfont)

    if clickable:
        # 右上角可点击跳转角标（蓝底/状态色白色 ↗ 矢量图标）
        bx = min(WIN_W - 8, x1 - 1)
        by = max(8, y0 + 1)
        badge_fill = border_col if border_col != (40, 40, 40, 255) else (59, 130, 246, 255)
        d.ellipse(
            [bx - 6, by - 6, bx + 6, by + 6],
            fill=badge_fill,
            outline=(255, 255, 255, 255),
            width=1,
        )
        d.line([(bx - 2.5, by + 2.5), (bx + 2.5, by - 2.5)], fill=(255, 255, 255, 255), width=2)
        d.line(
            [(bx - 0.5, by - 2.5), (bx + 2.5, by - 2.5), (bx + 2.5, by + 0.5)],
            fill=(255, 255, 255, 255),
            width=2,
        )


def draw_hearts(canvas: Image.Image, hearts: list[dict], now: Optional[float] = None) -> None:
    if not hearts:
        return
    if now is None:
        now = time.time()
    d = ImageDraw.Draw(canvas)
    for h in hearts:
        age = now - h["t0"]
        if age >= HEART_LIFETIME:
            continue
        progress = age / HEART_LIFETIME
        y = h["y"] - HEART_RISE_SPEED * age
        x = h["x"] + math.sin(age * 4) * HEART_SWAY_AMP * progress
        size = int(HEART_START_SIZE + (HEART_END_SIZE - HEART_START_SIZE) * progress)
        alpha = 255 if progress <= 0.6 else int(255 * (1 - (progress - 0.6) / 0.4))
        r = size // 2
        color = (255, 80, 100, alpha)
        d.ellipse([x - r, y - r, x, y], fill=color)
        d.ellipse([x, y - r, x + r, y], fill=color)
        d.polygon([(x - r, y - 1), (x + r, y - 1), (x, y + r)], fill=color)


def draw_sparkles(canvas: Image.Image, sparkles: list[dict], now: Optional[float] = None) -> None:
    """绘制四芒星解压/庆祝粒子。"""
    if not sparkles:
        return
    if now is None:
        now = time.time()
    d = ImageDraw.Draw(canvas)
    for s in sparkles:
        age = now - s["t0"]
        if age >= SPARKLE_LIFETIME:
            continue
        p = age / SPARKLE_LIFETIME
        x = s["x"] + s["vx"] * age
        y = s["y"] + s["vy"] * age + 40.0 * age * age
        r = max(2, int(round(s.get("size", 7) * (1.0 - 0.5 * p))))
        alpha = int(255 * (1.0 - p))
        rgb = s.get("color", (255, 210, 70))
        color = (rgb[0], rgb[1], rgb[2], max(0, min(255, alpha)))
        pts = [
            (x, y - r), (x + r * 0.3, y - r * 0.3),
            (x + r, y), (x + r * 0.3, y + r * 0.3),
            (x, y + r), (x - r * 0.3, y + r * 0.3),
            (x - r, y), (x - r * 0.3, y - r * 0.3),
        ]
        d.polygon(pts, fill=color)


def to_bgra(rgba: Image.Image) -> bytes:
    r, g, b, a = rgba.split()
    r = ImageChops.multiply(r, a)
    g = ImageChops.multiply(g, a)
    b = ImageChops.multiply(b, a)
    return Image.merge("RGBA", (b, g, r, a)).tobytes()


def to_hardcut_rgb(rgba: Image.Image) -> Image.Image:
    rgb = Image.new("RGB", rgba.size, (0, 255, 0))
    mask = rgba.getchannel("A").point(lambda v: 255 if v >= 128 else 0)
    rgb.paste(rgba.convert("RGB"), mask=mask)
    return rgb
