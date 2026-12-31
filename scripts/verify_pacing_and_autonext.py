"""验证：听音检验答对自动下一题（答错手动），以及两种模式 8 单位掉 1 张天体卡。"""
from __future__ import annotations

import sys
from playwright.sync_api import sync_playwright

BASE = "http://127.0.0.1:6631"
USER = "节奏验证用户"


def seed(pg):
    pg.evaluate("""(u) => {
      localStorage.setItem('hz_current', u);
      localStorage.setItem('hz_voice_enabled', '0');
      localStorage.removeItem('hz_atlas_' + u);
      localStorage.removeItem('hz_atlas_state_' + u);
      localStorage.removeItem('hz_tested_' + u);
      localStorage.removeItem('hz_quiz_correct_' + u);
      localStorage.removeItem('hz_progress_' + u);
      localStorage.setItem('hz_progress_' + u, JSON.stringify(
        (window.WORD_BANK && WORD_BANK.all || []).slice(0, 60).map(x => ({c:x.c, mark:'ok', level:'all', p:''}))
      ));
    }""", USER)


def main():
    fails = []
    with sync_playwright() as p:
        b = p.chromium.launch(headless=True)
        pg = b.new_page(viewport={"width": 390, "height": 844})
        errs = []
        pg.on("pageerror", lambda e: errs.append(str(e)))

        # ===== 听音检验 =====
        pg.goto(f"{BASE}/quiz.html", wait_until="domcontentloaded")
        seed(pg)
        pg.reload(wait_until="domcontentloaded")

        def cur():
            return pg.evaluate("""() => ({
              idx: window.__quizState().idx,
              ch: window.__quizState().questions[window.__quizState().idx].ch,
              right: window.__quizState().right,
              wrong: window.__quizState().wrong,
              cards: window.__quizState().newCards,
              fb: document.getElementById('feedback').textContent,
              hasNextBtn: !!document.querySelector('#feedback .fb-next')
            })""")

        def pick(choice):
            pg.click(f'.choice[data-c="{choice}"]')

        # 1) 答对 → 无「下一题」按钮，约 0.9s 后自动进入下一题
        q0 = cur()
        pick(q0["ch"])
        after_ok = cur()
        if after_ok["hasNextBtn"]:
            fails.append("答对后仍显示「下一题」按钮")
        pg.wait_for_timeout(1300)
        q1 = cur()
        if q1["idx"] != q0["idx"] + 1:
            fails.append(f"答对未自动下一题: {q0['idx']} -> {q1['idx']}")
        else:
            print(f"OK  答对自动下一题: {q0['idx']} -> {q1['idx']}")

        # 2) 答错 → 显示「下一题」按钮，且等待后不自动跳
        wrong_choice = pg.evaluate("""() => {
          const q = window.__quizState().questions[window.__quizState().idx];
          return [...document.querySelectorAll('.choice')].map(x => x.getAttribute('data-c')).find(c => c !== q.ch);
        }""")
        pick(wrong_choice)
        after_bad = cur()
        if not after_bad["hasNextBtn"]:
            fails.append("答错后缺少「下一题」按钮")
        pg.wait_for_timeout(1300)
        if cur()["idx"] != after_bad["idx"]:
            fails.append("答错后竟自动跳题")
        else:
            print("OK  答错停留并保留「下一题」按钮")
        pg.click("#feedback .fb-next")
        pg.wait_for_timeout(100)
        if cur()["idx"] != after_bad["idx"] + 1:
            fails.append("答错点「下一题」未前进")

        # 3) 累计答对 8 题掉 1 张卡，卡窗关闭后自动跳下一题
        got_before = pg.evaluate("(u) => (JSON.parse(localStorage.getItem('hz_atlas_' + u) || '[]')).length", USER)
        for step in range(8):
            q = cur()
            pick(q["ch"])
            if pg.locator(".cr-veil.show").count():
                break
            pg.wait_for_timeout(1050)
        got_after = pg.evaluate("(u) => (JSON.parse(localStorage.getItem('hz_atlas_' + u) || '[]')).length", USER)
        if got_after != got_before + 1:
            fails.append(f"听音检验答对 8 题未掉 1 卡: {got_before} -> {got_after}")
        else:
            print("OK  听音检验每答对 8 题掉 1 张卡")
        if pg.locator(".cr-veil.show").count():
            idx_before_close = cur()["idx"]
            pg.click("#crOk")
            pg.wait_for_timeout(600)
            if cur()["idx"] == idx_before_close:
                fails.append("卡窗关闭后未自动下一题")
            else:
                print("OK  卡窗关闭后自动下一题")

        # ===== 星辰闯关：激励条口径（页末验收细节见 verify_page_check.py） =====
        pg.goto(f"{BASE}/word-test.html?stage=1", wait_until="domcontentloaded")
        pg.evaluate("""(u) => {
          localStorage.setItem('hz_current', u);
                  localStorage.setItem('hz_voice_enabled', '0');
          ['hz_progress_', 'hz_tested_', 'hz_atlas_', 'hz_atlas_state_', 'hz_page_checked_'].forEach(p => localStorage.removeItem(p + u));
        }""", USER)
        pg.reload(wait_until="domcontentloaded")
        remain = pg.locator("#goalRemain").inner_text()
        if "本页全对得" not in remain:
            fails.append(f"激励条未显示页末验收口径: {remain}")
        else:
            print(f"OK  闯关激励条: {remain}")

        if errs:
            fails.append("pageerror: " + "; ".join(errs))
        b.close()

    if fails:
        print("\n".join("FAIL " + x for x in fails))
        sys.exit(1)
    print("PASS: 自动下一题与 8 单位掉落节奏验证通过")


if __name__ == "__main__":
    main()
