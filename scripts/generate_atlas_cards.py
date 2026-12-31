"""为 atlas-roster.csv 新增的 90 颗天体生成 3:4 满幅图鉴卡图。

路线：
  - 真实影像（星野笔记 NASA 原图 / NASA 图像库下载）→ 3:4 合成 → 豆包 /v1/images/edits 轻度润色
  - 恒星 → 按真实光谱色 + 辨识特征走豆包 /v1/images/generations（避免星野笔记圆盘图千篇一律）
输出：atlas/cards/<cat>__<slug>.webp（768×1024）+ atlas/cards/thumbs/...（450×600）
幂等：atlas/raw-polished/<id>.webp 缓存已存在则跳过。
"""
from __future__ import annotations

import csv
import io
import json
import math
import sys
import time
import urllib.request
from pathlib import Path

from PIL import Image, ImageEnhance

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import build_nasa_cards as bc  # noqa: E402

NASA_DIR = Path(r"C:\Users\99432\code\WorkBuddy_workspace\mkdocs-blog\docs\assets\planets")
ASTRO = Path(r"C:\Users\99432\code\WorkBuddy_workspace\mkdocs-blog\docs\data")
CACHE = ROOT / "atlas/raw-polished"
EDIT_API = "http://127.0.0.1:9090/v1/images/edits"
GEN_API = "http://127.0.0.1:9090/v1/images/generations"
MODEL = "doubao-image"
HYG = {x["proper"]: x for x in json.loads((ASTRO / "catalog-bright.json").read_text(encoding="utf8"))["stars"] if x.get("proper")}
ASTRO_ID = {x["id"]: x for x in json.loads((ASTRO / "astro.json").read_text(encoding="utf8"))["objects"]}

COMMON_EDIT = (
    "Polish this real astronomical reference into cinematic astrophotography: strictly preserve "
    "the object's real shape, surface features, colors, clouds, rings, craters, dust lanes and "
    "proportions, only enhance lighting, fine detail and the surrounding deep starfield. "
    "Vertical 3:4 portrait, centered subject with generous dark starfield around it, "
    "no text, no labels, no watermark, no border."
)
COMMON_GEN = (
    "Cinematic astrophotography, vertical 3:4 portrait composition, the celestial object centered "
    "in the upper-middle area occupying about 45 percent of the frame, generous dark starfield "
    "and delicate nebula wisps around it, no text, no labels, no watermark, no border, "
    "no frame, high detail, rich contrast"
)
TONE = {
    "star": "deep sapphire and midnight-indigo starfield with subtle cosmic dust",
    "nebula": "magenta, violet and cyan glowing gas clouds with delicate filaments",
    "galaxy": "indigo deep cosmos with faint distant galaxies and fine star clusters",
    "structure": "large-scale cosmic web filaments glowing in blue and violet",
}

# 4 颗不在星野笔记精档里的著名星云：改从 NASA 公开图像库取真实原图
NASA_URL = {
    "nebula:ngc7635": "https://images-assets.nasa.gov/image/GSFC_20171208_Archive_e000383/GSFC_20171208_Archive_e000383~medium.jpg",
    "nebula:ic1805": "https://images-assets.nasa.gov/image/PIA13112/PIA13112~medium.jpg",
    "nebula:ic1848": "https://images-assets.nasa.gov/image/PIA13014/PIA13014~medium.jpg",
    "nebula:ngc2024": "https://images-assets.nasa.gov/image/PIA18249/PIA18249~medium.jpg",
}

# 41 颗新增恒星：光谱色 + 辨识特征，避免千篇一律的圆盘
SPECTRAL = {
    "blue": "vivid electric blue-white with intense hot core and crisp cyan diffraction rays",
    "white": "brilliant pure white-blue with fine icy halo and subtle diffraction spikes",
    "yellow_white": "warm golden-white with soft amber corona and delicate stellar flares",
    "yellow": "luminous golden yellow with gentle solar granulation and warm halo",
    "orange": "rich tangerine orange giant with swollen mottled surface and amber glow",
    "red": "deep crimson-red swollen surface with coppery dust veil and warm ember halo",
}
STAR_VISUAL = {
    "polaris": ("yellow_white", "distant yellow-white supergiant with a tiny pale blue companion glint and faint pulsation halo"),
    "altair": ("white", "rapidly spinning flattened white star with a faint equatorial dust ring and crisp blue-white sheen"),
    "vega": ("white", "brilliant blue-white star surrounded by a delicate tilted frosty debris disk and subtle diffraction spikes"),
    "sirius_a": ("white", "dazzling blue-white main-sequence star with a tiny white-dwarf companion spark nearby"),
    "canopus": ("yellow_white", "super-luminous pale yellow-white supergiant with broad warm halo in a sparse southern starfield"),
    "dubhe": ("orange", "warm orange giant at the Big Dipper bowl with a faint blue-white companion gleam"),
    "merak": ("white", "clean white A-type star with gentle blue halo and a thin dust wisp"),
    "phecda": ("white", "crisp white star with subtle cyan bloom and a handful of faint neighbours"),
    "megrez": ("white", "soft white A-type star with delicate blue-white glow and quiet starfield"),
    "alioth": ("white", "brightest white star of the Big Dipper with silvery halo and faint magnetic-spectrum shimmer"),
    "mizar": ("white", "white main-sequence star paired with a tiny close companion spark and faint surrounding stars"),
    "alkaid": ("blue", "hot blue-white B-type star at the tip of the Dipper handle with sharp sapphire rays"),
    "procyon_a": ("yellow_white", "warm golden-white subgiant with compact golden corona and a faint distant white-dwarf spark"),
    "formalhaut": ("white", "white A-type star encircled by a striking bright tilted debris belt and distant dust ring"),
    "regulus": ("blue", " rapid-rotating blue-white lion-heart star with an oblate bright disk and faint blue glare"),
    "spica": ("blue", "tight blue-white binary pair glowing with sapphire light and delicate stellar wind"),
    "algol": ("white", "the famous Demon Star: bright blue-white primary partly shaded by a darker companion and faint orbital gas stream"),
    "pegasi_51": ("yellow", "sun-like yellow subgiant with a tiny dark planet silhouette gliding across its glow"),
    "eridani_40a": ("orange", "warm orange K-type dwarf with a subtle dusty disk and two faint companion sparks"),
    "beta_pictoris": ("white", "young white star with a dramatic edge-on dusty debris disk and one bright planet dot"),
    "capella": ("yellow", "golden-yellow giant star shining with a second close golden companion in a soft shared halo"),
    "mirfak": ("yellow_white", "yellow-white supergiant with broad luminous halo and faint surrounding blue star cluster"),
    "wezen": ("yellow_white", "huge pale golden-yellow supergiant with spacious warm corona and delicate dust veil"),
    "almaaz": ("yellow_white", "yellow-white supergiant partly veiled by a dark tilted eclipsing dust disk"),
    "diphda": ("orange", "warm orange K-type giant with smooth coppery glow and sparse southern stars"),
    "bellatrix": ("blue", "brilliant blue-white giant star on Orion's shoulder with crisp sapphire radiance"),
    "adhara": ("blue", "hot blue-white bright giant with intense cyan halo and faint blue nebulosity"),
    "achernar": ("blue", "extremely flattened rapidly spinning blue star with a bright equatorial ring of ejected gas"),
    "hadar": ("blue", "luminous blue-white giant with a close bright companion and faint blue star cluster"),
    "mimosa": ("blue", "vivid electric blue Southern Cross star with soft turquoise halo and warm red dust nearby"),
    "castor": ("white", "bright white star with several tiny companion stars forming a wide multiple-system sparkle"),
    "alpheratz": ("blue", "blue-white subgiant with silvery halo and a faint distant galaxy in the background"),
    "pistol_star": ("blue", "explosive luminous blue variable near the galactic center wrapped in warm dusty orange clouds"),
    "r136a1": ("blue", "colossal hyper-luminous blue Wolf-Rayet star blazing inside a glowing turquoise nebula"),
    "mu_cephei": ("red", "deep garnet-red hypergiant known as the Garnet Star with a dusty crimson envelope"),
    "sirius_b": ("white", "tiny blazing white dwarf star with a crisp hot blue-white halo and a bright distant companion glow"),
    "eridani_40b": ("white", "small brilliant white dwarf with a faint warm red-dwarf companion spark beside it"),
    "procyon_b": ("white", "compact pale white dwarf with a delicate blue halo and a distant yellow star glow"),
    "crab_pulsar": ("blue", "tiny intense blue neutron star spinning inside swirling cyan and amber supernova-remnant filaments"),
    "vela_pulsar": ("blue", "compact blue neutron star with delicate pulsar wind arcs inside a glowing turquoise supernova shell"),
    "sgr_1806_20": ("red", "magnetar neutron star with a fierce scarlet-violet magnetic flare arc and faint X-ray glow"),
}
# 不太熟但保留的 F 组/白矮星已在上表；如新增 slug 缺条目则按光谱色兜底
STAR_PROPER = {
    "polaris": "Polaris", "dubhe": "Dubhe", "merak": "Merak", "phecda": "Phecda", "megrez": "Megrez",
    "alioth": "Alioth", "mizar": "Mizar", "alkaid": "Alkaid", "procyon_a": "Procyon",
    "capella": "Capella", "wezen": "Wezen", "diphda": "Diphda", "bellatrix": "Bellatrix",
    "achernar": "Achernar", "hadar": "Hadar", "mimosa": "Mimosa", "castor": "Castor",
    "alpheratz": "Alpheratz", "adhara": "Adhara", "altair": "Altair", "vega": "Vega",
    "sirius_a": "Sirius", "canopus": "Canopus", "formalhaut": "Fomalhaut", "regulus": "Regulus",
    "spica": "Spica", "algol": "Algol", "mirfak": "Mirfak",
}


def fetch(url: str, timeout: int = 120) -> bytes:
    with urllib.request.urlopen(url, timeout=timeout) as r:
        return r.read()


def crop_3_4(im: Image.Image) -> Image.Image:
    w, h = im.size
    im = im.crop((0, 0, w, int(h * 0.91)))  # 裁豆包右下角水印
    w, h = im.size
    if w / h > 3 / 4:
        nw = int(h * 3 / 4)
        im = im.crop(((w - nw) // 2, 0, (w + nw) // 2, h))
    else:
        nh = int(w * 4 / 3)
        im = im.crop((0, (h - nh) // 2, w, (h + nh) // 2))
    return im.resize((bc.W, bc.H), Image.LANCZOS)


def prepare_ref(row: dict, idx: int) -> Image.Image | None:
    cid = row["id"]
    cat = row["category"]
    aid = row["astroId"]
    if cid in NASA_URL:
        try:
            src = Image.open(io.BytesIO(fetch(NASA_URL[cid], 60))).convert("RGBA")
            return bc.compose(src, idx, cat, force_full=True)
        except Exception as e:
            print(f"  NASA download failed for {cid}: {e}", flush=True)
            return None
    if aid and (NASA_DIR / (aid + ".webp")).exists():
        src = Image.open(NASA_DIR / (aid + ".webp")).convert("RGBA")
        if cat in ("moon", "planet", "black_hole"):
            bg = Image.new("RGBA", src.size, (0, 0, 0, 0))
            bg.alpha_composite(src)
            frac = 0.72 if aid == "haumea" else None
            return bc.compose(bg.convert("RGB"), idx, cat, frac_override=frac, isolated_override=True)
        return bc.compose(src, idx, cat, force_full=True, isolated_override=True)
    return None


def gen_text(prompt: str) -> Image.Image:
    payload = json.dumps({"model": MODEL, "prompt": prompt, "n": 1}).encode("utf8")
    req = urllib.request.Request(GEN_API, data=payload, headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=240) as r:
        url = json.loads(r.read().decode("utf8"))["data"][0]["url"]
    return crop_3_4(Image.open(io.BytesIO(fetch(url))).convert("RGB"))


def gen_edit(ref: Image.Image, prompt: str) -> Image.Image:
    buf = io.BytesIO()
    ref.save(buf, "PNG")
    b = buf.getvalue()
    boundary = "----WBBoundaryAtlasV3"
    parts = []

    def add(name: str, val, filename: str | None = None):
        h = f'--{boundary}\r\nContent-Disposition: form-data; name="{name}"' \
            + (f'; filename="{filename}"' if filename else "") + "\r\n"
        if filename:
            h += "Content-Type: image/png\r\n"
        h += "\r\n"
        parts.append(h.encode() + (val.encode() if isinstance(val, str) else val) + b"\r\n")

    add("image", b, "ref.png")
    add("prompt", prompt)
    body = b"".join(parts) + f"--{boundary}--\r\n".encode()
    req = urllib.request.Request(EDIT_API, data=body,
                                 headers={"Content-Type": f"multipart/form-data; boundary={boundary}"})
    with urllib.request.urlopen(req, timeout=240) as r:
        url = json.loads(r.read().decode("utf8"))["data"][0]["url"]
    return crop_3_4(Image.open(io.BytesIO(fetch(url))).convert("RGB"))


def with_retry(fn, label: str) -> Image.Image:
    for attempt in range(6):
        try:
            return fn()
        except Exception as e:
            msg = str(e)
            wait = 18 + 6 * attempt if any(k in msg for k in ("710022002", "访问频繁", "502", "429")) else 6 + 4 * attempt
            print(f"  retry {attempt + 1}/6 in {wait}s for {label}: {msg[:110]}", flush=True)
            time.sleep(wait)
    raise RuntimeError(f"failed: {label}")


def star_prompt(row: dict) -> str:
    slug = row["id"].split(":")[1]
    sp, detail = STAR_VISUAL.get(slug, ("yellow_white", "glowing star with delicate corona"))
    color = SPECTRAL[sp]
    proper = STAR_PROPER.get(slug)
    if proper and proper in HYG:
        e = HYG[proper].get("estimate") or {}
        temp = (e.get("temp_k") or {}).get("value")
        if temp:
            detail += f", surface temperature about {int(temp)} K"
    return f"Realistic {row['nameEn']} ({row['name']}): {color}, {detail}. {TONE['star']}. {COMMON_GEN}"


def real_prompt(row: dict) -> str:
    return (f"{row['nameEn']} ({row['name']}): {row['hint']}. {COMMON_EDIT}")


def main():
    CACHE.mkdir(parents=True, exist_ok=True)
    rows = [r for r in csv.DictReader((ROOT / "scripts/atlas-roster.csv").open(encoding="utf-8-sig"))
            if r["imgPlan"] == "new"]
    only = set(sys.argv[1:])
    if only:
        rows = [r for r in rows if r["id"] in only or r["name"] in only or r["id"].split(":")[1] in only]
    print("jobs", len(rows), flush=True)
    for i, row in enumerate(rows):
        cid = row["id"]
        big = ROOT / row["big"]
        thumb = ROOT / row["thumb"]
        cached = CACHE / (cid.replace(":", "__") + ".webp")
        if cached.exists() and big.exists() and thumb.exists():
            continue
        if cached.exists():
            out = Image.open(cached).convert("RGB")
        else:
            is_star = row["category"] == "star"
            ref = None if is_star else prepare_ref(row, i + 1)
            if ref is not None:
                print(f"[{i + 1}/{len(rows)}] img2img {cid} ({row['name']})", flush=True)
                out = with_retry(lambda: gen_edit(ref, real_prompt(row)), cid)
            else:
                p = star_prompt(row) if is_star else f"{row['nameEn']} ({row['name']}): {row['hint']}. {TONE.get(row['category'], '')}. {COMMON_GEN}"
                print(f"[{i + 1}/{len(rows)}] gen {cid} ({row['name']})", flush=True)
                out = with_retry(lambda: gen_text(p), cid)
            out.save(cached, "WEBP", quality=90, method=5)
        big.parent.mkdir(parents=True, exist_ok=True)
        thumb.parent.mkdir(parents=True, exist_ok=True)
        out.save(big, "WEBP", quality=88, method=5)
        out.resize((450, 600), Image.LANCZOS).save(thumb, "WEBP", quality=86, method=5)
        print(f"  OK {row['big']}", flush=True)
        if i < len(rows) - 1:
            time.sleep(6)
    print("ALL DONE", flush=True)


if __name__ == "__main__":
    main()
