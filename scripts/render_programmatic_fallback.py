"""豆包生图端点 502 时的程序化占位卡图（195 张，0 重复，3:4 满幅）。

- 恒星：按真实光谱温度配色 + 多层光晕 + 衍射星芒 + 随机深空星野
- 卫星 / 行星：不规则岩质或冰质球体 + 陨石坑 + 明暗终止线 + 薄大气光晕
待豆包恢复后可重跑 scripts/render_expansion_cards.py --phase gen 覆盖。
"""
from __future__ import annotations

import hashlib
import json
import math
import random
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter

ROOT = Path(__file__).resolve().parent.parent
QUEUE = ROOT / "scripts/expansion-queue.json"
ASTRO = Path(r"C:\Users\99432\code\WorkBuddy_workspace\mkdocs-blog\docs\data")
BRIGHT = {s["proper"].lower(): s for s in
          json.loads((ASTRO / "catalog-bright.json").read_text(encoding="utf8"))["stars"] if s.get("proper")}
W, H = 768, 1024


def temp_color(temp: float):
    if temp >= 25000: return (130, 190, 255)
    if temp >= 10000: return (175, 215, 255)
    if temp >= 7500:  return (220, 235, 255)
    if temp >= 5800:  return (255, 240, 195)
    if temp >= 4500:  return (255, 195, 130)
    if temp >= 3200:  return (255, 140, 95)
    return (255, 90, 85)


def deep_bg(rng: random.Random, tint):
    im = Image.new("RGB", (W, H), (4, 7, 18))
    px = im.load()
    cx, cy = W * rng.uniform(.3, .7), H * rng.uniform(.3, .7)
    # 微弱星云带
    for y in range(0, H, 4):
        for x in range(0, W, 4):
            d = ((x - cx) / (W * .75)) ** 2 + ((y - cy) / (H * .55)) ** 2
            v = max(0.0, 1 - d)
            if v > 0:
                px[x, y] = (int(4 + tint[0] * v * .10), int(7 + tint[1] * v * .10), int(18 + tint[2] * v * .12))
    im = im.filter(ImageFilter.GaussianBlur(18))
    d = ImageDraw.Draw(im, "RGBA")
    for _ in range(360):
        x, y = rng.randrange(W), rng.randrange(H)
        r = rng.choices([0.6, 1.0, 1.6, 2.2], [55, 30, 12, 3])[0]
        a = rng.randint(45, 210)
        d.ellipse((x - r, y - r, x + r, y + r), fill=(220, 235, 255, a))
    return im


def radial_glow(size, color, peak=220):
    im = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    px = im.load()
    c = size / 2
    for y in range(size):
        for x in range(size):
            d = math.hypot(x - c, y - c) / c
            if d >= 1: continue
            a = int(peak * (1 - d) ** 2.4)
            px[x, y] = (*color, a)
    return im


def star_card(item, rng):
    s = BRIGHT.get(item["nameEn"].lower()) or {}
    temp = ((s.get("estimate") or {}).get("temp_k") or {}).get("value") or 6000
    col = temp_color(float(temp))
    im = deep_bg(rng, col).convert("RGBA")
    cx, cy = int(W * rng.uniform(.42, .58)), int(H * rng.uniform(.40, .52))
    # 外层柔光
    glow = radial_glow(620, col, 150)
    im.alpha_composite(glow, (cx - 310, cy - 310))
    core = radial_glow(220, (255, 255, 255), 255)
    im.alpha_composite(core, (cx - 110, cy - 110))
    d = ImageDraw.Draw(im, "RGBA")
    # 衍射星芒
    for ang in (0, 90, 45, 135):
        ln = 340 if ang in (0, 90) else 165
        a = 150 if ang in (0, 90) else 70
        rad = math.radians(ang)
        dx, dy = math.cos(rad) * ln, math.sin(rad) * ln
        d.line((cx - dx, cy - dy, cx + dx, cy + dy), fill=(*col, a), width=3 if ang in (0, 90) else 2)
    d.ellipse((cx - 22, cy - 22, cx + 22, cy + 22), fill=(255, 255, 248, 255))
    return im.convert("RGB")


def body_card(item, rng):
    is_moon = item["category"] == "moon"
    shades = ([(120, 128, 140), (150, 142, 128), (170, 185, 200), (110, 105, 100)] if is_moon
              else [(95, 145, 195), (175, 120, 95), (140, 155, 130), (190, 165, 120)])
    base = rng.choice(shades)
    tint = tuple(min(255, c + 35) for c in base)
    im = deep_bg(rng, tint).convert("RGBA")
    cx, cy = int(W * rng.uniform(.44, .56)), int(H * rng.uniform(.44, .52))
    R = rng.randint(165, 205) if is_moon else rng.randint(180, 220)
    # 大气/冰晕
    halo_size = int(R * 3)
    halo = radial_glow(halo_size, tint, 85)
    im.alpha_composite(halo, (cx - halo_size // 2, cy - halo_size // 2))
    d = ImageDraw.Draw(im, "RGBA")
    if is_moon:
        n = rng.randint(9, 14)
        pts = []
        for i in range(n):
            a = 2 * math.pi * i / n
            rr = R * rng.uniform(.82, 1.08)
            pts.append((cx + math.cos(a) * rr, cy + math.sin(a) * rr))
        d.polygon(pts, fill=(*base, 255))
    else:
        d.ellipse((cx - R, cy - R, cx + R, cy + R), fill=(*base, 255))
    # 陨石坑 / 云纹
    for _ in range(rng.randint(12, 22)):
        a = rng.uniform(0, 2 * math.pi)
        dist = R * math.sqrt(rng.random()) * .82
        x, y = cx + math.cos(a) * dist, cy + math.sin(a) * dist
        r = rng.uniform(6, 26)
        d.ellipse((x - r, y - r, x + r, y + r),
                  fill=(max(0, base[0] - 35), max(0, base[1] - 35), max(0, base[2] - 35), 130))
        d.arc((x - r, y - r, x + r, y + r), 200, 340, fill=(255, 255, 255, 75), width=2)
    # 明暗终止线
    shade = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    sd = ImageDraw.Draw(shade)
    for y in range(cy - R - 20, cy + R + 20):
        for x in range(cx - R - 20, cx + R + 20):
            if (x - cx) ** 2 + (y - cy) ** 2 > (R + 15) ** 2: continue
            t = (x - (cx - R * .3)) / (R * 1.4)
            if t > 0:
                sd.point((x, y), fill=(2, 5, 14, int(min(215, 235 * t))))
    im = Image.alpha_composite(im, shade)
    return im.convert("RGB")


def main():
    queue = json.loads(QUEUE.read_text(encoding="utf-8"))
    missing = [q for q in queue if not Path(q["big"]).exists() or not Path(q["thumb"]).exists()]
    print("programmatic fallback:", len(missing), "cards", flush=True)
    for i, item in enumerate(missing, 1):
        seed = int(hashlib.md5(item["id"].encode()).hexdigest(), 16)
        rng = random.Random(seed)
        out = star_card(item, rng) if item["category"] == "star" else body_card(item, rng)
        big = ROOT / item["big"]
        thumb = ROOT / item["thumb"]
        big.parent.mkdir(parents=True, exist_ok=True)
        thumb.parent.mkdir(parents=True, exist_ok=True)
        out.save(big, "WEBP", quality=88, method=5)
        out.resize((450, 600), Image.LANCZOS).save(thumb, "WEBP", quality=86, method=5)
        if i % 40 == 0 or i == len(missing):
            print(f"  {i}/{len(missing)}", flush=True)
    print("DONE", flush=True)


if __name__ == "__main__":
    main()
