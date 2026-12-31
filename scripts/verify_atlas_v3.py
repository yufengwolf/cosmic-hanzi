"""浏览器端验证天体图鉴 v4：1200 卡、12 大类、稀有度排序、折叠/模糊查找、随机抽卡、双视口 0 错误。"""
from __future__ import annotations

import csv
import json
import sys
from collections import Counter
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
TOTAL = sum(1 for _ in csv.DictReader((ROOT / "scripts/atlas-roster.csv").open(encoding="utf-8-sig")))
BASE = "http://127.0.0.1:6631"
VIEWPORTS = [(390, 844), (820, 1180)]
PAGES = ["index.html", "card.html", "word-test.html", "quiz.html",
         "profile.html", "graduate.html", "usage.html", "settings.html"]


def main():
    shots = "--shots" in sys.argv
    errs = []
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        for w, h in VIEWPORTS:
            ctx = browser.new_context(viewport={"width": w, "height": h}, service_workers="block")
            page = ctx.new_page()
            console_errs = []
            page.on("console", lambda m: console_errs.append(m.text) if m.type == "error" else None)
            page.on("pageerror", lambda e: console_errs.append(str(e)))
            for path in PAGES:
                console_errs.clear()
                page.goto(f"{BASE}/{path}", wait_until="networkidle")
                page.wait_for_timeout(150)
                overflow = page.evaluate("document.documentElement.scrollWidth - document.documentElement.clientWidth")
                if overflow > 2:
                    errs.append(f"{w}x{h} {path}: 横向溢出 {overflow}px")
                if console_errs:
                    errs.append(f"{w}x{h} {path}: console error {console_errs[:3]}")
                if path == "card.html":
                    n = page.locator(".card-item").count()
                    sec = page.locator(".hero-sec").count()
                    if n < TOTAL or sec != 12:
                        errs.append(f"{w}x{h} card.html: 卡片 {n} / 分区 {sec}")
                    info = page.evaluate("""() => {
                      const order = {common:0, rare:1, epic:2, legendary:3};
                      const domCats = Array.from(document.querySelectorAll('.hero-sec')).map(e => e.dataset.cat);
                      const cats = ATLAS.categories.map(c => c.id);
                      const out = {};
                      for (const c of cats) {
                        const arr = ATLAS.cards.filter(x => x.category === c)
                          .sort((a,b) => (order[a.rarity]-order[b.rarity]) || (b.diameterKm||0)-(a.diameterKm||0)
                            || a.name.localeCompare(b.name,'zh'));
                        const sec = document.querySelector(`.hero-sec[data-cat="${c}"]`);
                        const dom = sec ? sec.querySelectorAll('.card-item .c-nm') : [];
                        out[c] = {
                          count: arr.length,
                          sorted: dom.length === arr.length && Array.from(dom).every((el,i) => el.textContent === arr[i].name),
                          kg: arr.every(x => !x.massText || x.massText === '暂无可靠质量' || x.massText.includes('kg'))
                        };
                      }
                      const rarOrder = domCats.map(c => order[(ATLAS.categories.find(x=>x.id===c)||{}).rarity]);
                      return {out, domCats, rarOrder, dataCats: cats,
                              moonNames: ATLAS.cards.filter(x => x.category==='moon').map(x=>x.name)};
                    }""")
                    if info["domCats"] != info["dataCats"]:
                        errs.append(f"{w}x{h} card.html: 类别顺序与数据不一致")
                    if info["rarOrder"] != sorted(info["rarOrder"]):
                        errs.append(f"{w}x{h} card.html: 类别未按普通→稀有→史诗→传说排列")
                    for c, d in info["out"].items():
                        if not (d["sorted"] and d["kg"]):
                            errs.append(f"{w}x{h} card.html {c}: 排序/质量异常 {d}")
                    # 折叠 / 模糊查找 / 稀有度筛选
                    page.click('.hero-sec[data-cat="planet"] .hero-head')
                    if page.locator('.hero-sec[data-cat="planet"] .card-item:visible').count() != 0:
                        errs.append(f"{w}x{h} card.html: 点击类别标题未折叠")
                    page.click('.hero-sec[data-cat="planet"] .hero-head')
                    page.fill("#searchInput", "halley")
                    if page.locator(".c-nm").all_inner_texts() != ["哈雷彗星"]:
                        errs.append(f"{w}x{h} card.html: 英文模糊查找异常 {page.locator('.c-nm').all_inner_texts()[:5]}")
                    page.fill("#searchInput", "冥王星")
                    if "冥王星" not in page.locator(".c-nm").all_inner_texts():
                        errs.append(f"{w}x{h} card.html: 中文查找异常")
                    page.click("#searchClear")
                    page.click('.rarity-pill[data-rar="legendary"]')
                    if page.locator(".card-item").count() != 38:
                        errs.append(f"{w}x{h} card.html: 传说筛选数量异常 {page.locator('.card-item').count()}")
                    page.click('.rarity-pill[data-rar="all"]')
                    import re as _re
                    if any(_re.fullmatch(r"[火木土天海冥阋]卫[一二三四五六七八九十]+", x)
                           or not _re.search(r"[\u4e00-\u9fff]", x)
                           for x in info["moonNames"]):
                        errs.append(f"{w}x{h} card.html: 卫星缺中文专名")
                    if w == 390:
                        shots and page.screenshot(path=str(ROOT / "_v3_card_mobile.png"), full_page=False)
                elif path == "word-test.html" and w == 390:
                    src = page.locator("#goalThumb").get_attribute("src")
                    if src != "assets/mystery-card.svg":
                        errs.append(f"word-test.html goalThumb 非神秘卡背: {src}")
                    shots and page.screenshot(path=str(ROOT / "_v3_wordtest_mobile.png"), full_page=False)
                elif path == "index.html" and w == 390:
                    tot = page.locator("#cardCnt ~ .of").inner_text()
                    if f"/{TOTAL}" not in tot:
                        errs.append(f"index.html 总数非 {TOTAL}: {tot}")
                    shots and page.screenshot(path=str(ROOT / "_v3_home_mobile.png"), full_page=False)
                elif path == "quiz.html" and w == 390:
                    badge = page.locator("#extraBadge").inner_text()
                    if f"0/{TOTAL}" not in badge:
                        errs.append(f"quiz.html 徽标异常: {badge}")

            # 抽卡引擎蒙特卡洛（浏览器内，基于真实 ATLAS.cards）
            page.goto(f"{BASE}/card.html", wait_until="networkidle")
            dist = page.evaluate("""() => {
              const all = ATLAS.cards.map(c => c.id);
              const rng = (() => { let s = 12345; return () => (s = (s*1103515245+12345) & 0x7fffffff) / 0x7fffffff; })();
              const sample = (n) => {
                const got = all.slice(0, n);
                const st = {}; const cnt = {};
                for (let i=0;i<2000;i++) { const c = ATLAS_ENGINE.rollCard(got, rng, st); if (c) cnt[c.rarity]=(cnt[c.rarity]||0)+1; }
                return cnt;
              };
              return {n0: sample(0), n50: sample(50), n150: sample(150), full: ATLAS_ENGINE.rollCard(all, rng, {})};
            }""")
            if dist["full"] is not None:
                errs.append("抽卡引擎全收集后仍返回卡片")
            ctx.close()
        browser.close()
    print("抽卡分布:", json.dumps(dist, ensure_ascii=False))
    if errs:
        print("FAIL:")
        for e in errs:
            print(" -", e)
        sys.exit(1)
    print(f"PASS: {TOTAL} 卡 / 12 大类 / 稀有度排序 / 折叠与模糊查找 / kg 质量 / 卫星专名 / 神秘卡背 / 双视口 0 错误 0 溢出")


if __name__ == "__main__":
    main()
