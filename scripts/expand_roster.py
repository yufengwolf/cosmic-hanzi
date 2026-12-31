"""把本地权威天体目录合并进 atlas-roster.csv（11 类，约 550～600 颗）。

数据源（均为本机已有真实目录，不臆造天体）：
  - WorkBuddy_workspace/mkdocs-blog/docs/data/astro.json（287 个中文名天体，含真实物理数据与星野笔记原图）
  - WorkBuddy_workspace/mkdocs-blog/docs/data/catalog-bright.json（335 颗 IAU 专名亮星，含温度/光度/半径/质量估算）
保留现有 210 条不动，追加去重后的新条目；同时输出 expansion-queue.json 供分批补卡图。
"""
from __future__ import annotations

import csv
import json
import math
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import patch_roster_210 as old  # noqa: E402

ASTRO = Path(r"C:\Users\99432\code\WorkBuddy_workspace\mkdocs-blog\docs\data")
ROSTER = ROOT / "scripts/atlas-roster.csv"
QUEUE = ROOT / "scripts/expansion-queue.json"

CAT_MAP = {
    "moon": "moon", "planet": "planet", "dwarf_planet": "planet",
    "asteroid": "asteroid", "comet": "comet", "star": "star",
    "star_system": "multiple_star", "black_hole": "black_hole",
    "nebula": "nebula", "cluster": "cluster", "galaxy": "galaxy",
    "structure": "structure",
}
RARITY = {
    "moon": "common", "planet": "common", "asteroid": "common",
    "comet": "rare", "star": "rare", "multiple_star": "rare", "cluster": "rare",
    "nebula": "rare", "galaxy": "epic", "black_hole": "legendary", "structure": "legendary",
}
SUBTYPE = {
    "moon": "天然卫星", "planet": "行星 & 矮行星", "asteroid": "小行星",
    "comet": "彗星", "star": "恒星", "multiple_star": "多星系统",
    "black_hole": "黑洞", "nebula": "星云", "cluster": "星团",
    "galaxy": "星系", "structure": "大尺度结构",
}
CON_ZH = {
    "And": "仙女座", "Ori": "猎户座", "CMa": "大犬座", "UMa": "大熊座", "Cas": "仙后座",
    "Cyg": "天鹅座", "Lyr": "天琴座", "Sco": "天蝎座", "Tau": "金牛座", "Gem": "双子座",
    "Leo": "狮子座", "Vir": "室女座", "Aql": "天鹰座", "Cen": "半人马座", "Cru": "南十字座",
    "Car": "船底座", "Vel": "船帆座", "Peg": "飞马座", "Per": "英仙座", "Psc": "双鱼座",
    "Ari": "白羊座", "Tri": "三角座", "Aur": "御夫座", "Boo": "牧夫座", "Her": "武仙座",
    "Oph": "蛇夫座", "Ser": "巨蛇座", "Cet": "鲸鱼座", "Eri": "波江座", "For": "天炉座",
    "Hor": "时钟座", "Phe": "凤凰座", "Dor": "剑鱼座", "Pic": "绘架座", "Pup": "船尾座",
    "Hya": "长蛇座", "Cnc": "巨蟹座", "Lib": "天秤座", "Sgr": "人马座", "Cap": "摩羯座",
    "Aqr": "宝瓶座", "Equ": "小马座", "Del": "海豚座", "Vul": "狐狸座", "Cep": "仙王座",
    "Dra": "天龙座", "UMi": "小熊座", "Cam": "鹿豹座", "Lyn": "天猫座", "Lep": "天兔座",
    "Col": "天鸽座", "Mon": "麒麟座", "CVn": "猎犬座", "Com": "后发座", "CrB": "北冕座",
    "CrA": "南冕座", "Sct": "盾牌座", "Sex": "六分仪座", "Crt": "巨爵座", "Crv": "乌鸦座",
    "Lup": "豺狼座", "Lupus": "豺狼座", "Ara": "天坛座", "Nor": "矩尺座", "Cir": "圆规座",
    "TrA": "南三角座", "Gru": "天鹤座", "Tuc": "杜鹃座", "Ind": "印第安座", "PsA": "南鱼座",
    "Mic": "显微镜座", "Tel": "望远镜座", "Sge": "天箭座", "Andromeda": "仙女座",
}

# 常见 IAU 专名亮星中文译名（仅收录无争议的；其余保留 IAU 正式专名）
EN_TO_ZH = {
    "sirius": "天狼星", "canopus": "老人星", "arcturus": "大角星", "vega": "织女星",
    "capella": "五车二", "rigel": "参宿七", "procyon": "南河三", "achernar": "水委一",
    "betelgeuse": "参宿四", "hadar": "马腹一", "altair": "牛郎星", "acrux": "十字架二",
    "aldebaran": "毕宿五", "antares": "心宿二", "spica": "角宿一", "pollux": "北河三",
    "fomalhaut": "北落师门", "deneb": "天津四", "mimosa": "十字架三", "regulus": "轩辕十四",
    "adhara": "弧矢七", "castor": "北河二", "gacrux": "十字架一", "bellatrix": "参宿五",
    "elnath": "五车五", "alnilam": "参宿二", "alnair": "鹤一", "alioth": "玉衡",
    "dubhe": "天枢", "wezen": "弧矢一", "alnitak": "参宿一", "mintaka": "参宿三",
    "alpheratz": "壁宿二", "mirach": "奎宿九", "almach": "天大将军一", "diphda": "土司空",
    "hamal": "娄宿三", "alphecca": "贯索四", "alhena": "井宿三", "polaris": "北极星",
    "mirfak": "天船三", "algol": "大陵五", "alcyone": "昴宿六", "alderamin": "天钩五",
    "schedar": "王良四", "caph": "王良一", "ruchbah": "阁道三", "sargas": "尾宿五",
    "kaus australis": "箕宿三", "menkalinan": "五车三", "atrium": "三角形三",
    "peacock": "孔雀十一", "avior": "海石一", "aspidiske": "海石二",
    "albaireo": "辇道增七", "albireo": "辇道增七", "mizar": "开阳", "alkaid": "摇光",
    "merak": "天璇", "phecda": "天玑", "megrez": "天权", "polaris australis": "南极星",
}


def slugify(s: str) -> str:
    s = re.sub(r"[^a-z0-9]+", "_", s.lower()).strip("_")
    return s or "obj"


def fmt_mass(m):
    if m is None:
        return "", ""
    try:
        m = float(m)
    except (TypeError, ValueError):
        return "", ""
    if not math.isfinite(m) or m <= 0 or m > 1e55:
        return "", ""
    exp = int(math.floor(math.log10(m)))
    mant = m / (10 ** exp)
    s = f"{mant:.2f}".rstrip("0").rstrip(".")
    return f"{m:.6g}", f"约 {s}×10{old.sup(exp)} kg"


def fmt_diam(km):
    if km is None:
        return "", ""
    try:
        km = float(km)
    except (TypeError, ValueError):
        return "", ""
    if not math.isfinite(km) or km <= 0 or km > 1e20:
        return "", ""
    return f"{km:.6g}", old.fmt_diam(km)


def main():
    rows = list(csv.DictReader(ROSTER.open(encoding="utf-8-sig")))
    fields = list(rows[0].keys())
    seen_ids = {r["id"] for r in rows}
    seen_names = {r["name"] for r in rows}
    seen_en = {r["nameEn"].strip().lower() for r in rows if r["nameEn"]}

    astro = json.loads((ASTRO / "astro.json").read_text(encoding="utf-8"))["objects"]
    bright = json.loads((ASTRO / "catalog-bright.json").read_text(encoding="utf-8"))["stars"]
    by_name_en = {o.get("name_en", "").strip().lower(): o for o in astro if o.get("name_en")}

    queue = []
    added = []

    def add(cat, name, name_en, subtype, diam_km, mass_kg, hint, ref_img, astro_url, source):
        cid = f"{cat}:{slugify(name_en or name)}"
        if cid in seen_ids or name in seen_names or (name_en and name_en.strip().lower() in seen_en):
            return False
        d_km, d_txt = fmt_diam(diam_km)
        m_kg, m_txt = fmt_mass(mass_kg)
        big = f"atlas/cards/{cat}__{slugify(name_en or name)}.webp"
        thumb = f"atlas/cards/thumbs/{cat}__{slugify(name_en or name)}.webp"
        row = {
            "id": cid, "category": cat, "rarity": RARITY[cat], "name": name,
            "nameEn": name_en or name, "subtype": subtype,
            "diameterKm": d_km, "diameterText": d_txt or "暂无可靠直径",
            "massKg": m_kg, "massText": m_txt or "暂无可靠质量",
            "hint": hint or f"{subtype} · {name_en or name}",
            "big": big, "thumb": thumb,
            "astroId": slugify(name_en or name), "astroUrl": astro_url,
            "imgPlan": "new",
        }
        rows.append(row)
        seen_ids.add(cid); seen_names.add(name)
        if name_en: seen_en.add(name_en.strip().lower())
        queue.append({"id": cid, "category": cat, "name": name, "nameEn": row["nameEn"],
                      "subtype": subtype, "ref": ref_img, "source": source,
                      "big": big, "thumb": thumb})
        added.append(row)
        return True

    # 1) 星野笔记 astro.json：中文名 + 真实图 + 权威物理数据
    for o in astro:
        cat = CAT_MAP.get(o.get("category"))
        if not cat:
            continue
        name = o.get("name", "").strip()
        name_en = o.get("name_en", "").strip()
        if not name or "：" in name or "NO." in name:
            continue
        phys = o.get("physical") or {}
        r = phys.get("radius_km")
        diam = float(r) * 2 if r else None
        mass = phys.get("mass_kg")
        if mass and float(mass) > 1e55:
            mass = None
        img = o.get("image") or ""
        ref = str(ASTRO.parent / "assets/planets" / Path(img).name) if img else ""
        if ref and not Path(ref).exists():
            ref = ""
        add(cat, name, name_en, o.get("subtype") or SUBTYPE[cat], diam, mass,
            o.get("tagline") or "", ref,
            f"https://astro-blog-eqt.pages.dev/objects/{o.get('id', '')}/", "astro")

    # 2) HYG 亮星：IAU 专名 + 严谨估算直径/质量
    for s in bright:
        proper = (s.get("proper") or "").strip()
        if not proper or proper.lower() in seen_en:
            continue
        # 与星野笔记已收录的英文名对应则跳过（已由 astro.json 覆盖中文名）
        if proper.lower() in by_name_en:
            continue
        est = s.get("estimate") or {}
        r_km = ((est.get("radius_sun") or {}).get("radius_km")) or None
        diam = float(r_km) * 2 if r_km else None
        mass = ((est.get("mass_sun") or {}).get("mass_kg")) or None
        con = CON_ZH.get(s.get("con") or "", "")
        spect = s.get("spect") or ""
        mag = s.get("mag")
        zh = EN_TO_ZH.get(proper.lower(), proper)
        if proper.lower() not in EN_TO_ZH:
            # 保留 IAU 正式专名，避免臆造中文译名
            zh = proper
        hint = f"{con} · {spect} 型恒星，视星等 {mag}" if mag is not None else f"{con} · {spect} 型恒星"
        add("star", zh, proper, "恒星（IAU 专名）", diam, mass, hint.strip(" ·"),
            "", "https://astro-blog-eqt.pages.dev/", "hyg")

    with ROSTER.open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader(); w.writerows(rows)
    QUEUE.write_text(json.dumps(queue, ensure_ascii=False, indent=1), encoding="utf-8")

    from collections import Counter
    print("总数:", len(rows), "新增:", len(added))
    print("分类:", dict(Counter(r["category"] for r in rows)))
    print("有真实参考图:", sum(1 for q in queue if q["ref"]))
    print("需 AI 生成:", sum(1 for q in queue if not q["ref"]))
    print("直径有效:", sum(1 for r in rows if r["diameterKm"]),
          "质量有效:", sum(1 for r in rows if r["massKg"]))


if __name__ == "__main__":
    main()
