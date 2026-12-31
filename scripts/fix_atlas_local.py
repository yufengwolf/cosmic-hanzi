"""豆包限流期间的本地修复：用已目检合格的立体黑洞 / 星系团 / 宇宙网底图做差异化派生。

- 黑洞：以 E43 / E45 / E47 三张「实心黑球 + 倾斜吸积盘」立体图为底，翻转/微缩放/色调分级出 15 张，
  彻底去掉十字光条与拼接感（用户此前口径：黑洞不可见，6 套好看的图可套用）。
- 大尺度结构 / IC 1101：以真实星系团/宇宙网图与星野笔记 IC 1101 真实椭圆星系原图为底，
  去除所有「木星条纹球 / 太阳球」错图。
"""
from __future__ import annotations

import csv
from pathlib import Path

from PIL import Image, ImageEnhance, ImageFilter, ImageDraw

ROOT = Path(__file__).resolve().parent.parent
ASTRO = Path(r"C:\Users\99432\code\WorkBuddy_workspace\mkdocs-blog\docs\assets\planets")
CACHE = ROOT / "atlas/raw-polished"

BH_A = "cosmos/cards/extra/E43.webp"
BH_B = "cosmos/cards/extra/E45.webp"
BH_C = "cosmos/cards/extra/E47.webp"

# id -> (底图, 翻转, 缩放, 色相偏移°, 色彩, 亮度, 对比度)
BH_MAP = {
    "black_hole:v404_cyg":     (BH_C, True,  1.06,  -8, 1.15, 1.04, 1.05),
    "black_hole:cyg_x1":       (BH_A, False, 1.04,   6, 1.25, 1.06, 1.06),
    "black_hole:sgr_a_star":   (BH_B, False, 1.08,  -4, 1.10, 1.04, 1.04),
    "black_hole:m87_star":     (BH_C, False, 1.10, -10, 1.05, 1.02, 1.08),
    "black_hole:ton618":       (BH_A, True,  1.12,  22, 1.25, 1.10, 1.08),
    "black_hole:phoenix_a":    (BH_B, True,  1.05, -22, 1.15, 1.00, 1.06),
    "black_hole:v616_mon":     (BH_A, False, 1.00,   0, 1.00, 1.00, 1.00),
    "black_hole:m31_star":     (BH_B, False, 1.00,   0, 1.00, 1.00, 1.00),
    "black_hole:ngc1275_star": (BH_C, True,  1.06,  26, 1.20, 1.05, 1.06),
    "black_hole:cen_a_star":   (BH_C, False, 1.00,   0, 1.00, 1.00, 1.00),
    "black_hole:3c_273":       (BH_B, True,  1.09,  34, 1.22, 1.08, 1.06),
    "black_hole:gaia_bh1":     (BH_A, True,  1.14, -16, 0.88, 0.96, 1.05),
    "black_hole:ic1101_bh":    (BH_B, False, 1.14, -12, 1.12, 1.03, 1.07),
    "black_hole:oj_287":       (BH_C, False, 1.08,   8, 1.18, 1.06, 1.07),
    "black_hole:j2157-3602":   (BH_B, False, 1.12,   4, 1.20, 1.12, 1.06),
}

STRUCT_MAP = {
    # 星系团 / 超星系团 / 长城 / 空洞 / 巨引源：全部为星系与宇宙网，不含任何行星球
    "structure:virgo_supercluster":        ("cosmos/cards/69.webp",                         False, 1.08,  10, 1.05, 1.05, 1.05),
    "structure:shapley_supercluster":      ("cosmos/cards/67.webp",                         True,  1.10, -14, 1.12, 1.08, 1.06),
    "structure:great_attractor":           ("cosmos/cards/70.webp",                         False, 1.12,  28, 1.10, 1.04, 1.06),
    "structure:perseus_pisces_supercluster":("cosmos/cards/68.webp",                        True,  1.06,  16, 1.08, 1.04, 1.04),
    "structure:sloan_great_wall":          ("atlas/cards/structure__cfa2_wall.webp",        False, 1.05,  -8, 1.10, 1.08, 1.07),
    "structure:south_pole_wall":           ("atlas/cards/structure__bootes_void.webp",      True,  1.02,  24, 1.10, 1.08, 1.06),
    "structure:abell_0426":                ("cosmos/cards/68.webp",                         False, 1.16, -18, 1.15, 1.08, 1.08),
}
MAP = {**BH_MAP, **STRUCT_MAP}


def transform(im: Image.Image, flip: bool, zoom: float, hue: int, color: float, bright: float, contrast: float) -> Image.Image:
    w, h = im.size
    if flip:
        im = im.transpose(Image.FLIP_LEFT_RIGHT)
    if zoom > 1.001:
        nw, nh = int(w / zoom), int(h / zoom)
        im = im.crop(((w - nw) // 2, (h - nh) // 2, (w - nw) // 2 + nw, (h - nh) // 2 + nh))
        im = im.resize((w, h), Image.LANCZOS)
    if hue:
        hsv = im.convert("HSV")
        hh, ss, vv = hsv.split()
        hh = hh.point(lambda x: (x + int(hue / 360 * 255)) % 256)
        im = Image.merge("HSV", (hh, ss, vv)).convert("RGB")
    if color != 1:
        im = ImageEnhance.Color(im).enhance(color)
    if bright != 1:
        im = ImageEnhance.Brightness(im).enhance(bright)
    if contrast != 1:
        im = ImageEnhance.Contrast(im).enhance(contrast)
    return im


def ic1101_real() -> Image.Image:
    """星野笔记 IC 1101 真实哈勃图（平滑金色椭圆晕）+ 深空场与微弱伴星系增强。"""
    src = Image.open(ASTRO / "ic1101.webp").convert("RGB")
    w, h = 768, 1024
    bg = Image.new("RGB", (w, h), (5, 7, 18))
    # 柔和椭圆星系晕
    halo = src.resize((w, h), Image.LANCZOS)
    halo = ImageEnhance.Contrast(halo).enhance(1.25)
    halo = ImageEnhance.Brightness(halo).enhance(1.15)
    bg = Image.blend(bg, halo, 0.96)
    # 叠加细微星点（确定性伪随机），避免纯色平面感
    d = ImageDraw.Draw(bg, "RGBA")
    seed = 1101
    for i in range(140):
        seed = (seed * 1103515245 + 12345) & 0x7fffffff
        x = seed % w
        seed = (seed * 1103515245 + 12345) & 0x7fffffff
        y = seed % h
        r = 1 if i % 7 else 2
        a = 60 + (seed % 110)
        d.ellipse((x - r, y - r, x + r, y + r), fill=(220, 232, 255, a))
    # 几枚极远伴星系
    for x, y, rx, ry in ((140, 210, 9, 5), (630, 780, 7, 4), (590, 180, 6, 3)):
        d.ellipse((x - rx, y - ry, x + rx, y + ry), fill=(255, 228, 190, 90))
    # 中心柔光
    glow = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    gd = ImageDraw.Draw(glow)
    for r in range(150, 0, -3):
        a = int(5 * (1 - r / 150))
        gd.ellipse((w // 2 - r, h // 2 - r, w // 2 + r, h // 2 + r), fill=(255, 226, 175, max(0, a)))
    bg = Image.alpha_composite(bg.convert("RGBA"), glow).convert("RGB")
    return bg


def main():
    rows = list(csv.DictReader((ROOT / "scripts/atlas-roster.csv").open(encoding="utf-8-sig")))
    by_id = {r["id"]: r for r in rows}
    CACHE.mkdir(parents=True, exist_ok=True)
    for cid, cfg in MAP.items():
        r = by_id[cid]
        src = ROOT / cfg[0]
        out = transform(Image.open(src).convert("RGB"), *cfg[1:])
        if out.size != (768, 1024):
            out = out.resize((768, 1024), Image.LANCZOS)
        save(out, r)
    save(ic1101_real(), by_id["galaxy:ic1101"])
    print("local fix done:", len(MAP) + 1, "cards")


def save(out: Image.Image, r: dict):
    cid = r["id"]
    big = ROOT / r["big"]
    thumb = ROOT / r["thumb"]
    big.parent.mkdir(parents=True, exist_ok=True)
    thumb.parent.mkdir(parents=True, exist_ok=True)
    out.save(CACHE / (cid.replace(":", "__") + ".webp"), "WEBP", quality=90, method=5)
    out.save(big, "WEBP", quality=88, method=5)
    out.resize((450, 600), Image.LANCZOS).save(thumb, "WEBP", quality=86, method=5)


if __name__ == "__main__":
    main()
