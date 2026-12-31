"""用「AI 恒星本体 × 40 张深空背景」自然合成新亮星卡图。

合成策略：中心椭圆羽化 + 暗部抑制 + screen 光叠加 + 随机旋转/缩放/镜像 +
暗角与细噪点，让发光恒星自然融入新背景，不出现拼贴边界。
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageEnhance

ROOT = Path(__file__).resolve().parent.parent
CSV = ROOT / "scripts/atlas-roster.csv"
BG_DIR = ROOT / "atlas/bg-v6"
PREVIEW = ROOT / "atlas/_preview_v6"
BRIGHT = Path(r"C:\Users\99432\code\WorkBuddy_workspace\mkdocs-blog\docs\data\catalog-bright.json")
W, H = 768, 1024
SPEC_GROUPS = "OBAFGKM"


def h32(s: str) -> int:
    return int.from_bytes(hashlib.blake2b(s.encode(), digest_size=4).digest(), "big")


def spec_group(subtype: str, name_en: str = "", bright_by_proper: dict | None = None) -> str:
    s = subtype or ""
    s = s.replace("型", " ")
    import re
    m = re.search(r"\b([OBAFGKM])\d", s)
    if m:
        return m.group(1)
    b = bright_by_proper or {}
    for key in (name_en, name_en.split(" ")[0]):
        info = b.get(key.lower())
        if info and info.get("spect"):
            return info["spect"][0] if info["spect"][0] in SPEC_GROUPS else "G"
    return "G"


def is_clean_frame(path: Path) -> bool:
    """剔除带画框/白边或整体过亮的素材，避免合成后露出拼贴边框。"""
    with Image.open(path) as im:
        a = np.asarray(im.convert("RGB").resize((192, 256)), dtype=np.float32)
    edge = np.concatenate([a[:4].reshape(-1, 3), a[-4:].reshape(-1, 3),
                           a[:, :4].reshape(-1, 3), a[:, -4:].reshape(-1, 3)])
    center = a[80:176, 48:144]
    em, cm = float(edge.mean()), float(center.mean())
    return em < 78 and em < max(cm * 1.45, 40) and float(a.mean()) < 105


BAD_BODY = ("脉冲星", "超新星", "星云", "遗迹", "星系", "白矮星", "中子星", "黑洞")


def load_bodies(bright_by_proper: dict) -> dict[str, list[Path]]:
    """仅用 TeleAI 纯恒星原图（1104×1472）建立按光谱分组的本体池。

    旧 NASA/艺术卡图混有玫瑰、行星、星系等非恒星元素，不能作本体。
    """
    pools: dict[str, list[Path]] = {c: [] for c in SPEC_GROUPS}
    old = ROOT / "scripts/atlas-roster-v5.csv"
    rows = list(csv.DictReader(old.open(encoding="utf-8-sig", newline=""))) if old.exists() else []
    for r in rows:
        if r["category"] != "star" or any(k in r["subtype"] for k in BAD_BODY):
            continue
        p = ROOT / "atlas/raw-ai" / (r["id"].replace(":", "__") + ".webp")
        if not p.exists():
            continue
        with Image.open(p) as im:
            if im.size != (1104, 1472):
                continue
        grp = spec_group(r["subtype"], r["nameEn"], bright_by_proper)
        if is_clean_frame(p):
            pools[grp].append(p)
    # 冷门组不足时借用相邻组
    order = list(SPEC_GROUPS)
    for g in order:
        if len(pools[g]) < 6:
            for other in order:
                if abs(order.index(g) - order.index(other)) == 1 and pools[other]:
                    pools[g].extend(pools[other][:12])
                    break
    return pools


def make_mask() -> np.ndarray:
    yy, xx = np.mgrid[0:H, 0:W]
    r = ((xx - W / 2) / (W * 0.48)) ** 2 + ((yy - H / 2) / (H * 0.45)) ** 2
    m = np.clip(1.0 - (r - 0.55) / 0.68, 0, 1)
    return m[..., None].astype(np.float32)


def make_vignette() -> np.ndarray:
    yy, xx = np.mgrid[0:H, 0:W]
    r = ((xx - W / 2) / (W * 0.62)) ** 2 + ((yy - H / 2) / (H * 0.62)) ** 2
    return (1.0 - 0.20 * np.clip(r, 0, 1.4))[..., None].astype(np.float32)


MASK = make_mask()
VIG = make_vignette()


def compose_one(src_img: Image.Image, bg_img: Image.Image, seed: int,
                tint: tuple[float, float, float] | None = None) -> Image.Image:
    rng = np.random.default_rng(seed)
    src = src_img.convert("RGB")
    # 随机几何变换打散重复感
    if rng.random() < 0.5:
        src = src.transpose(Image.FLIP_LEFT_RIGHT)
    angle = float(rng.uniform(-8, 8))
    src = src.rotate(angle, resample=Image.BICUBIC, fillcolor=(0, 0, 0))
    scale = float(rng.uniform(0.86, 1.14))
    dx, dy = int(rng.integers(-14, 15)), int(rng.integers(-18, 19))
    nw, nh = int(W * scale), int(H * scale)
    z = src.resize((nw, nh), Image.LANCZOS)
    canvas = Image.new("RGB", (W, H), (0, 0, 0))
    canvas.paste(z, ((W - nw) // 2 + dx, (H - nh) // 2 + dy))
    src = canvas

    arr = np.asarray(src, dtype=np.float32)
    arr = np.clip((arr - 13.0) * 1.06, 0, 255) * MASK
    if tint:
        arr[..., 0] *= tint[0]
        arr[..., 1] *= tint[1]
        arr[..., 2] *= tint[2]
    bg = np.asarray(bg_img.convert("RGB"), dtype=np.float32)
    # screen 混合：黑底完全透明，发光体与光晕自然叠加
    out = 255.0 - (255.0 - bg) * (255.0 - np.clip(arr, 0, 255)) / 255.0
    # 轻微对比/亮度扰动 + 统一暗角 + 细噪点
    out = np.clip((out - 108.0) * float(rng.uniform(0.97, 1.04)) + 108.0, 0, 255)
    out *= VIG
    out += rng.normal(0, 1.3, out.shape).astype(np.float32)
    return Image.fromarray(np.clip(out, 0, 255).astype(np.uint8))


def save_pair(im: Image.Image, big: Path, thumb: Path):
    big.parent.mkdir(parents=True, exist_ok=True)
    thumb.parent.mkdir(parents=True, exist_ok=True)
    im.save(big, "WEBP", quality=88, method=5)
    im.resize((450, 600), Image.LANCZOS).save(thumb, "WEBP", quality=86, method=5)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=0, help="小样张数（0=全量）")
    ap.add_argument("--preview", action="store_true", help="输出到 atlas/_preview_v6/")
    args = ap.parse_args()

    bright = json.loads(BRIGHT.read_text(encoding="utf8"))["stars"]
    bright_by_proper = {s["proper"].lower(): s for s in bright if s.get("proper")}
    pools = load_bodies(bright_by_proper)
    bgs = [p for p in sorted(BG_DIR.glob("bg_*.webp")) if is_clean_frame(p)]
    assert bgs, "缺少 atlas/bg-v6/ 合格背景素材"
    print("body pools:", {k: len(v) for k, v in pools.items()}, "backgrounds:", len(bgs))

    rows = list(csv.DictReader(CSV.open(encoding="utf-8-sig", newline="")))
    todo = [r for r in rows if not (ROOT / r["big"]).exists()]
    # 只有恒星用合成；其余类别若缺图则报错提示
    other = [r for r in todo if r["category"] != "star"]
    if other:
        print("WARNING 非恒星缺图:", len(other), [r["id"] for r in other[:8]])
    todo = [r for r in todo if r["category"] == "star"]
    if args.limit:
        step = max(1, len(todo) // args.limit)
        todo = todo[::step][:args.limit]
    print("compose jobs:", len(todo))

    for i, r in enumerate(todo, 1):
        seed = h32(r["id"])
        grp = spec_group(r["subtype"], r["nameEn"], bright_by_proper)
        pool = pools.get(grp) or pools["G"]
        src = pool[seed % len(pool)]
        bg = bgs[(seed >> 7) % len(bgs)]
        tint = {"O": (0.96, 0.99, 1.06), "B": (0.97, 1.0, 1.04),
                "K": (1.05, 1.0, 0.94), "M": (1.09, 0.98, 0.90)}.get(grp)
        with Image.open(src) as s, Image.open(bg) as b:
            im = compose_one(s, b, seed, tint=tint)
        big = (PREVIEW if args.preview else ROOT) / r["big"]
        thumb = (PREVIEW if args.preview else ROOT) / r["thumb"]
        save_pair(im, big, thumb)
        if i % 100 == 0 or i == len(todo):
            print(f"progress {i}/{len(todo)}", flush=True)


if __name__ == "__main__":
    main()
