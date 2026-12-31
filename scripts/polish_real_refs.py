"""真实天文影像 → 豆包图生图（/v1/images/edits）轻度润色 → 3:4 满幅图鉴卡。

口径（用户 2026-12-27 定案）：卫星/行星等真实存在的天体，必须先用网上真实影像
（星野笔记 NASA 图库 / 用户自找图片）作参考底图，再 AI 润色，不凭空生成。
真实特征（表面纹理、云带、冰羽、环系、大气色）全部保留；AI 只做光影、细节、星空背景润色。

输出：
  cosmos/real-polished/<slug>.webp        润色缓存（768×1024，幂等）
  cosmos/cards/<no>.webp 等               按 hero-cards.js / extra-cards.js 槽位复制
"""
from __future__ import annotations

import io
import json
import re
import shutil
import sys
import time
import urllib.request
from pathlib import Path

from PIL import Image, ImageEnhance

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import build_nasa_cards as bc  # noqa: E402

NASA_DIR = Path(r"C:\Users\99432\code\WorkBuddy_workspace\mkdocs-blog\docs\assets\planets")
USER_LANIAKEA = Path(r"C:\Users\99432\Downloads\拉尼亚凯亚.png")
CACHE = ROOT / "cosmos/real-polished"
API = "http://127.0.0.1:9090/v1/images/edits"
bc_no = 1

COMMON = ("Polish this real astronomical reference into cinematic astrophotography: "
          "strictly preserve the object's real surface features, colors, clouds, rings, "
          "craters and proportions, only enhance lighting, fine detail and the surrounding "
          "deep starfield. Vertical 3:4 portrait, centered subject with generous starfield, "
          "no text, no labels, no watermark, no border.")

# (slug, target_big, target_thumb, hero, nasa_id|None, 专属提示)
JOBS = [
    # 主图鉴 1–12：卫星与（矮）行星
    ("01-phobos", "cosmos/cards/01.webp", "cosmos/cards/thumbs/01.webp", "moon", "phobos",
     "Phobos: irregular potato-shaped dark reddish-grey moon with Stickney crater and parallel grooves"),
    ("02-enceladus", "cosmos/cards/02.webp", "cosmos/cards/thumbs/02.webp", "moon", "enceladus",
     "Enceladus: brilliant icy white moon with blue tiger-stripe fractures and south polar ice plumes"),
    ("03-europa", "cosmos/cards/03.webp", "cosmos/cards/thumbs/03.webp", "moon", "europa",
     "Europa: smooth pale ice shell crossed by reddish-brown intersecting cracks"),
    ("04-moon", "cosmos/cards/04.webp", "cosmos/cards/thumbs/04.webp", "moon", "moon",
     "Earth's Moon: dark maria, bright ray craters and terminator relief"),
    ("05-titan", "cosmos/cards/05.webp", "cosmos/cards/thumbs/05.webp", "moon", "titan",
     "Titan: thick hazy orange-gold methane atmosphere with subtle cloud bands"),
    ("06-ganymede", "cosmos/cards/06.webp", "cosmos/cards/thumbs/06.webp", "moon", "ganymede",
     "Ganymede: grooved dark ancient terrain and brighter cratered regions"),
    ("07-mercury", "cosmos/cards/07.webp", "cosmos/cards/thumbs/07.webp", "planet", "mercury",
     "Mercury: densely cratered grey-brown rocky surface with sharp terminator"),
    ("08-mars", "cosmos/cards/08.webp", "cosmos/cards/thumbs/08.webp", "planet", "mars",
     "Mars: rust-red deserts, dark canyon systems and bright polar cap"),
    ("09-venus", "cosmos/cards/09.webp", "cosmos/cards/thumbs/09.webp", "planet", "venus",
     "Venus: dense swirling creamy-yellow sulfuric acid cloud bands"),
    ("10-earth", "cosmos/cards/10.webp", "cosmos/cards/thumbs/10.webp", "planet", "earth",
     "Earth: blue oceans, continents, white cloud swirls and thin atmospheric limb glow"),
    ("11-saturn", "cosmos/cards/11.webp", "cosmos/cards/thumbs/11.webp", "planet", "saturn",
     "Saturn: creamy gold cloud bands, subtle atmospheric shading and complete detached icy rings with no cut-off edges, no artificial outlines or glowing symbols"),
    ("12-jupiter", "cosmos/cards/12.webp", "cosmos/cards/thumbs/12.webp", "planet", "jupiter",
     "Jupiter: turbulent orange-white belt zones and the Great Red Spot"),
    # 拓展 E01–E12：其余卫星与矮行星/冰巨星
    ("E01-io", "cosmos/cards/extra/E01.webp", "cosmos/cards/extra/thumbs/E01.webp", "moon", "io",
     "Io: vivid sulfur-yellow volcanic moon with dark red-brown lava patches"),
    ("E02-callisto", "cosmos/cards/extra/E02.webp", "cosmos/cards/extra/thumbs/E02.webp", "moon", "callisto",
     "Callisto: ancient dark heavily cratered icy surface with bright frost rays"),
    ("E03-rhea", "cosmos/cards/extra/E03.webp", "cosmos/cards/extra/thumbs/E03.webp", "moon", "rhea",
     "Rhea: icy grey Saturn moon with bright wispy ice cliffs and craters"),
    ("E04-titania", "cosmos/cards/extra/E04.webp", "cosmos/cards/extra/thumbs/E04.webp", "moon", "titania",
     "Titania: pale blue-grey cratered Uranus moon with deep canyon scarps"),
    ("E05-triton", "cosmos/cards/extra/E05.webp", "cosmos/cards/extra/thumbs/E05.webp", "moon", "triton",
     "Triton: pinkish nitrogen-ice cantaloupe terrain with dark geyser streaks"),
    ("E06-charon", "cosmos/cards/extra/E06.webp", "cosmos/cards/extra/thumbs/E06.webp", "moon", "charon",
     "Charon: grey icy surface, reddish north polar cap and vast dark canyon belt"),
    ("E07-ceres", "cosmos/cards/extra/E07.webp", "cosmos/cards/extra/thumbs/E07.webp", "planet", "ceres",
     "Ceres: dark rocky dwarf planet with bright salt deposits inside Occator crater"),
    ("E08-pluto", "cosmos/cards/extra/E08.webp", "cosmos/cards/extra/thumbs/E08.webp", "planet", "pluto",
     "Pluto: bright heart-shaped nitrogen-ice Tombaugh Regio and rugged brown mountains"),
    ("E09-eris", "cosmos/cards/extra/E09.webp", "cosmos/cards/extra/thumbs/E09.webp", "planet", "eris",
     "Eris: pale reflective icy dwarf planet with thin frosty haze"),
    ("E10-makemake", "cosmos/cards/extra/E10.webp", "cosmos/cards/extra/thumbs/E10.webp", "planet", "makemake",
     "Makemake: reddish-brown icy dwarf planet with faint methane frost"),
    ("E11-neptune", "cosmos/cards/extra/E11.webp", "cosmos/cards/extra/thumbs/E11.webp", "planet", "neptune",
     "Neptune: deep azure blue ice giant with white methane cloud streaks and dark storm"),
    ("E12-uranus", "cosmos/cards/extra/E12.webp", "cosmos/cards/extra/thumbs/E12.webp", "planet", "uranus",
     "Uranus: smooth pale cyan ice giant with faint tilt ring and subtle banding"),
    # 用户自找图片：拉尼亚凯亚超星系团（大众认知中的金色流动纤维网）
    ("70-laniakea", "cosmos/cards/70.webp", "cosmos/cards/thumbs/70.webp", "structure", None,
     "Laniakea Supercluster: preserve the exact golden luminous galaxy-flow filaments and "
     "converging cosmic web streams of the reference, enhance star detail, deep navy-blue space, "
     "remove every watermark and character"),
    # 真实海山二参考图
    ("E30-eta-carinae", "cosmos/cards/extra/E30.webp", "cosmos/cards/extra/thumbs/E30.webp", "blue_supergiant", "eta_carinae",
     "Eta Carinae: luminous electric-blue hypergiant star with mottled surface, brilliant core "
     "and faint warm bipolar Homunculus nebula lobes"),
]


def prepare_ref(job: tuple) -> Image.Image:
    slug, big, thumb, hero, nasa_id, detail = job
    if slug == "70-laniakea":
        # 2048×1152 横图：保留完整金色纤维结点与周围蓝色宇宙网，右下角水印用暗星空覆盖，
        # 再 screen 融入 3:4 深空背景，既符合大众认知也留出星空层次
        im = Image.open(USER_LANIAKEA).convert("RGB")
        w, h = im.size
        from PIL import ImageDraw
        ImageDraw.Draw(im).rectangle((int(w * 0.84), int(h * 0.90), w, h),
                                     fill=(6, 10, 26))
        im = bc.compose(im, 0, "structure", force_full=True, zoom=0.98)
        return ImageEnhance.Color(im).enhance(1.08)
    src = Image.open(NASA_DIR / (nasa_id + ".webp")).convert("RGBA")
    # 透明底真实 NASA 主体 → 3:4 深空背景融合（土星保留完整环宽）
    bg = Image.new("RGBA", src.size, (0, 0, 0, 0))
    bg.alpha_composite(src)
    frac = 0.72 if nasa_id == "saturn" else None
    return bc.compose(bg.convert("RGB"), bc_no, hero, frac_override=frac, isolated_override=True)


def polish(ref: Image.Image, detail: str, prompt_extra: str = "") -> Image.Image:
    buf = io.BytesIO()
    ref.save(buf, "PNG")
    b = buf.getvalue()
    boundary = "----WBBoundaryCosmicRealRef"
    parts = []

    def add(name: str, val, filename: str | None = None):
        h = f"--{boundary}\r\nContent-Disposition: form-data; name=\"{name}\"" \
            + (f"; filename=\"{filename}\"" if filename else "") + "\r\n"
        if filename:
            h += "Content-Type: image/png\r\n"
        h += "\r\n"
        v = val.encode() if isinstance(val, str) else val
        parts.append(h.encode() + v + b"\r\n")

    add("image", b, "ref.png")
    add("prompt", detail + ". " + COMMON + " " + prompt_extra)
    body = b"".join(parts) + f"--{boundary}--\r\n".encode()
    req = urllib.request.Request(API, data=body,
                                 headers={"Content-Type": f"multipart/form-data; boundary={boundary}"})
    for attempt in range(6):
        try:
            with urllib.request.urlopen(req, timeout=240) as r:
                url = json.loads(r.read().decode("utf8"))["data"][0]["url"]
            with urllib.request.urlopen(url, timeout=120) as r:
                im = Image.open(io.BytesIO(r.read())).convert("RGB")
            # 裁掉豆包右下角水印（底部 9%），再居中裁 3:4 满幅
            w, h = im.size
            im = im.crop((0, 0, w, int(h * 0.91)))
            tw, th = im.size
            if tw / th > 3 / 4:
                nw = int(th * 3 / 4)
                im = im.crop(((tw - nw) // 2, 0, (tw + nw) // 2, th))
            else:
                nh = int(tw * 4 / 3)
                im = im.crop((0, (th - nh) // 2, tw, (th + nh) // 2))
            return im.resize((bc.W, bc.H), Image.LANCZOS)
        except Exception as e:
            wait = 18 + 6 * attempt if any(k in str(e) for k in ("710022002", "访问频繁", "502", "429")) else 5 + 3 * attempt
            print(f"  retry {attempt + 1}/6 in {wait}s: {str(e)[:100]}", flush=True)
            time.sleep(wait)
    raise RuntimeError("polish failed")


def main():
    CACHE.mkdir(parents=True, exist_ok=True)
    only = set(sys.argv[1:])
    for idx, job in enumerate(JOBS):
        slug, big, thumb, hero, nasa_id, detail = job
        if only and slug not in only:
            continue
        cached = CACHE / (slug + ".webp")
        if cached.exists():
            out = Image.open(cached).convert("RGB")
        else:
            global bc_no
            bc_no = idx + 1
            ref = prepare_ref(job)
            print(f"[{idx + 1}/{len(JOBS)}] polish {slug} from real reference...", flush=True)
            out = polish(ref, detail)
            out.save(cached, "WEBP", quality=90, method=5)
        for rel, size in ((big, (bc.W, bc.H)), (thumb, (450, 600))):
            p = ROOT / rel
            p.parent.mkdir(parents=True, exist_ok=True)
            out.resize(size, Image.LANCZOS).save(p, "WEBP", quality=88, method=5)
        print(f"  OK {slug} -> {big}", flush=True)
        if not cached.exists() or idx < len(JOBS) - 1:
            time.sleep(6)
    print("ALL DONE", flush=True)


if __name__ == "__main__":
    main()
