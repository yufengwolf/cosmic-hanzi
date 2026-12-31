"""生成可编辑的 72 天体清单 CSV 与 Markdown 对照表。

来源：星野笔记 astro.json（287 个精档天体）+ catalog-bright.json（1539 亮星）。
12 类 × 6 个；类型按体积升序（卫星 → 大尺度结构），类内也按直径升序（小的先获得）。
用户可直接编辑 scripts/cosmic-roster.csv，然后执行 build_cosmic_data.py 重建卡池。
"""
from __future__ import annotations

import csv
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ASTRO = Path(r"C:\Users\99432\code\WorkBuddy_workspace\mkdocs-blog")
sys.path.insert(0, str(ASTRO / "scripts"))
import star_classes as SC  # noqa: E402

LY_KM = 9.4607304725808e12
SITE = "https://astro-blog-eqt.pages.dev"

TYPE_META = {
    "moon": ("卫星", "#a8c6e8", "簇拥行星的岩石与冰质伙伴"),
    "planet": ("（矮）行星", "#5fd0c0", "环绕恒星运行的球形世界，含冥王星等矮行星"),
    "red_dwarf": ("红矮星", "#e05a5a", "恒星 · 寿命极长的低温红色小矮星"),
    "yellow_dwarf": ("黄矮星", "#ffd166", "恒星 · 温和稳定的太阳型黄矮星"),
    "blue_supergiant": ("蓝超巨星", "#59b2ff", "恒星 · 炽热明亮的蓝色超巨星"),
    "red_giant": ("红巨星", "#ff8b5a", "恒星 · 步入晚年的橙红巨星"),
    "red_supergiant": ("红超巨星", "#ff6b4a", "恒星 · 膨胀至极致的红超巨星"),
    "black_hole": ("黑洞", "#6c7bff", "连光都无法逃逸的时空深渊"),
    "cluster": ("星团", "#5fa8ff", "引力维系的同源星群"),
    "nebula": ("星云", "#d073f0", "恒星诞生的气体与尘埃摇篮"),
    "galaxy": ("星系", "#9b7bff", "亿万恒星汇聚的岛屿宇宙"),
    "structure": ("大尺度结构", "#8b7bff", "宇宙网与可观测视界"),
}

# 每类 6 个，按辨识度挑选；生成时按真实直径自动升序
ROSTER = {
    "moon": ["phobos", "enceladus", "europa", "moon", "titan", "ganymede"],
    "planet": ["mercury", "mars", "venus", "earth", "saturn", "jupiter"],
    "red_dwarf": ["trappist_1", "proxima_centauri", "barnard_s_star", "gliese_581", "eridani_40c", "capella_bb"],
    "yellow_dwarf": ["hip_8102", "kepler_22", "sun", "kepler_452", "cancri_55", "alphacen_a"],
    "blue_supergiant": ["adhara", "naos", "hip_25930", "aludra", "rigel", "deneb"],
    "red_giant": ["arcturus", "aldebaran", "hip_101243", "hip_89642", "mirach", "mira"],
    "red_supergiant": ["antares", "betelgeuse", "uy_scuti", "rw_cephei", "s_persei", "stephenson_2_18"],
    "black_hole": ["v404_cyg", "cyg_x1", "sgr_a_star", "m87_star", "ton618", "phoenix_a"],
    "cluster": ["m45", "hyades", "m44", "m7", "m13", "omega_cen"],
    "nebula": ["m57", "horsehead", "m1", "m42", "m16", "tarantula"],
    "galaxy": ["smc", "lmc", "m104", "m33", "milky_way", "m31"],
    "structure": ["local_group", "coma_cluster", "virgo_cluster", "laniakea", "hercules_corona_wall", "observable_universe"],
}

# 亮星补充的中文名（bright catalog 无中文名条目时）
BRIGHT_ZH = {
    "hip_8102": "鲸鱼座 τ", "hip_25930": "参宿三", "hip_101243": "天鹅座 ω²", "hip_89642": "人马座 η",
}
# 天体辨识提示（写入 CSV「辨识描述」，用于图像提示与卡片简介）
HINT = {
    "phobos": "火星的土豆形小卫星", "enceladus": "南极喷发冰羽的冰卫星", "europa": "冰壳下藏有海洋的木卫二",
    "moon": "夜空中最熟悉的月球，布满环形山", "titan": "拥有浓厚大气与液态甲烷湖的土卫六", "ganymede": "太阳系最大卫星，比水星还大",
    "mercury": "最靠近太阳的岩质小行星", "mars": "红色沙漠行星，人类探测最多", "venus": "浓密硫酸云笼罩的炽热行星",
    "earth": "我们的蓝色家园，有海洋与生命", "saturn": "带着壮丽冰环的气态巨行星", "jupiter": "太阳系最大行星，著名大红斑",
    "hip_8102": "距离太阳系最近的类太阳恒星之一", "kepler_22": "拥有类地行星开普勒22b的黄矮星",
    "sun": "太阳系的中心恒星，万物光热之源", "kepler_452": "被称为地球表亲的宿主恒星",
    "cancri_55": "拥有多颗系外行星的黄矮星", "alphacen_a": "离太阳最近的恒星系统主星",
    "trappist_1": "拥有七颗类地行星的超冷红矮星", "proxima_centauri": "距太阳最近的恒星，比邻星",
    "barnard_s_star": "自行速度最快的红矮星", "gliese_581": "著名系外行星格利泽581g的母星",
    "eridani_40c": "波江座40三星系统中的红矮星", "capella_bb": "五车二双星系统中的红矮星伴星",
    "adhara": "大犬座明亮蓝超巨星弧矢七", "naos": "船尾座炽热蓝超巨星弧矢增二十二",
    "hip_25930": "猎户座腰带三星之一参宿三", "aludra": "大犬座蓝超巨星弧矢二",
    "rigel": "猎户座最亮星参宿七，蓝白超巨星", "deneb": "天鹅座尾羽天津四，最遥远的一等星",
    "arcturus": "牧夫座最亮星大角星，橙红巨星", "aldebaran": "金牛座牛眼毕宿五，橙红巨星",
    "hip_101243": "天鹅座橙红巨星", "hip_89642": "人马座橙红巨星",
    "mirach": "仙女座腰带上的红巨星奎宿九", "mira": "鲸鱼座周期变星蒭藁增二",
    "antares": "天蝎座心宿二，红超巨星之心", "betelgeuse": "猎户座肩头参宿四，著名的红超巨星",
    "uy_scuti": "体积曾居榜首的红超巨星盾牌座UY", "rw_cephei": "仙王座巨型红超巨星",
    "s_persei": "英仙座庞大红超巨星", "stephenson_2_18": "已知体积最大的恒星之一",
    "v404_cyg": "天鹅座恒星级黑洞双星", "cyg_x1": "人类确认的第一个黑洞候选体天鹅座X-1",
    "sgr_a_star": "银河系中心的超大质量黑洞", "m87_star": "人类拍下首张照片的黑洞M87*",
    "ton618": "已知最重的超大质量黑洞之一", "phoenix_a": "凤凰座极亮类星体中心的黑洞",
    "m45": "肉眼可见的昴星团（七姊妹）", "hyades": "金牛座V形毕星团", "m44": "巨蟹座蜂巢星团",
    "m7": "天蝎座尾部的托勒密星团", "m13": "武仙座最亮的球状星团", "omega_cen": "银河系最大球状星团半人马座ω",
    "m57": "天琴座著名的环状星云", "horsehead": "猎户座黑马头剪影星云", "m1": "超新星爆发遗迹蟹状星云",
    "m42": "猎户座腰带下的恒星摇篮", "m16": "鹰状星云与创生之柱", "tarantula": "大麦哲伦云中的巨型蜘蛛星云",
    "smc": "银河系最近的伴星系小麦哲伦云", "lmc": "夜空可见的大麦哲伦云", "m104": "带暗尘带的草帽星系",
    "m33": "本星系群第三大星系三角座", "milky_way": "我们所在的银河系", "m31": "肉眼可见的最远天体仙女座星系",
    "local_group": "包含银河系与仙女座的本星系群", "coma_cluster": "数千星系组成的后发座星系团",
    "virgo_cluster": "离我们最近的富星系团室女座", "laniakea": "银河系所属的拉尼亚凯亚超星系团",
    "hercules_corona_wall": "横跨数十亿光年的武仙-北冕座长城", "observable_universe": "光能抵达的全部宇宙范围",
}


def fmt_diameter(km: float) -> str:
    if km >= LY_KM * 1e8:
        return f"约 {km / LY_KM / 1e8:.2f} 亿光年"
    if km >= LY_KM * 1e4:
        return f"约 {km / LY_KM / 1e4:.2f} 万光年"
    if km >= LY_KM:
        return f"约 {km / LY_KM:,.2f} 光年"
    if km >= 1e8:
        return f"约 {km / 1e8:.2f} 亿 km"
    if km >= 1e4:
        return f"约 {km / 1e4:,.1f} 万 km"
    return f"约 {km:,.0f} km"


def main():
    astro = json_load(ASTRO / "docs/data/astro.json")["objects"]
    bright = json_load(ASTRO / "docs/data/catalog-bright.json")["stars"]
    amap = {o["id"]: o for o in astro}
    bmap = {s["id"]: s for s in bright}
    zh = {}
    for p in (ASTRO / "docs/catalog").glob("hip_*.md"):
        m = re.search(r'<span class="cat-name"[^>]*>([^<]+)</span>', p.read_text(encoding="utf8"))
        if m:
            zh[p.stem] = m.group(1).strip()

    rows = []
    for ti, (cat, ids) in enumerate(ROSTER.items(), 1):
        zh_cat, color, desc = TYPE_META[cat]
        resolved = []
        for oid in ids:
            if oid in amap:
                o = amap[oid]
                r = (o.get("physical") or {}).get("radius_km")
                name = o["name"]
                en = o.get("name_en") or ""
                url = f"{SITE}/objects/{oid}/"
                tag = o.get("tagline") or ""
                src = "astro"
            else:
                s = bmap[oid]
                r = (s.get("estimate") or {}).get("radius_sun", {}).get("radius_km")
                name = BRIGHT_ZH.get(oid) or zh.get(oid) or s.get("proper") or s.get("bayer") or oid
                en = s.get("proper") or s.get("bayer") or ""
                url = f"{SITE}/catalog/{oid}/"
                tag = f"{SC.names(cat)[0]} · 光谱型 {s.get('spect') or '—'}"
                src = "bright"
            assert r and r > 0, oid
            resolved.append({
                "id": oid, "name": name, "name_en": en, "radius_km": float(r),
                "tagline": tag, "astroUrl": url, "src": src,
            })
        resolved.sort(key=lambda x: x["radius_km"])
        for ri, obj in enumerate(resolved, 1):
            rows.append({
                "类别序号": ti, "类别ID": cat, "类别名": zh_cat, "类内序号": ri,
                "天体名称": obj["name"], "英文名": obj["name_en"],
                "直径km": f"{obj['radius_km'] * 2:.1f}", "直径显示": fmt_diameter(obj["radius_km"] * 2),
                "辨识描述": HINT.get(obj["id"], obj["tagline"] or zh_cat),
                "星野笔记ID": obj["id"], "星野笔记链接": obj["astroUrl"], "数据来源": obj["src"],
            })

    csv_path = ROOT / "scripts/cosmic-roster.csv"
    with csv_path.open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)

    # 可读性更好的 Markdown 表，方便用户直接对照修改
    md = ["# 星辰识字 · 72 天体清单（可编辑）", "",
          "> 编辑 `scripts/cosmic-roster.csv` 后执行 `python scripts/build_cosmic_data.py` 即可重建卡池。",
          "> 顺序：类别从卫星到大尺度结构，类内按直径从小到大（小的先获得）。", ""]
    for cat in ROSTER:
        zh_cat, color, desc = TYPE_META[cat]
        sub = [r for r in rows if r["类别ID"] == cat]
        md += [f"## {sub[0]['类别序号']}. {zh_cat}（{desc}）", "",
               "| 序 | 天体 | 英文名 | 直径 | 辨识描述 | 星野笔记 |",
               "|---|---|---|---|---|---|"]
        for r in sub:
            md.append(f"| {r['类内序号']} | {r['天体名称']} | {r['英文名']} | {r['直径显示']} | {r['辨识描述']} | [查看]({r['星野笔记链接']}) |")
        md.append("")
    (ROOT / "天体清单.md").write_text("\n".join(md), encoding="utf8")

    # 可直接在浏览器查看的对照表
    html = ["<!DOCTYPE html><html lang='zh-CN'><head><meta charset='utf-8'>",
            "<meta name='viewport' content='width=device-width,initial-scale=1'>",
            "<title>星辰识字 · 72 天体清单</title>",
            "<style>body{font-family:'PingFang SC','Microsoft YaHei',sans-serif;background:#060b1e;color:#e6f4ff;margin:0;padding:24px}",
            "h1{font-size:22px;color:#6ee7f5;margin:0 0 8px}p.tip{color:#9cb7da;font-size:13px;margin:0 0 20px}",
            "table{width:100%;border-collapse:collapse;background:#0e1b3d;border-radius:12px;overflow:hidden;margin-bottom:22px}",
            "th,td{padding:9px 12px;text-align:left;border-bottom:1px solid rgba(126,226,255,.14);font-size:13px}",
            "th{background:#152756;color:#6ee7f5;font-weight:800}tr:last-child td{border-bottom:0}",
            "h2{font-size:16px;color:#cffafe;margin:0 0 8px}a{color:#7ff0e4;text-decoration:none}",
            ".idx{color:#6ee7f5;font-weight:800}.r{color:#9cb7da}</style></head><body>",
            "<h1>星辰识字 · 72 天体清单（小 → 大）</h1>",
            "<p class='tip'>12 类 × 6 个；类别与类内均按真实直径升序。编辑 scripts/cosmic-roster.csv 后运行 build_cosmic_data.py 即可同步卡池。</p>"]
    for cat in ROSTER:
        zh_cat, _, desc = TYPE_META[cat]
        sub = [r for r in rows if r["类别ID"] == cat]
        html += [f"<h2>{sub[0]['类别序号']}. {zh_cat} <span class='r'>· {desc}</span></h2>",
                 "<table><tr><th>序</th><th>天体</th><th>英文名</th><th>直径</th><th>辨识描述</th><th>星野笔记</th></tr>"]
        for r in sub:
            html.append(f"<tr><td class='idx'>{r['类内序号']}</td><td>{r['天体名称']}</td><td class='r'>{r['英文名']}</td>"
                        f"<td class='r'>{r['直径显示']}</td><td>{r['辨识描述']}</td>"
                        f"<td><a href='{r['星野笔记链接']}' target='_blank'>查看 ↗</a></td></tr>")
        html.append("</table>")
    html.append("</body></html>")
    (ROOT / "天体清单.html").write_text("\n".join(html), encoding="utf8")
    print("rows:", len(rows), "->", csv_path.name, "天体清单.md", "天体清单.html")
    for cat in ROSTER:
        sub = [r for r in rows if r["类别ID"] == cat]
        print(f"  {sub[0]['类别序号']:2d}. {TYPE_META[cat][0]:6s} " + " → ".join(r["天体名称"] for r in sub))


def json_load(p):
    import json
    return json.loads(p.read_text(encoding="utf8"))


if __name__ == "__main__":
    main()
