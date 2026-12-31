"""重构天体名单：以大质量天体为主，小行星精简到约 20 张，亮星按 IAU 星等 ≤6 扩充。

单一真源仍为 scripts/atlas-roster.csv；新增 alias 字段标注中西名/星官别名/系统重复。
"""
from __future__ import annotations

import csv
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CSV = ROOT / "scripts/atlas-roster.csv"
BRIGHT = Path(r"C:\Users\99432\code\WorkBuddy_workspace\mkdocs-blog\docs\data\catalog-bright.json")
HK = ROOT / "scripts/_hk_stars.json"
FIELDS = ["id", "category", "rarity", "name", "nameEn", "subtype", "diameterKm",
          "diameterText", "massKg", "massText", "hint", "big", "thumb", "astroId",
          "astroUrl", "imgPlan", "alias"]

CON_ZH = {
    "And": "仙女", "Ant": "唧筒", "Aps": "天燕", "Aqr": "宝瓶", "Aql": "天鹰",
    "Ara": "天坛", "Ari": "白羊", "Aur": "御夫", "Boo": "牧夫", "Cae": "雕具",
    "Cam": "鹿豹", "Cnc": "巨蟹", "CVn": "猎犬", "CMa": "大犬", "CMi": "小犬",
    "Cap": "摩羯", "Car": "船底", "Cas": "仙后", "Cen": "半人马", "Cep": "仙王",
    "Cet": "鲸鱼", "Cha": "蝘蜓", "Cir": "圆规", "Col": "天鸽", "Com": "后发",
    "CrA": "南冕", "CrB": "北冕", "Crv": "乌鸦", "Crt": "巨爵", "Cru": "南十字",
    "Cyg": "天鹅", "Del": "海豚", "Dor": "剑鱼", "Dra": "天龙", "Equ": "小马",
    "Eri": "波江", "For": "天炉", "Gem": "双子", "Gru": "天鹤", "Her": "武仙",
    "Hor": "时钟", "Hya": "长蛇", "Hyi": "水蛇", "Ind": "印第安", "Lac": "蝎虎",
    "Leo": "狮子", "LMi": "小狮", "Lep": "天兔", "Lib": "天秤", "Lup": "豺狼",
    "Lyn": "天猫", "Lyr": "天琴", "Men": "山案", "Mic": "显微镜", "Mon": "麒麟",
    "Mus": "苍蝇", "Nor": "矩尺", "Oct": "南极", "Oph": "蛇夫", "Ori": "猎户",
    "Pav": "孔雀", "Peg": "飞马", "Per": "英仙", "Phe": "凤凰", "Pic": "绘架",
    "Psc": "双鱼", "PsA": "南鱼", "Pup": "船尾", "Pyx": "罗盘", "Ret": "网罟",
    "Sge": "天箭", "Sgr": "人马", "Sco": "天蝎", "Scl": "玉夫", "Sct": "盾牌",
    "Ser": "巨蛇", "Sex": "六分仪", "Tau": "金牛", "Tel": "望远镜", "Tri": "三角",
    "TrA": "南三角", "Tuc": "杜鹃", "UMa": "大熊", "UMi": "小熊", "Vel": "船帆",
    "Vir": "室女", "Vol": "飞鱼", "Vul": "狐狸",
}

BAYER = {
    "Alp": "α", "Bet": "β", "Gam": "γ", "Del": "δ", "Eps": "ε", "Zet": "ζ",
    "Eta": "η", "The": "θ", "Iot": "ι", "Kap": "κ", "Lam": "λ", "Mu": "μ",
    "Nu": "ν", "Xi": "ξ", "Omi": "ο", "Pi": "π", "Rho": "ρ", "Sig": "σ",
    "Tau": "τ", "Ups": "υ", "Phi": "φ", "Chi": "χ", "Psi": "ψ", "Ome": "ω",
}
BAYER_ZH = {
    "α": "阿尔法", "β": "贝塔", "γ": "伽马", "δ": "德尔塔", "ε": "艾普西隆",
    "ζ": "泽塔", "η": "伊塔", "θ": "西塔", "ι": "约塔", "κ": "卡帕",
    "λ": "拉姆达", "μ": "缪", "ν": "纽", "ξ": "克西", "ο": "奥米克戎",
    "π": "派", "ρ": "柔", "σ": "西格玛", "τ": "陶", "υ": "宇普西隆",
    "φ": "斐", "χ": "希", "ψ": "普西", "ω": "欧米伽",
}
SUP = str.maketrans("0123456789", "⁰¹²³⁴⁵⁶⁷⁸⁹")

# 直径 ≥200 km 之外仍值得保留的知名小行星
AST_KEEP_EXTRA = {
    "asteroid:chiron", "asteroid__243_ida", "asteroid__10199_chariklo",
    "asteroid__617_patroclus", "asteroid:16_psyche", "asteroid__16_psyche",
    "asteroid__944_hidalgo",
}
# 已有专名但旧表漏掉的亮星（含中文星官名）
MISSING_PROPER = [
    ("Procyon", "南河三"), ("Acrux", "十字架二"), ("Naos", "弧矢七"),
    ("Almaaz", "柱一"), ("Alcor", "辅"),
]


def dia_km(r: dict) -> float:
    m = re.search(r"([\d,.]+)\s*(万|亿)?\s*km", r["diameterText"] or "")
    if not m:
        return 0.0
    v = float(m.group(1).replace(",", ""))
    mul = {"万": 1e4, "亿": 1e8}.get(m.group(2), 1)
    return v * mul


def paths(cid: str) -> tuple[str, str]:
    k = cid.replace(":", "__")
    return f"atlas/cards/{k}.webp", f"atlas/cards/thumbs/{k}.webp"


def fmt_diam(km: float | None) -> tuple[str, str]:
    if not km or km <= 0:
        return "", "暂无可靠直径"
    if km >= 1e8:
        return str(km), f"约 {km / 1e8:.2f} 亿 km"
    if km >= 1e4:
        return str(km), f"约 {km / 1e4:.1f} 万 km"
    return str(km), f"约 {km:,.0f} km"


def fmt_mass(kg: float | None) -> tuple[str, str]:
    if not kg or kg <= 0:
        return "", "暂无可靠质量"
    exp = int(f"{kg:.3e}".split("e")[1])
    mant = kg / (10 ** exp)
    return str(kg), f"约 {mant:.2f}×10{str(exp).translate(SUP)} kg"


def bayer_label(bayer: str) -> str:
    if not bayer:
        return ""
    m = re.match(r"([A-Za-z]+)(?:-(\d+))?", bayer)
    if not m or m.group(1) not in BAYER:
        return ""
    letter = BAYER[m.group(1)]
    return letter + ((m.group(2) or "").translate(SUP) if m.group(2) else "")


def spec_type(spect: str) -> str:
    s = spect or ""
    m = re.search(r"([OBAFGKM]\d(?:\.\d)?[IV]+[a-z]?)", s)
    temp = {"O": "蓝色", "B": "蓝白色", "A": "银白色", "F": "黄白色",
            "G": "金黄色", "K": "橙色", "M": "红色"}.get(s[:1], "")
    code = m.group(1) if m else ""
    if "III" in code:
        lum = "巨星"
    elif "IV" in code:
        lum = "亚巨星"
    elif "V" in code:
        lum = "主序星"
    elif "I" in code:
        lum = "超巨星"
    else:
        lum = "恒星"
    cls = f"{temp}{lum}" if temp else lum
    return f"{m.group(1)} 型{cls}" if m else cls


def main():
    rows = list(csv.DictReader(CSV.open(encoding="utf-8-sig", newline="")))
    for r in rows:
        r.setdefault("alias", "")

    # 1. 小行星精简：直径 ≥200 km 或知名特例
    kept_ast, removed_ast = [], []
    for r in rows:
        if r["category"] != "asteroid":
            continue
        if dia_km(r) >= 200 or r["id"] in AST_KEEP_EXTRA:
            kept_ast.append(r)
        else:
            removed_ast.append(r)
    keep_ids = {r["id"] for r in rows} - {r["id"] for r in removed_ast}
    out = [r for r in rows if r["id"] in keep_ids]

    # 2. 建立已有索引
    by_en = {r["nameEn"].strip().lower(): r for r in out if r["nameEn"]}
    by_zh = {r["name"]: r for r in out}
    hk = json.loads(HK.read_text(encoding="utf8"))
    hk_by_en = {x[0].lower(): x for x in hk}
    bright = json.loads(BRIGHT.read_text(encoding="utf8"))["stars"]
    bright_by_proper = {s["proper"].lower(): s for s in bright if s.get("proper")}

    # 3. 补漏掉的 5 颗专名亮星
    for proper, zh in MISSING_PROPER:
        s = bright_by_proper.get(proper.lower())
        if not s:
            continue
        cid = f"star:hip_{s['hip']}" if s.get("hip") else f"star:{proper.lower().replace(' ', '_')}"
        if cid in keep_ids or zh in by_zh:
            continue
        big, thumb = paths(cid)
        est = s.get("estimate") or {}
        dkm = (est.get("radius_sun") or {}).get("diameter_km")
        mkg = (est.get("mass_sun") or {}).get("mass_kg")
        dk, dt = fmt_diam(dkm)
        mk, mt = fmt_mass(mkg)
        con = CON_ZH.get(s.get("con") or "", "")
        b = bayer_label(s.get("bayer") or "")
        aliases = [proper]
        if con and b:
            aliases.append(f"{con}座 {b}")
        out.append({
            "id": cid, "category": "star", "rarity": "rare", "name": zh, "nameEn": proper,
            "subtype": spec_type(s.get("spect") or ""), "diameterKm": dk, "diameterText": dt,
            "massKg": mk, "massText": mt,
            "hint": f"{con + '座' if con else ''}著名亮星，视星等 {s.get('mag')}，距地球约 {s.get('dist_ly', 0):,.0f} 光年",
            "big": big, "thumb": thumb, "astroId": "", "astroUrl": "", "imgPlan": "new",
            "alias": "；".join(aliases),
        })
        keep_ids.add(cid)
        by_zh[zh] = out[-1]

    # 4. 按 IAU 星等 ≤6 扩充其余亮星（优先中文星官名，其次「星座+拜耳字母」）
    added = 0
    for s in bright:
        mag = s.get("mag")
        if mag is None or mag > 6:
            continue
        proper = (s.get("proper") or "").strip()
        bayer = bayer_label(s.get("bayer") or "")
        con = CON_ZH.get(s.get("con") or "", "")
        if not (proper or bayer):
            continue
        hip = s.get("hip")
        cid = f"star:hip_{hip}" if hip else f"star:{proper.lower().replace(' ', '_')}"
        if cid in keep_ids:
            continue
        if proper and proper.lower() in by_en:
            continue
        hk_entry = hk_by_en.get(proper.lower()) if proper else None
        # 合并逗号分隔的星官别名，如「天枢，北斗一」
        zh = hk_entry[1].split("，")[0].strip() if hk_entry else ""
        if not zh:
            if con and bayer:
                zh = f"{con}座 {bayer}"
            else:
                continue
        if zh in by_zh:
            # 同名但不同星，避免重名造成识字混乱
            continue
        name_en = proper or f"{s.get('con', '')} {s.get('bayer', '')}"
        big, thumb = paths(cid)
        est = s.get("estimate") or {}
        dkm = (est.get("radius_sun") or {}).get("diameter_km")
        mkg = (est.get("mass_sun") or {}).get("mass_kg")
        dk, dt = fmt_diam(dkm)
        mk, mt = fmt_mass(mkg)
        aliases = []
        if proper and proper != zh:
            aliases.append(proper)
        if con and bayer:
            aliases.append(f"{con}座 {bayer}")
        if hk_entry and "，" in hk_entry[1]:
            aliases.append(hk_entry[1].split("，", 1)[1].strip())
        hint = f"{con + '座' if con else ''}恒星，视星等 {mag:.2f}"
        if s.get("dist_ly"):
            hint += f"，距地球约 {s['dist_ly']:,.0f} 光年"
        out.append({
            "id": cid, "category": "star", "rarity": "rare", "name": zh,
            "nameEn": name_en, "subtype": spec_type(s.get("spect") or ""),
            "diameterKm": dk, "diameterText": dt, "massKg": mk, "massText": mt,
            "hint": hint, "big": big, "thumb": thumb, "astroId": "", "astroUrl": "",
            "imgPlan": "new", "alias": "；".join(dict.fromkeys(aliases)),
        })
        keep_ids.add(cid)
        by_zh[zh] = out[-1]
        if proper:
            by_en[proper.lower()] = out[-1]
        added += 1

    # 5. alias 补充：已有卡的中西名互指，以及多星系统卡指向主卡
    for r in out:
        a = r.get("alias", "").strip()
        parts = [p.strip() for p in re.split(r"[；;]", a) if p.strip() != r["name"]]
        if not parts and r["nameEn"] and r["nameEn"] != r["name"] and "×" not in r["nameEn"]:
            parts = [r["nameEn"]]
        r["alias"] = "；".join(dict.fromkeys(parts))
        if r["category"] == "multiple_star" and r["name"].endswith(("双星", "三合星", "四合星", "六合星")):
            base = re.sub(r"(双星|三合星|四合星|六合星)$", "", r["name"])
            if base in by_zh and by_zh[base]["id"] != r["id"]:
                r["alias"] = "；".join(filter(None, [r["alias"], f"主星：{base}"]))

    with CSV.open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS)
        w.writeheader()
        w.writerows(out)

    from collections import Counter
    print("removed asteroids:", len(removed_ast), "kept asteroids:", len(kept_ast))
    print("added stars:", added, "total:", len(out))
    print("by category:", dict(Counter(r["category"] for r in out)))
    print("with alias:", sum(1 for r in out if r["alias"]))


if __name__ == "__main__":
    main()
