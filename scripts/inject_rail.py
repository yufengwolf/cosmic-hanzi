"""幂等给所有 HTML 页面注入 yufeng 共享侧栏宿主片段与顶栏槽位。"""
from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SNIPPET = """<!-- yufeng 共享侧栏：样式与脚本单一来源 https://yufeng-8x3.pages.dev -->
<link rel="stylesheet" href="./rail-host.css">
<link rel="preload" as="style" href="https://yufeng-8x3.pages.dev/rail.css" onload="this.onload=null;this.rel='stylesheet'">
<noscript><link rel="stylesheet" href="https://yufeng-8x3.pages.dev/rail.css"></noscript>
<script>
(function () {
  var s = document.createElement('script');
  s.src = 'https://yufeng-8x3.pages.dev/rail.js';
  s.setAttribute('data-current', 'cosmic-hanzi');
  s.async = true;
  document.head.appendChild(s);
})();
</script>
"""


def main():
    n = 0
    for p in sorted(ROOT.glob("*.html")):
        s = p.read_text(encoding="utf8")
        orig = s
        if "data-current', 'cosmic-hanzi'" not in s:
            assert "</head>" in s, p.name
            s = s.replace("</head>", SNIPPET + "</head>", 1)
        s = s.replace('class="topbar"', 'class="topbar home-actions"')
        if s != orig:
            p.write_text(s, encoding="utf8", newline="")
            n += 1
    print("updated pages:", n)


if __name__ == "__main__":
    main()
