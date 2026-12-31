"""低频调用本地豆包 API，为 12 类天体各生成 1 张风格各异的深空星空背景。

串行 + 间隔 6s，避免触发限流；裁去底部 9% 水印后居中裁成 3:4 竖版，
供 scripts/build_nasa_cards.py 合成为 768×1024 满幅图鉴卡。
"""
from __future__ import annotations

import io
import json
import time
import urllib.request
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
API = "http://127.0.0.1:9090/v1/images/generations"
MODEL = "doubao-image"
OUT = ROOT / "cosmos/bg-raw"
OUT.mkdir(parents=True, exist_ok=True)

COMMON = ("Vertical deep space starfield backdrop with rich layered nebula wisps, "
          "crisp scattered stars and fine cosmic dust, no central planet, no large sphere, "
          "no text, no watermark, no border, cinematic astrophotography, dark velvet background")

PROMPTS = {
    "moon": "cool silver-blue starfield with faint milky-way dust and delicate icy nebula veil, quiet and crisp",
    "planet": "luminous teal and sapphire cosmic haze with bright star clusters and soft golden dust lanes",
    "red_dwarf": "deep crimson and dusky rose nebula filaments with scattered warm amber stars",
    "yellow_dwarf": "warm golden-amber galactic glow with fine star dust and subtle honey-colored nebula",
    "blue_supergiant": "electric sapphire and cyan nebula with radiant blue star wind streamers",
    "red_giant": "amber-orange and copper cosmic dust clouds with glowing orange star points",
    "red_supergiant": "dramatic scarlet and ember-red deep nebula with dense rich starfield",
    "black_hole": "violet and dark gold gravitational light arcs with swirling distant star streams",
    "cluster": "dense blue-violet star sea with countless tiny sparkling stars and soft galactic glow",
    "nebula": "magenta, violet and cyan glowing gas clouds with delicate filaments and young bright stars",
    "galaxy": "indigo deep cosmos with faint distant spiral galaxies and fine star clusters",
    "structure": "large-scale cosmic web filaments glowing in blue and violet with galaxy nodes",
}


def fetch_img(url: str) -> Image.Image:
    with urllib.request.urlopen(url, timeout=120) as r:
        raw = r.read()
    im = Image.open(io.BytesIO(raw)).convert("RGB")
    w, h = im.size
    im = im.crop((0, 0, w, int(h * 0.91)))  # 去底部豆包水印
    # center-crop 到 3:4，再缩到 768×1024
    target_ratio = 3 / 4
    if im.width / im.height > target_ratio:
        nw = int(im.height * target_ratio)
        im = im.crop(((im.width - nw) // 2, 0, (im.width + nw) // 2, im.height))
    else:
        nh = int(im.width / target_ratio)
        im = im.crop((0, (im.height - nh) // 2, im.width, (im.height + nh) // 2))
    return im.resize((768, 1024), Image.LANCZOS)


def gen_one(key: str, prompt: str) -> None:
    dst = OUT / f"{key}.webp"
    if dst.exists():
        print(f"skip {key}", flush=True)
        return
    payload = {"model": MODEL, "prompt": f"{prompt}. {COMMON}", "n": 1}
    req = urllib.request.Request(API, data=json.dumps(payload).encode("utf8"),
                                 headers={"Content-Type": "application/json"})
    for attempt in range(6):
        try:
            with urllib.request.urlopen(req, timeout=180) as r:
                url = json.loads(r.read().decode("utf8"))["data"][0]["url"]
            im = fetch_img(url)
            im.save(dst, "WEBP", quality=88, method=5)
            print(f"OK {key} -> {dst.name} {im.size}", flush=True)
            return
        except Exception as e:
            msg = str(e)
            wait = 18 + 6 * attempt if any(k in msg for k in ("710022002", "访问频繁", "502", "429")) else 5 + 3 * attempt
            print(f"  {key} retry {attempt + 1}/6 in {wait}s: {msg[:110]}", flush=True)
            time.sleep(wait)
    raise RuntimeError(f"bg failed for {key}")


def main():
    items = list(PROMPTS.items())
    for i, (key, prompt) in enumerate(items):
        gen_one(key, prompt)
        if i < len(items) - 1:
            time.sleep(6)


if __name__ == "__main__":
    main()
