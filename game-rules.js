/* ===== 星辰识字 · 星力等级、勋章与双入口闯关路线（全端统一规则） =====
   字库：2536 字（《现代汉语常用字表》2500 常用字全覆盖 + 36 表外字），按笔画顺序，全量带拼音
   双入口路线（全局 67 关，按字集不重叠拆成两条独立赛道）：
     启蒙闯关 qimeng ：全局 1–40 关 / 1200 字（启蒙段 1–20 带拼音 + 巩固段 21–40 脱拼音）· 6字/页大字格
     小学闯关 xiaoxue：全局 41–67 关 / 1336 字（小学段）· 8字/页紧凑格
   两条赛道共用 hz_progress_<用户> 认读记录与同一本天体图鉴；
   听音检验为共享入口，自动汇聚两路解锁（已学/待复考）的字。
   星力等级：每认 50 字升 1 级，0 字 = Lv.1
   勋章：NO.0 认字 1 个即得；之后每升 2 级得 1 枚（等价于每认 100 字 1 枚）
   统计口径：按「字」去重，同一字只算一次 */
window.GAME = {
  // 已认字数 → 星力等级（Lv.1 起步）
  levelOf: function(ok) { return Math.floor(ok / 50) + 1; },
  // 已认字数 → 勋章数
  medalOf: function(ok) { return Math.floor(Math.floor(ok / 50) / 2); },
  // 统一路线总关数（全局编号 1–67）
  stageCount: function() {
    var ps = (window.WORD_BANK && WORD_BANK.phases) || [];
    return ps.length ? ps[ps.length - 1].to : 67;
  },
  // 双入口赛道定义（字集互不重叠，合计覆盖全部 2536 字）
  TRACKS: {
    qimeng: {
      id: 'qimeng', name: '启蒙闯关', from: 1, to: 40,
      segments: [ { name: '启蒙段', from: 1, to: 20 }, { name: '巩固段', from: 21, to: 40 } ],
      desc: '3–6岁 · 6字/页大字格'
    },
    xiaoxue: {
      id: 'xiaoxue', name: '小学闯关', from: 41, to: 67,
      segments: [ { name: '小学段', from: 41, to: 67 } ],
      desc: '1–4年级 · 8字/页紧凑格'
    }
  },
  trackId: function(key) { return GAME.TRACKS[key] ? key : 'qimeng'; },
  trackInfo: function(track) {
    var id = GAME.trackId(track);
    var t = GAME.TRACKS[id];
    var words = [];
    for (var s = t.from; s <= t.to; s++) {
      var ws = GAME.stageInfo(s).words;
      for (var i = 0; i < ws.length; i++) words.push(ws[i]);
    }
    return {
      id: id, name: t.name, desc: t.desc, from: t.from, to: t.to,
      segments: t.segments, count: t.to - t.from + 1,
      words: words, total: words.length
    };
  },
  trackStageCount: function(track) { return GAME.trackInfo(track).count; },
  // 赛道内本地关号（1..N）↔ 全局关号（1..67）
  localToGlobalStage: function(track, local) {
    var t = GAME.TRACKS[GAME.trackId(track)];
    return Math.min(t.to, Math.max(t.from, t.from + Math.max(1, local) - 1));
  },
  globalToLocalStage: function(track, globalStage) {
    var t = GAME.TRACKS[GAME.trackId(track)];
    return globalStage - t.from + 1;
  },
  // 按赛道字集统计已认字数（共用 hz_progress_<用户>，按字去重）
  trackStats: function(track, progressArr) {
    var info = GAME.trackInfo(track);
    var arr = progressArr;
    if (!arr) {
      try {
        arr = JSON.parse(localStorage.getItem('hz_progress_' + (localStorage.getItem('hz_current') || '小朋友1')) || '[]');
      } catch (e) { arr = []; }
    }
    var okMap = {}, noMap = {};
    for (var i = 0; i < arr.length; i++) {
      var it = arr[i];
      if (it && it.mark === 'ok') okMap[it.c] = 1;
      else if (it && it.mark === 'no' && !okMap[it.c]) noMap[it.c] = 1;
    }
    var ok = 0, no = 0;
    for (var j = 0; j < info.words.length; j++) {
      var c = info.words[j];
      if (okMap[c]) ok++;
      else if (noMap[c]) no++;
    }
    return { ok: ok, no: no, total: info.words.length, touched: ok + no };
  },
  // 全量拼音映射
  pinyinMap: function() {
    var m = {}, all = (window.WORD_BANK && WORD_BANK.all) || [];
    for (var i = 0; i < all.length; i++) if (all[i].p) m[all[i].c] = all[i].p;
    return m;
  },
  // 某一关的字表、节奏与阶段信息
  stageInfo: function(stage) {
    var all = (window.WORD_BANK && WORD_BANK.all) || [];
    var phases = (window.WORD_BANK && WORD_BANK.phases) || [];
    var ph = phases[phases.length - 1];
    for (var i = 0; i < phases.length; i++) {
      if (stage >= phases[i].from && stage <= phases[i].to) { ph = phases[i]; break; }
    }
    if (!ph) ph = { id: 'qimeng', name: '启蒙段', desc: '', from: 1, to: 20,
                    start: 0, end: 600, perStage: 30, grid: 'junior', pinyin: true };
    var start = ph.start + (Math.max(1, stage) - ph.from) * ph.perStage;
    var end = Math.min(ph.end, start + ph.perStage);
    var slices = all.slice(start, end).map(function(w) { return typeof w === 'string' ? w : w.c; });
    return {
      stage: stage, phase: ph, words: slices, total: slices.length,
      grid: ph.grid, pageSize: ph.grid === 'advanced' ? 8 : 6,
      showPinyin: !!ph.pinyin, stageCount: GAME.stageCount()
    };
  },
  // 当前用户完整统计：读 localStorage（用户数据 hz_users/hz_current + 认读记录 hz_progress_<用户>）
  stats: function() {
    var okMap = {}, noMap = {};
    try {
      var user = localStorage.getItem('hz_current') || '小朋友1';
      var arr = JSON.parse(localStorage.getItem('hz_progress_' + user) || '[]');
      for (var i = 0; i < arr.length; i++) {
        var it = arr[i];
        if (it.mark === 'ok') okMap[it.c] = 1;
        else if (it.mark === 'no' && !okMap[it.c]) noMap[it.c] = 1;
      }
    } catch (e) {}
    var ok = 0; for (var k in okMap) ok++;
    var no = 0; for (var k in noMap) no++;
    var medal = 0;
    if (window.MEDAL_GOT && ok != null) medal = MEDAL_GOT(ok).length;
    else medal = GAME.medalOf(ok) + (ok >= 1 ? 1 : 0);
    return { ok: ok, no: no, level: GAME.levelOf(ok), medal: medal };
  }
};
