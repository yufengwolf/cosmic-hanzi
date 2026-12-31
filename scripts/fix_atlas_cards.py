"""重做 v3 目检不合格的黑洞 / 大尺度结构 / IC 1101 星系卡图。

覆盖写入 atlas/cards + thumbs + atlas/raw-polished 缓存（幂等，可传 ID 参数只重做指定项）。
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

BH_CORE = (
    "Single coherent photorealistic black hole in deep space, vertical 3:4 portrait, "
    "centered and occupying about 40 percent of frame width with generous dark starfield: "
    "a solid pitch-black spherical event horizon with strong gravitational lensing, "
    "a tilted thin luminous accretion disk wrapping around it in real 3D perspective "
    "(front half crossing below the dark sphere, back half bent upward into a bright lensed arc above it), "
    "volumetric depth, Doppler brightness asymmetry, hot plasma glow, faint lensed background stars, "
    "NO cross-shaped diffraction spikes, NO vertical or horizontal laser beams, "
    "NO split panels, NO collage, NO duplicate rings, NO text, NO labels, NO watermark, NO border."
)
BH_STYLE = {
    "black_hole:v404_cyg": "warm amber-orange accretion disk seen at 25 degrees tilt, soft dusty glow",
    "black_hole:cyg_x1": "icy blue-white hot accretion disk tilted 20 degrees, a small distant blue companion star glint",
    "black_hole:sgr_a_star": "compact golden-white disk with a faint swirling dust lane and dense Galactic-center starfield",
    "black_hole:m87_star": "asymmetric glowing orange-white photon ring with a very subtle short faint jet to the upper right, not a cross",
    "black_hole:ton618": "blazing violet-white ultra-luminous disk tilted 30 degrees, intense lensing halo",
    "black_hole:phoenix_a": "deep crimson-gold disk tilted 22 degrees, warm cluster galaxies faint in background",
    "black_hole:v616_mon": "small dark sphere with a thin cyan-amber disk at 35 degrees, quiet starfield",
    "black_hole:m31_star": "steeply tilted 45 degrees warm gold disk with a faint Andromeda star haze behind",
    "black_hole:ngc1275_star": "broad blue-violet disk at 18 degrees, gentle gas filaments around it",
    "black_hole:cen_a_star": "thick dusty amber disk at 28 degrees with faint relativistic jet haze to one side only",
    "black_hole:3c_273": "bright sapphire-white disk at 32 degrees, one subtle narrow jet angled upper left, NO straight vertical beam",
    "black_hole:gaia_bh1": "quiet dark sphere with a thin pale-gold disk at 40 degrees, sparse nearby stars",
    "black_hole:ic1101_bh": "massive deep-orange disk at 24 degrees with a clearly visible spherical black shadow and luminous front edge",
    "black_hole:oj_287": "turbulent orange-white double-brightened disk at 20 degrees with a solid black central shadow",
    "black_hole:j2157_3602": "huge brilliant golden-white disk at 30 degrees, strong 3D foreshortening and bright lensed upper arc, solid black sphere center",
}
STRUCT_CORE = (
    "Wide-field deep-space astrophotography, vertical 3:4 portrait, cinematic volumetric depth, "
    "thousands of tiny distinct galaxies and star points clustered along large-scale cosmic filaments, "
    "delicate blue-violet and warm gold luminous gas haze, vast dark voids between threads, "
    "NO single large round planet, NO striped gas giant like Jupiter, NO sun-like star ball, "
    "NO central spherical object, NO black hole ring, NO text, NO labels, NO watermark, NO border."
)
STRUCT_STYLE = {
    "structure:virgo_supercluster": "a rich scattered sheet of hundreds of small spiral and elliptical galaxies around the Local Group region, soft blue-neutral cosmic dust",
    "structure:shapley_supercluster": "an exceptionally dense concentration of thousands of tiny golden-white galaxies gathered into several intersecting filaments, vast scale",
    "structure:great_attractor": "a subtle gravitational convergence of galaxy filaments flowing toward a bright but diffuse hidden mass region, no distinct central sphere",
    "structure:perseus_pisces_supercluster": "two enormous faint galaxy sheets connected by thin blue-white filaments, cool indigo tone, grand scale",
    "structure:sloan_great_wall": "a long sweeping curved wall of galaxies stretching diagonally across the frame, bright knot clusters along the ridge, dark voids above and below",
    "structure:south_pole_wall": "a vast ghostly curved wall of faint galaxies sweeping across the lower two thirds, deep teal-violet glow, quiet starfield above",
    "structure:abell_0426": "a rich galaxy cluster: hundreds of small elliptical golden galaxies scattered in a glowing hot X-ray gas cloud, a few bright member galaxies with faint halos, no single dominant sphere",
    "galaxy:ic1101": (
        "The giant elliptical galaxy IC 1101: an enormous smooth luminous golden-white oval stellar halo "
        "filling the center, extremely dense bright core, vast diffuse extended envelope of billions of "
        "unresolved stars, a few tiny faint companion galaxies nearby, NO bands, NO stripes, NO Jupiter-like "
        "surface, NO spiral arms, NO central dark hole, NO text, NO labels, NO watermark, NO border."
    ),
}
PROMPTS = {}
for cid, st in BH_STYLE.items():
    PROMPTS[cid] = f"{BH_CORE} Distinctive feature: {st}."
for cid, st in STRUCT_STYLE.items():
    core = "" if cid == "galaxy:ic1101" else STRUCT_CORE + " "
    PROMPTS[cid] = core + f"Subject: {st}."


def slow_retry(fn, label: str):
    for attempt in range(8):
        try:
            return fn()
        except Exception as e:
            msg = str(e)
            wait = 55 + 15 * attempt if any(k in msg for k in ("710022002", "502", "429", "rate limited", "访问频繁")) else 15 + 5 * attempt
            print(f"  retry {attempt + 1}/8 in {wait}s for {label}: {msg[:120]}", flush=True)
            time.sleep(wait)
    raise RuntimeError(f"failed: {label}")


def main():
    only = set(sys.argv[1:])
    rows = list(csv.DictReader((ROOT / "scripts/atlas-roster.csv").open(encoding="utf-8-sig")))
    by_id = {r["id"]: r for r in rows}
    todo = [cid for cid in PROMPTS if cid in by_id and (not only or cid in only or cid.split(":")[1] in only)]
    print("fix jobs", len(todo), flush=True)
    time.sleep(45)  # 等待限流窗口恢复
    for i, cid in enumerate(todo, 1):
        r = by_id[cid]
        print(f"[{i}/{len(todo)}] {cid} ({r['name']})", flush=True)
        out = slow_retry(lambda p=PROMPTS[cid]: g.gen_text(p), cid)
        cached = g.CACHE / (cid.replace(":", "__") + ".webp")
        out.save(cached, "WEBP", quality=90, method=5)
        big = ROOT / r["big"]
        thumb = ROOT / r["thumb"]
        big.parent.mkdir(parents=True, exist_ok=True)
        thumb.parent.mkdir(parents=True, exist_ok=True)
        out.save(big, "WEBP", quality=88, method=5)
        out.resize((450, 600), Image.LANCZOS).save(thumb, "WEBP", quality=86, method=5)
        print(f"  OK {r['big']}", flush=True)
        if i < len(todo):
            time.sleep(15)
    print("FIX DONE", flush=True)


if __name__ == "__main__":
    main()
