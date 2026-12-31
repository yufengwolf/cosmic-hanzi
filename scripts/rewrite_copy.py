"""把原「汉字保卫战 · 十二生肖」全站文案、图片路径与深绿配色重置为「星辰识字 · 宇宙天体」。

幂等：可重复运行。仅替换可见文案与资源路径，不动存档键、CSS 类名与 JS 字段名。
"""
from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

COPY = [
    ("汉字保卫战", "星辰识字"),
    ("十二生肖英雄", "十二类天体"),
    ("我的生肖英雄卡", "我的天体图鉴"),
    ("我的生肖英雄", "我的天体图鉴"),
    ("生肖英雄卡", "天体图鉴卡"),
    ("生肖形态卡", "天体图鉴卡"),
    ("生肖英雄", "天体"),
    ("十二生肖", "十二类天体"),
    ("生肖", "天体"),
    ("（基础 + 五行）", "（按体积降序）"),
    ("12 天体 × 6 形态", "12 类天体 × 6 个"),
    ("12 生肖 × 6 形态", "12 类天体 × 6 个"),
    ("全部五行形态", "全部 72 张天体图鉴"),
    ("72 种形态", "72 张天体图鉴"),
    ("形态卡", "天体卡"),
    ("五行形态", "体积形态"),
    ("识字萌芽", "星火初燃"),
    ("识字王者", "星辰大海"),
    ("即将进入战场！", "即将启程星际识字之旅！"),
    ("正在集结十二类天体…", "正在点亮十二类天体图鉴…"),
    ("光之守卫者", "星轨守护者"),
    ("守卫者", "星轨守护者"),
    ("幼小衔接 · 小学进阶 <em>双段识字闯关</em>", "幼小衔接 · 小学进阶 <em>星际识字之旅</em>"),
    ("首次加载约 27.5MB", "首次加载约 28MB"),
    ("查看我的天体英雄", "查看我的天体图鉴"),
    ("查看我的天体卡", "查看我的天体图鉴"),
    ("奖励天体卡", "天体图鉴卡"),
    ("天体英雄卡", "天体图鉴卡"),
    ("通关领卡片 · 敬请期待", "累计测试 30 字解锁第一张"),
]

COLOR = {
    "#0c2a1e": "#080c20",
    "#123a2e": "#1b2352",
    "#1a2f2a": "#141a3a",
}

PATHS = [
    ("heroes/zodiac-data.js", "cosmos/cosmic-data.js"),
    ("heroes/forms/tiger/tiger_metal.webp", "cosmos/forms/galaxy/galaxy_r2.webp"),
    ("heroes/forms/_thumbs/_base_tiger.webp", "cosmos/forms/_thumbs/base_structure.webp"),
    ("heroes/forms/_thumbs/_base_rabbit.webp", "cosmos/forms/_thumbs/base_galaxy.webp"),
    ("heroes/", "cosmos/"),
    ('alt="寅虎·赤啸"', 'alt="可观测宇宙"'),
    ('alt="卯兔·月刃"', 'alt="仙女座星系"'),
]


def apply_once(text: str) -> str:
    for a, b in COPY:
        text = text.replace(a, b)
    for a, b in PATHS:
        text = text.replace(a, b)
    for a, b in COLOR.items():
        text = text.replace(a, b)
    return text


def main():
    files = sorted(list(ROOT.glob("*.html")) + list(ROOT.glob("*.js")))
    for p in files:
        if p.name in ("word-bank.js", "hero-cards.js", "medal-data.js", "cosmic-data.js", "sw.js"):
            continue
        old = p.read_text(encoding="utf8")
        new = apply_once(old)
        if new != old:
            p.write_text(new, encoding="utf8")
            print("rewrite", p.name)

    # card.html：卡片标签、弹层字段、星野笔记外链
    p = ROOT / "card.html"
    s = p.read_text(encoding="utf8")
    s = s.replace("c.beast + '-' + c.elShort + '形态'", "c.heroName + ' · ' + c.elShort")
    s = s.replace("c.beast + '-' + c.elShort + '形态 · ' + c.role", "c.heroName + ' · ' + c.elShort + ' · ' + c.role")
    s = s.replace("'<div class=\"ci-row\"><b>英雄</b><span>'", "'<div class=\"ci-row\"><b>天体类型</b><span>'")
    s = s.replace("'<div class=\"ci-row\"><b>座右铭</b><span>'", "'<div class=\"ci-row\"><b>一句话简介</b><span>'")
    s = s.replace("'<div class=\"ci-row\"><b>场景</b><span>' + (c.scene || '—') + '</div>'",
                  "'<div class=\"ci-row\"><b>直径</b><span>' + (c.scene || '—') + '</span></div>'\n"
                  "        + '<div class=\"ci-row\"><b>星野笔记</b><span><a href=\"' + (c.astroUrl || 'https://astro-blog-eqt.pages.dev/') + '\" target=\"_blank\" rel=\"noopener\">查看详细数据 ↗</a></span></div>'")
    p.write_text(s, encoding="utf8")

    # profile.html / word-test.html：发卡文案带天体名
    for fn in ("profile.html", "word-test.html"):
        p = ROOT / fn
        s = p.read_text(encoding="utf8")
        s = s.replace("cardObj.beast + '-' + cardObj.elShort + '形态'", "cardObj.heroName + ' · ' + cardObj.name")
        s = s.replace("c.beast + '-' + c.elShort + '形态'", "c.heroName + ' · ' + c.name")
        p.write_text(s, encoding="utf8")

    # index.html：页脚增加星野笔记打通入口
    p = ROOT / "index.html"
    s = p.read_text(encoding="utf8")
    s = s.replace("免费试用 <span class=\"dot\">·</span> 家长可陪同测评 <span class=\"dot\">·</span> 多孩档案",
                  "免费试用 <span class=\"dot\">·</span> 家长可陪同测评 <span class=\"dot\">·</span> "
                  "<a href=\"https://astro-blog-eqt.pages.dev/\" target=\"_blank\" rel=\"noopener\" style=\"color:inherit\">天体数据 · 星野笔记 ↗</a>")
    p.write_text(s, encoding="utf8")

    # usage.html：规则文案
    p = ROOT / "usage.html"
    s = p.read_text(encoding="utf8")
    s = s.replace("12 类天体 × 6 形态（按体积降序）", "12 类天体 × 6 个（按体积降序，类型间也按体积降序）")
    s = s.replace("每累计测试 30 个不同字解锁下一张", "每累计测试 30 个不同字解锁下一张")
    p.write_text(s, encoding="utf8")

    # manifest.webmanifest
    mf = {
        "name": "星辰识字 · 天体图鉴", "short_name": "星辰识字",
        "description": "以宇宙天体为主题的儿童识字闯关工具，数据源自星野笔记",
        "start_url": "./", "scope": "./", "display": "standalone",
        "background_color": "#080c20", "theme_color": "#080c20",
        "icons": [
            {"src": "icons/icon-192.png", "sizes": "192x192", "type": "image/png"},
            {"src": "icons/icon-512.png", "sizes": "512x512", "type": "image/png"},
        ],
    }
    (ROOT / "manifest.webmanifest").write_text(json.dumps(mf, ensure_ascii=False, indent=2) + "\n", encoding="utf8")
    print("done")


if __name__ == "__main__":
    main()
