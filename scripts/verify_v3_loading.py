"""验证三级缓存（核心秒开 + 缩略图后台预热 + 高清按需/可选）与 UI 文案清理。"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

BASE = "http://127.0.0.1:6631"
ROOT = Path(__file__).resolve().parent.parent


def main():
    errs = []
    # TTS 预下载只含单字；词组/天体名按需首次播放缓存
    sw = (ROOT / "sw.js").read_text(encoding="utf8")
    tts_block = re.search(r"const TTS_PRECACHE = \[([\s\S]*?)\];", sw).group(1)
    tts_list = re.findall(r"'([^']+)'", tts_block)
    idx_src = (ROOT / "audio-index.js").read_text(encoding="utf8")
    idx = json.loads(idx_src[idx_src.index("{"):idx_src.rindex("}") + 1])
    by_path = {v: k for k, v in idx.items()}
    bad_tts = [f for f in tts_list if len(by_path.get(f[2:], "x")) != 1]
    tts_bytes = int(re.search(r"const TTS_BYTES = (\d+);", sw).group(1))
    if bad_tts or tts_bytes > 20 * 1048576:
        errs.append(f"TTS 预下载包含非单字或过大: bad={len(bad_tts)} bytes={tts_bytes}")
    with sync_playwright() as p:
        b = p.chromium.launch(headless=True)
        ctx = b.new_context(viewport={"width": 390, "height": 844})
        pg = ctx.new_page()
        logs = []
        pg.on("console", lambda m: logs.append((m.type, m.text)) if m.type == "error" else None)
        pg.on("pageerror", lambda e: logs.append(("pageerror", str(e))))

        # 注入消息监听，在 SW 注册前捕获进度
        pg.add_init_script("""
          window.__swMsgs = [];
          if ('serviceWorker' in navigator) {
            navigator.serviceWorker.addEventListener('message', function(e) {
              if (e.data && e.data.type) window.__swMsgs.push(e.data);
            });
          }
        """)
        pg.goto(f"{BASE}/index.html?splash=1", wait_until="domcontentloaded")
        mb_txt = pg.locator("#spMb").inner_text()
        if not re.search(r"\d+\.\d+\s*MB", mb_txt):
            errs.append(f"启动页未显示具体 MB 资源数字: {mb_txt}")
        print("splash size:", mb_txt)
        seen_enter = []
        for _ in range(60):
            st = pg.evaluate("""() => ({
                p: document.getElementById('spNum').textContent,
                tip: document.getElementById('spTip').textContent,
                btn: getComputedStyle(document.getElementById('spStart')).display,
                vis: getComputedStyle(document.getElementById('spSplash')).display
            })""")
            if st["p"] == "100%":
                seen_enter.append(st["tip"])
            if st["vis"] == "none":
                break
            pg.wait_for_timeout(50)
        if not seen_enter or not any("正在打开首页" in t for t in seen_enter):
            errs.append("启动页到 100% 时缺少「正在打开首页…」反馈")
        if pg.evaluate("getComputedStyle(document.getElementById('spStart')).display") != "none":
            errs.append("启动页仍残留等待手动点击的「开启」按钮")
        try:
            pg.wait_for_function("getComputedStyle(document.getElementById('spSplash')).display === 'none'", timeout=4000)
        except Exception:
            errs.append("启动页 100% 后未自动进入（仍需手动点开启）")
        pg.wait_for_timeout(2000)
        msgs = pg.evaluate("window.__swMsgs")
        prog = [m for m in msgs if m["type"] == "hz-progress"]
        thumb = [m for m in msgs if m["type"] == "hz-thumb-progress"]
        if not prog or prog[-1]["done"] != prog[-1]["total"]:
            errs.append(f"核心预缓存未完成: {prog[-1:]}")
        if prog and prog[-1]["totalBytes"] > 6 * 1048576:
            errs.append(f"核心预缓存过大: {prog[-1]['totalBytes']/1048576:.1f} MB")
        print("core:", prog[-1] if prog else None)
        print("thumb progress events:", len(thumb), thumb[-1] if thumb else None)

        # 文案与闯关页冗余
        pg.goto(f"{BASE}/word-test.html?stage=1", wait_until="networkidle")
        if pg.locator(".sheet-head").count():
            errs.append("word-test.html 仍存在 .sheet-head（启蒙段 / 认识 / 不认识）")
        body = pg.locator("body").inner_text()
        for bad in ("不会再按固定顺序", "不知道下一颗是谁", "不剧透"):
            if bad in body:
                errs.append(f"word-test.html 仍含历史解释文案: {bad}")

        # 目标弹窗文案
        pg.evaluate("openGoalModal()")
        gm = pg.locator("#gmBox").inner_text()
        for bad in ("不会再按固定顺序", "不知道下一颗是谁"):
            if bad in gm:
                errs.append(f"目标弹窗仍含历史解释: {bad}")
        print("goal modal:", gm.replace("\n", " | ")[:120])

        # 默认普通版
        pg.goto(f"{BASE}/card.html", wait_until="networkidle")
        src = pg.locator(".card-item img:not(.rarity-chip)").first.get_attribute("src")
        if "/thumbs/" not in src:
            errs.append(f"默认非普通版缩略图: {src}")
        print("card default src:", src)

        # 切换高清版
        pg.evaluate("localStorage.setItem('hz_img_quality','hd')")
        pg.reload(wait_until="networkidle")
        src = pg.locator(".card-item img:not(.rarity-chip)").first.get_attribute("src")
        if "/thumbs/" in src or not src.endswith(".webp"):
            errs.append(f"高清版未生效: {src}")
        print("card hd src:", src)

        # 设置页：默认普通版 + 高清版手动下载按钮
        pg.goto(f"{BASE}/settings.html", wait_until="networkidle")
        pg.evaluate("document.getElementById('mask').classList.remove('show')")
        init = pg.locator("#hdStatus").inner_text()
        if pg.locator("#hdBtn").inner_text() != "下载高清版" or "225 MB" not in init:
            errs.append(f"设置页高清默认状态异常: {init}")
        pg.click("#hdBtn")
        if pg.evaluate("localStorage.getItem('hz_hd_downloading')") != "1" or "停止下载" not in pg.locator("#hdBtn").inner_text():
            errs.append("设置页高清下载按钮未生效")
        pg.click("#hdBtn")
        if pg.evaluate("localStorage.getItem('hz_hd_downloading')") != "0":
            errs.append("设置页高清下载未停止")
        print("settings hd status:", pg.locator("#hdStatus").inner_text())

        # 听音检验：朗读「词语的某个字」（如「入口的入」），不再只读词语
        ctx2 = b.new_context(viewport={"width": 390, "height": 844}, service_workers="block")
        ctx2.add_init_script("""
          localStorage.setItem('hz_splash_seen','1');
          localStorage.setItem('hz_voice_enabled','1');
          localStorage.setItem('hz_current','测试娃');
          localStorage.setItem('hz_progress_测试娃', JSON.stringify([
            {c:'入',mark:'ok'},{c:'人',mark:'ok'},{c:'口',mark:'ok'},{c:'八',mark:'ok'}]));
          window.__spoken = [];
          Object.defineProperty(window,'speechSynthesis',{value:{
            cancel(){}, speak(u){ window.__spoken.push(u.text); if(u.onend) setTimeout(u.onend,10); },
            getVoices(){ return []; } }, configurable:true});
        """)
        q = ctx2.new_page()
        q.goto(f"{BASE}/quiz.html", wait_until="networkidle")
        q.wait_for_timeout(450)
        qs = q.evaluate("window.__quizState().questions.map(x => x.ch + ':' + x.word)")
        for i in range(len(qs)):
            q.evaluate(f"window.__quizState().idx={i}; window.__quizState().answered=false; replay();")
        spoken = q.evaluate("window.__spoken")
        expected = [w + '的' + c for c, w in (x.split(':') for x in qs)]
        if any(e not in spoken for e in expected):
            errs.append(f"听音检验朗读不是「词语的某个字」: {spoken} vs {expected}")
        if "提示：要找的是第" in q.locator("#listenSub").inner_text():
            errs.append("听音检验仍残留第几个字的位置提示")
        print("quiz spoken:", spoken)
        ctx2.close()

        if logs:
            errs.append(f"console errors: {logs[:3]}")
        ctx.close()
        b.close()
    if errs:
        print("FAIL:")
        for e in errs:
            print(" -", e)
        sys.exit(1)
    print("PASS: 核心秒开 / 缩略图后台预热 / 高清按需可切换 / UI 文案清理完成")


if __name__ == "__main__":
    main()
