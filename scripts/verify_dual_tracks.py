"""验证：启蒙 / 小学双入口独立解锁、字集不重叠，检验模式共享并汇聚两路解锁字。"""
from __future__ import annotations

import sys
from playwright.sync_api import sync_playwright

BASE = "http://127.0.0.1:6631"
USER = "双入口验证用户"


def seed(pg):
    pg.evaluate("""(u) => {
      localStorage.setItem('hz_current', u);
      localStorage.setItem('hz_voice_enabled', '0');
      ['hz_progress_', 'hz_tested_', 'hz_atlas_', 'hz_atlas_state_', 'hz_page_checked_', 'hz_quiz_correct_'].forEach(p => localStorage.removeItem(p + u));
    }""", USER)


def main():
    fails = []
    with sync_playwright() as p:
        b = p.chromium.launch(headless=True)
        pg = b.new_page(viewport={"width": 390, "height": 844})
        errs = []
        pg.on("pageerror", lambda e: errs.append(str(e)))

        # ===== 首页三入口 =====
        pg.goto(f"{BASE}/index.html", wait_until="domcontentloaded")
        seed(pg)
        pg.reload(wait_until="domcontentloaded")
        hrefs = pg.eval_on_selector_all(".modules .module", "els => els.map(e => e.getAttribute('href'))")
        if hrefs != ["level-map.html?track=qimeng", "level-map.html?track=xiaoxue", "quiz.html"]:
            fails.append(f"首页入口不是双闯关+共享检验: {hrefs}")
        else:
            print("OK  首页三入口:", hrefs)
        qimeng_prog = pg.locator("#mProg").inner_text()
        xiaoxue_prog = pg.locator("#xProg").inner_text()
        if qimeng_prog != "已认 0 / 1200 字" or xiaoxue_prog != "已认 0 / 1336 字":
            fails.append(f"首页赛道进度口径错误: {qimeng_prog} / {xiaoxue_prog}")
        else:
            print("OK  首页赛道进度:", qimeng_prog, "|", xiaoxue_prog)

        # ===== 字集不重叠且覆盖全量 =====
        sets = pg.evaluate("""() => {
          const q = GAME.trackInfo('qimeng'), x = GAME.trackInfo('xiaoxue');
          const qs = new Set(q.words), xs = new Set(x.words);
          let overlap = 0;
          qs.forEach(c => { if (xs.has(c)) overlap++; });
          return { qCount: q.words.length, xCount: x.words.length, qStages: q.count,
                   xStages: x.count, overlap, total: WORD_BANK.all.length };
        }""")
        if (sets["qCount"] != 1200 or sets["xCount"] != 1336 or sets["qStages"] != 40
                or sets["xStages"] != 27 or sets["overlap"] != 0
                or sets["qCount"] + sets["xCount"] != sets["total"]):
            fails.append(f"双赛道字集/关数不达标: {sets}")
        else:
            print("OK  双赛道字集不重叠且覆盖全量:", sets)

        # ===== 启蒙 / 小学关卡地图独立解锁 =====
        for track, exp in [("qimeng", (40, ["启蒙段", "巩固段"])), ("xiaoxue", (27, ["小学段"]))]:
            pg.goto(f"{BASE}/level-map.html?track={track}", wait_until="domcontentloaded")
            n = pg.locator(".stage-btn").count()
            heads = pg.eval_on_selector_all(".phase-head .ph-n", "els => els.map(e => e.textContent)")
            first = pg.locator('.stage-btn[data-stage="1"]').get_attribute("class")
            second = pg.locator('.stage-btn[data-stage="2"]').get_attribute("class")
            if n != exp[0] or heads != exp[1] or "sb-current" not in first or "sb-lock" not in second:
                fails.append(f"{track} 关卡地图异常: n={n} heads={heads} first={first} second={second}")
            else:
                print(f"OK  {track} 关卡地图: {n} 关 / {heads} / 第1关可玩第2关锁")

        # ===== 认字页参数换算 =====
        pg.goto(f"{BASE}/word-test.html?track=qimeng&stage=1", wait_until="domcontentloaded")
        qt = pg.locator("#pageTitle").inner_text()
        qtotal = pg.locator("#totalLabel").inner_text()
        pg.goto(f"{BASE}/word-test.html?track=xiaoxue&stage=1", wait_until="domcontentloaded")
        xt = pg.locator("#pageTitle").inner_text()
        xtotal = pg.locator("#totalLabel").inner_text()
        if "启蒙闯关 · 第1关" not in qt or qtotal != "/ 30" or "小学闯关 · 第1关" not in xt or xtotal != "/ 50":
            fails.append(f"认字页赛道换算异常: {qt} {qtotal} | {xt} {xtotal}")
        else:
            print("OK  认字页赛道换算:", qt, qtotal, "|", xt, xtotal)
        q_ps = pg.evaluate("() => GAME.stageInfo(1).pageSize")
        x_ps = pg.evaluate("() => GAME.stageInfo(41).pageSize")
        x_cells = pg.locator("#grid .cell").count()
        if q_ps != 6 or x_ps != 8 or x_cells != 8:
            fails.append(f"页大小异常: 启蒙={q_ps} 小学={x_ps} 小学格子={x_cells}")
        else:
            print("OK  小学页 8 字一小关（启蒙 6 字/页）")

        # ===== 真实完成启蒙第 1 页听声验收 =====
        pg.goto(f"{BASE}/word-test.html?track=qimeng&stage=1", wait_until="domcontentloaded")
        for _ in range(6):
            if pg.locator("#celeModal.show").count():
                pg.click("#celeModal .cele-btn")
                pg.wait_for_timeout(120)
            ch = pg.evaluate("""() => { const c = document.querySelector('.cell.current'); return c ? c.getAttribute('data-char') : null; }""")
            if not ch:
                break
            pg.click(f'.cell[data-char="{ch}"]')
            pg.wait_for_timeout(60)
            if pg.locator("#pcVeil.show").count():
                break
        if not pg.locator("#pcVeil.show").count():
            fails.append("启蒙第 1 页未触发页末听声验收")
        else:
            q1 = pg.evaluate("() => { const s = window.__pageCheckState(); return { chars: s.chars.slice(), len: s.queue.length, target: s.queue[s.idx] }; }")
            for _ in range(q1["len"]):
                st = pg.evaluate("() => { const s = window.__pageCheckState(); return s ? s.queue[s.idx] : null; }")
                if not st:
                    break
                pg.click(f'#pcOpts .pc-opt[data-c="{st}"]')
                pg.wait_for_timeout(1050)
            pg.wait_for_timeout(900)
            got = pg.evaluate("(u) => (JSON.parse(localStorage.getItem('hz_atlas_' + u) || '[]')).length", USER)
            if got != 1:
                fails.append(f"启蒙第 1 页全对未发卡: {got}")
            else:
                print("OK  启蒙第 1 页全对发 1 张天体卡")
            if pg.locator(".cr-veil.show").count():
                pg.click("#crOk")
                pg.wait_for_timeout(250)

        # ===== 启蒙第 1 关通关后第 2 关解锁；小学仍停在第 1 关 =====
        pg.goto(f"{BASE}/level-map.html?track=qimeng", wait_until="domcontentloaded")
        q2before = pg.locator('.stage-btn[data-stage="2"]').get_attribute("class")
        pg.evaluate("""(args) => {
          const arr = JSON.parse(localStorage.getItem('hz_progress_' + args.u) || '[]');
          args.words.forEach(c => { if (!arr.some(x => x.c === c)) arr.push({ c: c, mark: 'ok', level: 'all', p: '' }); });
          localStorage.setItem('hz_progress_' + args.u, JSON.stringify(arr));
        }""", {"u": USER, "words": pg.evaluate("() => GAME.stageInfo(1).words")})
        pg.reload(wait_until="domcontentloaded")
        q1map = pg.locator('.stage-btn[data-stage="1"]').get_attribute("class")
        q2after = pg.locator('.stage-btn[data-stage="2"]').get_attribute("class")
        pg.goto(f"{BASE}/level-map.html?track=xiaoxue", wait_until="domcontentloaded")
        x1 = pg.locator('.stage-btn[data-stage="1"]').get_attribute("class")
        x2 = pg.locator('.stage-btn[data-stage="2"]').get_attribute("class")
        if ("sb-done" not in q1map or "sb-lock" not in q2before or "sb-current" not in q2after
                or "sb-current" not in x1 or "sb-lock" not in x2):
            fails.append(f"双赛道独立解锁异常: q1={q1map} q2before={q2before} q2after={q2after} x1={x1} x2={x2}")
        else:
            print("OK  启蒙通关后第 2 关解锁，小学仍停第 1 关（互不串扰）")

        # ===== 检验模式汇聚启蒙已解锁字 =====
        pg.goto(f"{BASE}/quiz.html", wait_until="domcontentloaded")
        q_learned = pg.evaluate("() => (window.__quizState() ? window.__quizState().learned : [])")
        if not q_learned or not set(q1["chars"]).issubset(set(q_learned)):
            fails.append(f"检验池未汇聚启蒙解锁字: {q_learned} vs {q1['chars']}")
        else:
            print("OK  检验池汇聚启蒙解锁字:", len(q_learned), "字")

        # ===== 小学解锁字也进入共享检验池 =====
        x_words = pg.evaluate("""() => {
          const ws = [];
          for (let s = 41; s <= 41; s++) ws.push(...GAME.stageInfo(s).words);
          return ws.slice(0, 16);
        }""")
        pg.evaluate("""(args) => {
          const arr = JSON.parse(localStorage.getItem('hz_progress_' + args.u) || '[]');
          args.words.forEach(c => { if (!arr.some(x => x.c === c)) arr.push({ c: c, mark: 'ok', level: 'all', p: '' }); });
          localStorage.setItem('hz_progress_' + args.u, JSON.stringify(arr));
        }""", {"u": USER, "words": x_words})
        pg.reload(wait_until="domcontentloaded")
        both = pg.evaluate("() => (window.__quizState() ? window.__quizState().learned : [])")
        if not set(x_words).issubset(set(both)) or not set(q1["chars"]).issubset(set(both)):
            fails.append(f"检验池未汇聚两路解锁字: {both[:20]} ...")
        else:
            print("OK  检验池共享两路解锁字:", len(both), "字")

        if errs:
            fails.append("pageerror: " + "; ".join(errs))
        b.close()

    if fails:
        print("\n".join("FAIL " + x for x in fails))
        sys.exit(1)
    print("PASS: 双入口独立解锁 + 检验共享验证通过")


if __name__ == "__main__":
    main()
