/* ===== 星辰识字 · 星徽章体系公共数据（全端统一，38 枚） =====
   规则：NO.0 认字 1 个即得；NO.1~NO.4 每 100 字 1 枚；NO.5~NO.36 每 65 字 1 枚；
   NO.37 终极徽章需 2540 字（满配独特字数） */
window.MEDAL_TOTAL = 38;
window.MEDALS = [
  [0, '星火初燃', './medals/m00.webp', 1],
  [1, '启明星光', './medals/m01.webp', 100],
  [2, '初识星图', './medals/m02.webp', 200],
  [3, '观星学徒', './medals/m03.webp', 300],
  [4, '巡天行者', './medals/m04.webp', 400],
  [5, '星河先锋', './medals/m05.webp', 500],
  [6, '星河先锋II', './medals/m06.webp', 565],
  [7, '银河斥候', './medals/m07.webp', 630],
  [8, '银河斥候II', './medals/m08.webp', 695],
  [9, '星云猎手', './medals/m09.webp', 760],
  [10, '星云猎手II', './medals/m10.webp', 825],
  [11, '新晋领航', './medals/m11.webp', 890],
  [12, '新晋领航II', './medals/m12.webp', 955],
  [13, '新晋领航III', './medals/m13.webp', 1020],
  [14, '新晋领航IV', './medals/m14.webp', 1085],
  [15, '新晋领航V', './medals/m15.webp', 1150],
  [16, '新晋领航VI', './medals/m16.webp', 1215],
  [17, '深空进阶', './medals/m17.webp', 1280],
  [18, '深空进阶II', './medals/m18.webp', 1345],
  [19, '深空进阶III', './medals/m19.webp', 1410],
  [20, '深空进阶IV', './medals/m20.webp', 1475],
  [21, '深空进阶V', './medals/m21.webp', 1540],
  [22, '深空进阶VI', './medals/m22.webp', 1605],
  [23, '星域精英', './medals/m23.webp', 1670],
  [24, '星域精英II', './medals/m24.webp', 1735],
  [25, '星域精英III', './medals/m25.webp', 1800],
  [26, '星域精英IV', './medals/m26.webp', 1865],
  [27, '星域精英V', './medals/m27.webp', 1930],
  [28, '星域精英VI', './medals/m28.webp', 1995],
  [29, '宇宙传说', './medals/m29.webp', 2060],
  [30, '宇宙传说II', './medals/m30.webp', 2125],
  [31, '宇宙传说III', './medals/m31.webp', 2190],
  [32, '宇宙传说IV', './medals/m32.webp', 2255],
  [33, '宇宙传说V', './medals/m33.webp', 2320],
  [34, '宇宙传说VI', './medals/m34.webp', 2385],
  [35, '星海宗师', './medals/m35.webp', 2450],
  [36, '星海宗师II', './medals/m36.webp', 2515],
  [37, '星辰大海', './medals/m37.webp', 2536],
];

/* 已认字数 ok → 已获得星徽章列表（含 NO.0，按解锁顺序） */
window.MEDAL_GOT = function (ok) {
  var got = [];
  for (var i = 0; i < MEDALS.length; i++) {
    if (ok >= MEDALS[i][3]) got.push(MEDALS[i]);
  }
  return got;
};
