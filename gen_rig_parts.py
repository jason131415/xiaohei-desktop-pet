"""从小黑坐姿基准帧自动拆分 2D 程序化骨骼图层（assets/rig/）。

输出图层（320x320 同画布坐标系，运行时按锚点变换合成，无接缝无重影）：
  - body.png        身体（不含尾巴，颈部略向上延展防歪头露缝）
  - tail.png        独立翘尾巴（严格沿臀尾透明缝切出，绕根部旋转不带出臀毛）
  - head_base.png   头部（不含左右耳，眼眶内部填充平滑金色虹膜供动态瞳孔追踪）
  - head_blink.png  闭眼/睡眠头部（不含左右耳）
  - head_yawn.png   打哈欠头部（不含左右耳）
  - head_lick.png   舔嘴头部（不含左右耳）
  - ear_left.png    左耳独立层（与头部无重影，支持灵动抖耳）
  - ear_right.png   右耳独立层（与头部无重影，支持灵动抖耳）
  - rig_meta.json   各部件锚点与眼球边界元数据
"""
from __future__ import annotations

import json
import os
from collections import deque
from PIL import Image, ImageChops

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
FRAMES_DIR = os.path.join(BASE_DIR, "assets", "frames")
RIG_DIR = os.path.join(BASE_DIR, "assets", "rig")


def _is_gold_eye(r: int, g: int, b: int, a: int) -> bool:
    return a > 200 and r > 140 and g > 95 and b < 120 and r > b + 45


def _detect_eyes(img: Image.Image) -> list[dict]:
    px = img.load()
    w, h = img.size
    seen = [[False] * w for _ in range(h)]
    comps = []
    for y in range(95, 165):
        for x in range(85, 235):
            if seen[y][x] or not _is_gold_eye(*px[x, y]):
                continue
            q = deque([(x, y)])
            seen[y][x] = True
            pts = []
            while q:
                cx, cy = q.popleft()
                pts.append((cx, cy))
                for dx in (-1, 0, 1):
                    for dy in (-1, 0, 1):
                        nx, ny = cx + dx, cy + dy
                        if 0 <= nx < w and 0 <= ny < h and not seen[ny][nx]:
                            if _is_gold_eye(*px[nx, ny]):
                                seen[ny][nx] = True
                                q.append((nx, ny))
            if len(pts) > 40:
                xs = [p[0] for p in pts]
                ys = [p[1] for p in pts]
                gold_rgb = [px[p[0], p[1]][:3] for p in pts]
                avg_r = sum(c[0] for c in gold_rgb) // len(gold_rgb)
                avg_g = sum(c[1] for c in gold_rgb) // len(gold_rgb)
                avg_b = sum(c[2] for c in gold_rgb) // len(gold_rgb)
                x0, y0, x1, y1 = min(xs), min(ys), max(xs), max(ys)
                comps.append({
                    "cx": (x0 + x1) / 2.0,
                    "cy": (y0 + y1) / 2.0,
                    "x0": x0,
                    "y0": y0,
                    "x1": x1,
                    "y1": y1,
                    "iris_rgb": [avg_r, avg_g, avg_b],
                })
    comps.sort(key=lambda c: c["cx"])
    if len(comps) < 2:
        return [
            {"cx": 134.0, "cy": 127.5, "rx": 17.0, "ry": 12.5, "x0": 117, "y0": 115, "x1": 151, "y1": 140, "iris_rgb": [212, 154, 48]},
            {"cx": 188.5, "cy": 124.0, "rx": 13.5, "ry": 12.0, "x0": 175, "y0": 112, "x1": 202, "y1": 136, "iris_rgb": [212, 154, 48]},
        ]
    out = []
    for c in (comps[0], comps[-1]):
        x0 = c["x0"] - 2
        x1 = c["x1"] + 7
        y0 = c["y0"] - 3
        y1 = c["y1"] + 3
        out.append({
            "cx": (x0 + x1) / 2.0,
            "cy": (y0 + y1) / 2.0,
            "rx": (x1 - x0) / 2.0,
            "ry": (y1 - y0) / 2.0,
            "x0": x0,
            "y0": y0,
            "x1": x1,
            "y1": y1,
            "iris_rgb": c["iris_rgb"],
        })
    return out


def _apply_mask(src: Image.Image, mask: Image.Image) -> Image.Image:
    r, g, b, a = src.split()
    new_a = ImageChops.multiply(a, mask)
    return Image.merge("RGBA", (r, g, b, new_a))


def _neck_y(x: int) -> float:
    dx = (x - 158.0) / 72.0
    return 172.0 - 10.0 * min(1.0, dx * dx)


def _build_ear_masks(w: int, h: int) -> tuple[Image.Image, Image.Image, Image.Image]:
    """返回 (left_ear_mask, right_ear_mask, head_no_ears_mask)，头部略覆盖耳根防露缝。"""
    lm = Image.new("L", (w, h), 0)
    rm = Image.new("L", (w, h), 0)
    hm = Image.new("L", (w, h), 0)
    lpx, rpx, hpx = lm.load(), rm.load(), hm.load()

    for y in range(h):
        for x in range(w):
            line_l = 102.0 - (x - 84.0) * (36.0 / 48.0)
            if x <= 136 and y <= line_l + 6.0:
                lpx[x, y] = 255
            line_r = 66.0 + (x - 174.0) * (34.0 / 36.0)
            if x >= 168 and y <= line_r + 6.0:
                rpx[x, y] = 255
            ny = _neck_y(x)
            if y <= ny + 3:
                in_ear_cut = (x <= 132 and y < line_l - 2.0) or (x >= 172 and y < line_r - 2.0)
                if not in_ear_cut:
                    if y <= ny - 3:
                        hpx[x, y] = 255
                    else:
                        hpx[x, y] = int(255 * (1.0 - (y - (ny - 3)) / 6.0))
    return lm, rm, hm


def _build_body_and_tail_masks(w: int, h: int) -> tuple[Image.Image, Image.Image]:
    """身体与尾巴蒙版：
    - 身体在颈肩范围 (96 <= x <= 206) 向上延伸 8px 垫在头后，完全无缝且不带胡须；
    - 尾巴沿臀尾天然透明缝 (x=220, y=222..236 -> x=210, y=266) 精确切出，绝不带出臀毛。
    """
    bm = Image.new("L", (w, h), 0)
    tm = Image.new("L", (w, h), 0)
    bpx, tpx = bm.load(), tm.load()

    for y in range(h):
        for x in range(w):
            ny = _neck_y(x)
            top_y = (ny - 8.0) if (96 <= x <= 206) else (ny + 3.0)

            # 精确沿臀尾缝隙切割：y<=236 在透明缝 x=220 切开，y=236..266 收拢到尾根 x=210
            if y <= 236:
                tail_edge_x = 220.0
            else:
                tail_edge_x = 220.0 - min(1.0, (y - 236.0) / 30.0) * 10.0

            if y >= top_y:
                is_tail_area = (y >= 222 and x >= tail_edge_x)
                if not is_tail_area:
                    if y < top_y + 4.0:
                        bpx[x, y] = int(255 * (y - top_y) / 4.0)
                    else:
                        bpx[x, y] = 255

            # 尾巴仅保留缝隙外侧，并在 y>=240 的尾根连接处向内多留 5px 藏于臀后防露缝
            inner_overlap = 5.0 if y >= 240 else 0.0
            if 222 <= y <= 268 and x >= tail_edge_x - inner_overlap:
                if x >= tail_edge_x:
                    tpx[x, y] = 255
                else:
                    tpx[x, y] = int(255 * (x - (tail_edge_x - inner_overlap)) / max(1.0, inner_overlap))

    return bm, tm


def _clear_pupils_to_iris(head_img: Image.Image, eyes: list[dict]) -> Image.Image:
    out = head_img.copy()
    px = out.load()
    w, h = out.size
    for eye in eyes:
        cx, cy = eye["cx"], eye["cy"]
        rx, ry = eye["rx"] * 0.88, eye["ry"] * 0.84
        ir, ig, ib = eye["iris_rgb"]
        for y in range(max(0, int(cy - ry - 2)), min(h, int(cy + ry + 3))):
            for x in range(max(0, int(cx - rx - 2)), min(w, int(cx + rx + 3))):
                nx = (x - cx) / max(1.0, rx)
                ny = (y - cy) / max(1.0, ry)
                dist2 = nx * nx + ny * ny
                if dist2 <= 0.82:
                    r, g, b, a = px[x, y]
                    if a < 180:
                        continue
                    if not _is_gold_eye(r, g, b, a):
                        shade = 1.08 - 0.22 * dist2
                        px[x, y] = (
                            max(0, min(255, int(ir * shade))),
                            max(0, min(255, int(ig * shade))),
                            max(0, min(255, int(ib * shade))),
                            a,
                        )
    return out


def generate_rig_assets() -> dict:
    os.makedirs(RIG_DIR, exist_ok=True)
    sit = Image.open(os.path.join(FRAMES_DIR, "frame_0_sit.png")).convert("RGBA")
    w, h = sit.size

    eyes = _detect_eyes(sit)
    left_ear_mask, right_ear_mask, head_mask = _build_ear_masks(w, h)
    body_mask, tail_mask = _build_body_and_tail_masks(w, h)

    body = _apply_mask(sit, body_mask)
    tail = _apply_mask(sit, tail_mask)
    ear_left = _apply_mask(sit, left_ear_mask)
    ear_right = _apply_mask(sit, right_ear_mask)
    head_raw = _apply_mask(sit, head_mask)
    head_base = _clear_pupils_to_iris(head_raw, eyes)

    body.save(os.path.join(RIG_DIR, "body.png"))
    tail.save(os.path.join(RIG_DIR, "tail.png"))
    ear_left.save(os.path.join(RIG_DIR, "ear_left.png"))
    ear_right.save(os.path.join(RIG_DIR, "ear_right.png"))
    head_base.save(os.path.join(RIG_DIR, "head_base.png"))

    expr_map = {
        "head_blink.png": "frame_1_blink.png",
        "head_yawn.png": "frame_2_yawn.png",
        "head_lick.png": "frame_3_lick.png",
    }
    for out_name, src_name in expr_map.items():
        src_path = os.path.join(FRAMES_DIR, src_name)
        src_img = Image.open(src_path).convert("RGBA") if os.path.isfile(src_path) else sit
        _apply_mask(src_img, head_mask).save(os.path.join(RIG_DIR, out_name))

    meta = {
        "canvas_size": [w, h],
        "neck_pivot": [158, 168],
        "tail_pivot": [213, 253],
        "left_ear_pivot": [110, 86],
        "right_ear_pivot": [190, 84],
        "eyes": eyes,
    }
    with open(os.path.join(RIG_DIR, "rig_meta.json"), "w", encoding="utf-8") as f:
        json.dump(meta, f, ensure_ascii=False, indent=2)
    return meta


if __name__ == "__main__":
    meta = generate_rig_assets()
    print("✓ Seamless rig assets regenerated in", RIG_DIR)
