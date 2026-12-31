"""从 scripts/atlas-roster.csv 生成 天体清单.md 与 天体清单.html（12 大类 / 动态数量）。"""
from __future__ import annotations

import csv
import html
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CSV = ROOT / "scripts" / "atlas-roster.csv"

CATS = [
    ("moon", "天然卫星", "普通池 · 簇拥行星的岩石与冰质伙伴"),
    ("planet", "行星", "普通池 · 环绕恒星运行的球形世界"),
    ("dwarf_planet", "矮行星", "普通池 · 足够圆却未能清空轨道的小世界"),
    ("asteroid", "小行星", "普通池 · 有正式专名的太阳系小天体"),
    ("star", "恒星", "稀有池 · 自行发光的炽热天体，含白矮星与中子星"),
    ("comet", "彗星", "稀有池 · 拖着冰尘长尾的太阳系访客"),
    ("multiple_star", "多星系统", "稀有池 · 引力缠绕的双星与聚星"),
    ("cluster", "星团", "稀有池 · 有传统名字的恒星家族"),
    ("nebula", "星云", "稀有池 · 星际气体与尘埃的云团"),
    ("galaxy", "星系", "史诗池 · 由无数恒星与星云组成的巨大系统"),
    ("black_hole", "黑洞", "传说池 · 引力强到连光都无法逃离"),
    ("structure", "大尺度结构", "传说池 · 星系团、超星系团与宇宙网"),
]
RARITY = {"common": "普通", "rare": "稀有", "epic": "史诗", "legendary": "传说"}


def main():
    with CSV.open(encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))
    assert len(rows) >= 210, len(rows)
    groups = defaultdict(list)
    for r in rows:
        groups[r["category"]].append(r)
    for cat, _, _ in CATS:
        groups[cat].sort(key=lambda r: float(r["diameterKm"] or 0), reverse=True)

    # Markdown
    md = [f"# 星辰识字 · 天体图鉴清单（{len(CATS)} 大类 {len(rows)} 颗）", "",
          "唯一真源：`scripts/atlas-roster.csv`；按大类归类，类内按直径由大到小排列。",
          "质量统一 kg（无可靠数据不硬编）。随机掉落，不固定顺序，不剧透下一张。", ""]
    for i, (cat, name, desc) in enumerate(CATS, 1):
        items = groups[cat]
        md += [f"## {i}. {name} · {desc}（{len(items)} 颗）", "",
               "| 序 | 天体 | 英文名 | 类型 | 直径 | 质量 | 辨识描述 | 星野笔记 |",
               "|---|---|---|---|---|---|---|---|"]
        for j, r in enumerate(items, 1):
            link = f"[查看]({r['astroUrl']})" if r["astroUrl"] else "—"
            md.append(f"| {j} | {r['name']} | {r['nameEn']} | {r['subtype']} | "
                      f"{r['diameterText']} | {r['massText'] or '—'} | {r['hint']} | {link} |")
        md.append("")
    (ROOT / "天体清单.md").write_text("\n".join(md) + "\n", encoding="utf-8")

    # HTML
    e = html.escape
    h = ["<!DOCTYPE html><html lang='zh-CN'><head><meta charset='utf-8'>",
         "<meta name='viewport' content='width=device-width,initial-scale=1'>",
         f"<title>星辰识字 · 天体图鉴清单（{len(rows)} 颗）</title>",
         "<style>body{font-family:'PingFang SC','Microsoft YaHei',sans-serif;background:#060b1e;color:#e6f4ff;margin:0;padding:24px}",
         "h1{font-size:22px;color:#6ee7f5;margin:0 0 8px}p.tip{color:#9cb7da;font-size:13px;margin:0 0 20px}",
         "table{width:100%;border-collapse:collapse;background:#0e1b3d;border-radius:12px;overflow:hidden;margin-bottom:22px}",
         "th,td{padding:9px 12px;text-align:left;border-bottom:1px solid rgba(126,226,255,.14);font-size:13px}",
         "th{background:#152756;color:#6ee7f5;font-weight:800}tr:last-child td{border-bottom:0}",
         "h2{font-size:16px;color:#cffafe;margin:0 0 8px}a{color:#7ff0e4;text-decoration:none}",
         ".idx{color:#6ee7f5;font-weight:800}.r{color:#9cb7da}.tag{display:inline-block;padding:1px 6px;border-radius:6px;font-size:11px;background:#1b356b;color:#cffafe}</style></head><body>",
         f"<h1>星辰识字 · 天体图鉴清单（{len(CATS)} 大类 {len(rows)} 颗）</h1>",
         "<p class='tip'>唯一真源 scripts/atlas-roster.csv；类内按直径由大到小排列；质量用 kg。随机掉落、不剧透下一张。改完执行 scripts/build_atlas.py 同步卡池。</p>"]
    for i, (cat, name, desc) in enumerate(CATS, 1):
        items = groups[cat]
        h.append(f"<h2>{i}. {e(name)} <span class='r'>· {e(desc)} · {len(items)} 颗 · {RARITY[items[0]['rarity']]}池</span></h2>")
        h.append("<table><tr><th>序</th><th>天体</th><th>英文名</th><th>类型</th><th>直径</th><th>质量</th><th>辨识描述</th><th>星野笔记</th></tr>")
        for j, r in enumerate(items, 1):
            link = f"<a href='{e(r['astroUrl'])}' target='_blank'>查看 ↗</a>" if r["astroUrl"] else "—"
            h.append(f"<tr><td class='idx'>{j}</td><td>{e(r['name'])}</td><td class='r'>{e(r['nameEn'])}</td>"
                     f"<td><span class='tag'>{e(r['subtype'])}</span></td><td class='r'>{e(r['diameterText'])}</td>"
                     f"<td class='r'>{e(r['massText'] or '—')}</td><td>{e(r['hint'])}</td><td>{link}</td></tr>")
        h.append("</table>")
    h.append("</body></html>")
    (ROOT / "天体清单.html").write_text("\n".join(h) + "\n", encoding="utf-8")
    print("天体清单.md / 天体清单.html:", len(rows), "条,", len(CATS), "大类")


if __name__ == "__main__":
    main()
