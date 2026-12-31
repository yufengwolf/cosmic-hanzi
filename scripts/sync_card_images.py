"""按新卡池对齐卡图文件：同名天体复用旧图，缺失天体写入 pending 清单待豆包生成。

以 git HEAD 中的旧 hero-cards.js / extra-cards.js 作为「名称→图片」映射来源，
所以即便按直径重排导致卡号变化，图片也能跟着天体名称走，不会串名。
"""
from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def load_var(src: str, var: str):
    return json.loads(re.search(r"window\." + var + r"\s*=\s*(\[.*\])\s*;", src, re.S).group(1))


def git_show(path: str) -> str:
    return subprocess.check_output(["git", "show", "HEAD:" + path], cwd=ROOT, text=True, encoding="utf8")


def main():
    old = load_var(git_show("hero-cards.js"), "HERO_CARDS") + load_var(git_show("extra-cards.js"), "EXTRA_CARDS")
    by_name = {}
    for c in old:
        by_name.setdefault(c["name"], (c["big"], c["url"]))

    new = load_var((ROOT / "hero-cards.js").read_text(encoding="utf8"), "HERO_CARDS") + \
          load_var((ROOT / "extra-cards.js").read_text(encoding="utf8"), "EXTRA_CARDS")

    plan = []
    pending = []
    for c in new:
        src = by_name.get(c["name"])
        if src and (ROOT / src[0]).exists() and (ROOT / src[1]).exists():
            if src[0] != c["big"] or src[1] != c["url"]:
                plan.append((src[0], c["big"], src[1], c["url"]))
        else:
            pending.append({
                "name": c["name"], "hero": c["hero"], "heroName": c["heroName"],
                "hint": c.get("motto") or c.get("hint") or "",
                "extra": bool(c.get("extra")),
                "big": c["big"], "thumb": c["url"],
            })

    # 先全部读入内存，再统一落盘，避免覆盖源图
    blobs = {}
    for sb, db, st, dt in plan:
        blobs[db] = (ROOT / sb).read_bytes()
        blobs[dt] = (ROOT / st).read_bytes()
    for path, data in blobs.items():
        p = ROOT / path
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(data)

    # 清掉待生成槽位里残留的旧编号图片，避免生成器误判为已存在
    for item in pending:
        for k in ("big", "thumb"):
            p = ROOT / item[k]
            if p.exists():
                p.unlink()

    (ROOT / "scripts/pending_cards.json").write_text(
        json.dumps(pending, ensure_ascii=False, indent=2), encoding="utf8")
    print(f"reused {len(new) - len(pending)} images ({len(plan)} moved), pending {len(pending)}")


if __name__ == "__main__":
    main()
