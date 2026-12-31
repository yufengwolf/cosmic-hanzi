"""低频调用本地豆包 API 补齐 pending_cards.json 中缺失的 3:4 图鉴卡图。

串行 + 6s 间隔避开限流；裁去底部 9% 水印后居中裁为 3:4，
输出 768×1024 大图与 450×600 缩略图；已存在则跳过（幂等）。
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

COMMON = ("Cinematic astrophotography, vertical 3:4 portrait composition, "
          "the celestial object centered in the upper-middle area occupying about 45 percent "
          "of the frame, generous dark starfield and delicate nebula wisps around it, "
          "no text, no labels, no watermark, no border, no frame, high detail, rich contrast")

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

VISUAL = {
    "蒂加登星": "tiny dim ruby-red dwarf star with warm red halo and two faint orbiting planet silhouettes",
    "鲁坦星": "compact crimson red dwarf star with soft red glow and a few tiny orbiting planet dots",
    "土卫五": "icy Saturn moon Rhea with bright wispy ice cliffs and densely cratered silver surface",
    "天卫三": "icy Uranus moon Titania with a pale blue-grey cratered surface and deep canyon scars",
    "海卫一": "Neptune moon Triton with pinkish nitrogen-ice cantaloupe terrain and dark geyser plumes",
    "冥卫一": "Charon with grey icy surface, reddish polar cap and a huge dark canyon belt",
    "谷神星": "dwarf planet Ceres with bright salt deposits inside Occator crater and dark rocky surface",
    "冥王星": "Pluto with a bright heart-shaped nitrogen ice plain Tombaugh Regio and rugged brown mountains",
    "阋神星": "icy distant dwarf planet Eris with pale reflective surface and a thin frosty haze",
    "鸟神星": "reddish icy dwarf planet Makemake with a dark reddish surface and faint methane frost",
    "罗斯154": "small active red dwarf flare star with sudden ruby eruption arcs and dark red surface",
    "格利泽699": "quiet dim red dwarf star with soft crimson radiance and faint red dust halo",
    "卡普坦星": "old metal-poor orange-red dwarf star with deep amber glow and sparse surrounding stars",
    "拉卡伊9352": "bright southern red dwarf star with crisp ruby core and gentle reddish corona",
    "开普勒37": "warm golden-yellow dwarf star with a tiny rocky planet silhouette crossing its disk",
    "开普勒62": "soft golden dwarf star with several small distant transiting planet silhouettes",
    "开普勒10": "bright yellow dwarf star with a close dark rocky planet casting a tiny transit shadow",
    "开普勒20": "golden sun-like star with a tidy row of small dark transiting planets",
    "军市一": "brilliant blue-white giant star with sharp cyan diffraction spikes in dark blue space",
    "参宿五": "bright blue-white giant star with luminous sapphire glow and delicate star rays",
    "尾宿八": "hot blue-white star in Scorpius with intense ice-blue radiance and faint blue nebulosity",
    "角宿一": "brilliant blue-white binary star shining with vivid sapphire and cyan radiance",
    "天鹰座 ζ": "warm orange giant star with soft amber corona and coppery stellar halo",
    "金牛座 ε": "orange-red giant star with swollen amber disk and gentle golden haze",
    "猎户座 μ": "orange-red giant star with warm tangerine glow in dusty Orion starfield",
    "武仙座 α": "huge deep red giant star with coppery swollen surface and surrounding dusty red cloud",
    "仙后座 ρ": "luminous warm yellow-orange hypergiant star with unstable glowing dust shells",
    "天蝎座 AH": "enormous deep crimson red supergiant with dusty scarlet envelope and faint dust arcs",
    "大犬座 VY": "colossal red supergiant with vast mottled crimson disk surrounded by thick dusty red clouds",
    "天鹅座 NML": "gigantic deep scarlet red supergiant with glowing red dust envelope and ember nebula",
    "麒麟座V616": "small stellar-mass black hole with dark event horizon, thin hot blue accretion arc and gas stream",
    "大麦哲伦云X-1": "stellar-mass black hole with dark core, bright X-ray hot accretion disk and blue companion star",
    "半人马座A*": "supermassive black hole with pitch-black shadow, glowing gold accretion disk and faint radio jets",
    "3C 273": "bright quasar core with a luminous blue-white relativistic jet shooting from a dark central black hole",
    "猎户座四边形星团": "four dazzling young blue-white stars clustered in glowing pink-orange Orion nebula gas",
    "M92 武仙座球状星团": "dense ancient globular cluster of countless tiny golden and white stars tightly packed",
    "M15 飞马座球状星团": "dense globular cluster with brilliant concentrated golden core and sparkling star halo",
    "M3 猎犬座球状星团": "rich spherical globular cluster of hundreds of thousands of tiny amber and white stars",
    "三叶星云": "Trifid nebula split into three pink and blue lobes by dark dust lanes with bright young stars",
    "面纱星云": "delicate supernova remnant filaments of glowing cyan and rose-red wispy veil across dark space",
    "礁湖星云": "Lagoon nebula M8 with luminous pink-magenta emission clouds and a dark dust lagoon",
    "船底座星云": "Carina nebula with towering cosmic dust pillars, glowing golden stars and crimson gas clouds",
    "黑眼星系": "spiral galaxy M64 with sweeping arms and a striking dark dust band across its bright core",
    "南风车星系": "bright face-on spiral galaxy M83 with vivid pink star-forming arms and golden core",
    "NGC 1300": "classic barred spiral galaxy with a long straight golden bar and sweeping blue arms",
    "波德星系": "elegant grand-design spiral galaxy M81 with smooth blue arms and warm luminous core",
    "雪茄星系": "edge-on starburst galaxy M82 shaped like a narrow golden cigar with glowing pink hydrogen plumes rising above and below its disk",
    "向日葵星系": "realistic face-on spiral galaxy M63 (Sunflower Galaxy) with many tightly wound golden-yellow spiral arms dotted with blue star clusters around a bright warm core, genuine astronomical photograph, absolutely no flowers or petals",
    "室女座超星系团": "rich sheet of countless glowing golden galaxies clustered in deep blue-violet space",
    "巨引源": "mysterious dense gravitational concentration of galaxies with warped glowing filaments converging",
    "斯隆长城": "enormous wall-like filament of thousands of glowing galaxies stretching across deep space",
    "南极墙": "vast curved cosmic wall of distant galaxies and luminous filaments in dark indigo space",
    "参宿六": "brilliant blue-white supergiant star Saiph in Orion with intense icy sapphire radiance and faint blue-white nebula glow",
    "十字架二": "large deep orange-red giant star Gacrux at the top of the Southern Cross with warm coppery swollen surface and soft amber halo",
    "卷舌二": "hot luminous blue supergiant star Menkib in Perseus with crisp electric-blue core and delicate cyan stellar wind",
    "英仙座 ζ": "brilliant blue-white supergiant star Zeta Persei with radiant sapphire glow and faint surrounding blue dust",
    "大犬座 ο²": "intense hot blue supergiant star Omicron2 Canis Majoris with bright ice-blue disk and soft turquoise halo",
    "辇道增七": "warm golden-orange giant star Albireo paired with a tiny sapphire-blue companion star in deep space",
}


def fetch_img(url: str) -> Image.Image:
    with urllib.request.urlopen(url, timeout=120) as r:
        raw = r.read()
    im = Image.open(io.BytesIO(raw)).convert("RGB")
    w, h = im.size
    im = im.crop((0, 0, w, int(h * 0.91)))
    target = 3 / 4
    if im.width / im.height > target:
        nw = int(im.height * target)
        im = im.crop(((im.width - nw) // 2, 0, (im.width + nw) // 2, im.height))
    else:
        nh = int(im.width / target)
        im = im.crop((0, (im.height - nh) // 2, im.width, (im.height + nh) // 2))
    return im.resize((768, 1024), Image.LANCZOS)


def gen_one(item: dict) -> None:
    big = ROOT / item["big"]
    thumb = ROOT / item["thumb"]
    if big.exists() and thumb.exists():
        print(f"skip {item['name']}", flush=True)
        return
    name = item["name"]
    if name not in VISUAL:
        raise RuntimeError(f"missing VISUAL prompt for {name}")
    prompt = f"{VISUAL[name]}. {TONE[item['hero']]}. {COMMON}"
    payload = {"model": MODEL, "prompt": prompt, "n": 1}
    req = urllib.request.Request(API, data=json.dumps(payload).encode("utf8"),
                                 headers={"Content-Type": "application/json"})
    for attempt in range(6):
        try:
            with urllib.request.urlopen(req, timeout=180) as r:
                url = json.loads(r.read().decode("utf8"))["data"][0]["url"]
            im = fetch_img(url)
            big.parent.mkdir(parents=True, exist_ok=True)
            thumb.parent.mkdir(parents=True, exist_ok=True)
            im.save(big, "WEBP", quality=88, method=5)
            im.resize((450, 600), Image.LANCZOS).save(thumb, "WEBP", quality=86, method=5)
            print(f"OK {item['big']} {name}", flush=True)
            return
        except Exception as e:
            msg = str(e)
            wait = 18 + 6 * attempt if any(k in msg for k in ("710022002", "访问频繁", "502", "429")) else 5 + 3 * attempt
            print(f"  retry {attempt + 1}/6 in {wait}s for {name}: {msg[:110]}", flush=True)
            time.sleep(wait)
    raise RuntimeError(f"failed for {name}")


def main():
    items = json.loads((ROOT / "scripts/pending_cards.json").read_text(encoding="utf8"))
    for i, item in enumerate(items):
        gen_one(item)
        if i < len(items) - 1:
            time.sleep(6)
    print("ALL DONE", len(items), flush=True)


if __name__ == "__main__":
    main()
