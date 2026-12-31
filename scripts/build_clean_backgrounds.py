"""构建零瑕疵深空合成背景池。

从 atlas/bg-v6 目视白名单精选纯星云/星野背景（剔除玫瑰、画框、行星弧/月牙/
黑圆盘、青绿漩涡冰晶），再用镜像/旋转/色温微扰扩展，避免重复使用同一张底图。
输出：atlas/bg-clean/bg_*.webp（768x1024）
"""
from __future__ import annotations

from pathlib import Path

import numpy as np
from PIL import Image, ImageEnhance

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "atlas/bg-v6"
OUT = ROOT / "atlas/bg-clean"
W, H = 768, 1024

# 目视审核通过的纯星云/星野背景：无玫瑰、画框、行星弧、月牙、黑圆盘、青绿漩涡
SAFE = [
    "bg_02.webp", "bg_04.webp", "bg_08.webp",
    "bg_34.webp", "bg_36.webp",
]

# 每张底图 5 种确定性变换：(水平翻转, 垂直翻转, 缩放, 亮度, 色温 RGB)
VARIANTS = [
    (False, False, 1.00, 1.00, (1.00, 1.00, 1.00)),
    (True,  False, 1.12, 0.94, (1.07, 0.98, 0.92)),
    (False, True,  1.20, 0.97, (0.92, 1.00, 1.08)),
    (True,  True,  1.08, 1.04, (1.03, 1.00, 0.97)),
    (False, False, 1.28, 0.90, (0.96, 1.02, 1.05)),
]


def transform(im: Image.Image, flip_x: bool, flip_y: bool, zoom: float,
              bright: float, tint: tuple[float, float, float]) -> Image.Image:
    if zoom > 1.0:
        cw, ch = int(W / zoom), int(H / zoom)
        x0, y0 = (W - cw) // 2, (H - ch) // 2
        im = im.crop((x0, y0, x0 + cw, y0 + ch)).resize((W, H), Image.LANCZOS)
    if flip_x:
        im = im.transpose(Image.FLIP_LEFT_RIGHT)
    if flip_y:
        im = im.transpose(Image.FLIP_TOP_BOTTOM)
    im = ImageEnhance.Brightness(im).enhance(bright)
    arr = np.asarray(im, dtype=np.float32) * np.array(tint, dtype=np.float32)
    return Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8))


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    for p in OUT.glob("bg_*.webp"):
        p.unlink()
    idx = 0
    for name in SAFE:
        src = SRC / name
        if not src.exists():
            raise FileNotFoundError(src)
        with Image.open(src) as im:
            base = im.convert("RGB").resize((W, H), Image.LANCZOS)
        for v in VARIANTS:
            transform(base, *v).save(
                OUT / f"bg_{idx:02d}.webp", "WEBP", quality=88, method=5
            )
            idx += 1
    print(f"clean backgrounds: {idx} -> {OUT}")


if __name__ == "__main__":
    main()
