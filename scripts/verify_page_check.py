"""单页试点验证：一页学完 → 页末听声小测 → 全对发 1 卡 → 自动翻页；答错可订正重测。"""
from __future__ import annotations

import sys
from playwright.sync_api import sync_playwright

BASE = "http://127.0.0.1:6631"
USER = "页末验收用户"


def seed(pg):
    pg.evaluate("""(u) => {
      localStorage.setItem('hz_current', u);
      localStorage.setItem('hz_voice_enabled', '0');
      ['hz_progress_', 'hz_tested_', 'hz_atlas_', 'hz_atlas_state_', 'hz_page_checked_'].forEach(p => localStorage.removeItem(p + u));
    }""", USER)


def main():
    fails = []
    with sync_playwright() as p:
        b = p.chromium.launch(headless=True)
        pg = b.new_page(viewport={"width": 390, "height": 844})
        errs = []
        pg.on("pageerror", lambda e: errs.append(str(e)))
        pg.goto(f"{BASE}/word-test.html?track=qimeng&stage=1", wait_until="domcontentloaded")
        seed(pg)
        pg.reload(wait_until="domcontentloaded")

        def dismiss_modals():
            if pg.locator("#celeModal.show").count():
                pg.click("#celeModal .cele-btn")
                pg.wait_for_timeout(120)

        def finish_page_chars():
            dismiss_modals()
            while True:
                dismiss_modals()
                ch = pg.evaluate("""() => {
                  const c = document.querySelector('.cell.current');
                  return c ? c.getAttribute('data-char') : null;
                }""")
                if not ch:
                    break
                pg.click(f'.cell[data-char="{ch}"]')
                pg.wait_for_timeout(60)
                if pg.locator("#pcVeil.show").count():
                    return True
            return False

        def pc_state():
            return pg.evaluate("""() => {
              const s = window.__pageCheckState();
              return s ? { idx: s.idx, target: s.queue[s.idx], round: s.round,
                           queueLen: s.queue.length, retry: s.retry.slice(), answered: s.answered } : null;
            }""")

        def pc_pick(wrong=False):
            st = pc_state()
            if not st:
                return None
            opts = pg.locator("#pcOpts .pc-opt")
            target = st["target"]
            choice = target
            if wrong:
                for i in range(opts.count()):
                    c = opts.nth(i).get_attribute("data-c")
                    if c != target:
                        choice = c
                        break
            pg.click(f'#pcOpts .pc-opt[data-c="{choice}"]')
            pg.wait_for_timeout(1800 if wrong else 1100)
            return target

        # ===== 第 1 页：全对 =====
        if not finish_page_chars():
            fails.append("认完第 1 页未触发页末听声小测")
        else:
            st0 = pc_state()
            print("OK  第 1 页触发听声小测:", st0["queueLen"], "字")
            if st0["queueLen"] != 6:
                fails.append(f"第 1 页字数应为 6，实际 {st0['queueLen']}")
            for _ in range(st0["queueLen"]):
                pc_pick()
            pg.wait_for_timeout(1100)
            got1 = pg.evaluate("(u) => (JSON.parse(localStorage.getItem('hz_atlas_' + u) || '[]')).length", USER)
            checked1 = pg.evaluate("(u) => (JSON.parse(localStorage.getItem('hz_page_checked_' + u) || '[]')).length", USER)
            if got1 != 1 or checked1 != 1:
                fails.append(f"第 1 页全对未发 1 卡: got={got1}, checked={checked1}")
            else:
                print("OK  第 1 页全对发 1 张卡")
            if pg.locator(".cr-veil.show").count():
                pg.click("#crOk")
                pg.wait_for_timeout(300)
            pbar = pg.locator("#pbarTxt").inner_text()
            if not pbar.startswith("2/"):
                fails.append(f"发卡后未自动翻到第 2 页: {pbar}")
            else:
                print("OK  发卡后自动翻到第 2 页:", pbar)

        # ===== 第 2 页：故意答错 1 题 → 订正重测 → 全对发卡 =====
        if not finish_page_chars():
            fails.append("认完第 2 页未触发页末听声小测")
        else:
            wrong_target = pc_pick(wrong=True)
            st_mid = pc_state()
            for _ in range(max(0, st_mid["queueLen"] - st_mid["idx"])):
                pc_pick()
            pg.wait_for_function("() => { const s = window.__pageCheckState(); return !s || s.round === 2; }", timeout=10000)
            st_after = pc_state()
            checked_after = pc_state()
            if not checked_after or checked_after["round"] != 2 or checked_after["target"] != wrong_target or checked_after["queueLen"] != 1:
                fails.append(f"答错未进入重测轮: {checked_after}")
            else:
                print("OK  答错进入订正重测轮:", checked_after["target"])
            prog = pg.evaluate("(u) => JSON.parse(localStorage.getItem('hz_progress_' + u) || '[]').filter(x => x.c === '%s' && x.mark === 'no').length" % wrong_target, USER)
            if prog < 1:
                fails.append(f"错字 {wrong_target} 未写入错字本")
            for _ in range(st_after["queueLen"] if st_after else 1):
                pc_pick()
            pg.wait_for_timeout(1100)
            got2 = pg.evaluate("(u) => (JSON.parse(localStorage.getItem('hz_atlas_' + u) || '[]')).length", USER)
            checked2 = pg.evaluate("(u) => (JSON.parse(localStorage.getItem('hz_page_checked_' + u) || '[]')).length", USER)
            if got2 != 2 or checked2 != 2:
                fails.append(f"重测全对未发第 2 张卡: got={got2}, checked={checked2}")
            else:
                print("OK  订正全对后发第 2 张卡")
            if pg.locator(".cr-veil.show").count():
                pg.click("#crOk")
                pg.wait_for_timeout(300)

        if errs:
            fails.append("pageerror: " + "; ".join(errs))
        b.close()

    if fails:
        print("\n".join("FAIL " + x for x in fails))
        sys.exit(1)
    print("PASS: 单页试点验证通过")


if __name__ == "__main__":
    main()
