/* ===== 天体图鉴 v3 · 共用开卡演出（闯关 / 听音检验） ===== */
window.CARD_REVEAL = (function () {
  var veil = null;
  var closeCb = null;
  var seq = 0;
  var COLORS = {
    common: { color: '#7dd3fc', glow: 'rgba(56,189,248,.45)', name: '普通', back: 'assets/rarity/common.svg' },
    rare: { color: '#fcd34d', glow: 'rgba(251,191,36,.5)', name: '稀有', back: 'assets/rarity/rare.svg' },
    epic: { color: '#c4b5fd', glow: 'rgba(167,139,250,.55)', name: '史诗', back: 'assets/rarity/epic.svg' },
    legendary: { color: '#fda4af', glow: 'rgba(251,113,133,.6)', name: '传说', back: 'assets/rarity/legendary.svg' }
  };
  var CAT_NAME = {};
  (window.ATLAS && window.ATLAS.categories || []).forEach(function (c) { CAT_NAME[c.id] = c.name; });

  function ensure() {
    if (veil) return veil;
    veil = document.createElement('div');
    veil.className = 'cr-veil';
    veil.innerHTML =
      '<div class="cr-burst"><div class="cr-flare"></div><div class="cr-flare"></div><div class="cr-flare"></div></div>' +
      '<div class="cr-stage"><div class="cr-flip">' +
        '<div class="cr-face back" id="crBack"><img id="crBackImg" alt="神秘卡背"></div>' +
        '<div class="cr-face front" id="crFront"><img id="crFrontImg" alt="天体卡" style="width:100%;height:100%;object-fit:cover;display:block"></div>' +
      '</div></div>' +
      '<div class="cr-info">' +
        '<div class="cr-rarity-badge" id="crBadge"></div>' +
        '<div class="cr-name" id="crName"></div>' +
        '<div class="cr-sub" id="crSub"></div>' +
        '<div class="cr-data" id="crData"></div>' +
        '<div class="cr-actions"><button class="cr-btn primary" id="crOk">收下这张卡</button>' +
        '<button class="cr-btn" id="crSpeak">🔊 听名字</button></div>' +
      '</div>';
    document.body.appendChild(veil);
    veil.querySelector('#crOk').onclick = close;
    veil.addEventListener('click', function (e) { if (e.target === veil) close(); });
    return veil;
  }

  function close() {
    if (!veil) return;
    seq++; // 作废未完成的清晰图加载，避免串卡/覆盖下一张
    veil.classList.remove('show', 'flipped');
    if (window.HZ_AUDIO) HZ_AUDIO.stop();
    setTimeout(function () { if (veil) veil.classList.remove('flipped'); }, 360);
    var cb = closeCb; closeCb = null;
    if (cb) cb();
  }

  function show(card, onClose) {
    if (!card) return;
    var v = ensure();
    var mySeq = ++seq;
    closeCb = onClose || null;
    var r = COLORS[card.rarity] || COLORS.common;
    v.setAttribute('data-rarity', card.rarity || 'common');
    v.style.setProperty('--cr-color', r.color);
    v.style.setProperty('--cr-glow', r.glow);
    v.querySelector('#crBackImg').src = 'assets/mystery-card.svg';
    // 开卡演出优先显示 768×1024 高清图：缩略图仅作秒开占位，
    // 避免高 DPR 手机上 450×600 缩略图被放大成模糊卡面。
    var front = v.querySelector('#crFrontImg');
    var hd = card.big || card.thumb;
    front.src = card.thumb || hd;
    var pre = new Image();
    pre.decoding = 'async';
    pre.onload = function () { if (mySeq === seq) front.src = hd; };
    pre.src = hd;
    v.querySelector('#crBadge').textContent = '✦ ' + r.name + '掉落 ✦';
    v.querySelector('#crName').textContent = card.name;
    v.querySelector('#crSub').textContent = (CAT_NAME[card.category] || card.category) + (card.nameEn ? ' · ' + card.nameEn : '');
    var rows = [
      '<div class="cr-row"><b>直径</b><span>' + (card.diameterText || '—') + '</span></div>',
      '<div class="cr-row"><b>质量</b><span>' + (card.massText || '暂无可靠数据') + '</span></div>',
      '<div class="cr-row"><b>简介</b><span>' + (card.hint || '—') + '</span></div>'
    ];
    if (card.subtype && card.subtype !== (CAT_NAME[card.category] || '')) {
      rows.push('<div class="cr-row"><b>类型</b><span>' + card.subtype + '</span></div>');
    }
    v.querySelector('#crData').innerHTML = rows.join('');
    v.querySelector('#crSpeak').onclick = function () {
      if (window.HZ_AUDIO) HZ_AUDIO.playText(card.name);
    };
    var ok = v.querySelector('#crOk');
    ok.onclick = close;
    v.classList.remove('flipped');
    v.classList.add('show');
    // 先显示神秘卡背，短暂停顿后翻转揭示
    setTimeout(function () { v.classList.add('flipped'); }, 620);
    if (window.HZ_AUDIO) HZ_AUDIO.playText('恭喜获得新天体图鉴卡');
  }

  function mysteryHTML() {
    var tiers = (window.ATLAS && window.ATLAS.rarities || []).map(function (t) {
      var c = COLORS[t.id] || COLORS.common;
      return '<span class="cr-tier" style="color:' + c.color + '">' + c.name + '</span>';
    }).join('');
    return '<div class="cr-mystery"><div class="cr-mystery-card">✦</div>' +
      '<h3>神秘天体卡</h3>' +
      '<p>认字或答对题目，就有机会收获一张天体卡。<br>普通 / 稀有 / 史诗 / 传说四档，收集越多，稀有天体越容易出现。</p>' +
      '<div>' + tiers + '</div></div>';
  }

  return { show: show, close: close, mysteryHTML: mysteryHTML, COLORS: COLORS };
})();
