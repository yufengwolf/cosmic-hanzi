"""验证离线 TTS 音频：索引/文件完整、点字读零延迟命中、onend 回调、降级与停止。"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
BASE = "http://127.0.0.1:6631"

INIT = """
(() => {
  window.__audioPlayed = [];
  window.__ttsCalled = [];
  const origPlay = HTMLMediaElement.prototype.play;
  HTMLMediaElement.prototype.play = function () {
    window.__audioPlayed.push(this.getAttribute('src') || this.src);
    window.__lastAudio = this;
    return Promise.resolve();
  };
  window.__origPlay = origPlay;
  Object.defineProperty(window, 'speechSynthesis', { value: {
    cancel(){}, resume(){}, speak(u){ window.__ttsCalled.push(u.text); },
    getVoices(){ return []; }
  }, configurable: true });
})();
"""


def main():
    fails = []
    idx_text = (ROOT / "audio-index.js").read_text(encoding="utf8")
    m = re.search(r"window\.HZ_AUDIO_INDEX\s*=\s*(\{.*\})\s*;", idx_text, re.S)
    if not m:
        print("FAIL audio-index.js 格式异常")
        sys.exit(1)
    idx = json.loads(m.group(1))
    print(f"index entries: {len(idx)}")
    if len(idx) < 6300:
        fails.append(f"索引条目不足: {len(idx)}")

    missing = [t for t, p in idx.items() if not (ROOT / p[2:]).exists()]
    if missing:
        fails.append(f"缺失音频文件 {len(missing)}: {missing[:5]}")
    total_bytes = sum((ROOT / p[2:]).stat().st_size for p in idx.values() if (ROOT / p[2:]).exists())
    print(f"audio files: {len(idx) - len(missing)} / {len(idx)}, {total_bytes/1048576:.2f} MB")

    # 抽样校验 mp3 文件头
    bad_head = []
    for t in list(idx)[:30] + ["织女二A2", "火卫一", "M87* 黑洞"]:
        p = idx.get(t)
        if not p:
            continue
        head = (ROOT / p[2:]).read_bytes()[:3]
        if not (head.startswith(b"ID3") or (head[0] == 0xFF and head[1] & 0xE0 == 0xE0)):
            bad_head.append((t, head))
    if bad_head:
        fails.append(f"非 mp3 文件头: {bad_head[:5]}")

    pages = [p for p in ROOT.glob("*.html") if "hz-audio.js" in p.read_text(encoding="utf8")]
    for p in pages:
        if "audio-index.js" not in p.read_text(encoding="utf8"):
            fails.append(f"{p.name} 未引入 audio-index.js")

    with sync_playwright() as p:
        b = p.chromium.launch(headless=True)
        pg = b.new_page(viewport={"width": 390, "height": 844}, service_workers="block")
        errs = []
        pg.on("pageerror", lambda e: errs.append(str(e)))
        pg.add_init_script(INIT)
        pg.goto(f"{BASE}/word-test.html", wait_until="domcontentloaded")

        def check_hit(text, label):
            pg.evaluate("window.__audioPlayed = []; window.__ttsCalled = [];")
            got = pg.evaluate("""(t) => {
              let ended = false;
              window.HZ_AUDIO.playText(t, { onend: () => { ended = true; } });
              window.__endedFlag = () => ended;
              return { has: window.HZ_AUDIO.hasAudio(t), played: window.__audioPlayed.slice(),
                       tts: window.__ttsCalled.slice(), src: window.HZ_AUDIO_INDEX[t] || null };
            }""", text)
            if not got["has"] or got["played"] != [got["src"]] or got["tts"]:
                fails.append(f"{label} 未走离线音频: {got}")
            else:
                print(f"OK  {label} -> {got['src']} (tts=0)")

        check_hit("一", "点字读 一")
        check_hit("织女二A2", "天体名 织女二A2")
        check_hit("M87* 黑洞", "英文代号 M87* 黑洞")
        check_hit("天炉座 σ", "希腊字母拜耳星名")
        check_hit("入口", "词组 入口")

        # onend 回调（听音检验自动下一题依赖）
        end_before = pg.evaluate("window.__endedFlag()")
        pg.evaluate("window.__lastAudio.dispatchEvent(new Event('ended'))")
        end_after = pg.evaluate("window.__endedFlag()")
        if end_before or not end_after:
            fails.append(f"onend 回调异常: before={end_before} after={end_after}")
        else:
            print("OK  onend 回调触发")

        # stop() 停止当前音频
        pg.evaluate("window.HZ_AUDIO.stop()")
        if pg.evaluate("window.__lastAudio.paused") is not True:
            fails.append("stop() 未暂停当前音频")
        else:
            print("OK  stop() 暂停当前音频")

        # 未命中文本降级 TTS
        pg.evaluate("window.__audioPlayed = []; window.__ttsCalled = [];")
        fb = pg.evaluate("""() => {
          window.HZ_AUDIO.playText('入口的入');
          return { played: window.__audioPlayed.slice(), tts: window.__ttsCalled.slice() };
        }""")
        if fb["played"] or fb["tts"] != ["入口的入"]:
            fails.append(f"未命中文本降级异常: {fb}")
        else:
            print(f"OK  未命中降级 TTS -> {fb['tts']}")

        if errs:
            fails.append("pageerror: " + "; ".join(errs))
        b.close()

    if fails:
        print("\n".join("FAIL " + x for x in fails))
        sys.exit(1)
    print("PASS: 离线 TTS 音频验证通过")


if __name__ == "__main__":
    main()
