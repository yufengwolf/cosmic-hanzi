"""由 scripts/cosmic-roster.csv 生成 cosmic-hanzi 的卡池与勋章数据。

用户编辑 CSV 后执行本脚本即可重建：
  cosmos/cosmic-data.js   window.COSMIC_TYPES / window.COSMIC_RANKS
  hero-cards.js           window.HERO_CARDS / window.HERO_CARD_TOTAL（兼容原框架字段）
  medal-data.js           window.MEDALS / window.MEDAL_GOT（38 枚星徽章）
  scripts/cosmic-manifest.json  图片生成与页面打通用清单

顺序规则：12 大类 × 6 = 72 张；内部按直径排序仅用于发卡顺序，卡面不显示 NO. 编号与大小排名。
"""
from __future__ import annotations

import csv
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SITE = "https://astro-blog-eqt.pages.dev"
ROSTER = ROOT / "scripts/cosmic-roster.csv"

TYPE_META = {
    "moon": ("卫星", "卫", "#a8c6e8", "簇拥行星的岩石与冰质伙伴"),
    "planet": ("（矮）行星", "行", "#5fd0c0", "环绕恒星运行的球形世界，含冥王星等矮行星"),
    "red_dwarf": ("红矮星", "红矮", "#e05a5a", "恒星 · 寿命极长的低温红色小矮星"),
    "yellow_dwarf": ("黄矮星", "黄矮", "#ffd166", "恒星 · 温和稳定的太阳型黄矮星"),
    "blue_supergiant": ("蓝超巨星", "蓝超", "#59b2ff", "恒星 · 炽热明亮的蓝色超巨星"),
    "red_giant": ("红巨星", "红巨", "#ff8b5a", "恒星 · 步入晚年的橙红巨星"),
    "red_supergiant": ("红超巨星", "红超", "#ff6b4a", "恒星 · 膨胀至极致的红超巨星"),
    "black_hole": ("黑洞", "洞", "#6c7bff", "连光都无法逃逸的时空深渊"),
    "cluster": ("星团", "团", "#5fa8ff", "引力维系的同源星群"),
    "nebula": ("星云", "云", "#d073f0", "恒星诞生的气体与尘埃摇篮"),
    "galaxy": ("星系", "系", "#9b7bff", "亿万恒星汇聚的岛屿宇宙"),
    "structure": ("大尺度结构", "宇", "#8b7bff", "宇宙网与可观测视界"),
}


def build():
    with ROSTER.open(encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))
    assert len(rows) == 72, len(rows)

    types, cards, manifest = [], [], []
    for ti, (key, (zh, short, color, desc)) in enumerate(TYPE_META.items(), 1):
        sub = [r for r in rows if r["类别ID"] == key]
        assert len(sub) == 6, (key, len(sub))
        sub.sort(key=lambda r: float(r["直径km"]))
        assert all(int(r["类别序号"]) == ti for r in sub), key
        types.append({
            "id": key, "no": ti, "name": zh, "short": short, "color": color,
            "desc": desc, "rankName": zh, "icon": f"assets/cat-icons/{key}.svg",
            "astroUrl": f"{SITE}/?filter={key}",
        })
        for ri, row in enumerate(sub, 1):
            suffix = "base" if ri == 1 else f"r{ri}"
            # 每张卡对应星野笔记 NASA 真实影像（由 scripts/build_nasa_cards.py 生成）
            no = len(cards) + 1
            thumb = f"cosmos/cards/thumbs/{no:02d}.webp"
            big = f"cosmos/cards/{no:02d}.webp"
            card = {
                "no": len(cards) + 1,
                "type": key,
                "hero": key,
                "heroName": zh,
                "branch": zh,
                "beast": "",
                "role": desc,
                "scene": row["直径显示"],
                "el": suffix,
                "elLabel": row["直径显示"].replace("约 ", "直径约 ", 1),
                "elShort": row["直径显示"].replace("约 ", "直径约 ", 1),
                "elColor": color,
                "elGlow": color,
                "motto": row["辨识描述"] or f"{zh} · {row['直径显示']}",
                "name": row["天体名称"],
                "url": thumb,
                "big": big,
                "astroId": row["星野笔记ID"],
                "astroUrl": row["星野笔记链接"],
                "diameterKm": float(row["直径km"]),
                "diameterText": row["直径显示"],
                "nameEn": row["英文名"],
                "hint": row["辨识描述"],
                "spectral": "",
                "src": row["数据来源"],
            }
            cards.append(card)
            manifest.append({
                "no": card["no"], "type": key, "typeZh": zh, "rank": ri,
                "name": row["天体名称"], "nameEn": row["英文名"], "diameterText": row["直径显示"],
                "tagline": row["辨识描述"], "subtype": desc, "spectral": "",
                "astroId": row["星野笔记ID"],
                "astroUrl": row["星野笔记链接"], "big": big, "thumb": thumb,
            })

    ranks = [
        {"key": "base", "label": "尺度 1/6", "prefix": "", "color": "#a8c6e8", "motto": "入门第一站", "order": 0},
        {"key": "r2", "label": "尺度 2/6", "prefix": "", "color": "#5fd0c0", "motto": "渐入星海", "order": 1},
        {"key": "r3", "label": "尺度 3/6", "prefix": "", "color": "#ffd166", "motto": "名声渐起", "order": 2},
        {"key": "r4", "label": "尺度 4/6", "prefix": "", "color": "#ff8b5a", "motto": "中坚尺度", "order": 3},
        {"key": "r5", "label": "尺度 5/6", "prefix": "", "color": "#d073f0", "motto": "宏伟之列", "order": 4},
        {"key": "r6", "label": "尺度 6/6", "prefix": "", "color": "#9b7bff", "motto": "尺度之巅", "order": 5},
    ]

    js = "/* 宇宙天体卡池 · 数据源：scripts/cosmic-roster.csv（星野笔记 astro.json + catalog-bright.json） */\n"
    js += "/* 12 天体类型 × 6 天体 = 72 张；类型按直径升序（卫星→大尺度结构），类内由小到大 */\n"
    js += "window.COSMIC_TYPES = " + json.dumps(types, ensure_ascii=False, indent=2) + ";\n\n"
    js += "window.COSMIC_RANKS = " + json.dumps(ranks, ensure_ascii=False, indent=2) + ";\n\n"
    js += "/* 兼容原框架变量名 */\n"
    js += "window.ZODIAC_HEROES = window.COSMIC_TYPES.map(function (t) {\n"
    js += "  return { id: t.id, branch: t.rankName, beast: t.short, name: t.name, role: t.desc,\n"
    js += "           accent: t.color, scene: t.desc, img: t.id + '.webp', done: true, forms: {} };\n"
    js += "});\n"
    js += "window.ZODIAC_ELEMENTS = window.COSMIC_RANKS;\n"
    js += "window.ZODIAC_FORM_DESIGN = {};\n"
    (ROOT / "cosmos/cosmic-data.js").write_text(js, encoding="utf8")

    cards_js = "/* ===== 星辰识字 · 天体卡池（12 类 × 6 = 72 张）=====\n"
    cards_js += "   数据源：scripts/cosmic-roster.csv（可编辑），由 scripts/build_cosmic_data.py 生成\n"
    cards_js += "   按大类归类，不显示 NO. 编号；每累计 30 个不同字发 1 张 */\n"
    cards_js += "window.HERO_CARDS = " + json.dumps(cards, ensure_ascii=False, indent=2) + ";\n"
    cards_js += "window.HERO_CARD_TOTAL = window.HERO_CARDS.length; /* 72 */\n"
    (ROOT / "hero-cards.js").write_text(cards_js, encoding="utf8")

    medal_names = [
        "星火初燃", "启明星光", "初识星图", "观星学徒", "巡天行者", "星河先锋",
        "星河先锋II", "银河斥候", "银河斥候II", "星云猎手", "星云猎手II",
        "新晋领航", "新晋领航II", "新晋领航III", "新晋领航IV", "新晋领航V", "新晋领航VI",
        "深空进阶", "深空进阶II", "深空进阶III", "深空进阶IV", "深空进阶V", "深空进阶VI",
        "星域精英", "星域精英II", "星域精英III", "星域精英IV", "星域精英V", "星域精英VI",
        "宇宙传说", "宇宙传说II", "宇宙传说III", "宇宙传说IV", "宇宙传说V", "宇宙传说VI",
        "星海宗师", "星海宗师II", "星辰大海",
    ]
    orig = (ROOT / "medal-data.js").read_text(encoding="utf8")
    thresholds = [int(m) for m in re.findall(r"\[\d+,\s*'[^']+',\s*'\./medals/m\d+\.webp',\s*(\d+)\]", orig)]
    assert len(thresholds) == 38, len(thresholds)
    mjs = "/* ===== 星辰识字 · 星徽章体系公共数据（全端统一，38 枚） =====\n"
    mjs += "   规则：NO.0 认字 1 个即得；NO.1~NO.4 每 100 字 1 枚；NO.5~NO.36 每 65 字 1 枚；\n"
    mjs += "   NO.37 终极徽章需 2540 字（满配独特字数） */\n"
    mjs += "window.MEDAL_TOTAL = 38;\nwindow.MEDALS = [\n"
    for i, (nm, th) in enumerate(zip(medal_names, thresholds)):
        mjs += f"  [{i}, '{nm}', './medals/m{i:02d}.webp', {th}],\n"
    mjs += "];\n\n"
    mjs += "/* 已认字数 ok → 已获得星徽章列表（含 NO.0，按解锁顺序） */\n"
    mjs += "window.MEDAL_GOT = function (ok) {\n"
    mjs += "  var got = [];\n"
    mjs += "  for (var i = 0; i < MEDALS.length; i++) {\n"
    mjs += "    if (ok >= MEDALS[i][3]) got.push(MEDALS[i]);\n"
    mjs += "  }\n"
    mjs += "  return got;\n};\n"
    (ROOT / "medal-data.js").write_text(mjs, encoding="utf8")

    (ROOT / "scripts/cosmic-manifest.json").write_text(
        json.dumps({"types": types, "cards": manifest}, ensure_ascii=False, indent=2), encoding="utf8")
    print("types:", len(types), "cards:", len(cards), "medals:", len(medal_names))
    for t in types:
        sub = [c for c in cards if c["type"] == t["id"]]
        print(f"  {t['no']:2d}. {t['name']:6s} {t['color']}  "
              f"{sub[0]['diameterText']} -> {sub[-1]['diameterText']}  | " + "、".join(c["name"] for c in sub))


if __name__ == "__main__":
    build()
