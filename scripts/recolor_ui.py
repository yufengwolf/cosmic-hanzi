"""全站 UI 配色重置：金色/墨绿模板色 → 深空青紫多色系，并接入 cosmic-theme.css。"""
import glob
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

# 顺序：先替换具体长串 rgba，再替换 hex
REPL = [
    # rgba 暖金 → 青/紫
    ("rgba(255,215,122,", "rgba(110,231,245,"),
    ("rgba(255,233,176,", "rgba(207,250,254,"),
    ("rgba(255,214,110,", "rgba(110,231,245,"),
    ("rgba(255,201,60,", "rgba(110,231,245,"),
    ("rgba(255,196,88,", "rgba(110,231,245,"),
    ("rgba(217,122,18,", "rgba(34,168,196,"),
    ("rgba(197,124,20,", "rgba(34,168,196,"),
    ("rgba(190,120,15,", "rgba(34,168,196,"),
    ("rgba(255,150,20,", "rgba(110,231,245,"),
    ("rgba(70,45,5,", "rgba(12,42,68,"),
    ("rgba(200,180,130,", "rgba(126,226,255,"),
    ("rgba(120,85,30,", "rgba(5,14,38,"),
    ("rgba(255,220,150,", "rgba(110,231,245,"),
    ("rgba(255,170,40,", "rgba(167,139,250,"),
    ("rgba(214,150,60,", "rgba(110,231,245,"),
    ("rgba(230,175,80,", "rgba(167,139,250,"),
    ("rgba(201,167,92,", "rgba(126,226,255,"),
    ("rgba(255,250,225,", "rgba(210,250,255,"),
    ("rgba(90,61,30,", "rgba(185,215,245,"),
    ("rgba(110,75,35,", "rgba(160,200,235,"),
    ("rgba(180,110,30,", "rgba(110,231,245,"),
    ("rgba(160,90,10,", "rgba(12,96,116,"),
    ("rgba(255,190,70,", "rgba(110,231,245,"),
    ("rgba(255,255,255,.6)", "rgba(255,255,255,.6)"),
    # hex 金色 → 青/紫
    ("#ffd77a", "#6ee7f5"),
    ("#ffe9b0", "#cffafe"),
    ("#fff6d8", "#e0fbff"),
    ("#fff3c4", "#b8f5ff"),
    ("#ffc93c", "#6ee7f5"),
    ("#ffd166", "#6ee7f5"),
    ("#f5a623", "#38bdf8"),
    ("#eda41c", "#22a8c4"),
    ("#d97a12", "#0891b2"),
    ("#a8640e", "#0f7a8c"),
    ("#b07a12", "#0e7490"),
    ("#f0a63a", "#38bdf8"),
    ("#7a4a05", "#063b4a"),
    ("#6b4a12", "#1e3a5f"),
    ("#4a3208", "#15304a"),
    ("#9a6412", "#0e7490"),
    ("#c59c4a", "#7dd3fc"),
    ("#120a18", "#070e26"),
    ("#1c0f12", "#0e1230"),
    ("#17101f", "#0a1230"),
    ("#1c1220", "#0b1634"),
    ("#4a2f12", "#0a2740"),
    ("#8a5a28", "#1b5d78"),
    ("#6b4420", "#13465c"),
    ("#3e2710", "#081e33"),
    ("#f8eccb", "#142954"),
    ("#f2dfac", "#0f2047"),
    ("#e7cd92", "#161840"),
    ("#9a9a9a", "#8fa8cc"),
    # 第二轮：细碎暖金/米黄
    ("rgba(255,214,122,.68)", "rgba(110,231,245,.68)"),
    ("rgba(255,120,20,0)", "rgba(110,231,245,0)"),
    ("rgba(190,105,12,", "rgba(3,40,60,"),
    ("rgba(222,155,30,", "rgba(110,231,245,"),
    ("rgba(224,122,18,", "rgba(34,168,196,"),
    ("rgba(160,80,8,", "rgba(3,40,60,"),
    ("#ffdf8e", "#0e6d7a"),
    ("#f8b53c", "#124b7a"),
    ("#e58f16", "#1b3670"),
    ("#ffedb8", "#7ff0e4"),
    ("#ffe9a8", "#cffafe"),
    ("#ffd27a", "#5eead4"),
    ("#fff3cf", "#e0fbff"),
    ("#fff3d0", "#e0fbff"),
    ("#fffdf5", "#f0f8ff"),
    ("#fffdf4", "#f0f8ff"),
    ("#fffef9", "#f0f8ff"),
    ("#fdf3d8", "#e4f3ff"),
    ("#f7f1e2", "#dcecff"),
    ("#ffc24d", "#5eead4"),
    ("#f6a623", "#22a8c4"),
    ("#d9cdb2", "#94a3c8"),
    ("#ffb62e", "#6ee7f5"),
    ("#ffb347", "#5eead4"),
    ("#e07a12", "#0e7490"),
    ("#e8a63a", "#a78bfa"),
    ("#ffea9a", "#cffafe"),
    ("#ffe3a8", "#b8f5ff"),
    ("#fff8d0", "#e0fbff"),
    ("#6b3a16", "#dff5ff"),
    ("#2a1a02", "#063b4a"),
]


def main():
    changed = []
    for f in sorted(glob.glob(str(ROOT / "*.html"))):
        p = Path(f)
        s = p.read_text(encoding="utf8")
        orig = s
        for a, b in REPL:
            if a != b:
                s = s.replace(a, b)
        if 'href="cosmic-theme.css"' not in s:
            s = s.replace("</head>", '  <link rel="stylesheet" href="cosmic-theme.css">\n</head>', 1)
        if p.name == "level-map.html":
            old = "      btn.setAttribute('data-stage', i);"
            new = ("      btn.setAttribute('data-stage', i);\n"
                   "      btn.style.setProperty('--lv', String(180 + (i * 17) % 150));")
            assert old in s
            if '--lv' not in s:/n                s = s.replace(old, new, 1)
        if s != orig:
            p.write_text(s, encoding="utf8")
            changed.append(p.name)

    mf = ROOT / "manifest.webmanifest"
    ms = mf.read_text(encoding="utf8")
    ms = re.sub(r'"theme_color"\s*:\s*"[^"]+"', '"theme_color": "#060b1e"', ms)
    ms = re.sub(r'"background_color"\s*:\s*"[^"]+"', '"background_color": "#060b1e"', ms)
    mf.write_text(ms, encoding="utf8")

    monster = ROOT / "assets/monster.jpg"
    if monster.exists():
        monster.unlink()
    print("recolor:", len(changed), "files ->", ", ".join(changed))


if __name__ == "__main__":
    main()
