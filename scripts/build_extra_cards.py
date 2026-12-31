"""从 scripts/extra-roster.csv 与 hero-cards.js 主题色生成 extra-cards.js。

与 hero-cards.js 合并后构成统一 144 张天体图鉴（12 类 × 12 = 144）：
编号 73–144，与闯关主图鉴 1–72 共用同一本图鉴与同一套进度存储 hz_cards_<用户>；
「星辰闯关」每认 30 个不同字、「听音检验」每答对 20 题，都从同一卡池顺序发放。
"""
from __future__ import annotations

import csv
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CSV = ROOT / "scripts/extra-roster.csv"
HERO = ROOT / "hero-cards.js"
OUT = ROOT / "extra-cards.js"
LY_KM = 9.4607e12


def parse_diameter_km(text: str) -> float | None:
    """把「约 3,643 km」「约 5.5 万光年」「约 1,000.00 光年」统一换算为 km。"""
    s = text.replace(",", "").replace("约", "").strip()
    m = re.match(r"^([\d.]+)\s*(亿|万)?\s*(光年|km|千米)$", s)
    if not m:
        return None
    val = float(m.group(1))
    mult = {"": 1, "万": 1e4, "亿": 1e8}[m.group(2) or ""]
    if m.group(3) == "光年":
        return val * mult * LY_KM
    return val * mult


def main():
    hero_src = HERO.read_text(encoding="utf8")
    arr = json.loads(re.search(r"window\.HERO_CARDS\s*=\s*(\[.*\])\s*;", hero_src, re.S).group(1))
    theme = {}
    for c in arr:
        if c["hero"] not in theme:
            theme[c["hero"]] = {
                "heroName": c["heroName"], "branch": c["branch"], "beast": c["beast"],
                "role": c["role"], "scene": c["scene"], "el": c["el"],
                "elLabel": f"直径{c['elShort'].replace('约 ', '约 ')}" if c["elShort"].startswith("约") else c["elShort"],
                "elColor": c["elColor"], "elGlow": c["elGlow"],
            }

    rows = list(csv.DictReader(CSV.open(encoding="utf-8-sig")))
    cards = []
    for i, r in enumerate(rows, 1):
        cid = r["类别ID"]
        t = theme[cid]
        no = 72 + i
        cards.append({
            "no": no,
            "code": f"E{i:02d}",
            "extra": True,
            "type": cid,
            "hero": cid,
            "heroName": t["heroName"],
            "branch": t["branch"],
            "beast": t["beast"],
            "role": t["role"],
            "scene": r["直径显示"],
            "diameterKm": parse_diameter_km(r["直径显示"]),
            "el": t["el"],
            "elLabel": "直径" + r["直径显示"],
            "elShort": r["直径显示"],
            "elColor": t["elColor"],
            "elGlow": t["elGlow"],
            "motto": r["童趣描述"],
            "name": r["天体名称"],
            "nameEn": r["英文名"],
            "hint": r["童趣描述"],
            "url": f"cosmos/cards/extra/thumbs/E{i:02d}.webp",
            "big": f"cosmos/cards/extra/E{i:02d}.webp",
            "astroUrl": "https://astro-blog-eqt.pages.dev/",
        })

    OUT.write_text(
        "/* ===== 星辰识字 · 统一天体图鉴后 72 张（12 类 × 6，编号 73–144） =====\n"
        "   数据源：scripts/extra-roster.csv，由 scripts/build_extra_cards.py 生成\n"
        "   与 hero-cards.js 合并为 144 张图鉴；闯关与听音检验共用同一发放进度 */\n"
        "window.EXTRA_CARDS = " + json.dumps(cards, ensure_ascii=False, indent=2) + ";\n",
        encoding="utf8",
    )
    print(f"built {len(cards)} extra cards across {len(set(r['类别ID'] for r in rows))} categories; "
          f"diameter parsed {sum(c['diameterKm'] is not None for c in cards)}/{len(cards)}")


if __name__ == "__main__":
    main()
