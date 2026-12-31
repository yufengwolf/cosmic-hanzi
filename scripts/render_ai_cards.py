"""用 AI 生图（TeleAI Xing-Image2.0 / 豆包）覆盖程序化示意卡图与错配恒星图。

严格按天体类别设定视觉（恒星必须自发光、禁行星盘/明暗终止线），
背景从 12 套深空主题中按 ID 哈希轮换，避免千篇一律。

用法：
  python scripts/render_ai_cards.py --scope sample        # 各类抽样 8 张，检查效果
  python scripts/render_ai_cards.py --scope v5            # 577 张 v5 新增天体
  python scripts/render_ai_cards.py --scope v4            # 195 张 v4 程序化兜底
  python scripts/render_ai_cards.py --scope starbad       # 明显错配的恒星复用图
  python scripts/render_ai_cards.py --scope all           # 以上全部
  python scripts/render_ai_cards.py --ids star:pollux,asteroid__15_eunomia
可选：--limit N --offset N --categories star,comet --force

缓存 atlas/raw-ai/<id>.webp，幂等断点续跑；限频 + 失败重试。
默认走 TeleAI Xing-Image2.0（Bearer 鉴权 + 异步回查，1 并发），豆包恢复后可 --provider doubao。
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import os
import sys
import threading
import time
import urllib.error
import urllib.request
import uuid
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import generate_atlas_cards as g  # noqa: E402

CACHE = ROOT / "atlas/raw-ai"
RAW_EXP = ROOT / "atlas/raw-exp"
V4Q = ROOT / "scripts/expansion-queue.json"
V5Q = ROOT / "scripts/expansion-v5-queue.json"
CSV = ROOT / "scripts/atlas-roster.csv"
ASTRO = Path(r"C:\Users\99432\code\WorkBuddy_workspace\mkdocs-blog\docs\data")
BRIGHT = {s["proper"].lower(): s for s in
          json.loads((ASTRO / "catalog-bright.json").read_text(encoding="utf8"))["stars"] if s.get("proper")}

MIN_GAP = 3.5
_last = [0.0]
_gate = threading.Lock()
TELEAI_CONF = ROOT / "scripts/teleai_config.json"

# 全部复用旧卡图的恒星：旧图多为暗球/带环行星，统一重绘为自发光恒星
STAR_BAD = [
    r["id"] for r in csv.DictReader(CSV.open(encoding="utf-8-sig", newline=""))
    if r["category"] == "star" and r["imgPlan"] == "reuse"
]

BACKGROUNDS = [
    "deep midnight sapphire starfield with faint lilac nebula wisps",
    "near-black indigo starfield with a sparse scatter of distant blue stars",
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
]

POSITIONS = [
    "centered slightly above middle",
    "slightly off-center to the upper left",
    "slightly off-center to the upper right",
]

COMMON = (
    "Photorealistic cinematic astrophotography, vertical 3:4 portrait composition, "
    "no text, no labels, no letters, no numbers, no watermark, no border, no frame, "
    "no collage, no constellation lines, no human, no spacecraft, rich contrast, fine detail, "
    "object {pos} occupying about {pct} percent of the frame, surrounded by {bg}."
)


def throttle(gap: float | None = None):
    gap = MIN_GAP if gap is None else gap
    with _gate:
        dt = time.time() - _last[0]
        if dt < gap:
            time.sleep(gap - dt)
        _last[0] = time.time()


def teleai_gen_text(prompt: str, timeout: int = 240) -> Image.Image:
    """TeleAI Xing-Image2.0：提交异步任务并轮询回查；仅 Bearer 鉴权，勿传 X-APP-ID。"""
    conf = json.loads(TELEAI_CONF.read_text(encoding="utf8")) if TELEAI_CONF.exists() else {}
    api_key = os.environ.get("TELEAI_API_KEY") or conf.get("apiKey") or ""
    if not api_key:
        raise RuntimeError("TeleAI 缺少 API Key（环境变量 TELEAI_API_KEY 或 scripts/teleai_config.json）")
    endpoint = conf.get("endpoint") or "https://api-maas.teleai.com.cn/aipaas/mllm/v1/aiGeneratedImage/multimodal"
    prefix = conf.get("filePrefix") or "https://api-maas.teleai.com.cn/aipaas-file/lm"
    headers = {"Content-Type": "application/json", "Authorization": "Bearer " + api_key}
    seq_id = "hz-" + uuid.uuid4().hex[:16]
    body = {
        "seq_id": seq_id, "task_id": 10001, "prompt": prompt, "batch_size": 1,
        "resolution_ratio": [3, 4], "return_mode": 1,
        "extra_message": [{"key": "quality", "value": "normal"}, {"key": "task", "value": "t2i"}],
    }
    req = urllib.request.Request(endpoint, data=json.dumps(body).encode("utf8"), headers=headers, method="POST")
    with urllib.request.urlopen(req, timeout=60) as r:
        sub = json.loads(r.read().decode("utf8"))
    if sub.get("code") != "10000" or sub.get("flag") == 0:
        raise RuntimeError(f"TeleAI submit failed: {sub.get('code')} {sub.get('message')}")
    query_url = sub.get("resultUrl") or "https://openapi.teleagi.cn/aipaas/lm/v1/asyncResult/query"
    q_headers = {"Authorization": "Bearer " + api_key}
    sep = "&" if "?" in query_url else "?"
    deadline = time.time() + timeout
    result = None
    while time.time() < deadline:
        time.sleep(2.5)
        try:
            with urllib.request.urlopen(
                urllib.request.Request(f"{query_url}{sep}requestId={seq_id}", headers=q_headers), timeout=40
            ) as r:
                result = json.loads(r.read().decode("utf8"))
        except Exception:
            continue
        if result.get("code") == "990003":
            continue
        if result.get("code") == "10000" and (result.get("data") or {}).get("status") == 2:
            break
        raise RuntimeError(f"TeleAI query failed: {result.get('code')} {result.get('message')}")
    else:
        raise RuntimeError(f"TeleAI timeout after {timeout}s seq_id={seq_id}")
    imgs = ((result.get("data") or {}).get("task_result") or {}).get("out_image") or []
    if not imgs:
        raise RuntimeError("TeleAI returned no images")
    path = imgs[0]
    url = path if path.startswith("http") else prefix + path
    last_err = None
    for h in ({}, q_headers):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=h), timeout=90) as r:
                raw = r.read()
            if raw:
                return Image.open(io.BytesIO(raw)).convert("RGB")
        except Exception as e:
            last_err = e
    raise RuntimeError(f"TeleAI download failed: {last_err}")


def seed_of(item: dict, salt: bytes = b"") -> int:
    return int.from_bytes(hashlib.blake2b(item["id"].encode(), digest_size=8, person=salt).digest(), "big")


CAT_BG_OFFSET = {
    "star": 0, "multiple_star": 5, "asteroid": 2, "comet": 7,
    "nebula": 9, "galaxy": 3, "cluster": 10, "moon": 4, "planet": 6,
    "dwarf_planet": 8, "black_hole": 1, "structure": 11,
}


def star_color(item: dict, h: int) -> str:
    """依据 IAU 亮星温度或光谱型给真实发光色。"""
    temp = None
    s = BRIGHT.get((item.get("nameEn") or "").lower()) or {}
    est = s.get("estimate") or {}
    t = (est.get("temp_k") or {}).get("value")
    if isinstance(t, (int, float)):
        temp = t
    sub = item.get("subtype") or ""
    if temp is None:
        # 从「K0III / M2Iab / G2V」等光谱型粗估
        import re
        m = re.search(r"\b([OBAFGKM])\s*\d", sub)
        if m:
            temp = {"O": 35000, "B": 20000, "A": 9000, "F": 6800,
                    "G": 5800, "K": 4400, "M": 3100}[m.group(1)]
    if temp is None:
        temp = [3200, 4200, 5700, 6500, 9000, 14000, 26000][h % 7]
    if temp >= 20000:
        return "intense electric blue-white photosphere with brilliant white-hot core and long sharp cyan diffraction spikes"
    if temp >= 10000:
        return "dazzling blue-white photosphere with luminous icy halo and crisp star diffraction rays"
    if temp >= 7500:
        return "brilliant silvery-white photosphere with delicate pale-blue corona and fine diffraction spikes"
    if temp >= 5800:
        return "radiant golden-white sun-like photosphere with warm amber corona and lively solar granulation"
    if temp >= 4500:
        return "blazing orange giant photosphere with glowing mottled surface and broad amber-gold corona"
    if temp >= 3200:
        return "glowing deep orange-red giant photosphere with turbulent convective cells and warm ember halo"
    return "luminous crimson-red cool star photosphere with glowing ruby corona and dusty red veil"


AST_FORMS = [
    "A nearly spherical rubble-pile body with a gently flattened pole",
    "A long cigar-shaped elongated body with a narrow waist",
    "A bilobed contact-binary body with two rounded lobes joined by a deep neck",
    "A flat pancake-shaped oblate body with a broad uneven plateau",
    "An angular jagged shard-like body with sharp facets and a deep cleft",
    "A round body dominated by one enormous impact basin spanning half the visible face",
    "A gravitationally bound binary pair of two separate asteroids",
    "A compact rounded body encircled by a faint narrow ring of dusty debris",
]
AST_MATERIALS = [
    "dark charcoal-black carbonaceous surface with very low albedo and fine regolith",
    "warm grey-brown stony silicate surface with scattered bright impact rays",
    "dull pewter-grey metallic surface with subtle sheen, hammered craters and matte oxidized patches",
    "bright pale basalt-grey surface with high albedo, matte dust and dark ejecta deposits",
    "chalky frost-white icy surface with pale blue frost in crevices",
    "deep rusty red-brown organic-rich surface with dark tar-like patches",
    "mottled olive-grey surface with dull greenish mineral flecks",
    "dusty ochre-tan surface with layered ridges and fine parallel grooves",
]
AST_LIGHTS = [
    "strong side-rim lighting leaving most of the body in dramatic silhouette",
    "high frontal sunlight revealing full surface texture and bright highlights",
    "grazing low-angle sunlight casting long shadows across craters and ridges",
    "backlit by a distant sun with a bright glowing halo along the edge",
    "soft double illumination from a nearby sun and faint reflected planetary light",
]
AST_SHOTS = [
    "whole body fully visible and isolated, filling about 60 percent of the frame",
    "whole body fully visible as a small distant view occupying about 25 percent of the frame",
    "whole body fully visible in a diagonal three-quarter view",
    "whole body fully visible in the lower half, seen from a slightly low angle",
    "whole body fully visible off-center in the upper left with open space below",
    "whole body fully visible at about 45 percent of the frame, rotated obliquely",
]
AST_BG = [
    "a glowing golden Milky Way core band with dense star clouds",
    "a faint warm zodiacal dust glow along the ecliptic plane",
    "the soft curved blue limb of a distant planet at the frame edge",
    "a luminous teal and violet nebula veil far behind",
    "a warm golden solar glare with subtle lens flare from a distant Sun",
    "a dark dust lane with a sparse scatter of crisp stars",
    "a cool blue-white distant star cluster glimmering in the background",
    "a dim reddish-brown cosmic dust cloud fading into deep black",
]
AST_REAL = {
    "asteroid__4_vesta": (
        "A nearly spherical bright protoplanet with a high-albedo pale basalt-grey surface, "
        "a colossal impact basin near its south pole, dark ejecta streaks and shallow grooves"
    ),
    "asteroid__pallas": (
        "A highly irregular tilted rocky body with a deeply gouged surface, sharp ridges, "
        "and several large dark craters"
    ),
    "asteroid__juno": (
        "An irregular potato-shaped stony asteroid with a pale tan silicate surface, "
        "one prominent crater and broad regolith plains"
    ),
    "asteroid__chiron": (
        "A dark reddish centaur body with a faint narrow dusty ring and a subtle blue-green coma"
    ),
    "asteroid__10199_chariklo": (
        "A small dark centaur body encircled by two narrow bright dusty rings"
    ),
    "asteroid__243_ida": (
        "A strongly elongated lumpy asteroid with a tiny companion moon hovering nearby"
    ),
    "asteroid__617_patroclus": (
        "Two similar-sized dark carbonaceous asteroids flying close together as a binary pair"
    ),
}


def asteroid_prompt_for(item: dict, provider: str) -> str:
    """小行星多维差异化：形态 × 材质 × 光照 × 构图 × 背景，按 ID 哈希分层取值。"""
    key = item["id"].replace(":", "__")
    real = AST_REAL.get(key)
    if real:
        form_desc = real
    else:
        fi = seed_of(item, b"ast-form") % 10
        fi = fi % 6 if fi >= 8 else fi  # 双星/带环仅占约 20%
        form = AST_FORMS[fi]
        mat = AST_MATERIALS[seed_of(item, b"ast-mat") % len(AST_MATERIALS)]
        form_desc = f"{form}, made of {mat}, craters and rough relief"
    light = AST_LIGHTS[seed_of(item, b"ast-light") % len(AST_LIGHTS)]
    shot = AST_SHOTS[seed_of(item, b"ast-shot") % len(AST_SHOTS)]
    bg = AST_BG[seed_of(item, b"ast-bg") % len(AST_BG)]
    view = "seen in full from outside as one isolated small body floating freely in open space"
    if provider == "teleai":
        return f"{form_desc}, {light}, {shot}, {view}, surrounded by {bg}, vertical 3:4 portrait, photorealistic deep-space astrophotography, crisp fine detail, pure outer space view."
    return (
        f"{form_desc}, {light}, {shot}, {view}, surrounded by {bg}, "
        "vertical 3:4 portrait composition, photorealistic deep-space astrophotography, "
        "no text, no labels, no letters, no numbers, no watermark, no border, "
        "no surface close-up, no ground landscape, rich contrast, fine detail."
    )


def prompt_for(item: dict) -> str:
    h = seed_of(item)
    cat = item["category"]
    bg = BACKGROUNDS[(h + CAT_BG_OFFSET.get(cat, 1)) % len(BACKGROUNDS)]
    pos = POSITIONS[(h >> 5) % len(POSITIONS)]
    pct = [38, 42, 46, 50][(h >> 9) % 4]
    name = item["name"]
    en = item.get("nameEn") or ""
    label = f"{name} ({en})" if en and en != name else name
    tail = COMMON.format(pos=pos, pct=pct, bg=bg)

    if cat == "star":
        color = star_color(item, h)
        flare = ["subtle natural lens bloom and six-point diffraction rays",
                 "soft radiant corona with delicate star spikes",
                 "brilliant central glow spilling light into the surrounding darkness"][h % 3]
        return (
            f"Self-luminous glowing star {label}: {color}, {flare}. "
            f"The star is blazing with its own light from an incandescent photosphere and radiant corona, "
            f"clearly a star rather than a planet. "
            f"STRICTLY NO planet, NO planetary disk, NO dark terminator shadow, NO dark side, "
            f"NO cloud bands, NO solid surface, NO rings, NO crescent. {tail}"
        )

    if cat == "multiple_star":
        c1 = star_color(item, h)
        c2 = star_color(item, h >> 4)
        return (
            f"Gravitationally bound multiple-star system {label}: two or three distinct self-luminous stars "
            f"close together in space, one {c1}, the companion {c2}, each with its own glowing corona "
            f"and crisp diffraction spikes, warm light interplay between them. "
            f"All stars blaze with their own light; STRICTLY NO planets, NO dark terminator, NO rings, NO single planet disk. {tail}"
        )

    if cat == "nebula":
        palettes = [
            "luminous magenta and violet hydrogen clouds with cyan oxygen filaments and dark dust lanes",
            "glowing teal and turquoise gas clouds with golden ionized rims and embedded young bright stars",
            "deep crimson and rose-red emission nebula with velvety dark dust pillars and sparkling stars",
            "ethereal blue and indigo reflection nebula with delicate wispy filaments and bright blue stars",
            "warm amber and copper cosmic clouds with dark silhouetted dust and fresh starlight",
        ]
        return (
            f"Glowing diffuse nebula {label}: {palettes[h % len(palettes)]}, "
            f"translucent layered gas illuminated from within by newborn stars, fine filamentary structure. "
            f"STRICTLY NO solid sphere, NO planet, NO round disk, NO hard edge. {tail}"
        )

    if cat == "galaxy":
        kind = ["grand-design spiral galaxy with sweeping luminous arms, dust lanes and a bright golden core",
                "barred spiral galaxy with a glowing central bar, blue star-forming arms and warm nucleus",
                "giant elliptical galaxy with a smooth radiant golden-white halo and swarms of tiny globular clusters",
                "edge-on spiral galaxy with a bright bulging core and a dark equatorial dust lane"][h % 4]
        return (
            f"Deep-space galaxy {label}: {kind}, surrounded by faint distant galaxies and pinpoint stars. "
            f"Clearly an immense galaxy of billions of stars; STRICTLY NO planet, NO solid ball, NO rings around a planet. {tail}"
        )

    if cat == "comet":
        return (
            f"Comet {label}: a small bright icy nucleus wrapped in a luminous fuzzy greenish-blue coma, "
            f"streaming a long straight blue ion tail and a broader curved pale-gold dust tail pointing away from the Sun, "
            f"fine debris sparkles along the tails. "
            f"STRICTLY NO planet disk, NO solid circular ball, NO rings. {tail}"
        )

    if cat == "cluster":
        return (
            f"Star cluster {label}: a dense gravitational gathering of hundreds of distinct glowing stars, "
            f"bright blue-white and golden members concentrated toward the center with fainter stars scattering outward, "
            f"each star with its own delicate diffraction spikes and soft halo, subtle unresolved starlight haze. "
            f"Clearly many individual stars; STRICTLY NO single planet, NO solid sphere, NO big central ball. {tail}"
        )

    if cat == "asteroid":
        return asteroid_prompt_for(item, "doubao")

    if cat == "moon":
        surface = ["heavily cratered grey rocky surface with bright ejecta rays",
                   "cracked pale ice crust with blue-white frost and ridges",
                   "sulphur-yellow and ochre volcanic plains with dark spots",
                   "banded icy surface with reddish fracture lines",
                   "charcoal basalt terrain with frosty polar caps"][h % 5]
        return (
            f"Natural satellite {label}: a non-luminous spherical moon with {surface}, "
            f"lit by a distant sun with a soft natural terminator shadow, no atmosphere glow, "
            f"clearly a moon rather than a star. STRICTLY NO self-luminous glow, NO corona, NO rings, NO cloud bands. {tail}"
        )

    if cat in ("planet", "dwarf_planet"):
        if cat == "dwarf_planet":
            kind = ["small icy dwarf planet with cracked nitrogen-ice plains and a thin frosty rim",
                    "rocky-ice dwarf world with dark organic-red terrain and bright frost patches",
                    "pale ochre dwarf planet with a smooth frozen surface and subtle cratering"][h % 3]
            return (
                f"Dwarf planet {label}: {kind}, a modest rounded world lit by a distant sun with a "
                f"natural terminator shadow, reflected light only, never emitting its own light. "
                f"STRICTLY NO blazing corona, NO star flare, NO self-illumination, NO giant planet bands. {tail}"
            )
        kind = ["gas giant with subtle banded cloud belts and a faint atmospheric limb glow",
                "rocky terrestrial world with continents, oceans and thin white clouds",
                "ice giant with smooth pale blue atmospheric bands and a delicate haze"][h % 3]
        return (
            f"Planet {label}: {kind}, lit by a distant sun with a natural terminator shadow, "
            f"reflected light only, never emitting its own light. "
            f"STRICTLY NO blazing corona, NO star flare, NO self-illumination. {tail}"
        )

    if cat == "black_hole":
        return (
            f"Supermassive black hole {label}: pitch-black circular event-horizon shadow surrounded by a "
            f"relativistically beamed glowing accretion disk and a thin bright photon ring, "
            f"gravitational lensing warping the background starlight. "
            f"STRICTLY NO solid planet surface, NO normal star disk. {tail}"
        )

    if cat == "structure":
        return (
            f"Large-scale cosmic structure {label}: immense web-like filaments of galaxies and luminous "
            f"dark-matter nodes stretching across deep space, faint blue-violet glow along the cosmic web, "
            f"countless tiny galaxies as points of light. "
            f"STRICTLY NO single big planet or solid sphere. {tail}"
        )

    return f"Celestial object {label}, realistic deep-space astrophotography. {tail}"


TELEAI_TAIL = "Vertical 3:4 portrait, photorealistic deep-space astrophotography, crisp fine detail, {bg}, pure outer space view."


def teleai_prompt_for(item: dict) -> str:
    """Xing-Image2.0 提示词：正面描述、不带天体名与负面词清单。

    实测该模型会把名称渲染成文字、并因「no constellation lines / no ground」等
    负面词反而画出星座连线和地表，故改为纯正面构图描述。
    """
    h = seed_of(item)
    cat = item["category"]
    bg = BACKGROUNDS[(h + CAT_BG_OFFSET.get(cat, 1)) % len(BACKGROUNDS)]
    tail = TELEAI_TAIL.format(bg=bg)

    if cat == "star":
        return (
            f"A single self-luminous glowing star with {star_color(item, h)}, "
            f"blazing with its own incandescent photosphere and radiant corona, "
            f"round luminous disk centered, {tail}"
        )
    if cat == "multiple_star":
        c1, c2 = star_color(item, h), star_color(item, h >> 4)
        return (
            f"Two or three distinct self-luminous stars bound close together, one with {c1}, "
            f"the companion with {c2}, each with its own glowing corona and soft diffraction spikes, "
            f"warm light interplay between them, {tail}"
        )
    if cat == "nebula":
        palettes = [
            "luminous magenta and violet hydrogen clouds with cyan oxygen filaments and dark dust lanes",
            "glowing teal and turquoise gas clouds with golden ionized rims and embedded young bright stars",
            "deep crimson and rose-red emission nebula with velvety dark dust pillars and sparkling stars",
            "ethereal blue and indigo reflection nebula with wispy filaments and bright blue stars",
            "warm amber and copper cosmic clouds with dark silhouetted dust and fresh starlight",
        ]
        return f"An immense luminous diffuse nebula of layered translucent gas with {palettes[h % 5]}, {tail}"
    if cat == "galaxy":
        kind = ["grand-design spiral galaxy with sweeping luminous arms, dust lanes and a bright golden core",
                "barred spiral galaxy with a glowing central bar, blue star-forming arms and warm nucleus",
                "giant elliptical galaxy with a smooth radiant golden-white halo and swarms of tiny globular clusters",
                "edge-on spiral galaxy with a bright bulging core and a dark equatorial dust lane"]
        return f"An immense {kind[h % 4]}, surrounded by faint distant galaxies and pinpoint stars, {tail}"
    if cat == "comet":
        return (
            "A small bright icy comet nucleus wrapped in a luminous fuzzy greenish-blue coma, "
            "streaming a long straight blue ion tail and a broader curved pale-gold dust tail, "
            "fine debris sparkles along the tails, " + tail
        )
    if cat == "cluster":
        return (
            "A dense gravitational gathering of hundreds of distinct glowing stars, bright blue-white "
            "and golden members concentrated toward the center with fainter stars scattering outward, "
            "each with delicate diffraction spikes and soft halo, " + tail
        )
    if cat == "asteroid":
        return asteroid_prompt_for(item, "teleai")
    if cat == "moon":
        surface = ["heavily cratered grey rocky surface with bright ejecta rays",
                   "cracked pale ice crust with blue-white frost and ridges",
                   "sulphur-yellow and ochre volcanic plains with dark spots",
                   "banded icy surface with reddish fracture lines",
                   "charcoal basalt terrain with frosty polar caps"][h % 5]
        return (
            f"A single isolated round natural satellite with {surface}, soft natural shading, "
            f"reflected sunlight only, whole sphere visible, {tail}"
        )
    if cat == "dwarf_planet":
        kind = ["pale grey-white frozen plains and dark reddish-brown cratered terrain",
                "mottled dark organic-red terrain with bright white frost patches",
                "smooth pale ochre icy crust with subtle cratering"][h % 3]
        return (
            f"A single isolated small round icy dwarf planet seen from deep space, whole sphere centered, "
            f"{kind}, half illuminated, {tail}"
        )
    if cat == "planet":
        kind = ["subtle banded cloud belts and a faint atmospheric limb glow",
                "continents, deep blue oceans and thin white clouds",
                "smooth pale blue atmospheric bands and a delicate haze"][h % 3]
        return (
            f"A single isolated round planet seen from deep space, whole sphere centered, {kind}, "
            f"half illuminated, {tail}"
        )
    if cat == "black_hole":
        return (
            "A pitch-black circular shadow of a supermassive black hole encircled by a brilliant "
            "relativistically warped glowing accretion disk and thin bright photon ring, "
            "background starlight lensed around it, " + tail
        )
    if cat == "structure":
        return (
            "Immense web-like filaments of tiny distant galaxies and luminous cosmic nodes stretching "
            "across deep space, faint blue-violet glow along the cosmic web, " + tail
        )
    return f"A single isolated celestial object suspended in deep space, {tail}"


def load_scope(scope: str, categories: set[str] | None, exclude_categories: set[str] | None = None) -> list[dict]:
    by_id = {}
    with CSV.open(encoding="utf-8-sig", newline="") as f:
        for r in csv.DictReader(f):
            by_id[r["id"]] = r

    v4 = []
    for q in json.loads(V4Q.read_text(encoding="utf-8")):
        if (CACHE.parent / "raw-exp" / (q["id"].replace(":", "__") + ".webp")).exists():
            continue
        if (ROOT / q["big"]).exists():
            v4.append(q)
    v5 = json.loads(V5Q.read_text(encoding="utf-8"))
    starbad = [by_id[i] for i in STAR_BAD if i in by_id]

    if scope == "v4":
        items = v4
    elif scope == "v5":
        items = v5
    elif scope == "starbad":
        items = starbad
    elif scope == "sample":
        picks = []
        for cat in ["star", "multiple_star", "asteroid", "comet", "nebula", "galaxy", "cluster"]:
            pool = [x for x in (v4 + v5 + starbad) if x["category"] == cat]
            if pool:
                picks.append(pool[len(pool) // 3])
        items = picks
    else:
        items = v4 + v5 + starbad

    if categories:
        items = [x for x in items if x["category"] in categories]
    if exclude_categories:
        items = [x for x in items if x["category"] not in exclude_categories]
    # 去重保序
    seen, out = set(), []
    for x in items:
        if x["id"] not in seen:
            seen.add(x["id"])
            out.append(x)
    return out


def save_pair(img: Image.Image, item: dict):
    big = ROOT / item["big"]
    thumb = ROOT / item["thumb"]
    big.parent.mkdir(parents=True, exist_ok=True)
    thumb.parent.mkdir(parents=True, exist_ok=True)
    img.convert("RGB").resize((768, 1024), Image.LANCZOS).save(big, "WEBP", quality=88, method=5)
    img.convert("RGB").resize((450, 600), Image.LANCZOS).save(thumb, "WEBP", quality=86, method=5)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--scope", default="all", choices=["sample", "v4", "v5", "starbad", "all"])
    ap.add_argument("--ids", help="逗号分隔的 id，优先于 scope")
    ap.add_argument("--categories", help="逗号分隔的类别过滤")
    ap.add_argument("--exclude-categories", help="逗号分隔的类别排除")
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--offset", type=int, default=0)
    ap.add_argument("--force", action="store_true", help="忽略缓存重新生成")
    ap.add_argument("--skip-cached", action="store_true", help="自动跳过已缓存项，不必手动算 offset")
    ap.add_argument("--sync-only", action="store_true", help="只把已缓存 AI 图写回 big/thumb，不调用生图 API")
    ap.add_argument("--shard", help="分片 i/n（0 起），用于两个后端并行且互不重叠")
    ap.add_argument("--workers", type=int, default=1, help="并发数（TeleAI 1 并发；豆包默认 3.5s 限频）")
    ap.add_argument("--provider", default="teleai", choices=["teleai", "doubao"], help="生图后端")
    args = ap.parse_args()

    cats = set(args.categories.split(",")) if args.categories else None
    excl = set(args.exclude_categories.split(",")) if args.exclude_categories else None
    if args.ids:
        by_id = {}
        with CSV.open(encoding="utf-8-sig", newline="") as f:
            for r in csv.DictReader(f):
                by_id[r["id"]] = r
        items = [by_id[i] for i in args.ids.split(",") if i in by_id]
    else:
        items = load_scope(args.scope, cats, excl)
    if args.skip_cached and not args.force:
        items = [x for x in items if not (CACHE / (x["id"].replace(":", "__") + ".webp")).exists()]
    if args.sync_only:
        items = [x for x in items if (CACHE / (x["id"].replace(":", "__") + ".webp")).exists()]
    if args.shard:
        si, sn = (int(v) for v in args.shard.split("/"))
        items = items[si::sn]
    items = items[args.offset: args.offset + args.limit if args.limit else None]
    CACHE.mkdir(parents=True, exist_ok=True)

    gen_fn = teleai_gen_text if args.provider == "teleai" else g.gen_text
    prompt_fn = teleai_prompt_for if args.provider == "teleai" else prompt_for
    gap = 1.2 if args.provider == "teleai" else MIN_GAP

    def gen_one(item):
        for attempt in range(6):
            try:
                throttle(gap)
                return gen_fn(prompt_fn(item))
            except Exception as e:
                wait = 8 + 8 * attempt
                print(f"  retry {attempt + 1}/6 {item['id']}: {str(e)[:100]}", flush=True)
                time.sleep(wait)
        raise RuntimeError("gen failed after 6 attempts")

    def render_one(item):
        cached = CACHE / (item["id"].replace(":", "__") + ".webp")
        if not args.force and cached.exists():
            out = Image.open(cached).convert("RGB")
            status = "CACHE"
        else:
            t0 = time.time()
            out = gen_one(item)
            out.save(cached, "WEBP", quality=90, method=5)
            status = f"NEW {time.time() - t0:.1f}s"
        save_pair(out, item)
        return status

    t_start = time.time()
    cached_n = sum(1 for x in items if (CACHE / (x["id"].replace(":", "__") + ".webp")).exists())
    print(f"scope={args.scope} provider={args.provider} jobs={len(items)} cached_in_range={cached_n} "
          f"need_gen={len(items) - cached_n} force={args.force} workers={args.workers}", flush=True)
    ok = fail = gen_n = hit_n = 0
    if args.workers <= 1:
        for i, item in enumerate(items, 1):
            try:
                status = render_one(item)
                ok += 1
                hit_n += status == "CACHE"
                gen_n += status != "CACHE"
                print(f"[{i}/{len(items)}] {item['id']} {item['name']} | {status}", flush=True)
            except Exception as e:
                fail += 1
                print(f"FAIL {item['id']} ({item['name']}): {str(e)[:120]}", flush=True)
            if i % 20 == 0 or i == len(items):
                print(f"progress {i}/{len(items)} ok={ok} fail={fail} new={gen_n} cache={hit_n}", flush=True)
    else:
        with ThreadPoolExecutor(max_workers=args.workers) as pool:
            futs = {pool.submit(render_one, x): x for x in items}
            for i, fut in enumerate(as_completed(futs), 1):
                x = futs[fut]
                try:
                    status = fut.result()
                    ok += 1
                    hit_n += status == "CACHE"
                    gen_n += status != "CACHE"
                    print(f"[{i}/{len(items)}] {x['id']} {x['name']} | {status}", flush=True)
                except Exception as e:
                    fail += 1
                    print(f"FAIL {x['id']} ({x['name']}): {str(e)[:120]}", flush=True)
                if i % 20 == 0 or i == len(items):
                    print(f"progress {i}/{len(items)} ok={ok} fail={fail} new={gen_n} cache={hit_n}", flush=True)
    all_items = items if (args.ids or args.categories) else load_scope(args.scope, None)
    remaining = sum(1 for x in all_items if not (CACHE / (x["id"].replace(":", "__") + ".webp")).exists())
    next_hint = "next=重跑同命令" if args.skip_cached else f"next_offset={args.offset + len(items)}"
    print(f"DONE ok={ok} fail={fail} new={gen_n} cache_hit={hit_n} "
          f"elapsed={time.time() - t_start:.0f}s remaining={remaining}/{len(all_items)} {next_hint}", flush=True)


if __name__ == "__main__":
    main()
