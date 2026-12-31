"""生成 12 个天体大类徽章 SVG 与 4 档稀有度徽章。"""
from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "assets/cat-icons"
RAR = ROOT / "assets/rarity"
OUT.mkdir(parents=True, exist_ok=True)
RAR.mkdir(parents=True, exist_ok=True)

TYPES = [
    ("moon", "#a8c6e8"),
    ("planet", "#5fd0c0"),
    ("dwarf_planet", "#8ce0b8"),
    ("star", "#ffd166"),
    ("black_hole", "#b794ff"),
    ("nebula", "#ff8fd1"),
    ("galaxy", "#7cc7ff"),
    ("structure", "#ffb478"),
    ("asteroid", "#c9b79c"),
    ("comet", "#9ef0ff"),
    ("multiple_star", "#ffe29a"),
    ("cluster", "#b6c9ff"),
]
BADGES = [
    ("common", "普通", "#7dd3fc"),
    ("rare", "稀有", "#fcd34d"),
    ("epic", "史诗", "#c4b5fd"),
    ("legendary", "传说", "#fda4af"),
]


def star(cx, cy, r, fill, op=1):
    return f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="{fill}" opacity="{op}"/>'


def body(cid: str, c: str) -> str:
    if cid == "moon":
        return (f'<circle cx="32" cy="32" r="15" fill="{c}"/>'
                f'<circle cx="39" cy="27" r="13.5" fill="#0b1730"/>'
                + star(24, 36, 2.2, "#0b1730", .55) + star(28, 25, 1.5, "#0b1730", .45)
                + star(21, 29, 1.2, "#fff", .8) + star(45, 17, 1.4, "#fff", .7))
    if cid == "planet":
        return (f'<ellipse cx="32" cy="32" rx="24" ry="8" fill="none" stroke="{c}" stroke-width="3" '
                f'transform="rotate(-22 32 32)" opacity=".85"/>'
                f'<circle cx="32" cy="32" r="13" fill="{c}"/>'
                f'<path d="M22 28 Q32 33 42 27" fill="none" stroke="#0b1730" stroke-width="2" opacity=".35"/>'
                f'<path d="M22 37 Q32 41 42 35" fill="none" stroke="#0b1730" stroke-width="2" opacity=".28"/>'
                f'<path d="M12 41 A24 8 -22 0 0 52 23" fill="none" stroke="{c}" stroke-width="3" '
                f'transform="rotate(-22 32 32)"/>')
    if cid == "dwarf_planet":
        return (f'<circle cx="32" cy="32" r="13" fill="{c}"/>'
                f'<ellipse cx="32" cy="32" rx="22" ry="6" fill="none" stroke="{c}" '
                f'stroke-width="1.6" stroke-dasharray="3 3" opacity=".7" transform="rotate(-18 32 32)"/>'
                + star(26, 28, 2.2, "#0b1730", .45) + star(37, 36, 1.8, "#0b1730", .4)
                + star(44, 16, 1.5, "#fff", .8) + star(14, 46, 1.2, "#fff", .7))
    if cid == "star":
        rays = "".join(f'<line x1="32" y1="6" x2="32" y2="15" stroke="{c}" stroke-width="2.5" '
                       f'stroke-linecap="round" transform="rotate({i*30} 32 32)" opacity=".9"/>'
                       for i in range(12))
        return (f'<circle cx="32" cy="32" r="22" fill="{c}" opacity=".16"/>'
                + rays
                + f'<path d="M32 12 L35.5 28.5 L52 32 L35.5 35.5 L32 52 L28.5 35.5 L12 32 L28.5 28.5 Z" '
                  f'fill="{c}" opacity=".95"/>'
                + f'<circle cx="32" cy="32" r="6.5" fill="#fff8d6"/>'
                + star(28, 28, 2.5, "#fff", .7))
    if cid == "black_hole":
        return (f'<ellipse cx="32" cy="32" rx="24" ry="9" fill="none" stroke="{c}" stroke-width="3.2" '
                f'transform="rotate(-20 32 32)" opacity=".9"/>'
                f'<circle cx="32" cy="32" r="11.5" fill="#040814" stroke="{c}" stroke-width="1.6"/>'
                f'<path d="M11 38 A23 9 -20 0 0 53 26" fill="none" stroke="{c}" stroke-width="3.2"/>'
                f'<circle cx="32" cy="32" r="15" fill="none" stroke="{c}" stroke-width="1" opacity=".5"/>')
    if cid == "nebula":
        return (f'<circle cx="32" cy="32" r="23" fill="{c}" opacity=".1"/>'
                f'<path d="M12 38 Q16 20 32 18 Q48 16 52 30 Q50 44 36 47 Q19 50 12 38 Z" '
                f'fill="{c}" opacity=".35"/>'
                f'<path d="M18 34 Q26 22 40 26 Q46 32 38 42 Q26 46 18 34 Z" '
                f'fill="#6ee7f5" opacity=".35"/>'
                + star(24, 26, 1.8, "#fff") + star(41, 31, 2.2, "#fff") + star(31, 41, 1.5, "#fff"))
    if cid == "galaxy":
        return (f'<circle cx="32" cy="32" r="23" fill="{c}" opacity=".1"/>'
                f'<path d="M32 32 C20 20 10 28 16 42 C20 51 34 50 44 42" fill="none" '
                f'stroke="{c}" stroke-width="4" stroke-linecap="round" opacity=".85"/>'
                f'<path d="M32 32 C44 44 54 36 48 22 C44 13 30 14 20 22" fill="none" '
                f'stroke="#c4b5fd" stroke-width="4" stroke-linecap="round" opacity=".85"/>'
                f'<circle cx="32" cy="32" r="6" fill="#fff3d6"/>'
                + star(46, 16, 1.4, "#fff") + star(16, 48, 1.3, "#fff"))
    if cid == "structure":
        pts = [(15, 22), (30, 15), (47, 22), (21, 38), (38, 35), (50, 45), (27, 50)]
        edges = [(0, 1), (1, 2), (0, 3), (1, 4), (2, 4), (3, 4), (3, 6), (4, 5), (4, 6), (5, 6)]
        lines = "".join(f'<line x1="{pts[a][0]}" y1="{pts[a][1]}" x2="{pts[b][0]}" y2="{pts[b][1]}" '
                        f'stroke="{c}" stroke-width="1.6" opacity=".65"/>' for a, b in edges)
        nodes = "".join(f'<circle cx="{x}" cy="{y}" r="{3.4 if i == 4 else 2.5}" '
                        f'fill="{"#fff" if i == 4 else c}"/>' for i, (x, y) in enumerate(pts))
        return f'<circle cx="32" cy="32" r="23" fill="{c}" opacity=".1"/>' + lines + nodes
    if cid == "asteroid":
        return (f'<polygon points="32,14 45,19 50,31 45,44 33,49 20,44 15,31 20,20" '
                f'fill="{c}" opacity=".88" stroke="#fff" stroke-opacity=".35" stroke-width="1"/>'
                f'<circle cx="27" cy="28" r="4" fill="#0b1730" opacity=".28"/>'
                f'<circle cx="39" cy="37" r="3" fill="#0b1730" opacity=".24"/>'
                f'<circle cx="38" cy="24" r="1.8" fill="#0b1730" opacity=".22"/>'
                + star(50, 16, 1.3, "#fff", .8))
    if cid == "comet":
        return (f'<path d="M26 34 Q10 26 7 14 Q18 20 30 30 Z" fill="{c}" opacity=".35"/>'
                f'<path d="M27 37 Q14 44 9 53 Q22 49 32 41 Z" fill="#6ee7f5" opacity=".28"/>'
                f'<path d="M27 35 L8 20" stroke="{c}" stroke-width="2" opacity=".75"/>'
                f'<circle cx="34" cy="35" r="6.5" fill="#eafcff"/>'
                f'<circle cx="34" cy="35" r="10" fill="{c}" opacity=".22"/>'
                + star(49, 18, 1.6, "#fff") + star(48, 48, 1.3, "#fff"))
    if cid == "multiple_star":
        pts = [(20, 40), (34, 24), (46, 39)]
        lines = "".join(f'<line x1="{pts[a][0]}" y1="{pts[a][1]}" x2="{pts[b][0]}" y2="{pts[b][1]}" '
                        f'stroke="{c}" stroke-width="1.2" opacity=".45" stroke-dasharray="3 3"/>'
                        for a, b in [(0, 1), (1, 2), (0, 2)])
        glows = "".join(f'<circle cx="{x}" cy="{y}" r="{r}" fill="{c}" opacity=".22"/>' for x, y, r in
                        [(20, 40, 10), (34, 24, 12), (46, 39, 9)])
        cores = "".join(f'<circle cx="{x}" cy="{y}" r="{r}" fill="{"#fff8d6" if i == 1 else c}"/>' for i, (x, y, r) in
                        enumerate([(20, 40, 4.2), (34, 24, 5.5), (46, 39, 3.8)]))
        return f'<circle cx="32" cy="32" r="23" fill="{c}" opacity=".08"/>' + lines + glows + cores
    if cid == "cluster":
        pts = [(18, 22), (26, 17), (33, 25), (43, 19), (48, 29), (22, 33), (31, 35),
               (39, 38), (27, 45), (36, 47), (46, 44), (16, 40), (32, 17)]
        return (f'<circle cx="32" cy="32" r="23" fill="{c}" opacity=".12"/>'
                + "".join(f'<circle cx="{x}" cy="{y}" r="{2.6 if i in (2, 6, 9) else 1.7}" '
                          f'fill="{"#fff" if i % 3 == 0 else c}" opacity="{.95 if i in (2, 6, 9) else .78}"/>'
                          for i, (x, y) in enumerate(pts)))
    raise RuntimeError(cid)


def main():
    for f in OUT.glob("*.svg"):
        f.unlink()
    for cid, c in TYPES:
        svg = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64" width="64" height="64">'
               f'<defs><radialGradient id="g" cx="50%" cy="40%" r="60%">'
               f'<stop offset="0%" stop-color="{c}" stop-opacity=".28"/>'
               f'<stop offset="100%" stop-color="#0b1730" stop-opacity="0"/>'
               f'</radialGradient></defs>'
               f'<rect x="2" y="2" width="60" height="60" rx="16" fill="#0b1730" '
               f'stroke="{c}" stroke-opacity=".55" stroke-width="2"/>'
               f'<rect x="2" y="2" width="60" height="60" rx="16" fill="url(#g)"/>'
               f'{body(cid, c)}</svg>')
        (OUT / f"{cid}.svg").write_text(svg, encoding="utf8")
    for rid, label, c in BADGES:
        # 菱形宝石徽章，左上角落款
        svg = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 40 40" width="40" height="40">'
               f'<defs><linearGradient id="b" x1="0" y1="0" x2="1" y2="1">'
               f'<stop offset="0%" stop-color="{c}" stop-opacity=".95"/>'
               f'<stop offset="100%" stop-color="{c}" stop-opacity=".45"/>'
               f'</linearGradient></defs>'
               f'<path d="M20 3 L36 20 L20 37 L4 20 Z" fill="url(#b)" stroke="#fff" stroke-opacity=".65" stroke-width="1.5"/>'
               f'<path d="M20 9 L29 20 L20 31 L11 20 Z" fill="none" stroke="#fff" stroke-opacity=".45" stroke-width="1"/>'
               f'<circle cx="20" cy="20" r="3.2" fill="#fff" opacity=".92"/></svg>')
        (RAR / f"{rid}.svg").write_text(svg, encoding="utf8")
    print("built", len(TYPES), "category icons +", len(BADGES), "rarity badges")


if __name__ == "__main__":
    main()
