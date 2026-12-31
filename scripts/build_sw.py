"""按当前静态文件清单重写 sw.js 的三级缓存清单并自动升版。

- PRECACHE：核心页面/脚本/样式/徽章（首次启动仅数 MB，不阻塞）
- THUMB_PRECACHE：450×600 普通版卡图（SW 激活后后台异步预热）
- HD_PRECACHE：768×1024 高清版卡图（默认不下载，设置页开启后后台预热；详情按需加载即缓存）
- TTS_PRECACHE：2539 个单字离线朗读 mp3（SW 激活后后台异步预热）；
  词组与天体名 mp3 走首次播放按需加载 + SW cache-first 落盘，避免整包多下约 48 MB
"""
from __future__ import annotations

import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SKIP_DIRS = {"scripts", ".git", "audio", "forms", "tts"}
SKIP_FILES = {"sw.js", "start-local.mjs", "README.md"}
SKIP_PREFIX = ("cosmos/nasa/", "cosmos/ai-raw/", "cosmos/web-raw/", "cosmos/blackholes/",
               "cosmos/cluster-raw/", "cosmos/bg-raw/", "cosmos/real-polished/",
               "atlas/raw-polished/", "atlas/raw-v31/", "atlas/raw-exp/", "atlas/raw-ai/",
               "atlas/bg-v6/", "atlas/bg-clean/")
CARD_DIRS = ("atlas/cards/", "cosmos/cards/")
THUMB_DIRS = ("atlas/cards/thumbs/", "cosmos/cards/thumbs/")


def collect():
    core, thumbs, hd, tts = [], [], [], []
    for p in sorted(ROOT.rglob("*")):
        if not p.is_file():
            continue
        rel = p.relative_to(ROOT)
        posix = rel.as_posix()
        if (any(part in SKIP_DIRS for part in rel.parts)
                or any(part.startswith("_") for part in rel.parts)
                or rel.name in SKIP_FILES):
            continue
        if posix.startswith(SKIP_PREFIX):
            continue
        entry = "./" + posix
        if posix.startswith(THUMB_DIRS):
            thumbs.append(entry)
        elif posix.startswith(CARD_DIRS):
            hd.append(entry)
        else:
            core.append(entry)
    # 仅预下载单字：点字读零延迟；词组/天体名首次播放时由 SW fetch 按需缓存
    idx = ROOT / "audio-index.js"
    tts = []
    if idx.exists():
        s = idx.read_text(encoding="utf8")
        audio = json.loads(s[s.index("{"):s.rindex("}") + 1])
        tts = sorted({v for t, v in audio.items() if len(t) == 1})
    return core, thumbs, hd, tts


def js_list(name: str, files: list[str]) -> str:
    return f"const {name} = [\n" + "".join(f"  '{f}',\n" for f in files) + "];"


def main():
    core, thumbs, hd, tts = collect()
    s = (ROOT / "sw.js").read_text(encoding="utf8")
    s = re.sub(r"const PRECACHE = \[[\s\S]*?\];", lambda _: js_list("PRECACHE", core), s, count=1)
    s = re.sub(r"const THUMB_PRECACHE = \[[\s\S]*?\];", lambda _: js_list("THUMB_PRECACHE", thumbs), s, count=1)
    s = re.sub(r"const HD_PRECACHE = \[[\s\S]*?\];", lambda _: js_list("HD_PRECACHE", hd), s, count=1)
    s = re.sub(r"const TTS_PRECACHE = \[[\s\S]*?\];", lambda _: js_list("TTS_PRECACHE", tts), s, count=1)
    core_bytes = sum((ROOT / f[2:]).stat().st_size for f in core)
    thumb_bytes = sum((ROOT / f[2:]).stat().st_size for f in thumbs)
    hd_bytes = sum((ROOT / f[2:]).stat().st_size for f in hd)
    tts_bytes = sum((ROOT / f[2:]).stat().st_size for f in tts)
    for name, val in (("TOTAL_BYTES", core_bytes), ("THUMB_BYTES", thumb_bytes),
                      ("HD_BYTES", hd_bytes), ("TTS_BYTES", tts_bytes)):
        s = re.sub(rf"const {name} = \d+;", f"const {name} = {val};", s, count=1)
    ver = bump_ver(re.search(r"const SW_VER = '([^']+)';", s).group(1))
    s = re.sub(r"const SW_VER = '([^']+)';", lambda m: "const SW_VER = '" + ver + "';", s, count=1)
    s = re.sub(r"const CACHE = '([^']+)';", lambda m: "const CACHE = '" + bump_cache(m.group(1)) + "';", s, count=1)
    (ROOT / "sw.js").write_text(s, encoding="utf8")
    print(f"core {len(core)} files {core_bytes/1048576:.2f} MB | "
          f"thumbs {len(thumbs)} {thumb_bytes/1048576:.2f} MB | "
          f"hd {len(hd)} {hd_bytes/1048576:.2f} MB | "
          f"tts {len(tts)} {tts_bytes/1048576:.2f} MB | {ver}")


def bump_ver(v: str) -> str:
    parts = v.split(".")
    parts[-1] = str(int(parts[-1]) + 1)
    return ".".join(parts)


def bump_cache(c: str) -> str:
    return re.sub(r"v(\d+)$", lambda m: "v" + str(int(m.group(1)) + 1), c)


if __name__ == "__main__":
    main()
