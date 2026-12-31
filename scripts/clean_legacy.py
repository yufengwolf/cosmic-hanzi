"""清理全站残留的旧主题文案与无用别名。"""
import glob
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def main():
    p = ROOT / "graduate.html"
    s = p.read_text(encoding="utf8")
    for a, b in [
        ("生 肖 英 雄 卡", "天 体 图 鉴"),
        ("汉 字<br>保 卫 战", "星 辰<br>识 字"),
        ("荣 誉 勋 章", "星 徽 章"),
        ("    monster:'assets/monster.jpg'\n", ""),
    ]:
        s = s.replace(a, b)
    p.write_text(s, encoding="utf8")

    for name in ("profile.html", "settings.html"):
        p = ROOT / name
        s = p.read_text(encoding="utf8")
        s = s.replace("      monster: 'assets/monster.jpg'\n", "")
        s = s.replace("    monster: 'assets/monster.jpg'\n", "")
        p.write_text(s, encoding="utf8")

    kws = ["生肖", "英雄", "五行", "保卫战", "战场", "兽首", "地支", "锐金", "苍木", "玄水",
           "赤炎", "厚土", "字怪", "战力", "识字萌芽", "识字王者", "monster.jpg"]
    left = []
    for f in sorted(glob.glob(str(ROOT / "*.html")) + glob.glob(str(ROOT / "*.js"))):
        if f.endswith("word-bank.js"):
            continue
        flat = re.sub(r"\s+", "", Path(f).read_text(encoding="utf8", errors="ignore"))
        hits = {k: flat.count(k) for k in kws if flat.count(k) > 0}
        if hits:
            left.append((Path(f).name, hits))
    print("leftover:", left)


if __name__ == "__main__":
    main()
