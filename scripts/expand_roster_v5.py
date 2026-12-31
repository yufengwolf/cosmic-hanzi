"""从权威中文目录扩充天体图鉴至约 1200 张（11 大类）。

数据源（均为本机缓存的权威名录，不臆造天体）：
  - scripts/_astorb.json：astorb.com「部分有中文名的小行星」842 颗，含中文专名与直径
  - scripts/_wiki_comets.json：中文维基百科「週期彗星列表」305 颗，含中文译名
  - scripts/_dict_星云/星团/星系/彗星.json：国家天文台「天文学名词」官方译名
  - 多星系统：IAU 命名亮星中公认的双星/聚星系统

用法：
  python scripts/expand_roster_v5.py            # 试算，输出 scripts/expansion-v5-preview.json
  python scripts/expand_roster_v5.py --apply    # 追加到 atlas-roster.csv 并写补图队列
"""
from __future__ import annotations

import argparse
import csv
import json
import re
from collections import Counter
from pathlib import Path

import opencc

ROOT = Path(__file__).resolve().parent.parent
CSV = ROOT / "scripts/atlas-roster.csv"
QUEUE = ROOT / "scripts/expansion-v5-queue.json"
PREVIEW = ROOT / "scripts/expansion-v5-preview.json"
T2S = opencc.OpenCC("t2s")

RARITY = {
    "asteroid": "common", "comet": "rare", "nebula": "rare",
    "cluster": "rare", "galaxy": "epic", "multiple_star": "rare",
}
SUBTYPE = {
    "asteroid": "小行星", "comet": "彗星", "nebula": "星云",
    "cluster": "星团", "galaxy": "星系", "multiple_star": "多星系统",
}
ASTEROID_FMT = {
    "asteroid": "atlas/cards/asteroid__{slug}.webp",
    "comet": "atlas/cards/comet__{slug}.webp",
    "nebula": "atlas/cards/nebula__{slug}.webp",
    "cluster": "atlas/cards/cluster__{slug}.webp",
    "galaxy": "atlas/cards/galaxy__{slug}.webp",
    "multiple_star": "atlas/cards/multiple_star__{slug}.webp",
}
# 已归入行星/矮行星的编号，避免与小行星重复
PLANET_NUMBERS = {1, 2, 3, 4, 5, 10, 16, 134340, 136108, 136199, 136472,
                  225088, 120347, 90482, 90377, 50000, 174567, 229762}
# 特别有辨识度的小行星（编号优先纳入，即便直径较小）
FAMOUS_ASTEROIDS = {433, 951, 2060, 4179, 99942, 101955, 162173, 486958,
                    1125, 1972, 1991, 1996, 2045, 25143, 25399, 2867, 21,
                    243, 624, 532, 87, 16, 88, 90, 243, 3763, 4660, 9969,
                    1904, 3769, 999, 528, 89, 1221, 1862, 1566, 944, 2062,
                    221, 4, 8, 9, 11, 12, 15, 18, 19, 20, 22, 26, 30, 31,
                    38, 39, 40, 41, 44, 45, 46, 47, 48, 49, 50, 52, 55, 56,
                    57, 58, 59, 60, 61, 62, 63, 64, 65, 66, 67, 68, 69, 70}
# 机构/项目/过长的译名不适合儿童卡片
BAD_ASTEROID_NAME = re.compile(
    r"天文台|天文学会|观测|搜寻|计划|大学|委员会|协会|中心|小组|卫星|巡天|研究所|"
    r"[A-Za-z0-9]|[\(\)（）;；:：/、]|星系|彗星|银河"
)
GENERIC_OBJECT = re.compile(
    r"^(行星状|发射|反射|暗|弥漫|亮|弥漫|暗弱|超新星|再发|共生|双极|椭圆|环状|螺旋|棒旋|不规则|透镜状|"
    r"球状|疏散|开放| globular|星协|巨星云|分子云|星系群|星系团|星系际|本星系群|星流|"
    r"哈雷型|恩克型|木星族|周期|非周期|长周期|短周期|大|小|亮|暗)"
)

MULTIPLE_STARS = [
    ("南门双星", "Alpha Centauri AB", 3, "半人马座 α 三星系统，含比邻星，是离太阳最近的恒星系统"),
    ("天狼星双星", "Sirius AB", 2, "夜空最亮恒星与一颗白矮星组成的双星"),
    ("北河二六合星", "Castor", 6, "双子座 α 的六颗引力束缚恒星"),
    ("辇道增七双星", "Albireo", 2, "天鹅座 β 的金蓝双星，望远镜下 colors 对比鲜明"),
    ("开阳双星", "Mizar", 2, "大熊座 ζ 与伴星辅，肉眼可辨的经典双星"),
    ("大陵五三合星", "Algol", 3, "英仙座 β 的食双星系统，亮度周期性变暗"),
    ("渐台二三合星", "Beta Lyrae", 3, "天琴座 β 的密近三合星，互相拉伸成椭球"),
    ("五车二四合星", "Capella", 4, "御夫座 α 由两对黄巨星组成的四合星"),
    ("参宿一三合星", "Alnitak", 3, "猎户腰带最东端，由三颗蓝超巨星组成"),
    ("参宿三双星", "Mintaka", 2, "猎户腰带西端，主星与伴星相互绕转"),
    ("轩辕十四双星", "Regulus", 2, "狮子座 α 与一颗暗伴星组成的双星"),
    ("心宿二双星", "Antares", 2, "天蝎座 α 红超巨星与蓝色伴星"),
    ("角宿一双星", "Spica", 2, "室女座 α 的密近蓝巨星双星"),
    ("北落师门双星", "Fomalhaut", 2, "南鱼座 α 与一颗红矮星伴星"),
    ("南河三双星", "Procyon", 2, "小犬座 α 与一颗白矮星伴星"),
    ("牛郎星三合星", "Altair", 3, "天鹰座 α 快速自转的恒星与两颗伴星"),
    ("参宿七双星", "Rigel", 2, "猎户座 β 蓝超巨星与伴星"),
    ("毕宿五双星", "Aldebaran", 2, "金牛座 α 红巨星与一颗红矮星"),
    ("天津四双星", "Deneb", 2, "天鹅座 α 与 nearby 伴星"),
    ("鹤二三合星", "Alnair", 3, "天鹤座 α 的三星系统"),
    ("王良四双星", "Schedar", 2, "仙后座 α 的橙巨星双星"),
    ("天大将军一双星", "Almach", 2, "仙女座 γ 的金蓝双星，也称天大将军一"),
]


def slug(s: str) -> str:
    s = re.sub(r"[^a-z0-9]+", "_", s.lower()).strip("_")
    return s[:52] or "obj"


def fmt_dia(km: float | None) -> str:
    if not km:
        return "暂无可靠直径"
    if km >= 10000:
        return f"约 {km / 10000:.2f} 万 km"
    if km >= 10:
        return f"约 {km:.1f} km"
    return f"约 {km:.2f} km"


def clean_zh(s: str) -> str:
    s = T2S.convert(s).strip()
    s = re.sub(r"\s+", "", s)
    return s.replace("號", "号").replace("－", "-")


def load_existing():
    with CSV.open(encoding="utf-8-sig", newline="") as f:
        r = csv.DictReader(f)
        return list(r), list(r.fieldnames)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true")
    args = ap.parse_args()
    rows, fields = load_existing()
    have_ids = {r["id"] for r in rows}
    have_names = {r["name"] for r in rows}
    have_en = {r["nameEn"].lower() for r in rows if r["nameEn"]}
    added = []

    def add(cat, name, name_en, dia, hint, key, check_en=True):
        name = clean_zh(name)
        if not name or "：" in name or "NO." in name or len(name) > 12:
            return False
        if name in have_names or (check_en and name_en and name_en.lower() in have_en):
            return False
        sid = f"{cat}__{slug(key)}"
        if sid in have_ids:
            return False
        have_names.add(name)
        if name_en:
            have_en.add(name_en.lower())
        have_ids.add(sid)
        added.append({
            "id": sid, "category": cat, "rarity": RARITY[cat], "name": name,
            "nameEn": name_en, "subtype": SUBTYPE[cat],
            "diameterKm": f"{dia:.3f}" if dia else "",
            "diameterText": fmt_dia(dia), "massKg": "", "massText": "暂无可靠质量",
            "hint": hint, "big": ASTEROID_FMT[cat].format(slug=slug(key)),
            "thumb": ASTEROID_FMT[cat].format(slug=slug(key)).replace("atlas/cards/", "atlas/cards/thumbs/"),
            "astroId": "", "astroUrl": "", "imgPlan": "new",
        })
        return True

    # 1. 小行星：优先直径大 + 知名编号，目标 333 颗（总计约 1200）
    ast = json.loads((ROOT / "scripts/_astorb.json").read_text(encoding="utf-8"))
    cand = [a for a in ast
            if a["num"] not in PLANET_NUMBERS
            and 2 <= len(a["zh"]) <= 7
            and not BAD_ASTEROID_NAME.search(a["zh"])
            and a["dia"] and a["dia"] > 0]
    cand.sort(key=lambda a: (a["num"] in FAMOUS_ASTEROIDS, a["dia"] or 0), reverse=True)
    n_ast = 0
    for a in cand:
        if n_ast >= 333:
            break
        hint = f"第 {a['num']} 号小行星，{a['en']}，直径 {fmt_dia(a['dia'])}"
        if add("asteroid", a["zh"], a["en"], a["dia"], hint, f"{a['num']}_{a['en']}"):
            n_ast += 1

    # 2. 彗星：中文维基周期彗星（按编号升序，优先低编号与有中文译名者）
    comets = json.loads((ROOT / "scripts/_wiki_comets.json").read_text(encoding="utf-8"))
    def cnum(pair):
        m = re.match(r"(\d+)[PD]/", pair[0])
        return int(m.group(1)) if m else 9999
    comets.sort(key=cnum)
    n_com = 0
    for des, zh in comets:
        if n_com >= 100:
            break
        zh = clean_zh(zh)
        if not zh.endswith("彗星") or len(zh) > 12:
            continue
        if add("comet", zh, des, None, f"已编号周期彗星 {des}，以发现者或轨道计算者命名", des.replace("/", "_").replace(" ", "_")):
            n_com += 1

    # 3. 星云 / 星团 / 星系：国家天文台天文学名词官方译名
    BAD_OBJECT = ("星系团", "星系群", "星群", "星协", "星集", "超级星团", "型", "[", "]",
                  "银河星云", "银河暗星云", "X射线星云", "变光星云", "移动星云",
                  "弓形激波星云", "沃尔夫-拉叶星云", "赫比格-阿罗星云", "恒星云",
                  "OB星团", "英仙星团", "金牛星团")
    for tag, cat, limit in [("星云", "nebula", 80), ("星团", "cluster", 25), ("星系", "galaxy", 35)]:
        items = json.loads((ROOT / f"scripts/_dict_{tag}.json").read_text(encoding="utf-8"))
        n = 0
        for it in items:
            if n >= limit:
                break
            zh, en = clean_zh(it["zh"]), it["en"]
            if not zh.endswith(tag) or len(zh) <= len(tag) + 1 or len(zh) > 12:
                continue
            if GENERIC_OBJECT.match(zh) or any(k in zh for k in BAD_OBJECT):
                continue
            if add(cat, zh, en, None, f"有传统名称的{SUBTYPE[cat]}（{en}）", en):
                n += 1
        print("added", cat, n)

    # 4. 彗星名词补充（著名非周期彗星；按英文姓去重的避免与周期彗星译名重复）
    def surname(en: str) -> str:
        t = re.sub(r"^\d+[pd]/", "", en.lower())
        t = re.sub(r"\b(comet|s)\b", " ", t)
        t = re.sub(r"[^a-z\- ]", " ", t).strip()
        return t.split()[0] if t else ""

    have_surnames = {surname(x) for x in have_en if surname(x)}
    for it in json.loads((ROOT / "scripts/_dict_彗星.json").read_text(encoding="utf-8")):
        zh, en = clean_zh(it["zh"]), it["en"]
        if not zh.endswith("彗星") or "型" in zh:
            continue
        sn = surname(en)
        if sn in have_surnames:
            continue
        if add("comet", zh, en, None, f"著名彗星（{en}）", en):
            have_surnames.add(sn)

    # 5. 多星系统：真实引力束缚的双星/聚星（允许与主星共享英文名）
    n_ms = 0
    for zh, en, cnt, hint in MULTIPLE_STARS:
        hint = hint.replace("colors", "色彩").replace("nearby", "邻近")
        if add("multiple_star", zh, en + " system", None, hint, en, check_en=False):
            n_ms += 1

    print("added asteroid", n_ast, "comet", n_com, "multiple_star", n_ms)
    print("total new", len(added), "=>", len(rows) + len(added))
    print("distribution", dict(Counter(r["category"] for r in rows + added)))
    PREVIEW.write_text(json.dumps(added, ensure_ascii=False, indent=1), encoding="utf-8")
    if args.apply:
        with CSV.open("a", encoding="utf-8-sig", newline="") as f:
            w = csv.DictWriter(f, fieldnames=fields)
            w.writerows(added)
        QUEUE.write_text(json.dumps(added, ensure_ascii=False, indent=1), encoding="utf-8")
        print("applied to", CSV)


if __name__ == "__main__":
    main()
