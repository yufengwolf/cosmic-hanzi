"""校验 scripts/atlas-roster.csv 并生成 atlas-data.js（12 大类 / 动态数量）。"""
from __future__ import annotations

import csv
import json
from collections import Counter
from pathlib import Path
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
# 按普通 → 稀有 → 史诗 → 传说排序，避免后扩充的类别堆在页面底部
CATS = [
    {"id": "moon", "name": "天然卫星", "rarity": "common", "icon": "assets/cat-icons/moon.svg",
     "color": "#a8c6e8", "desc": "簇拥行星的岩石与冰质伙伴"},
    {"id": "planet", "name": "行星", "rarity": "common", "icon": "assets/cat-icons/planet.svg",
     "color": "#5fd0c0", "desc": "环绕恒星运行的球形世界"},
    {"id": "dwarf_planet", "name": "矮行星", "rarity": "common", "icon": "assets/cat-icons/dwarf_planet.svg",
     "color": "#8ce0b8", "desc": "足够圆却未能清空轨道的小世界"},
    {"id": "asteroid", "name": "小行星", "rarity": "common", "icon": "assets/cat-icons/asteroid.svg",
     "color": "#c9b79c", "desc": "有正式专名的太阳系岩石与金属小世界"},
    {"id": "star", "name": "恒星", "rarity": "rare", "icon": "assets/cat-icons/star.svg",
     "color": "#ffd166", "desc": "自己发光发热的炽热星球"},
    {"id": "comet", "name": "彗星", "rarity": "rare", "icon": "assets/cat-icons/comet.svg",
     "color": "#9ef0ff", "desc": "拖着冰尘长尾穿过内太阳系的访客"},
    {"id": "multiple_star", "name": "多星系统", "rarity": "rare", "icon": "assets/cat-icons/multiple_star.svg",
     "color": "#ffe29a", "desc": "彼此引力缠绕的双星与聚星"},
    {"id": "cluster", "name": "星团", "rarity": "rare", "icon": "assets/cat-icons/cluster.svg",
     "color": "#b6c9ff", "desc": "成群诞生、有传统名字的恒星家族"},
    {"id": "nebula", "name": "星云", "rarity": "rare", "icon": "assets/cat-icons/nebula.svg",
     "color": "#ff8fd1", "desc": "恒星诞生的气体与尘埃摇篮"},
    {"id": "galaxy", "name": "星系", "rarity": "epic", "icon": "assets/cat-icons/galaxy.svg",
     "color": "#7cc7ff", "desc": "亿万恒星汇聚的岛屿宇宙"},
    {"id": "black_hole", "name": "黑洞", "rarity": "legendary", "icon": "assets/cat-icons/black_hole.svg",
     "color": "#b794ff", "desc": "连光都无法逃逸的时空深渊"},
    {"id": "structure", "name": "大尺度结构", "rarity": "legendary", "icon": "assets/cat-icons/structure.svg",
     "color": "#ffb478", "desc": "宇宙网与可观测视界"},
]
RARITIES = [
    {"id": "common", "name": "普通", "color": "#7dd3fc", "bg": "rgba(56,189,248,.18)"},
    {"id": "rare", "name": "稀有", "color": "#fcd34d", "bg": "rgba(251,191,36,.18)"},
    {"id": "epic", "name": "史诗", "color": "#c4b5fd", "bg": "rgba(167,139,250,.20)"},
    {"id": "legendary", "name": "传说", "color": "#fda4af", "bg": "rgba(251,113,133,.20)"},
]


def main(check_images: bool = True):
    rows = list(csv.DictReader((ROOT / "scripts/atlas-roster.csv").open(encoding="utf-8-sig")))
    ids = [r["id"] for r in rows]
    assert len(ids) == len(set(ids)) and len(ids) >= 210, "ID 必须唯一且不少于 210 条"
    cats = {c["id"] for c in CATS}
    assert all(r["category"] in cats for r in rows), "存在 12 类之外的类别"
    assert all(r["imgPlan"] in ("reuse", "new") for r in rows)
    assert all((not r["massText"]) or r["massText"] == "暂无可靠质量"
               or ("kg" in r["massText"] and "1e" not in r["massText"]) for r in rows)
    assert all(r["diameterText"] for r in rows), "直径不可为空"
    assert all(r["name"] for r in rows)
    assert all("：" not in r["name"] and "NO." not in r["name"] for r in rows)

    missing = []
    dup_imgs = []
    if check_images:
        import hashlib
        seen = {}
        for r in rows:
            for k, size in (("big", (768, 1024)), ("thumb", (450, 600))):
                p = ROOT / r[k]
                if not p.exists():
                    missing.append((r["id"], k, "missing"))
                    continue
                with Image.open(p) as im:
                    if im.size != size:
                        missing.append((r["id"], k, im.size))
                if k == "big":
                    h = hashlib.md5(p.read_bytes()).hexdigest()
                    if h in seen:
                        dup_imgs.append((seen[h], r["id"]))
                    else:
                        seen[h] = r["id"]

    cards = []
    for r in rows:
        cards.append({
            "id": r["id"], "category": r["category"], "rarity": r["rarity"],
            "name": r["name"], "nameEn": r["nameEn"], "subtype": r["subtype"],
            "diameterKm": float(r["diameterKm"]) if r["diameterKm"] else None,
            "diameterText": r["diameterText"],
            "massKg": float(r["massKg"]) if r["massKg"] else None,
            "massText": r["massText"],
            "hint": r["hint"], "big": r["big"], "thumb": r["thumb"],
            "astroId": r["astroId"], "astroUrl": r["astroUrl"],
            "alias": r.get("alias", ""),
        })
    # 类内按直径降序（稳定）
    for cat in CATS:
        pass
    out = (
        f"/* ===== 星辰识字 · 天体图鉴 v4（{len(CATS)} 大类 / {len(cards)} 颗，单一真源） =====\n"
        "   数据源：scripts/atlas-roster.csv，由 scripts/build_atlas.py 生成\n"
        "   抽卡：atlas-engine.js 加权随机；直径/质量详情见卡片弹窗 */\n"
        "window.ATLAS = {\n"
        "  version: 3,\n"
        "  categories: " + json.dumps(CATS, ensure_ascii=False, indent=2) + ",\n"
        "  rarities: " + json.dumps(RARITIES, ensure_ascii=False, indent=2) + ",\n"
        "  cards: " + json.dumps(cards, ensure_ascii=False, indent=2) + "\n"
        "};\n"
    )
    (ROOT / "atlas-data.js").write_text(out, encoding="utf8")
    print("wrote atlas-data.js:", len(cards), "cards", dict(Counter(r["category"] for r in rows)))
    print("missing/bad images:", len(missing), missing[:8])
    if dup_imgs:
        print("duplicate big images:", len(dup_imgs), dup_imgs[:8])
    return missing + dup_imgs


if __name__ == "__main__":
    main(check_images="--no-images" not in __import__("sys").argv)
