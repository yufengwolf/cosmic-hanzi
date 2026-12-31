"""从旧双档字库 + 《现代汉语常用字表》2500 生成统一渐进式字库 word-bank.js。

规则：
- 旧 junior/advanced 合并去重，繁体转简体（opencc t2s），剔除日文异体「売」
- 以《现代汉语常用字表》2500 常用字（笔画顺序）为主序，表外字按原顺序追加末尾
- 全量补拼音：旧 junior 拼音优先，其余由 pypinyin 生成
- 分段渐进：启蒙段 30字/关 → 巩固段 30字/关 → 小学段 50字/关（界面不展示节奏描述）
"""
from __future__ import annotations

import json
import math
import re
from pathlib import Path

from opencc import OpenCC
from pypinyin import Style, lazy_pinyin

ROOT = Path(__file__).resolve().parent.parent
OLD = ROOT / "word-bank.js"
FREQ = ROOT / "scripts/modern-chinese-2500.txt"
OUT = ROOT / "word-bank.js"
ALIEN = {"売"}  # 日文新字体异体，规范简体「卖」已在 2500 表内


def main():
    s = OLD.read_text(encoding="utf8")
    if "junior:" in s[:80]:
        j = json.loads(re.search(r"junior:\s*(\[.*?\])\s*,\s*advanced", s, re.S).group(1))
        a = json.loads(re.search(r"advanced:\s*(\[.*?\])\s*[,}]", s, re.S).group(1))
        old_pinyin = {x["c"]: x["p"] for x in j if x.get("p")}

        cc = OpenCC("t2s")
        raw = [x["c"] for x in j] + a
        simp = list(dict.fromkeys(cc.convert(c) for c in raw if cc.convert(c) not in ALIEN))

        freq = [c for c in FREQ.read_text(encoding="utf8") if "\u4e00" <= c <= "\u9fff"]
        assert len(freq) == len(set(freq)) == 2500, "字表应为 2500 个唯一汉字"
        freq_set = set(freq)
        simp_set = set(simp)
        tail = [c for c in simp if c not in freq_set]
        # 补齐常用字表中原字库漏收的字（如「雹」），确保 2500 常用字全覆盖
        ordered = freq + tail
        assert len(ordered) == len(set(ordered)), "合并后仍有重复字"

        py = lazy_pinyin("".join(ordered), style=Style.TONE, errors=lambda x: list(x))
        assert len(py) == len(ordered), "拼音长度与字表不一致"
        entries = [{"c": c, "p": old_pinyin.get(c, p)} for c, p in zip(ordered, py)]
        assert all(e["p"] for e in entries), "存在缺失拼音"
    else:
        entries = json.loads(re.search(r"all:\s*(\[.*?\])\s*,\s*phases", s, re.S).group(1))
        freq = [c for c in FREQ.read_text(encoding="utf8") if "\u4e00" <= c <= "\u9fff"]
        freq_set = set(freq)
        tail = [e["c"] for e in entries if e["c"] not in freq_set]

    n = len(entries)
    q1, q2 = 600, 1200  # 启蒙段 / 巩固段字数，其余为小学段
    phases = [
        {"id": "qimeng", "name": "启蒙段", "desc": "",
         "from": 1, "to": q1 // 30, "start": 0, "end": q1, "perStage": 30,
         "grid": "junior", "pinyin": True},
        {"id": "gonggu", "name": "巩固段", "desc": "",
         "from": q1 // 30 + 1, "to": q2 // 30, "start": q1, "end": q2, "perStage": 30,
         "grid": "junior", "pinyin": False},
        {"id": "xiaoxue", "name": "小学段", "desc": "",
         "from": q2 // 30 + 1, "to": q2 // 30 + math.ceil((n - q2) / 50),
         "start": q2, "end": n, "perStage": 50, "grid": "advanced", "pinyin": False},
    ]

    body = "var WORD_BANK = {\n  all: " + json.dumps(entries, ensure_ascii=False, separators=(",", ":")) + ",\n"
    body += "  phases: " + json.dumps(phases, ensure_ascii=False, separators=(",", ":")) + "\n};\n"
    OUT.write_text(body, encoding="utf8")
    print(f"unified {n} chars, {phases[-1]['to']} stages; freq covered {len(freq_set & {e['c'] for e in entries})}/2500, tail {len(tail)}")


if __name__ == "__main__":
    main()
