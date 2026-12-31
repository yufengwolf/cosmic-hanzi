"""验证天体名朗读：单段连续朗读、零语音切换，拉丁字母按英文字母名发音。"""
from __future__ import annotations

import sys
from playwright.sync_api import sync_playwright

BASE = "http://127.0.0.1:6631"

INIT = """
(() => {
  window.__spoken = [];
  window.__lastSpoken = [];
  const Orig = window.SpeechSynthesisUtterance;
  window.SpeechSynthesisUtterance = function (text) {
    const u = new Orig(text);
    window.__spoken.push(u);
    return u;
  };
  window.SpeechSynthesisUtterance.prototype = Orig.prototype;
  Object.defineProperty(Orig.prototype, 'voice', {
    configurable: true,
    get() { return this.__mockVoice; },
    set(v) { this.__mockVoice = v; }
  });
  const origSpeak = speechSynthesis.speak.bind(speechSynthesis);
  speechSynthesis.speak = function (u) {
    if (u.__hzWarmup) { window.__warmupCount = (window.__warmupCount || 0) + 1; window.__spoken.pop(); return origSpeak(u); }
    window.__lastSpoken = window.__spoken.map(x => ({
      text: x.text,
      lang: x.lang,
      voice: x.__mockVoice ? (x.__mockVoice.lang || '') : ''
    }));
    return origSpeak(u);
  };
  window.__setVoices = function (list) {
    speechSynthesis.getVoices = () => list;
    speechSynthesis.dispatchEvent(new Event('voiceschanged'));
    if (typeof speechSynthesis.onvoiceschanged === 'function') speechSynthesis.onvoiceschanged();
  };
  window.__setVoices([
    { lang: 'zh-CN', name: 'Mock ZH', localService: true },
    { lang: 'en-US', name: 'Mock EN', localService: true }
  ]);
})();
"""


def main():
    fails = []
    with sync_playwright() as p:
        b = p.chromium.launch(headless=True)
        pg = b.new_page(viewport={"width": 390, "height": 844})
        errs = []
        pg.on("pageerror", lambda e: errs.append(str(e)))
        pg.add_init_script(INIT)
        pg.goto(f"{BASE}/card.html", wait_until="domcontentloaded")

        def spoken(name):
            # 这里测系统 TTS 降级路径与读音规则，先清空离线音频索引
            pg.evaluate("window.__spoken = []; window.__lastSpoken = []; window.HZ_AUDIO_INDEX = {};")
            pg.evaluate("(t) => window.HZ_AUDIO.playText(t)", name)
            return [(x["text"], x["lang"]) for x in pg.evaluate("window.__lastSpoken.slice()")]

        cases = [
            ("火卫一", [("火卫一", "zh-CN")]),
            ("织女二A2", [("织女二 诶 2", "zh-CN")]),
            ("天狼星A", [("天狼星 诶", "zh-CN")]),
            ("M87*", [("M 87", "en-US")]),
            ("NGC 1300", [("N G C 1300", "en-US")]),
            ("天鹅座 X-1", [("天鹅座 艾克斯 1", "zh-CN")]),
            ("IC 1101 中心黑洞", [("爱 西 1101 中心黑洞", "zh-CN")]),
            ("波江座40B", [("波江座 40 比", "zh-CN")]),
            ("天炉座 σ", [("天炉座 西格玛", "zh-CN")]),
            ("巨蛇座 τ⁵", [("巨蛇座 陶 五", "zh-CN")]),
            ("1300", [("1300", "zh-CN")]),
        ]
        for name, expected in cases:
            got = spoken(name)
            if got != expected:
                fails.append(f"{name}: expected {expected}, got {got}")
            else:
                print(f"OK  {name} -> {got}")

        # 真实弹层 🔊 按钮：单段朗读，无中英切换
        pg.evaluate("window.__spoken = []; window.__lastSpoken = []; window.HZ_AUDIO_INDEX = {};")
        pg.evaluate("openCard('star:sirius_a')")
        pg.click("#cSpeak")
        got = [(x["text"], x["lang"]) for x in pg.evaluate("window.__lastSpoken.slice()")]
        if got != [("天狼星 诶", "zh-CN")]:
            fails.append(f"弹层按钮朗读异常: {got}")
        else:
            print(f"OK  弹层 🔊 -> {got}")

        # 无英文语音时仍一致（含中文走中文音译）
        pg.evaluate("window.__setVoices([{ lang: 'zh-CN', name: 'Mock ZH', localService: true }]);")
        got = spoken("天狼星A")
        if got != [("天狼星 诶", "zh-CN")]:
            fails.append(f"无英文语音兜底异常: {got}")
        else:
            print(f"OK  无英文语音兜底 -> {got}")

        # 首次手势静音预热 + 本地语音优先（避免在线语音冷启动卡顿）
        warm = pg.evaluate("window.__warmupCount || 0")
        if warm < 1:
            fails.append(f"首次手势未触发 TTS 预热: {warm}")
        else:
            print(f"OK  首次手势预热 {warm} 次")
        local = pg.evaluate("""() => {
          window.__setVoices([
            { lang: 'zh-CN', name: 'Microsoft Huihui Online', localService: false },
            { lang: 'zh-CN', name: 'Local Chinese', localService: true }
          ]);
          return window.HZ_AUDIO.voice().name;
        }""")
        if local != "Local Chinese":
            fails.append(f"未优先本地语音: {local}")
        else:
            print(f"OK  本地语音优先 -> {local}")

        if errs:
            fails.append("pageerror: " + "; ".join(errs))
        b.close()

    if fails:
        print("\n".join("FAIL " + x for x in fails))
        sys.exit(1)
    print("PASS: 单段连续朗读 + 英文字母读音验证通过")


if __name__ == "__main__":
    main()
