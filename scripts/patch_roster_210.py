"""v3.1 名单补丁：203 → 210（删 5 个凑数大尺度，补 12 颗著名天体）。

- 删除：巨引源、英仙-双鱼超星系团、南极墙、CfA2 长城、宇宙网
- 新增：7 个有真实天文影像的著名星系团 + 2 星云 + 2 星系 + 1 恒星
- 幂等：重复执行不追加重复行；按 id 更新描述字段。
"""
from __future__ import annotations

import csv
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CSV = ROOT / "scripts/atlas-roster.csv"
LY = 9.4607e12
MSUN = 1.98847e30

REMOVE = {
    "structure:great_attractor",
    "structure:perseus_pisces_supercluster",
    "structure:south_pole_wall",
    "structure:cfa2_wall",
    "structure:cosmic_web",
}

FIELDS = ["id", "category", "rarity", "name", "nameEn", "subtype",
          "diameterKm", "diameterText", "massKg", "massText", "hint",
          "big", "thumb", "astroId", "astroUrl", "imgPlan"]


def sup(n: int) -> str:
    return str(n).translate(str.maketrans("-0123456789", "⁻⁰¹²³⁴⁵⁶⁷⁸⁹"))


def fmt_diam(km: float) -> str:
    if km < 1e5:
        return f"约 {round(km):,} km"
    if km < 1e8:
        v = km / 1e4
        return (f"约 {v:,.0f}" if v >= 1000 else f"约 {v:.1f}") + " 万 km"
    ly = km / LY
    if ly < 1:
        return f"约 {km / 1e8:,.0f} 亿 km"
    if ly < 1e4:
        return f"约 {ly:,.0f} 光年"
    return f"约 {ly / 1e4:,.2f} 万光年"


def fmt_kg(m) -> str:
    if m is None:
        return ""
    exp = int(__import__("math").floor(__import__("math").log10(float(m))))
    mant = float(m) / (10 ** exp)
    s = f"{mant:.2f}".rstrip("0").rstrip(".")
    return f"约 {s}×10{sup(exp)} kg"


def row(cid, cat, rarity, name, name_en, subtype, dkm, mkg, hint):
    slug = cid.split(":", 1)[1]
    return {
        "id": cid, "category": cat, "rarity": rarity,
        "name": name, "nameEn": name_en, "subtype": subtype,
        "diameterKm": round(float(dkm), 2), "diameterText": fmt_diam(dkm),
        "massKg": "" if mkg is None else mkg, "massText": fmt_kg(mkg),
        "hint": hint,
        "big": f"atlas/cards/{cat}__{slug}.webp",
        "thumb": f"atlas/cards/thumbs/{cat}__{slug}.webp",
        "astroId": "", "astroUrl": "", "imgPlan": "new",
    }


ADD = [
    # 7 个著名星系团（均有哈勃/钱德拉/韦布真实影像风格，放弃凑数的大尺度概念）
    row("structure:bullet_cluster", "structure", "legendary", "子弹星系团", "Bullet Cluster (1E 0657-56)",
        "星系团碰撞", 6.5e6 * LY, 4.0e14 * MSUN,
        "两个星系团迎面相撞，炽热气体被撞在中间，暗物质却径直穿过，是暗物质存在的关键证据"),
    row("structure:abell_2744", "structure", "legendary", "潘多拉星系团", "Abell 2744 (Pandora's Cluster)",
        "并合星系团", 1.0e7 * LY, 2.0e15 * MSUN,
        "由至少四个星系团并合而成，强大引力把遥远星系拉成弯曲的光弧，像宇宙放大镜"),
    row("structure:abell_370", "structure", "legendary", "阿贝尔 370", "Abell 370",
        "引力透镜星系团", 9.0e6 * LY, 2.5e15 * MSUN,
        "最早被发现带有巨大引力透镜光弧的星系团，背景星系被拉伸成细长的蓝色弧线"),
    row("structure:abell_2218", "structure", "legendary", "阿贝尔 2218", "Abell 2218",
        "引力透镜星系团", 8.0e6 * LY, 1.4e15 * MSUN,
        "成千上万个星系聚成紧凑一团，把更远处的星系折射成一圈圈同心光弧"),
    row("structure:abell_2029", "structure", "legendary", "阿贝尔 2029", "Abell 2029",
        "富星系团", 1.0e7 * LY, 3.0e15 * MSUN,
        "中心躺着一颗极其巨大的椭圆星系，周围簇拥着数千个成员星系，X 射线炽热气体弥漫其间"),
    row("structure:leo_cluster", "structure", "legendary", "狮子座星系团", "Leo Cluster (Abell 1367)",
        "星系团", 7.0e6 * LY, 6.0e14 * MSUN,
        "狮子座方向约一亿光年外的星系团，旋涡星系正在与高温气体相互作用，梳出长长的尾迹"),
    row("structure:hercules_cluster", "structure", "legendary", "武仙座星系团", "Hercules Cluster (Abell 2151)",
        "星系团", 6.0e6 * LY, 4.0e14 * MSUN,
        "以众多明亮旋涡星系著称的星系团，色彩斑斓的星系密集分布在深空之中"),
    # 2 著名星云
    row("nebula:boomerang", "nebula", "rare", "回旋镖星云", "Boomerang Nebula",
        "双极原行星云", 2.0 * LY, None,
        "宇宙中已知最冷的地方之一，温度只比绝对零度高 1 度，气体向两侧喷出形成回旋镖轮廓"),
    row("nebula:ant_nebula", "nebula", "rare", "蚂蚁星云", "Ant Nebula (Menzel 3)",
        "双极行星状星云", 1.0 * LY, None,
        "垂死恒星喷出的气体形成细腰双瓣，轮廓酷似一只蚂蚁，中心藏着致密的白矮星"),
    # 2 著名星系
    row("galaxy:ngc891", "galaxy", "epic", "银边星系", "NGC 891 (Silver Sliver Galaxy)",
        "侧向旋涡星系", 1.5e5 * LY, 1.4e11 * MSUN,
        "几乎完全侧对着我们，一道明亮的银白薄盘横贯暗空，尘埃带把星光切得丝丝分明"),
    row("galaxy:ngc1365", "galaxy", "epic", "大棒旋星系", "NGC 1365 (Great Barred Spiral Galaxy)",
        "棒旋星系", 2.0e5 * LY, 2.0e11 * MSUN,
        "棒旋星系的教科书范本，长长的中心恒星棒把气体卷进两条舒展的螺旋臂"),
    # 1 著名恒星
    row("star:alcor", "star", "rare", "辅星", "Alcor (80 Ursae Majoris)",
        "主序星", 2.5e6, 3.6e30,
        "北斗七星勺柄末端开阳旁边的伴星，肉眼能分辨出它俩，常用来测试视力"),
]


def main():
    with CSV.open(encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))
    rows = [r for r in rows if r["id"] not in REMOVE]
    by_id = {r["id"]: r for r in rows}
    for a in ADD:
        if a["id"] in by_id:
            by_id[a["id"]].update(a)
        else:
            rows.append(a)
    assert len(rows) == 210, len(rows)
    assert len({r["id"] for r in rows}) == 210
    with CSV.open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS)
        w.writeheader()
        w.writerows(rows)
    from collections import Counter
    print("wrote", len(rows), dict(Counter(r["category"] for r in rows)))
    print("diameter coverage:", sum(bool(r["diameterText"]) for r in rows))
    print("mass coverage:", sum(bool(r["massText"]) for r in rows))


if __name__ == "__main__":
    main()
