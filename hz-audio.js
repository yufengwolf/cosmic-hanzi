/* 星辰识字 · 系统语音朗读（Web Speech API，无需下载语音包）
   由设备/浏览器自带 TTS 发音；保留 HZ_AUDIO 接口兼容各页面。
   天体名中的拉丁字母（A / M87 / NGC 1300 等）按英文字母名发音，
   避免中文语音把字母读成拼音韵母（A→啊、E→鹅、I→衣）。
   全程只朗读一段、只用一个语音，杜绝中英语音切换造成的停顿。 */
(function () {
  'use strict';

  var VOICE_KEY = 'hz_voice_enabled';
  var synth = window.speechSynthesis;
  var zhVoice = null;
  var enVoice = null;
  var warned = false;

  // 无英文语音时的中文音译兜底，仍读英文字母名而非拼音韵母
  var LETTER_ZH = {
    A: '诶', B: '比', C: '西', D: '迪', E: '伊', F: '艾弗', G: '吉',
    H: '艾尺', I: '爱', J: '杰', K: '开', L: '艾勒', M: '艾姆', N: '恩',
    O: '哦', P: '皮', Q: '丘', R: '阿尔', S: '艾斯', T: '提', U: '优',
    V: '维', W: '达布溜', X: '艾克斯', Y: '歪', Z: '贼德'
  };
  var GREEK_ZH = {
    'α': '阿尔法', 'β': '贝塔', 'γ': '伽马', 'δ': '德尔塔', 'ε': '艾普西隆', 'ζ': '泽塔',
    'η': '伊塔', 'θ': '西塔', 'ι': '约塔', 'κ': '卡帕', 'λ': '拉姆达', 'μ': '缪',
    'ν': '纽', 'ξ': '克西', 'ο': '奥米克戎', 'π': '派', 'ρ': '柔', 'σ': '西格玛',
    'τ': '陶', 'υ': '宇普西隆', 'φ': '斐', 'χ': '希', 'ψ': '普西', 'ω': '欧米伽',
    '⁰': '零', '¹': '一', '²': '二', '³': '三', '⁴': '四', '⁵': '五', '⁶': '六',
    '⁷': '七', '⁸': '八', '⁹': '九'
  };

  function enabled() { return localStorage.getItem(VOICE_KEY) !== '0'; }

  function voiceByLang(prefix, prefer) {
    if (!synth || !synth.getVoices) return null;
    var vs = (synth.getVoices() || []).filter(function (v) {
      return new RegExp('^' + prefix, 'i').test(v.lang || '');
    });
    if (!vs.length) return null;
    var target = (prefix === 'en' ? 'en-us' : 'zh-cn');
    vs.sort(function (a, b) {
      var sa = (a.lang || '').toLowerCase().replace('_', '-') === target ? 0 : 1;
      var sb = (b.lang || '').toLowerCase().replace('_', '-') === target ? 0 : 1;
      if (sa !== sb) return sa - sb;
      // 本机已下载的离线语音零延迟；在线语音首次合成需联网下载，移动端常卡数秒
      var la = a.localService ? 0 : 1;
      var lb = b.localService ? 0 : 1;
      if (la !== lb) return la - lb;
      var pa = prefer.test(a.name || '') ? 0 : 1;
      var pb = prefer.test(b.name || '') ? 0 : 1;
      return pa - pb;
    });
    return vs[0];
  }

  function pickVoice() {
    return voiceByLang('zh', /(Xiaoxiao|Huihui|Yaoyao|Yunxi|Tingting|Mei-Jia|Google 普通话|Microsoft)/i);
  }
  function pickEnVoice() {
    return voiceByLang('en', /(Microsoft|Google|Zira|David|Aria|Jenny|Samantha)/i);
  }

  function refreshVoice() { zhVoice = pickVoice(); enVoice = pickEnVoice(); }
  if (synth) {
    refreshVoice();
    if (synth.addEventListener) synth.addEventListener('voiceschanged', refreshVoice);
    else synth.onvoiceschanged = refreshVoice;
  }

  // 首次用户手势内静音预热系统 TTS 引擎，把手机端首次联网/加载语音的
  // 数秒延迟提前到入口点击，避免点字时「点了没反应」
  var warmed = false;
  function warmup() {
    if (warmed || !synth) return;
    warmed = true;
    try {
      refreshVoice();
      var u = new SpeechSynthesisUtterance('一');
      u.lang = 'zh-CN';
      u.volume = 0;
      u.rate = 1;
      u.__hzWarmup = true;
      var v = zhVoice || pickVoice();
      if (v) u.voice = v;
      synth.speak(u);
    } catch (e) {}
  }
  if (synth && typeof document !== 'undefined' && document.addEventListener) {
    document.addEventListener('pointerdown', warmup, { once: true, capture: true, passive: true });
    document.addEventListener('touchstart', warmup, { once: true, capture: true, passive: true });
  }

  // 单段朗读计划：含中文用中文语音 + 字母名的中文音译；纯英文/代号用英文语音逐字母读。
  // 只产出一个 utterance，避免中英语音来回切换导致字母处长时间停顿。
  function speechPlan(text) {
    var hasZh = /[\u3400-\u9fff]/.test(text);
    var hasLatin = /[A-Za-z]/.test(text);
    if (hasZh || !hasLatin) {
      var zh = text.replace(/[A-Za-zα-ωΑ-Ω⁰-⁹]|[0-9]+(?:\.[0-9]+)?/g, function (tk) {
        var v = /^[A-Za-z]$/.test(tk) ? (LETTER_ZH[tk.toUpperCase()] || tk) : (GREEK_ZH[tk] || tk);
        return ' ' + v + ' ';
      }).replace(/[\s\-\*·]+/g, ' ').trim();
      return { lang: 'zh-CN', text: zh };
    }
    var en = text.replace(/[^A-Za-z0-9.\s]+/g, ' ');
    en = en.replace(/[A-Za-z]/g, function (ch) { return ch.toUpperCase() + ' '; })
      .replace(/\s+/g, ' ').trim();
    return { lang: 'en-US', text: en };
  }

  var curAudio = null;

  function stopAudio() {
    if (curAudio) {
      try { curAudio.pause(); curAudio.currentTime = 0; } catch (e) {}
      curAudio = null;
    }
  }

  // 优先播放预生成的离线 mp3：零延迟、离线可用、不依赖系统 TTS
  function playAudio(src, text, opts) {
    stopAudio();
    try {
      var a = new Audio(src);
      curAudio = a;
      a.preload = 'auto';
      if (typeof opts.onstart === 'function') opts.onstart();
      if (typeof opts.onend === 'function') a.onended = opts.onend;
      if (typeof opts.onerror === 'function') a.onerror = function (e) { opts.onerror(e); };
      var p = a.play();
      if (p && typeof p.catch === 'function') {
        p.catch(function () { speakTTS(text, opts); }); // 自动播放受限时降级系统 TTS
      }
      if (navigator.vibrate) { try { navigator.vibrate(10); } catch (e) {} }
      return true;
    } catch (e) {
      stopAudio();
      return false;
    }
  }

  function speakTTS(text, opts) {
    if (!synth || typeof window.SpeechSynthesisUtterance !== 'function') {
      if (!warned && opts.onerror) {
        warned = true;
        opts.onerror({ name: 'SpeechUnsupported', message: '当前浏览器不支持语音朗读' });
      }
      return;
    }
    try {
      synth.cancel();
      // Chrome 后台化后 TTS 会进入 paused，resume 避免「点了没反应」
      if (typeof synth.resume === 'function') { try { synth.resume(); } catch (e) {} }
      var plan = speechPlan(text);
      if (!plan.text) return;
      var isEn = plan.lang === 'en-US';
      var v = isEn ? (enVoice || pickEnVoice()) : (zhVoice || pickVoice());
      var u = new SpeechSynthesisUtterance(plan.text);
      u.lang = plan.lang;
      if (v) u.voice = v;
      var rate = opts.rate != null ? opts.rate : (text.length <= 1 ? 0.85 : 0.95);
      u.rate = isEn ? Math.max(0.8, Math.min(1, rate)) : rate;
      u.pitch = 1;
      u.volume = 1;
      if (typeof opts.onstart === 'function') u.onstart = opts.onstart;
      if (typeof opts.onend === 'function') u.onend = opts.onend;
      if (typeof opts.onerror === 'function') u.onerror = opts.onerror;
      synth.speak(u); // 留在用户手势同步栈内，iOS 才允许发声
      if (navigator.vibrate) { try { navigator.vibrate(10); } catch (e) {} }
    } catch (e) {
      if (opts.onerror) opts.onerror({ name: 'SpeechError', message: String(e) });
    }
  }

  function hasAudio(text) {
    return !!(window.HZ_AUDIO_INDEX && window.HZ_AUDIO_INDEX[text]);
  }

  function speak(text, opts) {
    opts = opts || {};
    if (!enabled()) return;
    text = String(text || '').trim();
    if (!text) return;
    if (synth) { try { synth.cancel(); } catch (e) {} }
    var src = window.HZ_AUDIO_INDEX && window.HZ_AUDIO_INDEX[text];
    if (src && playAudio(src, text, opts)) return;
    speakTTS(text, opts);
  }

  window.HZ_AUDIO = {
    speak: speak,
    playChar: function (ch, opts) {
      speak(ch, Object.assign({ rate: 0.85 }, opts || {}));
    },
    playText: function (text, opts) {
      speak(text, Object.assign({ rate: 0.95 }, opts || {}));
    },
    play: function (text, opts) { speak(text, opts); },
    stop: function () {
      stopAudio();
      if (synth) { try { synth.cancel(); } catch (e) {} }
    },
    hasAudio: hasAudio,
    voice: function () { return zhVoice || pickVoice(); },
    enVoice: function () { return enVoice || pickEnVoice(); },
    // 供测试断言实际朗读文本与语言
    speechPlan: speechPlan
  };
})();
