/* ===== 天体图鉴 v3 · 四档稀有度加权随机抽卡引擎 =====
   纯函数，可独立用 Node 做蒙特卡洛验证；档内等概率，空档权重按比例重分配。 */
(function (root) {
  var TIERS = ['common', 'rare', 'epic', 'legendary'];
  // 按已收集数 N 分段的档位权重（%）
  var CURVE = [
    { max: 19,  w: [90, 8, 1.5, 0.5] },
    { max: 49,  w: [72, 22, 5, 1] },
    { max: 89,  w: [46, 40, 10, 4] },
    { max: 129, w: [28, 46, 17, 9] },
    { max: 1e9, w: [18, 48, 21, 13] }
  ];
  var CAT_RARITY = {
    moon: 'common', planet: 'common', dwarf_planet: 'common', asteroid: 'common',
    star: 'rare', comet: 'rare', multiple_star: 'rare', cluster: 'rare', nebula: 'rare',
    galaxy: 'epic', black_hole: 'legendary', structure: 'legendary'
  };

  function rarityOf(cat) { return CAT_RARITY[cat] || 'common'; }

  function tierWeights(n, streakCommon, streakNoHigh) {
    var base = CURVE[CURVE.length - 1].w;
    for (var i = 0; i < CURVE.length; i++) {
      if (n <= CURVE[i].max) { base = CURVE[i].w; break; }
    }
    var w = base.slice();
    if ((streakCommon || 0) >= 6) {
      w[1] *= 2; w[2] *= 2; w[3] *= 2;
    }
    if ((streakNoHigh || 0) >= 12) {
      w[2] *= 1.5; w[3] *= 1.5;
    }
    return w;
  }

  function groups(cards, gotIds) {
    var got = {};
    for (var i = 0; i < gotIds.length; i++) got[gotIds[i]] = 1;
    var g = { common: [], rare: [], epic: [], legendary: [] };
    for (var j = 0; j < cards.length; j++) {
      if (!got[cards[j].id]) g[cards[j].rarity || rarityOf(cards[j].category)].push(cards[j]);
    }
    return g;
  }

  /** 返回下一张卡对象；全收集返回 null。rng 默认 Math.random，可注入做确定性验证 */
  function rollCard(gotIds, rng, state) {
    var cards = (root.ATLAS && root.ATLAS.cards) || [];
    var g = groups(cards, gotIds || []);
    var available = TIERS.filter(function (t) { return g[t].length > 0; });
    if (!available.length) return null;
    rng = rng || Math.random;
    state = state || {};
    var w = tierWeights((gotIds || []).length, state.streakCommon, state.streakNoHigh);
    var total = 0, i;
    for (i = 0; i < available.length; i++) total += w[TIERS.indexOf(available[i])];
    var r = rng() * total, pick = available[available.length - 1];
    for (i = 0; i < available.length; i++) {
      var t = available[i];
      r -= w[TIERS.indexOf(t)];
      if (r <= 0) { pick = t; break; }
    }
    // 维护隐形防背统计（调用方需把 state 持久化或复用）
    if (pick === 'common') {
      state.streakCommon = (state.streakCommon || 0) + 1;
      state.streakNoHigh = (state.streakNoHigh || 0) + 1;
    } else {
      state.streakCommon = 0;
      state.streakNoHigh = (pick === 'epic' || pick === 'legendary') ? 0 : (state.streakNoHigh || 0) + 1;
    }
    var pool = g[pick];
    return pool[Math.floor(rng() * pool.length)];
  }

  function key(user) { return 'hz_atlas_' + (user || '小朋友1'); }
  function getGot(user) {
    try {
      var a = JSON.parse(localStorage.getItem(key(user)) || '[]');
      return Array.isArray(a) ? a : [];
    } catch (e) { return []; }
  }
  function addGot(user, id) {
    var a = getGot(user);
    if (a.indexOf(id) < 0) { a.push(id); try { localStorage.setItem(key(user), JSON.stringify(a)); } catch (e) {} }
    return a;
  }
  function stats(gotIds) {
    var cards = (root.ATLAS && root.ATLAS.cards) || [];
    var got = {}, byCat = {}, byRarity = {};
    var i;
    for (i = 0; i < gotIds.length; i++) got[gotIds[i]] = 1;
    for (i = 0; i < cards.length; i++) {
      var c = cards[i];
      if (!got[c.id]) continue;
      byCat[c.category] = (byCat[c.category] || 0) + 1;
      byRarity[c.rarity] = (byRarity[c.rarity] || 0) + 1;
    }
    return { total: cards.length, got: Object.keys(byCat).reduce(function (s, k) { return s + byCat[k]; }, 0),
             byCat: byCat, byRarity: byRarity };
  }

  root.ATLAS_ENGINE = {
    TIERS: TIERS, CURVE: CURVE, CAT_RARITY: CAT_RARITY,
    rarityOf: rarityOf, tierWeights: tierWeights, groups: groups,
    rollCard: rollCard, key: key, getGot: getGot, addGot: addGot, stats: stats
  };
})(typeof window !== 'undefined' ? window : globalThis);

if (typeof module !== 'undefined' && module.exports) module.exports = (typeof window !== 'undefined' ? window : globalThis).ATLAS_ENGINE;
