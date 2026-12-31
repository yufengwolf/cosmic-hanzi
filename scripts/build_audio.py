"""预生成汉字 / 词组 / 天体名的离线 TTS 音频（edge-tts）。

从 word-bank.js、word-groups.js、atlas-data.js 提取唯一文本，按 hz-audio.js
相同的 speechPlan 规则转成朗读文本（字母按英文字母名读），生成 mp3 到 tts/，
并输出 audio-index.js 供前端零延迟命中播放。

用法：
  python scripts/build_audio.py                 # 幂等生成全部
  python scripts/build_audio.py --limit 200     # 分批
  python scripts/build_audio.py --workers 6
"""
from __future__ import annotations

import argparse
import asyncio
import hashlib
import json
import re
import time
from pathlib import Path

import edge_tts

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "tts"
INDEX = ROOT / "audio-index.js"

LETTER_ZH = {
    "A": "诶", "B": "比", "C": "西", "D": "迪", "E": "伊", "F": "艾弗", "G": "吉",
    "H": "艾尺", "I": "爱", "J": "杰", "K": "开", "L": "艾勒", "M": "艾姆", "N": "恩",
    "O": "哦", "P": "皮", "Q": "丘", "R": "阿尔", "S": "艾斯", "T": "提", "U": "优",
    "V": "维", "W": "达布溜", "X": "艾克斯", "Y": "歪", "Z": "贼德",
}
GREEK_ZH = {
    "α": "阿尔法", "β": "贝塔", "γ": "伽马", "δ": "德尔塔", "ε": "艾普西隆", "ζ": "泽塔",
    "η": "伊塔", "θ": "西塔", "ι": "约塔", "κ": "卡帕", "λ": "拉姆达", "μ": "缪",
    "ν": "纽", "ξ": "克西", "ο": "奥米克戎", "π": "派", "ρ": "柔", "σ": "西格玛",
    "τ": "陶", "υ": "宇普西隆", "φ": "斐", "χ": "希", "ψ": "普西", "ω": "欧米伽",
    "⁰": "零", "¹": "一", "²": "二", "³": "三", "⁴": "四", "⁵": "五", "⁶": "六",
    "⁷": "七", "⁸": "八", "⁹": "九",
}
ZH_VOICE = "zh-CN-XiaoxiaoNeural"
EN_VOICE = "en-US-AriaNeural"


def speech_plan(text: str) -> tuple[str, str]:
    """与 hz-audio.js#speechPlan 保持完全一致。"""
    has_zh = bool(re.search(r"[\u3400-\u9fff]", text))
    has_latin = bool(re.search(r"[A-Za-z]", text))
    if has_zh or not has_latin:
        def repl(m):
            tk = m.group(0)
            if len(tk) == 1 and tk.isascii() and tk.isalpha():
                v = LETTER_ZH.get(tk.upper(), tk)
            else:
                v = GREEK_ZH.get(tk, tk)
            return " " + v + " "
        zh = re.sub(r"[A-Za-zα-ωΑ-Ω⁰-⁹]|[0-9]+(?:\.[0-9]+)?", repl, text)
        zh = re.sub(r"[\s\-\*·]+", " ", zh).strip()
        return "zh-CN", zh
    en = re.sub(r"[^A-Za-z0-9.\s]+", " ", text)
    en = re.sub(r"[A-Za-z]", lambda m: m.group(0).upper() + " ", en)
    en = re.sub(r"\s+", " ", en).strip()
    return "en-US", en


def load_texts() -> list[str]:
    chars = re.findall(r'"c":"([^"]+)"', (ROOT / "word-bank.js").read_text(encoding="utf8"))
    s = (ROOT / "word-groups.js").read_text(encoding="utf8")
    groups = json.loads(re.search(r"var WORD_GROUPS\s*=\s*(\{.*\})\s*;", s, re.S).group(1))
    words = [w for arr in groups.values() for w in arr]
    import csv
    with (ROOT / "scripts/atlas-roster.csv").open(encoding="utf-8-sig", newline="") as f:
        names = [r["name"] for r in csv.DictReader(f)]
    seen, out = set(), []
    for t in chars + words + names:
        t = t.strip()
        if t and t not in seen:
            seen.add(t)
            out.append(t)
    return out


def path_for(text: str) -> Path:
    h = hashlib.sha1(text.encode("utf8")).hexdigest()
    return OUT / h[:2] / (h + ".mp3")


def _cached(text: str) -> bool:
    p = path_for(text)
    return p.exists() and p.stat().st_size > 100


async def gen_one(text: str, force: bool) -> tuple[str, str | None]:
    dest = path_for(text)
    if not force and dest.exists() and dest.stat().st_size > 100:
        return text, None
    lang, say = speech_plan(text)
    voice = ZH_VOICE if lang == "zh-CN" else EN_VOICE
    for attempt in range(3):
        try:
            dest.parent.mkdir(parents=True, exist_ok=True)
            # 单条强超时：避免个别网络挂起拖垮整个批次
            await asyncio.wait_for(
                edge_tts.Communicate(say, voice, rate="-10%").save(str(dest)),
                timeout=25,
            )
            if dest.exists() and dest.stat().st_size > 100:
                return text, None
            raise RuntimeError("empty mp3")
        except Exception as e:
            if attempt == 2:
                try:
                    if dest.exists():
                        dest.unlink()
                except Exception:
                    pass
                return text, f"{type(e).__name__}: {str(e)[:80]}"
            await asyncio.sleep(1.0 * (attempt + 1))
    return text, "unreachable"


def write_index(texts: list[str], missing: set[str]):
    m = {t: "./tts/" + path_for(t).relative_to(OUT).as_posix()
         for t in texts if t not in missing and path_for(t).exists()}
    INDEX.write_text("/* 自动生成：scripts/build_audio.py，离线 TTS 音频索引 */\n"
                     "window.HZ_AUDIO_INDEX = " + json.dumps(m, ensure_ascii=False, separators=(",", ":")) + ";\n",
                     encoding="utf8")
    return m


async def main_async(args):
    full = load_texts()
    texts = full[args.offset:]
    if args.limit:
        texts = texts[:args.limit]
    need = sum(1 for t in texts if args.force or not (path_for(t).exists() and path_for(t).stat().st_size > 100))
    print(f"total={len(full)} jobs={len(texts)} need_gen={need} workers={args.workers}", flush=True)
    q: asyncio.Queue[str] = asyncio.Queue()
    for t in texts:
        q.put_nowait(t)
    t0 = time.time()
    ok = fail = done = gen_n = 0
    errors = []
    last_report = t0
    write_index(full, set())  # 启动即刷新索引（缓存命中部分立即可用）

    async def worker():
        nonlocal ok, fail, done, gen_n, last_report
        while True:
            try:
                text = q.get_nowait()
            except asyncio.QueueEmpty:
                return
            _, err = await gen_one(text, args.force)
            if err:
                fail += 1
                errors.append((text, err))
            else:
                ok += 1
                if args.force or not _cached(text):
                    gen_n += 1
            done += 1
            now = time.time()
            if done == len(texts) or now - last_report >= 10 or done % 50 == 0:
                last_report = now
                write_index(full, set())
                print(f"progress {done}/{len(texts)} ok={ok} fail={fail} new={gen_n} "
                      f"indexed={sum(1 for t in full if path_for(t).exists())} "
                      f"elapsed={now - t0:.0f}s", flush=True)

    await asyncio.gather(*(worker() for _ in range(args.workers)))
    m = write_index(full, {t for t, _ in errors})
    size = sum((ROOT / p[2:]).stat().st_size for p in m.values() if (ROOT / p[2:]).exists())
    print(f"DONE ok={ok} fail={fail} indexed={len(m)} size={size/1048576:.2f} MB "
          f"elapsed={time.time() - t0:.0f}s", flush=True)
    if errors:
        print("ERRORS:", errors[:10], flush=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--offset", type=int, default=0)
    ap.add_argument("--workers", type=int, default=8)
    ap.add_argument("--force", action="store_true")
    args = ap.parse_args()
    asyncio.run(main_async(args))


if __name__ == "__main__":
    main()
