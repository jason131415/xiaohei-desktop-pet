"""统一小黑所有姿态与动画帧的毛发色温与明度，严格保护金色瞳孔、粉色耳内/肉垫与白色胸毛。"""
from __future__ import annotations

import os
from PIL import Image

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
REF_PATH = os.path.join(BASE_DIR, "assets", "rig", "sit_whole.png")

TARGETS = [
    os.path.join(BASE_DIR, "assets", "frames", "frame_5_wave.png"),
    os.path.join(BASE_DIR, "assets", "frames", "frame_6_paw.png"),
    os.path.join(BASE_DIR, "assets", "rig", "pose_run.png"),
    os.path.join(BASE_DIR, "assets", "rig", "pose_run_0.png"),
    os.path.join(BASE_DIR, "assets", "rig", "pose_run_1.png"),
    os.path.join(BASE_DIR, "assets", "rig", "pose_run_2.png"),
    os.path.join(BASE_DIR, "assets", "rig", "pose_run_3.png"),
    os.path.join(BASE_DIR, "assets", "rig", "pose_dangle.png"),
    os.path.join(BASE_DIR, "assets", "rig", "pose_sleep.png"),
    os.path.join(BASE_DIR, "assets", "rig", "pose_stretch.png"),
]


def _is_fur_pixel(r: int, g: int, b: int, a: int) -> bool:
    if a < 120:
        return False
    # 排除白色胸毛与亮高光
    if r > 138 and g > 138 and b > 138:
        return False
    # 排除金色虹膜
    if r > 105 and (r - b) > 30 and g > 75:
        return False
    # 排除粉色耳内、鼻头与肉垫
    if r > 108 and (r - g) > 15 and b > 70:
        return False
    # 暗部毛发与轮廓灰黑区
    return r <= 145 and g <= 145 and b <= 145


def _fur_stats(img: Image.Image) -> tuple[float, float, float]:
    px = img.load()
    w, h = img.size
    sr = sg = sb = cnt = 0
    for y in range(h):
        for x in range(w):
            r, g, b, a = px[x, y]
            if _is_fur_pixel(r, g, b, a):
                sr += r
                sg += g
                sb += b
                cnt += 1
    if cnt == 0:
        return (62.0, 61.0, 59.0)
    return (sr / cnt, sg / cnt, sb / cnt)


def normalize_image(path: str, ref_rgb: tuple[float, float, float]) -> tuple[tuple[int, int, int], tuple[int, int, int]]:
    img = Image.open(path).convert("RGBA")
    before = _fur_stats(img)
    rr, rg, rb = ref_rgb
    br, bg, bb = before

    kr = rr / max(1.0, br)
    kg = rg / max(1.0, bg)
    kb = rb / max(1.0, bb)

    px = img.load()
    w, h = img.size
    for y in range(h):
        for x in range(w):
            r, g, b, a = px[x, y]
            if not _is_fur_pixel(r, g, b, a):
                continue
            nr = max(0, min(255, int(round(r * kr))))
            ng = max(0, min(255, int(round(g * kg))))
            nb = max(0, min(255, int(round(b * kb))))
            px[x, y] = (nr, ng, nb, a)

    img.save(path)
    after = _fur_stats(img)
    return (int(round(br)), int(round(bg)), int(round(bb))), (
        int(round(after[0])), int(round(after[1])), int(round(after[2]))
    )


def main() -> None:
    ref = Image.open(REF_PATH).convert("RGBA")
    ref_rgb = _fur_stats(ref)
    print(f"Reference sit_whole fur RGB: ({ref_rgb[0]:.1f}, {ref_rgb[1]:.1f}, {ref_rgb[2]:.1f})")
    for path in TARGETS:
        if not os.path.isfile(path):
            continue
        before, after = normalize_image(path, ref_rgb)
        print(f"  {os.path.basename(path):18s} {before} -> {after}")


if __name__ == "__main__":
    main()
