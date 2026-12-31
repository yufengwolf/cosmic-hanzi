"""生成 40 张深空背景素材，供恒星本体自然合成使用（不占逐卡生图额度）。"""
from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import generate_atlas_cards as g  # noqa: E402
import render_ai_cards as r  # noqa: E402

OUT = ROOT / "atlas/bg-v6"

# 40 套纯背景：暗、空、无主体，只保留星场/银河/尘埃/星云薄纱
SCENES = [
    "deep midnight sapphire starfield with faint lilac nebula wisps",
    "near-black indigo starfield with sparse distant blue pinpoint stars",
    "midnight violet starfield with delicate teal cosmic dust",
    "dark navy starfield with a faint golden Milky Way haze",
    "deep charcoal-blue starfield with subtle cyan nebulosity",
    "dark amber interstellar dust with warm golden micro-glow",
    "dark crimson hydrogen-alpha nebula veil with sparse pinpoint stars",
    "cool slate-blue starfield with fine distant star-cluster bokeh",
    "ink-black deep space with a dense dusting of tiny crisp stars",
    "deep teal-turquoise nebula edge fading into a dark vignette",
    "warm sepia cosmic dust lane with faint faraway stars",
    "blue-violet cosmic fog with a few bright foreground stars",
    "a sweeping diagonal Milky Way dust band with dark rifts and faint star clouds",
    "a pale golden galactic core glow diffusing through dark brown dust lanes",
    "a delicate rose-magenta emission nebula cloud drifting across one corner",
    "a cool emerald oxygen nebula veil with fine filamentary structure",
    "a broad smoky charcoal dust lane crossing a sparse starfield",
    "a distant unresolved globular cluster haze in a dark indigo field",
    "a soft silver-blue reflection nebula glowing around empty dark space",
    "a faint copper-red nebula arc along the lower edge of a dark field",
    "an ultramarine deep-space void with scattered crisp white micro-stars",
    "a subtle turquoise planetary-nebula halo fading softly into black",
    "a warm ochre zodiacal dust glow with a gentle ecliptic gradient",
    "a dark burgundy interstellar cloud with thin translucent edges",
    "a sparse ancient starfield with a few amber and blue color-contrast stars",
    "a faint lavender molecular cloud with delicate dark dust filaments",
    "a misty steel-blue cosmic fog with pinpricks of distant starlight",
    "a dark olive-gold nebula smudge behind a quiet starfield",
    "a deep cobalt starfield with a dim violet nebula band at the top",
    "a faint peach-colored galactic haze low in the frame",
    "a quiet black-void backdrop with a thin diagonal ribbon of faint stars",
    "a delicate aqua nebula wisp curling from the upper right",
    "a dark slate-violet dust cloud with a soft warm rim",
    "a faint crimson star-forming region glow near one edge",
    "a dense but dim distant galaxy-field grain in deep navy space",
    "a soft moonlit-blue fog with tiny pinpoint stars scattered unevenly",
    "a very dark sepia interstellar void with a faint bronze sheen",
    "a thin golden Milky Way wisp crossing the upper third",
    "a subtle plum-violet nebula glow with fine dust speckles",
    "a crisp near-black starfield with a faint teal haze in one corner",
]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--provider", default="teleai", choices=["teleai", "doubao"])
    ap.add_argument("--shard", help="分片 i/n")
    args = ap.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    gen_fn = r.teleai_gen_text if args.provider == "teleai" else g.gen_text
    idxs = list(range(len(SCENES)))
    if args.shard:
        si, sn = (int(v) for v in args.shard.split("/"))
        idxs = idxs[si::sn]

    for i in idxs:
        f = OUT / f"bg_{i:02d}.webp"
        if f.exists():
            print(f"[{i + 1}/{len(SCENES)}] bg_{i:02d} | CACHE", flush=True)
            continue
        scene = SCENES[i]
        if args.provider == "teleai":
            prompt = (
                f"Empty deep-space background backdrop: {scene}, "
                "dark and uncluttered open space in the center, only faint distant pinpoint stars "
                "and delicate diffuse cosmic haze, no large central object, no planet, no bright sun, "
                "vertical 3:4 portrait, photorealistic astrophotography, pure outer space view."
            )
        else:
            prompt = (
                f"Empty deep-space background backdrop: {scene}, "
                "dark and uncluttered open space in the center, only faint distant pinpoint stars "
                "and delicate diffuse cosmic haze, no large central object, no planet, no bright sun, "
                "no text, no watermark, vertical 3:4 portrait, photorealistic astrophotography."
            )
        t0 = time.time()
        try:
            im = gen_fn(prompt)
            im.convert("RGB").resize((768, 1024), Image.LANCZOS).save(f, "WEBP", quality=88, method=5)
            print(f"[{i + 1}/{len(SCENES)}] bg_{i:02d} | NEW {time.time() - t0:.1f}s", flush=True)
        except Exception as e:
            print(f"FAIL bg_{i:02d}: {str(e)[:120]}", flush=True)


if __name__ == "__main__":
    main()
