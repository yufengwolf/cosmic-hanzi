"""为扩充的 413 张天体卡补图：131 张真实星野笔记原图合成 + 282 颗 IAU 亮星 AI 生成。

用法：
  python scripts/render_expansion_cards.py --phase ref
  python scripts/render_expansion_cards.py --phase gen --limit 100
限速 3.5s（17 RPM），缓存 atlas/raw-exp/，幂等可断点续跑。
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import build_nasa_cards as bc  # noqa: E402
import generate_atlas_cards as g  # noqa: E402

QUEUE = ROOT / "scripts/expansion-queue.json"
CACHE = ROOT / "atlas/raw-exp"
ASTRO = Path(r"C:\Users\99432\code\WorkBuddy_workspace\mkdocs-blog\docs\data")
BRIGHT = {s["proper"].lower(): s for s in
          json.loads((ASTRO / "catalog-bright.json").read_text(encoding="utf8"))["stars"] if s.get("proper")}
MIN_GAP = 3.5   # 全局 17 RPM 上限
_last = [0.0]
_gate = threading.Lock()


def throttle():
    with _gate:
        dt = time.time() - _last[0]
        if dt < MIN_GAP:
            time.sleep(MIN_GAP - dt)
        _last[0] = time.time()


def card_prompt(item: dict) -> str:
    en = item["nameEn"]
    h = int(hashlib.md5(item["id"].encode()).hexdigest()[:6], 16)
    if item["category"] != "star":
        kind = {
            "moon": "small irregular rocky or icy natural satellite with craters and subtle surface relief",
            "planet": "distant exoplanet / minor planetary world with believable atmospheric or rocky detail",
        }.get(item["category"], item["subtype"])
        shade = ["slate grey and dusty beige", "pale ice blue and frost white",
                 "warm ochre and rust brown", "charcoal basalt with faint icy veins"][h % 4]
        return (
            f"Photorealistic deep-space astrophotography of {en} ({item['name']}): "
            f"a {kind}, tones of {shade}, lit by a distant sun with soft terminator shadow, "
            f"vertical 3:4 portrait, centered object occupying about 45 percent of the frame, "
            f"generous dark starfield around it, no text, no labels, no watermark, no border, no collage."
        )
    s = BRIGHT.get(en.lower()) or {}
    est = s.get("estimate") or {}
    temp = (est.get("temp_k") or {}).get("value") or 6000
    if temp >= 25000:
        color = "intense electric blue-white with razor-sharp cyan diffraction spikes"
    elif temp >= 10000:
        color = "brilliant blue-white with crisp icy halo and fine diffraction rays"
    elif temp >= 7500:
        color = "bright silvery white with delicate pale-blue corona"
    elif temp >= 5800:
        color = "warm golden-white sun-like glow with soft amber corona"
    elif temp >= 4500:
        color = "rich tangerine-orange giant glow with mottled surface"
    elif temp >= 3200:
        color = "deep coppery red-orange giant with warm ember halo"
    else:
        color = "deep crimson-red cool star with dusty ruby halo"
    h = int(hashlib.md5(item["id"].encode()).hexdigest()[:6], 16)
    bg = [
        "deep midnight sapphire starfield with faint lilac nebula wisps",
        "near-black indigo starfield with a sparse scatter of distant blue stars",
        "midnight violet starfield with delicate teal cosmic dust",
        "dark navy starfield with a faint golden milky-way haze",
        "deep charcoal-blue starfield with subtle cyan nebulosity",
    ][h % 5]
    tilt = ["slightly off-center upper-left", "centered upper-middle", "slightly off-center upper-right"][h % 3]
    return (
        f"Photorealistic astrophotography of the named star {en} ({item['name']}), "
        f"effective temperature about {int(temp)} K: {color}. "
        f"Vertical 3:4 portrait, the luminous star {tilt} occupying about 42 percent of the frame, "
        f"{bg}, rich contrast, natural stellar bloom and subtle lens diffraction, "
        f"no text, no labels, no watermark, no border, no collage, no planets."
    )


def save_pair(img: Image.Image, item: dict):
    big = ROOT / item["big"]
    thumb = ROOT / item["thumb"]
    big.parent.mkdir(parents=True, exist_ok=True)
    thumb.parent.mkdir(parents=True, exist_ok=True)
    img = img.convert("RGB").resize((768, 1024), Image.LANCZOS)
    img.save(big, "WEBP", quality=88, method=5)
    img.resize((450, 600), Image.LANCZOS).save(thumb, "WEBP", quality=86, method=5)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--phase", choices=["ref", "gen"], required=True)
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--offset", type=int, default=0)
    args = ap.parse_args()

    queue = json.loads(QUEUE.read_text(encoding="utf-8"))
    items = [q for q in queue if (bool(q["ref"]) if args.phase == "ref" else not q["ref"])]
    items = items[args.offset: args.offset + args.limit if args.limit else None]
    done = fail = 0
    CACHE.mkdir(parents=True, exist_ok=True)

    pending = [q for q in items if not (ROOT / q["big"]).exists() or not (ROOT / q["thumb"]).exists()]
    done = len(items) - len(pending)

    def gen_one(item):
        for attempt in range(4):
            try:
                throttle()
                return g.gen_text(card_prompt(item))
            except Exception as e:
                if attempt == 3:
                    raise
                print(f"  retry {attempt + 1}/4 {item['id']}: {str(e)[:90]}", flush=True)
                time.sleep(4 + 4 * attempt)

    def render_one(item):
        cached = CACHE / (item["id"].replace(":", "__") + ".webp")
        if not cached.exists():
            out = gen_one(item)
            out.save(cached, "WEBP", quality=90, method=5)
        save_pair(Image.open(cached).convert("RGB"), item)
        return item["id"]

    if args.phase == "ref":
        for i, item in enumerate(pending):
            try:
                src = Image.open(item["ref"]).convert("RGBA")
                save_pair(bc.compose(src, i + 1, item["category"], force_full=True, isolated_override=True), item)
                done += 1
            except Exception as e:
                fail += 1
                print(f"FAIL {item['id']}: {e}", flush=True)
    else:
        with ThreadPoolExecutor(max_workers=2) as pool:
            futs = {pool.submit(render_one, q): q for q in pending}
            total = len(pending)
            for i, fut in enumerate(as_completed(futs), 1):
                q = futs[fut]
                try:
                    fut.result()
                    done += 1
                except Exception as e:
                    fail += 1
                    print(f"FAIL {q['id']}: {e}", flush=True)
                if i % 20 == 0 or i == total:
                    print(f"[{args.phase}] {i}/{total} ok={done} fail={fail}", flush=True)
    print(f"DONE {args.phase}: ok={done} fail={fail} total={len(items)}", flush=True)


if __name__ == "__main__":
    main()
