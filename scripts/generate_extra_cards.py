"""低频调用本地豆包 API，为 24 个拓展天体生成 3:4 满幅图鉴卡图。

串行 + 间隔 6s，避免限流；裁去底部 9% 水印后居中裁成 3:4，
输出 768×1024 大图与 450×600 缩略图。已存在的图自动跳过（幂等）。
"""
from __future__ import annotations

import csv
import io
import json
import time
import urllib.request
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
API = "http://127.0.0.1:9090/v1/images/generations"
MODEL = "doubao-image"
OUT = ROOT / "cosmos/cards/extra"
THUMBS = OUT / "thumbs"
OUT.mkdir(parents=True, exist_ok=True)
THUMBS.mkdir(parents=True, exist_ok=True)

COMMON = ("Cinematic astrophotography, vertical 3:4 portrait composition, "
          "the celestial object centered in the upper-middle area occupying about 45 percent "
          "of the frame, generous dark starfield and delicate nebula wisps around it, "
          "no text, no labels, no watermark, no border, no frame, high detail, rich contrast")

# 每个天体的视觉特征（英文），按真实天文形态描述
VISUAL = {
    "木卫一": "volcanic moon Io with bright sulfur-yellow and orange surface, glowing lava plumes and dark volcanic calderas",
    "木卫四": "ancient icy moon Callisto heavily covered with craters, dark rocky surface with bright icy crater rims",
    "海王星": "deep azure blue ice giant Neptune with swirling white methane clouds and a great dark storm",
    "天王星": "pale cyan ice giant Uranus with subtle banded atmosphere and faint thin tilted rings",
    "沃尔夫359": "small dim crimson red dwarf star with quiet reddish glow and faint reddish nebula haze",
    "罗斯128": "compact warm red dwarf star with soft ruby halo and delicate red stellar flares",
    "开普勒186": "warm yellow dwarf star with golden glow and tiny distant orbiting planet silhouettes",
    "开普勒11": "bright golden yellow dwarf star surrounded by a tidy row of small transiting planets",
    "参宿一": "brilliant blue supergiant star with intense sapphire radiance and blue stellar wind",
    "参宿二": "massive luminous blue-white supergiant with strong cyan diffraction spikes and glowing blue haze",
    "北河三": "large orange-red giant star with warm amber swollen disk and coppery stellar halo",
    "娄宿三": "warm orange-red giant star with glowing tangerine surface and soft dusty red corona",
    "天鹅座χ": "deep red pulsing supergiant star surrounded by thin concentric dust shells and ember glow",
    "WOH G64": "enormous deep crimson red supergiant with dusty red-orange envelope and surrounding dust clouds",
    "M31*": "black hole with pitch-black event horizon, thin tilted glowing accretion disk and warm gold gravitational lensing arc",
    "NGC 1275*": "supermassive black hole with dark central shadow, swirling violet-blue accretion disk and faint relativistic jets",
    "M22 人马座球状星团": "dense spherical globular cluster of hundreds of thousands of tiny golden and white ancient stars",
    "英仙座双星团": "two adjacent sparkling open star clusters side by side, dense blue-white star swarms with faint nebulosity",
    "猫眼星云": "Cat's Eye planetary nebula with concentric teal, emerald and crimson glowing rings around a bright central star",
    "玫瑰星云": "Rosette Nebula with pink and rose-red petal-like gas clouds, dark dust lanes and young bright stars",
    "涡状星系": "face-on spiral galaxy M51 with two sweeping arms, pink star-forming regions and a small companion galaxy",
    "风车星系": "grand design pinwheel spiral galaxy M101 with wide blue arms, glowing star clusters and warm core",
    "夏普力超星系团": "rich supercluster of countless glowing golden galaxy nodes connected by faint cosmic filaments",
    "英仙-双鱼超星系团": "vast wall-like supercluster stretching diagonally, dense river of galaxies in deep blue-violet space",
}

TONE = {
    "moon": "cool silver-blue starfield with icy nebula veil",
    "planet": "luminous teal and sapphire cosmic haze with golden dust lanes",
    "red_dwarf": "deep crimson and dusky rose nebula filaments with amber stars",
    "yellow_dwarf": "warm golden-amber galactic glow with fine star dust",
    "blue_supergiant": "electric sapphire nebula with radiant blue star wind",
    "red_giant": "amber-orange and copper cosmic dust clouds",
    "red_supergiant": "dramatic scarlet and ember-red deep nebula",
    "black_hole": "violet and dark gold gravitational light arcs with swirling distant stars",
    "cluster": "dense blue-violet star sea with countless tiny sparkling stars",
    "nebula": "magenta, violet and cyan glowing gas clouds with delicate filaments",
    "galaxy": "indigo deep cosmos with faint distant galaxies and fine star clusters",
    "structure": "large-scale cosmic web filaments glowing in blue and violet",
}


def fetch_img(url: str) -> Image.Image:
    with urllib.request.urlopen(url, timeout=120) as r:
        raw = r.read()
    im = Image.open(io.BytesIO(raw)).convert("RGB")
    w, h = im.size
    im = im.crop((0, 0, w, int(h * 0.91)))  # 去底部豆包水印
    target_ratio = 3 / 4
    if im.width / im.height > target_ratio:
        nw = int(im.height * target_ratio)
        im = im.crop(((im.width - nw) // 2, 0, (im.width + nw) // 2, im.height))
    else:
        nh = int(im.width / target_ratio)
        im = im.crop((0, (im.height - nh) // 2, im.width, (im.height + nh) // 2))
    return im.resize((768, 1024), Image.LANCZOS)


def gen_one(no: int, name: str, cid: str) -> None:
    dst = OUT / f"E{no:02d}.webp"
    thumb = THUMBS / f"E{no:02d}.webp"
    if dst.exists() and thumb.exists():
        print(f"skip E{no:02d} {name}", flush=True)
        return
    prompt = f"{VISUAL[name]}. {TONE[cid]}. {COMMON}"
    payload = {"model": MODEL, "prompt": prompt, "n": 1}
    req = urllib.request.Request(API, data=json.dumps(payload).encode("utf8"),
                                 headers={"Content-Type": "application/json"})
    for attempt in range(6):
        try:
            with urllib.request.urlopen(req, timeout=180) as r:
                url = json.loads(r.read().decode("utf8"))["data"][0]["url"]
            im = fetch_img(url)
            im.save(dst, "WEBP", quality=88, method=5)
            im.resize((450, 600), Image.LANCZOS).save(thumb, "WEBP", quality=86, method=5)
            print(f"OK E{no:02d} {name} -> {dst.name}", flush=True)
            return
        except Exception as e:
            msg = str(e)
            wait = 18 + 6 * attempt if any(k in msg for k in ("710022002", "访问频繁", "502", "429")) else 5 + 3 * attempt
            print(f"  E{no:02d} {name} retry {attempt + 1}/6 in {wait}s: {msg[:110]}", flush=True)
            time.sleep(wait)
    raise RuntimeError(f"extra card failed for E{no:02d} {name}")


def main():
    rows = list(csv.DictReader((ROOT / "scripts/extra-roster.csv").open(encoding="utf-8-sig")))
    for i, row in enumerate(rows):
        gen_one(i + 1, row["天体名称"], row["类别ID"])
        if i < len(rows) - 1:
            time.sleep(6)


if __name__ == "__main__":
    main()
