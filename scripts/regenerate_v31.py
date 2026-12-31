"""v3.1 卡图重绘：IC 1101、重复图、大尺度结构、新增 12 颗天体、部分黑洞变体。

严格限速：豆包 API 20 RPM，脚本每次 POST 间隔 >= 3.5s（<= 17 次/分），含重试。
幂等：结果缓存 atlas/raw-v31/<id>.webp；存在则直接落盘，不重复请求。
"""
from __future__ import annotations

import csv
import sys
import time
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import generate_atlas_cards as g  # noqa: E402

CACHE = ROOT / "atlas/raw-v31"
MIN_GAP = 3.5  # 17 req/min，留 3 RPM 余量
_last = [0.0]

BASE = (
    "Photorealistic deep-space astrophotography, vertical 3:4 portrait, centered celestial object "
    "occupying about 45 percent of the frame with generous dark starfield around it, rich contrast, "
    "no text, no labels, no watermark, no border, no frame, no collage, no split panels."
)

PROMPTS = {
    # 用户点名重绘：IC 1101 巨型椭圆星系（绝不能是条纹球 / 旋涡 / 圆盘环）
    "galaxy:ic1101": (
        "Hubble Space Telescope photograph of IC 1101, an immense giant elliptical galaxy: "
        "a smooth, featureless, softly glowing cream-gold elliptical body with a bright compact core "
        "and a very faint wide outer halo; absolutely no spiral arms, no disk, no ring, no stripes, "
        "no planetary surface; surrounded by tiny distant background galaxies and faint globular "
        "star clusters in a deep black starfield. " + BASE
    ),
    # 7 个新增著名星系团（真实天文摄影风格，非散布方块 / 非行星球）
    "structure:bullet_cluster": (
        "Chandra X-ray and Hubble optical composite of the Bullet Cluster: two colliding galaxy clusters, "
        "a dense blue-tinted main cluster on the right and a smaller bullet-shaped subcluster on the left, "
        "pinkish hot X-ray gas cloud trailing between them, hundreds of tiny golden elliptical galaxies, "
        "gravitational lensing arcs, deep black starfield. " + BASE
    ),
    "structure:abell_2744": (
        "JWST deep field photograph of Abell 2744 Pandora's Cluster: a rich swarm of hundreds of small "
        "golden and white galaxies clustered around several bright cores, striking elongated blue "
        "gravitational-lensing arcs curving around the cluster mass, far background galaxies, "
        "deep black space. " + BASE
    ),
    "structure:abell_370": (
        "Hubble photograph of Abell 370 galaxy cluster: a dense concentration of yellowish elliptical "
        "and spiral galaxies with a dramatic long curved blue gravitational lensing arc sweeping across "
        "the field, faint scattered background galaxies, deep black starfield. " + BASE
    ),
    "structure:abell_2218": (
        "Hubble photograph of Abell 2218: a tight rich cluster of warm golden galaxies surrounded by "
        "multiple concentric thin blue gravitational lensing arcs and tiny arclets, deep black sky "
        "with a few distant field galaxies. " + BASE
    ),
    "structure:abell_2029": (
        "Chandra and optical view of Abell 2029: one colossal smooth golden elliptical galaxy at the "
        "center embedded in a huge diffuse blue-white X-ray glowing gas halo, encircled by many tiny "
        "companion galaxies, deep black space. " + BASE
    ),
    "structure:leo_cluster": (
        "Deep astrophotograph of the Leo Cluster Abell 1367: a loose gathering of bright blue spiral "
        "galaxies with delicate tidal tails and warm golden ellipticals, faint intergalactic gas, "
        "scattered distant galaxies in deep black starfield. " + BASE
    ),
    "structure:hercules_cluster": (
        "Deep astrophotograph of the Hercules Cluster Abell 2151: a colorful group of face-on and "
        "tilted spiral galaxies with blue star-forming arms and golden elliptical galaxies, "
        "no center sphere, no planet, deep black starfield. " + BASE
    ),
    # 2 新增星云
    "nebula:boomerang": (
        "Boomerang Nebula, the coldest known place in the universe: a symmetrical bipolar hourglass "
        "of pale golden-white fine dust and gas expanding in two curved lobes like a boomerang, "
        "a tiny bright central star, dark cold space around it. " + BASE
    ),
    "nebula:ant_nebula": (
        "Ant Nebula Menzel 3: a delicate bipolar planetary nebula with two lobed warm orange-red "
        "gas wings narrowing at a bright waist, fine filamentary structure, a tiny white dwarf core, "
        "deep black starfield. " + BASE
    ),
    # 2 新增星系
    "galaxy:ngc891": (
        "NGC 891 Silver Sliver Galaxy seen almost perfectly edge-on: a razor-thin bright silvery "
        "spiral disk crossing the frame diagonally, a dark dust lane slicing along its middle, "
        "faint blue star clusters above and below the plane, sparse distant galaxies. " + BASE
    ),
    "galaxy:ngc1365": (
        "NGC 1365 Great Barred Spiral Galaxy seen face-on: a long bright golden central stellar bar "
        "spawning two sweeping spiral arms rich with blue young star clusters and dark dust lanes, "
        "small companion galaxy nearby, deep black starfield. " + BASE
    ),
    # 1 新增恒星
    "star:alcor": (
        "Alcor, the famous naked-eye companion of Mizar in the Big Dipper: a crisp brilliant "
        "white A-type main-sequence star with a soft icy blue-white halo and subtle diffraction "
        "spikes, a tiny distant companion spark, quiet deep sapphire starfield. " + BASE
    ),
    # 4 组恒星完全重复图：给每组第二颗单独生成
    "star:naos": (
        "Naos (Zeta Puppis), an extremely hot blue supergiant: blazing electric blue-white core "
        "with fierce ultraviolet glow and delicate stellar wind wisps, sparse southern starfield. " + BASE
    ),
    "star:aludra": (
        "Aludra (Eta Canis Majoris), a luminous blue supergiant: intense sapphire-blue star "
        "with a broad cyan halo and faint surrounding blue nebula glow, warm dust specks nearby. " + BASE
    ),
    "star:trappist_1": (
        "TRAPPIST-1, an ultra-cool red dwarf: a small deep crimson-red star with a soft ember glow "
        "and a neat row of tiny faint planetary silhouettes crossing in front, quiet dark starfield. " + BASE
    ),
    "star:s_persei": (
        "S Persei, a huge red supergiant: swollen deep orange-red mottled stellar surface with a "
        "coppery dusty envelope and faint surrounding blue cluster stars, warm crimson halo. " + BASE
    ),
    # 2 张仍为派生的大尺度结构
    "structure:virgo_supercluster": (
        "Wide-field deep survey of the Virgo Supercluster: a vast filamentary web of thousands of "
        "tiny galaxies streaming toward a brighter dense Virgo core, faint blue-violet cosmic web "
        "threads weaving through dark voids, no single large planet or sphere. " + BASE
    ),
    "structure:sloan_great_wall": (
        "Large-scale galaxy survey visualization of the Sloan Great Wall: a long sweeping curved "
        "filament of countless small glowing galaxies forming a cosmic wall across deep space, "
        "dark empty voids on both sides, no single planet or sphere. " + BASE
    ),
    # 5 张黑洞差异化立体变体（实心黑球 + 倾斜吸积盘，无十字光条、无拼接）
    "black_hole:m87_star": (
        "M87* supermassive black hole: a perfectly round pitch-black shadow sphere with a bright "
        "asymmetric orange-white tilted accretion disk wrapping around it, relativistic beaming "
        "brighter on one side, faint violet jet base, deep black starfield, single coherent subject. " + BASE
    ),
    "black_hole:cyg_x1": (
        "Cygnus X-1 stellar-mass black hole: a small solid black sphere pulling a glowing blue "
        "accretion stream from a hot blue companion star, tilted amber-white disk, crisp 3D depth, "
        "single coherent subject, deep starfield. " + BASE
    ),
    "black_hole:v404_cyg": (
        "V404 Cygni black hole: solid pitch-black sphere with a steeply tilted thin ruby-gold "
        "accretion disk and subtle lensed light arching over the top, faint dust cloud, "
        "single coherent subject, deep starfield. " + BASE
    ),
    "black_hole:ton618": (
        "TON 618 ultramassive black hole: enormous black shadow sphere encircled by a vast "
        "luminous tilted violet-white accretion disk with swirling hot plasma, strong gravitational "
        "lensing halo, deep starfield, single coherent subject. " + BASE
    ),
    "black_hole:j2157-3602": (
        "Black hole J2157-3602: a solid black sphere with a brilliant tilted cyan-gold quasar "
        "accretion disk, luminous inner ring and subtle lensed upper arc, deep black starfield, "
        "single coherent subject. " + BASE
    ),
}


def throttle():
    gap = time.time() - _last[0]
    if gap < MIN_GAP:
        time.sleep(MIN_GAP - gap)
    _last[0] = time.time()


def gen(prompt: str) -> Image.Image:
    import io
    import json
    import urllib.request
    payload = json.dumps({"model": g.MODEL, "prompt": prompt, "n": 1}).encode("utf8")
    for attempt in range(6):
        throttle()
        try:
            req = urllib.request.Request(g.GEN_API, data=payload,
                                         headers={"Content-Type": "application/json"})
            with urllib.request.urlopen(req, timeout=240) as r:
                url = json.loads(r.read().decode("utf8"))["data"][0]["url"]
            return g.crop_3_4(Image.open(io.BytesIO(g.fetch(url))).convert("RGB"))
        except Exception as e:
            msg = str(e)
            wait = 20 + 8 * attempt if any(k in msg for k in ("710022002", "429", "502", "访问频繁")) else 5 + 5 * attempt
            print(f"    retry {attempt+1}/6 in {wait}s: {msg[:110]}", flush=True)
            time.sleep(wait)
    raise RuntimeError("generation failed")


def save(out: Image.Image, r: dict):
    big = ROOT / r["big"]
    thumb = ROOT / r["thumb"]
    big.parent.mkdir(parents=True, exist_ok=True)
    thumb.parent.mkdir(parents=True, exist_ok=True)
    out.save(big, "WEBP", quality=88, method=5)
    out.resize((450, 600), Image.LANCZOS).save(thumb, "WEBP", quality=86, method=5)


def main():
    CACHE.mkdir(parents=True, exist_ok=True)
    rows = list(csv.DictReader((ROOT / "scripts/atlas-roster.csv").open(encoding="utf-8-sig")))
    by_id = {r["id"]: r for r in rows}
    todo = [(cid, p) for cid, p in PROMPTS.items() if cid in by_id]
    print("jobs", len(todo), flush=True)
    for i, (cid, prompt) in enumerate(todo, 1):
        r = by_id[cid]
        cached = CACHE / (cid.replace(":", "__") + ".webp")
        if cached.exists():
            out = Image.open(cached).convert("RGB")
        else:
            print(f"[{i}/{len(todo)}] {cid} ({r['name']})", flush=True)
            out = gen(prompt)
            out.save(cached, "WEBP", quality=90, method=5)
        save(out, r)
        print(f"  OK {r['big']}", flush=True)
    print("ALL DONE", flush=True)


if __name__ == "__main__":
    main()
