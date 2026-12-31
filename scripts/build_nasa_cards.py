"""按 cosmic-roster.csv 的直径升序，为 72 张天体卡匹配星野笔记的 NASA 真实影像。

输出：
  cosmos/cards/<no:02d>.webp          768×1024（3:4 竖版）弹窗大图，满幅可直接导出/打印
  cosmos/cards/thumbs/<no:02d>.webp    450×600 列表缩略图
  scripts/nasa-card-map.json           来源与匹配审计表

源图：WorkBuddy_workspace/mkdocs-blog/docs/assets/planets/<星野笔记ID>.webp
未命中的 catalog 天体使用同类真实 NASA 影像作参考底图（见 FALLBACK）。
"""
from __future__ import annotations

import csv
import json
import math
import random
from pathlib import Path

from PIL import Image, ImageChops, ImageEnhance, ImageFilter, ImageDraw

ROOT = Path(__file__).resolve().parent.parent
ROSTER = ROOT / "scripts/cosmic-roster.csv"
NASA_DIR = Path(r"C:\Users\99432\code\WorkBuddy_workspace\mkdocs-blog\docs\assets\planets")
OUT_REF = ROOT / "cosmos/nasa"
OUT_BIG = ROOT / "cosmos/cards"
OUT_THUMB = OUT_BIG / "thumbs"
MAP_OUT = ROOT / "scripts/nasa-card-map.json"
BG_DIR = ROOT / "cosmos/bg-raw"
W, H = 768, 1024  # 3:4 竖版，与图鉴卡片容器同比例，满幅无留白

# 4 个 bright catalog 天体在星野笔记无独立 NASA 图，选同类真实影像作底图
FALLBACK = {
    "hip_8102": ("alphacen_a", "黄矮星同类参考：南门二A"),
    "hip_25930": ("vega", "蓝白亮星同类参考：织女星"),
    "hip_101243": ("mu_cephei", "红巨星同类参考：仙王座 μ"),
    "hip_89642": ("pollux", "橙红巨星同类参考：北河三"),
}

# 6 张黑洞：AI 生成绚丽黑洞可视化（纯黑圆形视界＋引力透镜吸积盘），名称可复用
BH_ASSETS = {
    43: ("cosmos/ai-raw/bh-01.png", "AI 生成 · 黑洞可视化（纯黑视界＋金橙吸积盘）"),
    44: ("cosmos/ai-raw/bh-02.png", "AI 生成 · 黑洞可视化（蓝紫电浆＋双极喷流）"),
    45: ("cosmos/ai-raw/bh-03.png", "AI 生成 · 黑洞可视化（赤金倾斜吸积盘）"),
    46: ("cosmos/ai-raw/bh-04.png", "AI 生成 · 黑洞可视化（冰蓝光子环＋侧视盘）"),
    47: ("cosmos/ai-raw/bh-05.png", "AI 生成 · 黑洞可视化（紫金类星体吸积盘）"),
    48: ("cosmos/ai-raw/bh-06.png", "AI 生成 · 黑洞可视化（白金高对比盘面）"),
}

# 1-12 行星/卫星：AI 按各自真实特征生成（纹理、大气、冰羽、条纹等）
AI_BODY_ASSETS = {
    1: ("cosmos/ai-raw/moon-phobos.png", "AI 生成 · 火卫一（土豆形不规则小卫星、斯蒂克尼陨石坑与沟槽）"),
    2: ("cosmos/ai-raw/moon-enceladus.png", "AI 生成 · 土卫二（亮白冰壳、蓝色虎纹裂隙与南极冰羽喷泉）"),
    3: ("cosmos/ai-raw/moon-europa.png", "AI 生成 · 木卫二（光滑冰壳、红褐色交错裂纹）"),
    4: ("cosmos/ai-raw/moon-lunar.png", "AI 生成 · 月球（月海、环形山与辐射纹）"),
    5: ("cosmos/ai-raw/moon-titan.png", "AI 生成 · 土卫六（浓厚橙金色甲烷雾霭大气球）"),
    6: ("cosmos/ai-raw/moon-ganymede.png", "AI 生成 · 木卫三（深色古老地形与浅色沟脊双色拼接）"),
    7: ("cosmos/ai-raw/planet-mercury.png", "AI 生成 · 水星（密布撞击坑的灰褐岩质行星）"),
    8: ("cosmos/ai-raw/planet-mars.png", "AI 生成 · 火星（锈红沙漠、水手号峡谷与极冠）"),
    9: ("cosmos/ai-raw/planet-venus.png", "AI 生成 · 金星（浓密金黄硫酸云与漩涡云带）"),
    10: ("cosmos/ai-raw/planet-earth.png", "AI 生成 · 地球（蓝色海洋、大陆、白云与大气辉光）"),
    11: ("cosmos/ai-raw/planet-saturn.png", "AI 生成 · 土星（奶油金云带与完整壮丽冰环）"),
    12: ("cosmos/ai-raw/planet-jupiter.png", "AI 生成 · 木星（橙白条纹带与大红斑）"),
}

# 13-42 恒星：每颗独立 ImageGen 绘制（不再母图复用），按光谱型配色与体积序递增取景占比
STAR_NOTES = {
    13: "AI 生成 · 红矮星（深红褐斑＋边缘耀斑）", 14: "AI 生成 · 红矮星（橙红强耀斑弧）",
    15: "AI 生成 · 红矮星（暗砖红星斑密布）", 16: "AI 生成 · 红矮星（锈红对流＋小日珥）",
    17: "AI 生成 · 红矮星（橙红黑子带＋赤道耀斑）", 18: "AI 生成 · 红矮星（琥珀橙颗粒＋极区耀斑）",
    19: "AI 生成 · 黄矮星（浅金细粒＋橙色边缘）", 20: "AI 生成 · 黄矮星（金黄黑子群＋光斑）",
    21: "AI 生成 · 黄矮星（太阳极紫外活跃区＋日珥）", 22: "AI 生成 · 黄矮星（暖黄白＋赤道橙带）",
    23: "AI 生成 · 黄矮星（琥珀金高对比爆发拱）", 24: "AI 生成 · 黄矮星（柠檬黄白炽核辉光）",
    25: "AI 生成 · 蓝超巨星（宝蓝蓝白辉核）", 26: "AI 生成 · 蓝超巨星（热电深蓝星风晕）",
    27: "AI 生成 · 蓝超巨星（冰蓝白＋同心光环）", 28: "AI 生成 · 蓝超巨星（蔚蓝钴斑亮带）",
    29: "AI 生成 · 蓝超巨星（蓝白衍射星芒）", 30: "AI 生成 · 蓝超巨星（苍蓝巨大柔纱包层）",
    31: "AI 生成 · 红巨星（琥珀橙平滑颗粒）", 32: "AI 生成 · 红巨星（焦橙大颗粒＋薄壳）",
    33: "AI 生成 · 红巨星（铜橙亮斑＋微尘絮）", 34: "AI 生成 · 红巨星（橘橙湍流＋外层气壳）",
    35: "AI 生成 · 红巨星（深焰橙红脉动环）", 36: "AI 生成 · 红巨星（深绯红巨型对流斑＋尾迹）",
    37: "AI 生成 · 红超巨星（猩红翻滚羽流）", 38: "AI 生成 · 红超巨星（血红烧沸巨斑）",
    39: "AI 生成 · 红超巨星（暗宝石红薄尘纱）", 40: "AI 生成 · 红超巨星（琥珀绯红膨胀壳）",
    41: "AI 生成 · 红超巨星（深红烈焰涡流）", 42: "AI 生成 · 红超巨星（暗绯红巨弧抛射）",
}


def ai_star_asset(no: int) -> tuple[str, str]:
    return (f"cosmos/ai-raw/star-{no}.png", STAR_NOTES.get(no, "AI 生成 · 恒星"))

# 大尺度结构 6 张：网上真实宇宙网 / 全天巡天图，经统一深空调色处理
WEB_STRUCTURES = {
    67: ("cosmos/web-raw/67-local-group.png", "网络宇宙网影像 · 本星系群引力纤维"),
    68: ("cosmos/web-raw/68-coma-cluster.jpg", "网络宇宙网影像 · 后发座星系团星系纤维"),
    69: ("cosmos/web-raw/69-virgo-cluster.jpg", "网络宇宙网影像 · 室女座星系团明亮节点"),
    70: ("cosmos/web-raw/70-laniakea.jpg", "网络暗物质纤维网 · 拉尼亚凯亚流动脉络"),
    71: ("cosmos/web-raw/71-great-wall.webp", "ESA 宇宙网艺术图 · 武仙-北冕座长城壁状纤维"),
    72: ("cosmos/web-raw/72-allsky.jpg", "网络全天巡天图 × ESA 宇宙网 · 可观测宇宙"),
}

# AI 天体统一留出明显星空背景：按体积序递增取景占比，主体约占画面 40%–50%
BODY_FRAC = {no: 0.60 + ((no - 1) % 6) * 0.014 for no in range(1, 13)}
BODY_FRAC[11] = 0.72  # 土星带完整冰环，留出环宽
STAR_FRAC = [0.60 + r * 0.02 for r in range(6)]
BH_FRAC = 0.68

# 49-54 星团：真实 NASA/天文摄影原图 + 低频豆包轻度润色（scripts/polish_clusters.py）
CLUSTER_POLISHED = {
    no: (f"cosmos/cluster-raw/polished/{no}.webp", "真实星团原图 × AI 轻度润色")
    for no in range(49, 55)
}

PROGRAM_OVERRIDES = {}


def is_isolated(im: Image.Image) -> bool:
    """判断是否黑底孤立主体（行星/卫星/恒星/带环行星/独立星系）。"""
    small = im.resize((24, 24)).convert("L")
    px = small.load()
    corner_lum = sum(px[x, y] for x, y in ((0, 0), (23, 0), (0, 23), (23, 23))) / 4
    center_lum = max(px[x, y] for x in range(8, 16) for y in range(8, 16))
    box = im.convert("L").point(lambda v: 255 if v > 20 else 0).getbbox()
    frac = max(box[2] - box[0], box[3] - box[1]) / max(im.size) if box else 0
    return corner_lum < 22 and center_lum > corner_lum + 40 and frac < 0.92


def bg_for(no: int, cid: str) -> Image.Image:
    """豆包生成的 3:4 深空背景，类内做镜像/位移/色偏/亮度差异化，压暗不抢主体。"""
    src = BG_DIR / f"{cid}.webp"
    if src.exists():
        im = Image.open(src).convert("RGB")
    else:
        im = Image.new("RGB", (W, H), (5, 7, 16))
    rank = (no - 1) % 6
    if rank % 2 == 1:
        im = im.transpose(Image.FLIP_LEFT_RIGHT)
    # 类内轻微取景位移，避免同组 6 张背景雷同
    dx = int((rank - 2.5) * W * 0.018)
    dy = int(((no * 3) % 5 - 2) * H * 0.014)
    if dx or dy:
        pad = max(abs(dx), abs(dy)) + 2
        im = im.crop((pad, pad, im.width - pad, im.height - pad))
        im = im.resize((W + pad * 2, H + pad * 2), Image.LANCZOS)
        im = im.crop((pad + dx, pad + dy, pad + dx + W, pad + dy + H))
    im = ImageEnhance.Brightness(im).enhance(0.62 + (rank % 3) * 0.06)
    r, g, b = im.split()
    gain = 1.0 + ((no % 5) - 2) * 0.035
    im = Image.merge("RGB", (
        r.point(lambda v: min(255, int(v * gain))),
        g,
        b.point(lambda v: min(255, int(v / max(gain, 0.5)))),
    ))
    # 中心适度压暗，避免背景亮涡与居中天体抢视觉；四周星云保持层次
    mask = Image.radial_gradient("L").resize((W, H)).point(lambda v: int(145 + 110 * (v / 255) ** 1.3))
    im = ImageChops.multiply(im, Image.merge("RGB", (mask, mask, mask)))
    return vignette(im, 0.20)


def vignette(im: Image.Image, strength: float = 0.22) -> Image.Image:
    w, h = im.size
    grad = Image.radial_gradient("L").resize((w, h))
    mask = grad.point(lambda v: int(255 * (1 - strength * (v / 255) ** 1.6)))
    dark = Image.new("RGB", (w, h), (3, 4, 10))
    return Image.composite(im, dark, mask)


def soft_black_lut(lo: int = 16, hi: int = 58):
    """把暗底平滑压到 0，亮部保留；避免硬阈值蒙版产生的锯齿边。"""
    lut = []
    for v in range(256):
        if v <= lo:
            lut.append(0)
        elif v >= hi:
            lut.append(v)
        else:
            t = (v - lo) / (hi - lo)
            lut.append(int(v * t * t))
    return lut * 3


def compose(src: Image.Image, no: int, cid: str = "", force_full: bool = False, zoom: float = 1.08,
            frac_override: float | None = None, isolated_override: bool | None = None) -> Image.Image:
    """3:4 竖版满幅：孤立天体 screen 融入豆包深空背景；满幅深空 cover 裁切保留细节。"""
    im = src.convert("RGB")
    isolated = False if force_full else (True if isolated_override else is_isolated(im))
    if isolated:
        box = im.convert("L").point(lambda v: 255 if v > 18 else 0).getbbox()
        if box:
            pad = int(min(im.size) * 0.025)
            x0, y0 = max(0, box[0] - pad), max(0, box[1] - pad)
            x1, y1 = min(im.width, box[2] + pad), min(im.height, box[3] + pad)
            crop = im.crop((x0, y0, x1, y1))
        else:
            crop = im
        aspect = crop.width / max(crop.height, 1)
        frac = frac_override or (0.64 if aspect > 1.18 else 0.56)
        scale = W * frac / max(crop.size)
        crop = crop.resize((int(crop.width * scale + 0.5), int(crop.height * scale + 0.5)), Image.LANCZOS)
        clean = crop.point(soft_black_lut()).filter(ImageFilter.GaussianBlur(0.4))
        bg = bg_for(no, cid)
        canvas = Image.new("RGB", (W, H), (0, 0, 0))
        cy = int(H * 0.44 - clean.height / 2)
        canvas.paste(clean, ((W - clean.width) // 2, cy))
        out = ImageChops.screen(bg, canvas)
    else:
        w, h = im.size
        s = max(W / w, H / h) * zoom
        im = im.resize((int(w * s + 0.5), int(h * s + 0.5)), Image.LANCZOS)
        x, y = (im.width - W) // 2, (im.height - H) // 2
        out = im.crop((x, y, x + W, y + H))
        out = ImageEnhance.Contrast(out).enhance(1.08)
        out = ImageEnhance.Color(out).enhance(1.18)
        lum = out.convert("L").resize((32, 32))
        avg = sum(lum.tobytes()) / (32 * 32)
        if avg < 78:
            boost = min(1.7, max(1.15, 78 / max(avg, 12)))
            out = out.point(lambda v: min(255, int(255 * ((v / 255) ** (1 / boost)))))
    return vignette(out, 0.16 if isolated else 0.14)


def web_structure(im: Image.Image, no: int) -> Image.Image:
    """网络宇宙网/全天图 → 3:4 竖版满幅：cover 裁切、锐化、青紫色调、暗角。"""
    im = im.convert("RGB")
    w, h = im.size
    s = max(W / w, H / h)
    im = im.resize((max(W, int(w * s + 0.5)), max(H, int(h * s + 0.5))), Image.LANCZOS)
    x, y = (im.width - W) // 2, (im.height - H) // 2
    out = im.crop((x, y, x + W, y + H))
    if max(w, h) < 1000:
        out = out.filter(ImageFilter.UnsharpMask(radius=1.2, percent=110, threshold=3))
    out = ImageEnhance.Contrast(out).enhance(1.10)
    out = ImageEnhance.Color(out).enhance(1.22)
    r, g, b = out.split()
    out = Image.merge("RGB", (
        r.point(lambda v: min(255, int(v * 0.96))),
        g.point(lambda v: min(255, int(v * 1.02))),
        b.point(lambda v: min(255, int(v * 1.10))),
    ))
    if no == 70:
        # 暗物质纤维网底图偏黑，提亮并染冷银蓝，避免深空卡片上过暗
        out = out.point(lambda v: min(255, int(255 * ((v / 255) ** 0.72))))
        r, g, b = out.split()
        out = Image.merge("RGB", (
            r.point(lambda v: int(v * 0.82)),
            g.point(lambda v: int(v * 0.92)),
            b,
        ))
    return vignette(out, 0.26)


def observable_universe() -> Image.Image:
    """全天巡天图以光混合叠加在 ESA 宇宙网底上，避免黑边与空白。"""
    bg = web_structure(Image.open(ROOT / "cosmos/web-raw/71-great-wall.webp"), 71)
    fg = Image.open(ROOT / "cosmos/web-raw/72-allsky.jpg").convert("RGB")
    box = fg.convert("L").point(lambda v: 255 if v > 12 else 0).getbbox()
    if box:
        fg = fg.crop(box)
    fw = int(W * 0.88)
    fg = fg.resize((fw, int(fg.height * fw / fg.width)), Image.LANCZOS)
    fg = fg.point(soft_black_lut(8, 42)).filter(ImageFilter.GaussianBlur(0.4))
    canvas = Image.new("RGB", (W, H), (0, 0, 0))
    canvas.paste(fg, ((W - fg.width) // 2, (H - fg.height) // 2))
    return vignette(ImageChops.screen(bg, canvas), 0.24)


def main():
    OUT_REF.mkdir(parents=True, exist_ok=True)
    OUT_BIG.mkdir(parents=True, exist_ok=True)
    OUT_THUMB.mkdir(parents=True, exist_ok=True)
    with ROSTER.open(encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))
    assert len(rows) == 72
    mapping = []
    for no, row in enumerate(rows, 1):
        rid = row["星野笔记ID"]
        cid = row["类别ID"]
        if no in AI_BODY_ASSETS:
            rel, note = AI_BODY_ASSETS[no]
            src = ROOT / rel
            nasa_id = f"ai_body_{no}"
            exact = False
            img = compose(Image.open(src), no, cid, isolated_override=True, frac_override=BODY_FRAC[no])
        elif no in BH_ASSETS:
            rel, note = BH_ASSETS[no]
            src = ROOT / rel
            nasa_id = f"ai_blackhole_{no}"
            exact = False
            img = compose(Image.open(src), no, cid, isolated_override=True, frac_override=BH_FRAC)
        elif 13 <= no <= 42:
            rel, note = ai_star_asset(no)
            src = ROOT / rel
            nasa_id = f"ai_star_{no}"
            exact = False
            img = compose(Image.open(src), no, cid, isolated_override=True,
                          frac_override=STAR_FRAC[(no - 13) % 6])
        elif no in CLUSTER_POLISHED:
            rel, note = CLUSTER_POLISHED[no]
            src = ROOT / rel
            nasa_id = f"cluster_polished_{no}"
            exact = False
            img = compose(Image.open(src), no, cid, force_full=True, zoom=1.0)
        elif no in WEB_STRUCTURES:
            rel, note = WEB_STRUCTURES[no]
            src = ROOT / rel
            nasa_id = f"web_structure_{no}"
            exact = False
            img = observable_universe() if no == 72 else web_structure(Image.open(src), no)
        else:
            if no in PROGRAM_OVERRIDES:
                nasa_id, note = PROGRAM_OVERRIDES[no]
            elif (NASA_DIR / f"{rid}.webp").exists():
                nasa_id, note = rid, "精确匹配星野笔记 NASA 影像"
            else:
                nasa_id, note = FALLBACK[rid]
            src = NASA_DIR / f"{nasa_id}.webp"
            if not src.exists():
                raise FileNotFoundError(src)
            exact = nasa_id == rid
            img = compose(Image.open(src), no, cid)
        ref = OUT_REF / f"{no:02d}.webp"
        big = OUT_BIG / f"{no:02d}.webp"
        thumb = OUT_THUMB / f"{no:02d}.webp"
        img.save(ref, "WEBP", quality=90, method=5)
        img.save(big, "WEBP", quality=86, method=5)
        img.resize((450, 600), Image.LANCZOS).save(thumb, "WEBP", quality=82, method=5)
        mapping.append({
            "no": no, "name": row["天体名称"], "type": row["类别名"],
            "diameterText": row["直径显示"], "astroId": rid,
            "nasaId": nasa_id, "exact": exact, "note": note,
            "big": f"cosmos/cards/{no:02d}.webp", "thumb": f"cosmos/cards/thumbs/{no:02d}.webp",
        })
    MAP_OUT.write_text(json.dumps(mapping, ensure_ascii=False, indent=2), encoding="utf8")
    exact = sum(1 for m in mapping if m["exact"])
    print(f"built {len(mapping)} cards, exact={exact}, fallback={len(mapping) - exact}")


if __name__ == "__main__":
    main()
