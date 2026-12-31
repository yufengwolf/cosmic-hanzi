"""v3.2 星系团/大尺度卡图修复：统一改为「哈勃深空场」真实星系群像，杜绝行星球/光环/黑洞眼。

沿用 regenerate_v31.gen 的 17 RPM 限速；覆盖 atlas/raw-v31 缓存并落盘。
"""
from __future__ import annotations

import csv
from pathlib import Path

import regenerate_v31 as r

ROOT = r.ROOT

CORE = (
    "Wide-field Hubble Deep Field astrophotograph: hundreds of tiny separate golden-white "
    "elliptical galaxies and small blue spiral galaxies scattered across a vast dark sky, "
    "many small independent galaxies of comparable size, absolutely NO large central sphere, "
    "NO planet, NO ring, NO accretion disk, NO black hole, NO single dominant round object. "
    "Vertical 3:4 portrait, deep black starfield, photorealistic, no text, no labels, no watermark, no border."
)

PROMPTS = {
    "structure:virgo_cluster": CORE.replace(
        "hundreds of tiny separate golden-white",
        "a very dense concentration of hundreds of tiny separate warm golden-white") +
        " A rich nearby galaxy cluster with many bright elliptical galaxies and a few enlarged foreground galaxies.",
    "structure:abell_0426": CORE.replace(
        "small blue spiral galaxies", "small blue spiral galaxies and glowing intracluster gas") +
        " A rich northern galaxy cluster with several long thin gravitational lensing arcs.",
    "structure:bullet_cluster": (
        "Wide-field Chandra X-ray and Hubble optical composite of two colliding galaxy clusters: "
        "two distinct clumps of dozens of small golden elliptical galaxies, one compact bullet-shaped "
        "clump on the left and a larger loose clump on the right, with a faint pinkish-hot X-ray gas "
        "cloud between them; absolutely NO large central sphere, NO planet, NO ring, NO black hole. "
        "Vertical 3:4 portrait, deep black starfield, photorealistic, no text, no labels, no watermark."
    ),
    "structure:abell_2744": CORE + " Several thin curved blue gravitational lensing arcs sweeping around multiple galaxy clumps.",
    "structure:abell_370": CORE + " One prominent long curved blue gravitational lensing arc crossing the galaxy concentration.",
    "structure:abell_2218": CORE + " A neat pattern of thin concentric blue lensing arclets around the densest galaxy clump.",
    "structure:abell_2029": (
        "Wide-field Hubble astrophotograph of Abell 2029: one very large smooth diffuse elliptical "
        "galaxy glowing softly cream-white with no sharp edge and no surface texture, surrounded by "
        "many dozens of tiny separate companion galaxies; absolutely NO planet surface, NO stripes, "
        "NO ring, NO disk, NO spiral arms, NO accretion disk. Vertical 3:4 portrait, deep black "
        "starfield, photorealistic, no text, no labels, no watermark."
    ),
    "structure:bootes_void": (
        "Wide-field deep galaxy survey photograph of a giant cosmic void: a largely empty dark "
        "central region containing only a handful of very faint distant dwarf galaxies, bordered on "
        "all sides by curving filaments of countless tiny golden and blue galaxies; absolutely NO "
        "large central sphere, NO ring, NO black hole, NO planet. Vertical 3:4 portrait, deep black "
        "starfield, photorealistic, no text, no labels, no watermark."
    ),
    "structure:sloan_great_wall": (
        "Wide-field deep galaxy survey photograph of the Sloan Great Wall: a long sweeping curved "
        "chain of countless tiny golden and blue galaxies forming a vast wall across the frame, with "
        "dark empty cosmic voids above and below; absolutely NO large central sphere, NO ring, "
        "NO planet, NO black hole. Vertical 3:4 portrait, deep black starfield, photorealistic, "
        "no text, no labels, no watermark."
    ),
    "structure:virgo_supercluster": (
        "Wide-field deep galaxy survey photograph of the Virgo Supercluster: broad filaments of "
        "countless small galaxies streaming toward a denser knot of golden elliptical galaxies, "
        "faint blue-violet intergalactic threads weaving between dark voids; absolutely NO large "
        "central sphere, NO ring, NO planet, NO black hole. Vertical 3:4 portrait, deep black "
        "starfield, photorealistic, no text, no labels, no watermark."
    ),
    "structure:hercules_corona_wall": (
        "Wide-field deep galaxy survey photograph of an immense cosmic wall: a vast arc of thousands "
        "of tiny distant galaxies tracing a glowing filament across dark space, faint violet-blue "
        "gas threads, dark voids on both sides; absolutely NO large central sphere, NO ring, "
        "NO planet, NO black hole. Vertical 3:4 portrait, deep black starfield, photorealistic, "
        "no text, no labels, no watermark."
    ),
}


def main():
    r.CACHE.mkdir(parents=True, exist_ok=True)
    rows = list(csv.DictReader((ROOT / "scripts/atlas-roster.csv").open(encoding="utf-8-sig")))
    by_id = {x["id"]: x for x in rows}
    print("jobs", len(PROMPTS), flush=True)
    for i, (cid, prompt) in enumerate(PROMPTS.items(), 1):
        row = by_id[cid]
        print(f"[{i}/{len(PROMPTS)}] {cid} ({row['name']})", flush=True)
        out = r.gen(prompt)
        out.save(r.CACHE / (cid.replace(":", "__") + ".webp"), "WEBP", quality=90, method=5)
        r.save(out, row)
        print("  OK", row["big"], flush=True)
    print("ALL DONE", flush=True)


if __name__ == "__main__":
    main()
