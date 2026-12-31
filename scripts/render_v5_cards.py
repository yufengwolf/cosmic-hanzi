"""为 v5 扩充的 577 张天体卡生成程序化示意卡图（3:4 满幅，768×1024 + 450×600）。

豆包生图服务暂不可用（502）时的兜底；按类别给差异化视觉：
  - 小行星：不规则岩质/金属小天体 + 陨石坑 + 明暗终止线
  - 彗星：冰质彗核 + 彗发 + 尘埃尾与离子尾
  - 星云：多层柔光气云 + 暗尘带 + 嵌入亮星
  - 星团：中心密集的星群 + 柔光核
  - 星系：倾斜旋臂/椭圆星系 + 明亮核心
  - 多星系统：2～4 颗不同光谱色亮星 + 衍射星芒
每张图以卡片 ID 作确定性种子，构图/配色/星野各不相同，0 重复。
"""
from __future__ import annotations

import hashlib
import json
import math
import random
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

ROOT = Path(__file__).resolve().parent.parent
QUEUE = ROOT / "scripts/expansion-v5-queue.json"
W, H = 768, 1024
Y, X = np.mgrid[0:H, 0:W].astype(np.float32)


def seed_of(s: str) -> int:
    return int.from_bytes(hashlib.sha256(s.encode()).digest()[:8], "big")


def glow_layer(cx, cy, rx, ry, color, peak=200, power=2.0):
    d = ((X - cx) / rx) ** 2 + ((Y - cy) / ry) ** 2
    a = np.clip(1 - d, 0, 1) ** power * (peak / 255.0)
    return np.stack([np.full_like(a, c) for c in color], axis=-1), a


def composite(base, color, alpha):
    a = alpha[..., None]
    return base * (1 - a) + np.array(color, dtype=np.float32) * a


def make_bg(rng, tint):
    cx, cy = W * rng.uniform(.25, .75), H * rng.uniform(.25, .75)
    arr = np.zeros((H, W, 3), dtype=np.float32)
    arr[:] = (4, 7, 17)
    for _ in range(3):
        c, a = glow_layer(cx + rng.uniform(-180, 180), cy + rng.uniform(-220, 220),
                          rng.uniform(240, 520), rng.uniform(300, 620), tint,
                          peak=rng.uniform(18, 40), power=1.6)
        arr = composite(arr, c, a)
    return arr


def add_stars(arr, rng, n=420):
    im = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8))
    d = ImageDraw.Draw(im, "RGBA")
    for _ in range(n):
        x, y = rng.randrange(W), rng.randrange(H)
        r = rng.choices([0.6, 1.0, 1.5, 2.2], [55, 30, 12, 3])[0]
        a = rng.randint(40, 215)
        col = rng.choice([(225, 238, 255), (255, 245, 225), (200, 222, 255)])
        d.ellipse((x - r, y - r, x + r, y + r), fill=(*col, a))
    return np.asarray(im, dtype=np.float32)


def finish(arr, rng):
    arr = add_stars(arr, rng)
    # 卡片 ID 唯一微星（保证 MD5 不重复）
    for i in range(3):
        x, y = rng.randrange(W), rng.randrange(H)
        arr[max(0, y - 1):y + 2, max(0, x - 1):x + 2] = (255, 255, 255)
    return Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), "RGB")


def draw_rock(im, rng, cx, cy, R, base, icy=False):
    d = ImageDraw.Draw(im, "RGBA")
    n = rng.randint(11, 17)
    pts = []
    phase = rng.uniform(0, 2 * math.pi)
    for i in range(n):
        a = 2 * math.pi * i / n + phase
        rr = R * rng.uniform(.76, 1.12)
        pts.append((cx + math.cos(a) * rr, cy + math.sin(a) * rr))
    # 主体 + 阴影层
    d.polygon(pts, fill=(*base, 255))
    shadow = tuple(int(c * .42) for c in base)
    d.polygon([(cx + (x - cx) * .99 + R * .24, cy + (y - cy) * .99 + R * .10) for x, y in pts],
              fill=(*shadow, 120))
    for _ in range(rng.randint(14, 26)):
        a = rng.uniform(0, 2 * math.pi)
        dist = R * math.sqrt(rng.random()) * .76
        x, y = cx + math.cos(a) * dist, cy + math.sin(a) * dist
        r = rng.uniform(5, R * .16)
        dark = tuple(max(0, int(c * rng.uniform(.45, .72))) for c in base)
        light = tuple(min(255, int(c * 1.15 + 18)) for c in base)
        d.ellipse((x - r, y - r, x + r, y + r), fill=(*dark, 190), outline=(*light, 120), width=2)
    if icy:
        for _ in range(6):
            a = rng.uniform(0, 2 * math.pi)
            x, y = cx + math.cos(a) * R * .6, cy + math.sin(a) * R * .6
            d.line((x, y, x + rng.uniform(-40, 40), y + rng.uniform(-40, 40)),
                   fill=(190, 225, 255, 90), width=2)
    return im


def asteroid_card(item, rng):
    tint = rng.choice([(120, 110, 95), (150, 135, 110), (95, 105, 120), (135, 120, 100)])
    arr = make_bg(rng, tint)
    base = np.array(rng.choice([(142, 130, 112), (168, 150, 124), (112, 110, 108),
                                (182, 162, 134), (124, 138, 148)]), dtype=np.float32)
    icy = "冰" in item["name"] or rng.random() < .2
    cx, cy = W * rng.uniform(.44, .56), H * rng.uniform(.43, .53)
    R = rng.randint(120, 195)
    # 傅里叶不规则轮廓
    phase = rng.uniform(0, 2 * math.pi)
    harmonics = [(rng.uniform(.04, .12), rng.randint(2, 5), rng.uniform(0, 2 * math.pi)) for _ in range(3)]
    dx, dy = X - cx, Y - cy
    ang = np.arctan2(dy, dx)
    rad = np.full_like(ang, 1.0)
    for amp, k, ph in harmonics:
        rad += amp * np.sin(k * ang + ph)
    d = np.hypot(dx, dy) / (R * rad)
    mask = np.clip((1.02 - d) * 18, 0, 1)
    # 球面明暗：左上受光，右下阴影
    lx, ly = -0.62, -0.52
    nz = np.sqrt(np.clip(1 - np.minimum(d, 1) ** 2, 0, 1))
    lit = np.clip((dx / R * lx + dy / R * ly) * .75 + nz * .85 + .12, .10, 1.35)
    # 表面细纹
    tex = (np.sin(dx * .045 + rng.uniform(0, 6)) * np.cos(dy * .051 + rng.uniform(0, 6)) * .06
           + np.sin(dx * .11 - dy * .09) * .025)
    body = base[None, None, :] * (lit + tex)[..., None]
    # 冰质偏冷高光
    if icy:
        body = body * np.array([.88, .96, 1.12], dtype=np.float32)
    arr = arr * (1 - mask[..., None]) + body * mask[..., None]
    c, a = glow_layer(cx, cy, R * 2.3, R * 2.3, base.astype(int).tolist(), peak=45)
    arr = composite(arr, c, a * (1 - mask) * .7)
    im = finish(arr, rng)
    d_im = ImageDraw.Draw(im, "RGBA")
    for _ in range(rng.randint(14, 26)):
        a0 = rng.uniform(0, 2 * math.pi)
        dist = R * math.sqrt(rng.random()) * .68
        x, y = cx + math.cos(a0) * dist, cy + math.sin(a0) * dist
        r = rng.uniform(5, R * .13)
        dark = tuple(int(c * .52) for c in base)
        light = tuple(min(255, int(c * 1.28 + 22)) for c in base)
        d_im.ellipse((x - r, y - r, x + r, y + r), fill=(*dark, 150), outline=(*light, 130), width=2)
    return im


def comet_card(item, rng):
    tint = rng.choice([(90, 180, 220), (110, 160, 220), (150, 200, 230)])
    arr = make_bg(rng, tint)
    cx, cy = W * rng.uniform(.30, .42), H * rng.uniform(.32, .42)
    ang = rng.uniform(.35, .95)
    # 彗发
    c, a = glow_layer(cx, cy, 135, 135, (150, 225, 255), peak=210, power=1.8)
    arr = composite(arr, c, a)
    c, a = glow_layer(cx, cy, 60, 60, (230, 250, 255), peak=235)
    arr = composite(arr, c, a)
    # 长尾（沿远离太阳方向）
    dx, dy = math.cos(ang), math.sin(ang)
    for i in range(45):
        t = i / 45
        tx, ty = cx + dx * (40 + t * 620), cy + dy * (40 + t * 620)
        c, a = glow_layer(tx, ty, 40 + t * 130, 28 + t * 80,
                          (130, 210, 255) if i % 3 else (235, 225, 200),
                          peak=55 * (1 - t), power=1.5)
        arr = composite(arr, c, a)
    im = finish(arr, rng)
    d = ImageDraw.Draw(im, "RGBA")
    # 离子尾细丝
    for k in range(5):
        off = rng.uniform(-45, 45)
        ex, ey = cx + dx * 690 + off, cy + dy * 690 + off * .6
        d.line((cx, cy, ex, ey), fill=(165, 225, 255, rng.randint(28, 60)), width=rng.randint(1, 3))
    d.ellipse((cx - 12, cy - 12, cx + 12, cy + 12), fill=(255, 255, 248, 255))
    return im


def nebula_card(item, rng):
    palettes = [((255, 120, 160), (110, 160, 255), (255, 210, 140)),
                ((120, 220, 255), (170, 120, 255), (255, 150, 200)),
                ((255, 160, 90), (200, 90, 140), (110, 190, 255)),
                ((130, 255, 200), (90, 150, 255), (255, 230, 160))]
    pal = rng.choice(palettes)
    arr = make_bg(rng, pal[0])
    cx, cy = W * rng.uniform(.4, .6), H * rng.uniform(.4, .6)
    for _ in range(9):
        col = rng.choice(pal)
        ox, oy = cx + rng.uniform(-210, 210), cy + rng.uniform(-260, 260)
        c, a = glow_layer(ox, oy, rng.uniform(120, 300), rng.uniform(150, 360), col,
                          peak=rng.uniform(65, 145), power=1.7)
        arr = composite(arr, c, a)
    # 暗尘带
    for _ in range(3):
        ox, oy = cx + rng.uniform(-140, 140), cy + rng.uniform(-160, 160)
        arr = composite(arr, (6, 8, 18), glow_layer(ox, oy, rng.uniform(70, 150),
                                                    rng.uniform(120, 220), (1, 1, 1), peak=160)[1])
    im = finish(arr, rng)
    d = ImageDraw.Draw(im, "RGBA")
    for _ in range(14):
        x, y = cx + rng.uniform(-220, 220), cy + rng.uniform(-260, 260)
        r = rng.uniform(1.2, 3.0)
        d.ellipse((x - r, y - r, x + r, y + r), fill=(255, 250, 240, 220))
    return im


def cluster_card(item, rng):
    tint = rng.choice([(130, 175, 255), (255, 215, 150), (180, 190, 255)])
    arr = make_bg(rng, tint)
    cx, cy = W * rng.uniform(.42, .58), H * rng.uniform(.40, .55)
    c, a = glow_layer(cx, cy, 260, 260, tint, peak=90, power=1.8)
    arr = composite(arr, c, a)
    im = finish(arr, rng)
    d = ImageDraw.Draw(im, "RGBA")
    for _ in range(rng.randint(90, 150)):
        r0 = abs(rng.gauss(0, 125))
        ang = rng.uniform(0, 2 * math.pi)
        x, y = cx + math.cos(ang) * r0, cy + math.sin(ang) * r0 * rng.uniform(.8, 1.2)
        rad = rng.choices([0.8, 1.4, 2.2, 3.2], [50, 32, 14, 4])[0]
        col = rng.choice([(225, 238, 255), (255, 240, 205), (190, 215, 255), (255, 210, 170)])
        d.ellipse((x - rad, y - rad, x + rad, y + rad), fill=(*col, rng.randint(140, 255)))
    return im


def galaxy_card(item, rng):
    tint = np.array(rng.choice([(190, 205, 255), (255, 215, 175), (210, 190, 255)]), dtype=np.float32)
    arr = make_bg(rng, tint.astype(int).tolist())
    cx, cy = W * .5, H * .48
    tilt = rng.uniform(.30, .68)
    rot = rng.uniform(-.6, .6)
    cr, sr = math.cos(rot), math.sin(rot)
    dx, dy = X - cx, Y - cy
    ux = dx * cr + dy * sr
    uy = (-dx * sr + dy * cr) / tilt
    r = np.hypot(ux, uy)
    th = np.arctan2(uy, ux)
    scale = rng.uniform(150, 220)
    spiral = rng.random() < .78
    if spiral:
        arms = 0.0
        for arm in range(2):
            twist = th - arm * math.pi - 2.1 * np.log(r / 28 + 1)
            arms += np.exp(-((np.sin(twist / 2)) ** 2) / .045)
        arms *= np.exp(-((r / scale) ** 1.4)) * np.clip((r - 12) / 40, 0, 1)
    else:
        arms = np.exp(-((r / scale) ** 2)) * .6
    disk = np.exp(-((r / (scale * 1.25)) ** 2)) * .55
    density = np.clip(arms * .75 + disk, 0, 1)
    arr = composite(arr, tint, density * .78)
    core = np.exp(-((r / 55) ** 2)) * .95
    arr = composite(arr, (255, 244, 218), core)
    im = finish(arr, rng)
    d = ImageDraw.Draw(im, "RGBA")
    for _ in range(rng.randint(40, 90)):
        a0 = rng.uniform(0, 2 * math.pi)
        rr = rng.uniform(20, scale * 1.4)
        lx, ly = rr * math.cos(a0), rr * math.sin(a0) * tilt
        x = cx + lx * cr - ly * sr
        y = cy + lx * sr + ly * cr
        rad = rng.uniform(.7, 1.8)
        d.ellipse((x - rad, y - rad, x + rad, y + rad), fill=(255, 250, 240, rng.randint(90, 200)))
    return im


def multi_card(item, rng):
    cols = [(130, 195, 255), (255, 225, 165), (255, 165, 120), (220, 235, 255)]
    n = rng.randint(2, 4)
    arr = make_bg(rng, cols[0])
    centers = []
    for i in range(n):
        if i == 0:
            cx, cy = W * .46, H * .47
        else:
            a = 2 * math.pi * i / n + rng.uniform(-.3, .3)
            dist = rng.uniform(130, 190)
            cx, cy = W * .46 + math.cos(a) * dist, H * .47 + math.sin(a) * dist
        col = cols[i % len(cols)]
        c, a = glow_layer(cx, cy, 145, 145, col, peak=175, power=2.0)
        arr = composite(arr, c, a)
        centers.append((cx, cy, col))
    im = finish(arr, rng)
    d = ImageDraw.Draw(im, "RGBA")
    for cx, cy, col in centers:
        for ang in (0, 90):
            ln = 110 if ang == 0 else 90
            dx, dy = math.cos(math.radians(ang)) * ln, math.sin(math.radians(ang)) * ln
            d.line((cx - dx, cy - dy, cx + dx, cy + dy), fill=(*col, 140), width=2)
        d.ellipse((cx - 13, cy - 13, cx + 13, cy + 13), fill=(255, 255, 250, 255))
    return im


RENDER = {
    "asteroid": asteroid_card, "comet": comet_card, "nebula": nebula_card,
    "cluster": cluster_card, "galaxy": galaxy_card, "multiple_star": multi_card,
}


def main():
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", help="只重渲染指定类别，逗号分隔")
    ap.add_argument("--force", action="store_true", help="覆盖已有卡图")
    args = ap.parse_args()
    only = set(args.only.split(",")) if args.only else None
    items = [i for i in json.loads(QUEUE.read_text(encoding="utf-8"))
             if only is None or i["category"] in only]
    made = 0
    for item in items:
        big = ROOT / item["big"]
        thumb = ROOT / item["thumb"]
        if not args.force and big.exists() and thumb.exists():
            continue
        rng = random.Random(seed_of(item["id"]))
        im = RENDER[item["category"]](item, rng)
        big.parent.mkdir(parents=True, exist_ok=True)
        thumb.parent.mkdir(parents=True, exist_ok=True)
        im.save(big, "WEBP", quality=88, method=4)
        im.resize((450, 600), Image.LANCZOS).save(thumb, "WEBP", quality=86, method=4)
        made += 1
        if made % 100 == 0:
            print("rendered", made, "/", len(items), flush=True)
    print("done, newly rendered:", made, "total queue:", len(items))


if __name__ == "__main__":
    main()
