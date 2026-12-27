/* BP3 language switch (Thai / English).
 * Thai stays the source text everywhere. In English mode, on-screen text and labels whose Thai is in the
 * dictionary (i18n_en.js) are swapped for English; switching back restores the exact Thai.
 * Thai users pay nothing: the dictionary is not loaded and nothing watches the page.
 * Never touched: what viewers typed (chat text, names) and anything the user typed in a field. */
(function () {
  'use strict';
  if (window.BP3I18N) return;
  var KEY = 'bp3_lang';
  var lang = 'th';
  try { if (localStorage.getItem(KEY) === 'en') lang = 'en'; } catch (e) {}
  var TH = /[฀-๿]/;
  var ATTRS = ['title', 'placeholder', 'aria-label', 'alt', 'data-tooltip', 'data-title', 'label'];
  // what viewers or the streamer wrote, and code: never translated
  // what viewers or the streamer wrote: chat (app and OBS widgets), names, song titles, draw entries and choices
  var SKIP = '.chat-username,.chat-body-msg,script,style,[contenteditable="true"],[data-i18n-skip],.bp3-i18n-skip,'
    + '.widget-type-chat,.live-chat-messages,.danmaku-bullet-item,.char-bubble,.bubble-text,.orig-text,.char-name,.np-title-text,'
    + '.gacha-winner-name,.giveaway-slot-reel-name,.slot-reel-item-text,.bp3rz-winner-name,.bp3rz-cardx,.bp3rz-tile,.bp3rz-lrow,'
    + '.bp3rz-reel-item,.bp3rz-face-text,.bp3rz-slice,.cwc-msg,.cwc-msg-author,.cwc-msg-text,'
    // the word-replacement dictionary: the words themselves are the streamer's data (the row buttons still switch)
    + '#dictTableBody td:nth-child(1),#dictTableBody td:nth-child(2)';
  var nodes = new WeakMap();   // text node -> {th, en}
  var attrs = new WeakMap();   // element -> {attr: {th, en}}
  var dict = null, tpl = null, missing = null, observer = null, pending = null;

  var tplRe = [], cache = new Map();
  function setDict(d) {
    dict = d || {};
    tpl = {}; tplRe = []; cache = new Map();
    for (var k in dict) {
      if (k.indexOf('{0}') < 0) continue;
      tpl[k] = dict[k];
      // "{0} people" style keys also match any text in the slots (names, channels...)
      var order = [];
      // a slot never spans a separator, so "A 1% · B 2%" is split and done part by part
      var src = k.replace(/[.*+?^$()|[\]\\]/g, '\\$&').replace(/\{(\d+)\}/g, function (_, i) { order.push(+i); return '([^\\n·•|]*?)'; });
      try { tplRe.push({re: new RegExp('^' + src + '$'), en: dict[k], order: order, fixed: k.replace(/\{\d+\}/g, '').length}); } catch (e) {}
    }
    // most specific first: "Connect {0} before turning this on" before "Connect {0}"
    tplRe.sort(function (a, b) { return b.fixed - a.fixed; });
  }
  if (window.BP3_I18N_EN) setDict(window.BP3_I18N_EN);

  // Thai -> English, or null when unknown. Keeps leading/trailing spaces, emoji/symbol prefixes and numbers.
  function tr(text) {
    if (!text || !TH.test(text) || !dict) return null;
    var m = /^(\s*)([\s\S]*?)(\s*)$/.exec(text), lead = m[1], core = m[2], trail = m[3];
    var hit = lookupPart(core, /^([^฀-๿A-Za-z0-9"'(«]*)([\s\S]*?)([\s.:…!?*]*)$/);
    if (hit === null) hit = bySeparators(core);
    if (hit === null) { if (missing) missing.add(core); return null; }
    return lead + hit + trail;
  }
  // "Twitch: ยังไม่ได้เชื่อม", "A · B", multi-line titles: translate each Thai part; every Thai part must be known
  function bySeparators(core) {
    // multi-line text: whole lines first, then each line by its separators
    if (core.indexOf('\n') >= 0) {
      var lines = core.split('\n'), anyLine = false;
      for (var li = 0; li < lines.length; li++) {
        if (!TH.test(lines[li])) continue;
        var tl = tr(lines[li]);
        if (tl === null) return null;
        lines[li] = tl; anyLine = true;
      }
      return anyLine ? lines.join('\n') : null;
    }
    var parts = core.split(/(\s*[:·•|]\s*)/);
    if (parts.length < 2) return null;
    var changed = false;
    for (var i = 0; i < parts.length; i += 2) {
      var p = parts[i];
      if (!p || !TH.test(p)) continue;
      var hit = lookupPart(p, /^([^฀-๿A-Za-z0-9"'(«]*)([\s\S]*?)([\s.…!?*]*)$/);
      if (hit === null) return null;
      parts[i] = hit; changed = true;
    }
    return changed ? parts.join('') : null;
  }
  // the whole text, then without its emoji and end marks. Exact texts win over "{0} messages" style keys,
  // or "➕ สุ่ม 1 ข้อความ" would come out half Thai
  function lookupPart(s, cut) {
    var hit = exact(s), m = hit === null && cut.exec(s), inner = null;
    if (m && !m[1] && !m[3]) m = null;
    if (m) { inner = exact(m[2]); if (inner !== null) return m[1] + inner + m[3]; }
    if (hit === null) hit = lookup(s);
    if (hit === null && m) { inner = lookup(m[2]); if (inner !== null) hit = m[1] + inner + m[3]; }
    return hit;
  }
  function exact(s) {
    if (!s) return null;
    if (Object.prototype.hasOwnProperty.call(dict, s)) return dict[s];
    var n = 0, nums = [];
    var key = s.replace(/\d+(?:[.,]\d+)*/g, function (x) { nums.push(x); return '{' + (n++) + '}'; });
    if (n && Object.prototype.hasOwnProperty.call(tpl, key)) {
      return tpl[key].replace(/\{(\d+)\}/g, function (_, i) { return nums[+i] !== undefined ? nums[+i] : ''; });
    }
    return null;
  }
  function lookup(s) {
    if (!s) return null;
    var out = exact(s);
    if (out !== null) return out;
    if (cache.has(s)) return cache.get(s);
    for (var t = 0; t < tplRe.length; t++) {
      var m = tplRe[t].re.exec(s);
      if (!m) continue;
      var vals = {};
      // a slot that is itself known Thai ("Switch to หน้า 1") is translated too
      for (var g = 0; g < tplRe[t].order.length; g++) {
        var v = m[g + 1];
        if (v && TH.test(v) && v !== s) { var inner = lookup(v); if (inner !== null) v = inner; }
        vals[tplRe[t].order[g]] = v;
      }
      out = tplRe[t].en.replace(/\{(\d+)\}/g, function (_, i) { return vals[+i] !== undefined ? vals[+i] : ''; });
      break;
    }
    if (cache.size > 5000) cache.clear();
    cache.set(s, out);
    return out;
  }

  function skipped(el) {
    // [data-i18n-sample]: the app's own sample text shown in a chat style (e.g. the translation preview)
    try { return !!(el && el.closest && el.closest(SKIP)) && !el.closest('[data-i18n-sample]'); } catch (e) { return false; }
  }
  function doText(node) {
    var cur = node.data, rec = nodes.get(node);
    if (lang === 'en') {
      if (rec && cur === rec.en) return;
      if (!TH.test(cur)) return;
      if (!node.parentElement || node.parentElement.tagName === 'TEXTAREA' || skipped(node.parentElement)) return;
      var en = tr(cur);
      if (en === null) return;
      nodes.set(node, {th: cur, en: en});
      node.data = en;
    } else if (rec) {
      if (cur === rec.en) node.data = rec.th;
      nodes.delete(node);
    }
  }
  function doAttrs(el) {
    var rec = attrs.get(el);
    for (var i = 0; i < ATTRS.length; i++) {
      var a = ATTRS[i];
      if (!el.hasAttribute(a)) continue;
      var cur = el.getAttribute(a), r = rec && rec[a];
      if (lang === 'en') {
        if (r && cur === r.en) continue;
        if (!TH.test(cur)) continue;
        var en = tr(cur);
        if (en === null) continue;
        if (!rec) { rec = {}; attrs.set(el, rec); }
        rec[a] = {th: cur, en: en};
        el.setAttribute(a, en);
      } else if (r) {
        if (cur === r.en) el.setAttribute(a, r.th);
        delete rec[a];
      }
    }
    // buttons made from <input type=button value=...>
    if ((el.tagName === 'INPUT') && /^(button|submit|reset)$/i.test(el.type)) {
      var rv = rec && rec.value, v = el.value;
      if (lang === 'en' && TH.test(v) && !(rv && v === rv.en)) {
        var e2 = tr(v); if (e2 !== null) { if (!rec) { rec = {}; attrs.set(el, rec); } rec.value = {th: v, en: e2}; el.value = e2; }
      } else if (lang !== 'en' && rv) { if (v === rv.en) el.value = rv.th; delete rec.value; }
    }
    // the app's own sample text in a field (e.g. sample choices) follows the language;
    // only when every line is exactly a known app text, so anything the user typed stays as typed
    // [data-i18n-own]: a field that only ever holds the user's own words (its value is never swapped)
    if ((el.tagName === 'TEXTAREA' || (el.tagName === 'INPUT' && /^(text|search|)$/i.test(el.type || ''))) && !el.hasAttribute('data-i18n-own')) {
      var dv = rec && rec.value, cur = el.value;
      if (lang === 'en' && cur && TH.test(cur) && !(dv && cur === dv.en)) {
        var lines = cur.split('\n'), ok = true;
        for (var li = 0; li < lines.length; li++) {
          var ln = lines[li].trim();
          if (!ln || !TH.test(ln)) continue;
          if (!Object.prototype.hasOwnProperty.call(dict, ln)) { ok = false; break; }
          lines[li] = lines[li].replace(ln, dict[ln]);
        }
        if (ok) {
          var en3 = lines.join('\n');
          if (en3 !== cur) { if (!rec) { rec = {}; attrs.set(el, rec); } rec.value = {th: cur, en: en3}; setValue(el, en3); }
        }
      } else if (lang !== 'en' && dv) { if (cur === dv.en) setValue(el, dv.th); delete rec.value; }
    }
  }
  function setValue(el, v) {
    el.value = v;
    try { el.dispatchEvent(new Event('input', {bubbles: true})); } catch (e) {}
  }
  function walk(root) {
    if (!root) return;
    if (root.nodeType === 3) { doText(root); return; }
    if (root.nodeType !== 1 && root.nodeType !== 9 && root.nodeType !== 11) return;
    if (root.nodeType === 1) { if (skipped(root)) return; doAttrs(root); if (root.tagName === 'TEXTAREA') return; }
    var w = document.createTreeWalker(root, 5, {acceptNode: function (n) {
      if (n.nodeType === 1) {
        var t = n.tagName;
        // text boxes: translate their hint and tooltip, never what is typed in them
        if (t === 'TEXTAREA') { if (!skipped(n)) doAttrs(n); return 2; }
        if (t === 'SCRIPT' || t === 'STYLE' || n.isContentEditable) return 2;
        if (n.matches && n.matches(SKIP) && !n.hasAttribute('data-i18n-sample')) {
          // a skipped area (chat list) may still hold the app's own placeholder text
          try { var inner = n.querySelectorAll('[data-i18n-sample]'); for (var q = 0; q < inner.length; q++) walk(inner[q]); } catch (e) {}
          return 2;
        }
        return 1;
      }
      return 1;
    }});
    var n;
    while ((n = w.nextNode())) { if (n.nodeType === 3) doText(n); else doAttrs(n); }
  }
  function applyAll() {
    walk(document.documentElement);
    try { if (document.title && TH.test(document.title)) { var t = tr(document.title); if (t !== null) document.title = t; } } catch (e) {}
  }

  function flush() {
    var list = pending; pending = null;
    if (!list) return;
    list.forEach(function (n) { if (n.isConnected) walk(n); });
  }
  function queue(n) {
    if (!pending) { pending = new Set(); Promise.resolve().then(flush); }
    pending.add(n);
  }
  function startObserver() {
    if (observer || typeof MutationObserver !== 'function') return;
    observer = new MutationObserver(function (muts) {
      for (var i = 0; i < muts.length; i++) {
        var m = muts[i];
        if (m.type === 'childList') { for (var j = 0; j < m.addedNodes.length; j++) queue(m.addedNodes[j]); }
        else if (m.type === 'characterData') queue(m.target);
        else if (m.type === 'attributes') queue(m.target);
      }
    });
    observer.observe(document.documentElement, {subtree: true, childList: true, characterData: true, attributes: true, attributeFilter: ATTRS.concat(['value'])});
  }
  function stopObserver() { if (observer) { observer.disconnect(); observer = null; } pending = null; }

  // dialogs raised by the app
  ['alert', 'confirm', 'prompt'].forEach(function (name) {
    var orig = window[name];
    if (typeof orig !== 'function') return;
    window[name] = function (msg) {
      var args = Array.prototype.slice.call(arguments);
      if (lang === 'en' && typeof msg === 'string') {
        args[0] = msg.split('\n').map(function (line) { var t = tr(line); return t === null ? line : t; }).join('\n');
      }
      return orig.apply(window, args);
    };
  });

  function loadDict(done) {
    if (dict) { done(); return; }
    var s = document.createElement('script');
    s.src = './i18n_en.js?v=' + (window.BP3_BUNDLE_VERSION || '1');
    s.onload = function () { setDict(window.BP3_I18N_EN); done(); };
    s.onerror = function () { done(); };
    (document.head || document.documentElement).appendChild(s);
  }

  function setLang(next, opts) {
    next = next === 'en' ? 'en' : 'th';
    if (!(opts && opts.fromStorage)) { try { localStorage.setItem(KEY, next); } catch (e) {} }
    if (next === lang && (next === 'th' || observer)) { notify(); return; }
    lang = next;
    document.documentElement.lang = next;
    if (next === 'en') {
      loadDict(function () { if (lang !== 'en') return; applyAll(); startObserver(); notify(); });
    } else {
      stopObserver(); applyAll(); notify();
    }
  }
  var listeners = [];
  function notify() { for (var i = 0; i < listeners.length; i++) { try { listeners[i](lang); } catch (e) {} } }

  window.addEventListener('storage', function (e) {
    if (e.key === KEY) setLang(e.newValue === 'en' ? 'en' : 'th', {fromStorage: true});
  });

  window.BP3I18N = {
    get lang() { return lang; },
    setLang: setLang,
    t: function (s) { if (lang !== 'en') return s; var r = tr(s); return r === null ? s : r; },
    onChange: function (fn) { listeners.push(fn); },
    apply: function (root) { if (lang === 'en') walk(root || document.documentElement); },
    // test/harvest helper: remember every Thai text that had no English
    collectMissing: function () { missing = missing || new Set(); return missing; }
  };

  /* ---- EN/TH toggle above the settings gear (main window), and the first-launch language question ---- */
  var isPopout = function () {
    try { return !!(window.opener || new URLSearchParams(location.search).has('popout')); } catch (e) { return false; }
  };
  // a brand-new install (no saved app data before this launch): ask once, until a language is chosen
  // only in the real app window (opened by the app with a _v=version tag), so pages opened by other tools are never covered
  var isAppWindow = function () { try { return new URLSearchParams(location.search).has('_v'); } catch (e) { return false; } };
  try {
    if (window.__bp3FreshProfile && !localStorage.getItem(KEY) && !isPopout() && isAppWindow()) localStorage.setItem('bp3_lang_ask', '1');
  } catch (e) {}
  function paintToggle() {
    var b = document.getElementById('btnRailLang');
    if (!b) return;
    b.textContent = lang === 'en' ? 'EN' : 'TH';
    b.title = lang === 'en' ? 'Language: English (click for Thai)' : 'ภาษา: ไทย (คลิกเพื่อเปลี่ยนเป็นอังกฤษ)';
    b.setAttribute('aria-label', b.title);
  }
  function addToggle() {
    var gear = document.getElementById('btnRailSettings');
    if (!gear || document.getElementById('btnRailLang') || isPopout()) return;   // tool windows follow the main window
    var b = document.createElement('button');
    b.type = 'button';
    b.id = 'btnRailLang';
    b.className = 'rail-icon-btn';
    b.setAttribute('data-i18n-skip', '');
    b.style.cssText = 'margin-bottom:6px;font-size:13px;font-weight:800;letter-spacing:.04em;';
    b.addEventListener('click', function () { setLang(lang === 'en' ? 'th' : 'en'); });
    gear.parentNode.insertBefore(b, gear);
    paintToggle();
  }
  function askLanguage() {
    try { if (localStorage.getItem(KEY) || localStorage.getItem('bp3_lang_ask') !== '1' || isPopout()) return; } catch (e) { return; }
    if (document.getElementById('bp3LangAsk')) return;
    var wrap = document.createElement('div');
    wrap.id = 'bp3LangAsk';
    wrap.setAttribute('data-i18n-skip', '');
    wrap.setAttribute('role', 'dialog');
    wrap.setAttribute('aria-modal', 'true');
    wrap.setAttribute('aria-labelledby', 'bp3LangAskTitle');
    wrap.style.cssText = 'position:fixed;inset:0;z-index:2147483000;display:flex;align-items:center;justify-content:center;background:rgba(5,8,16,.72);font-family:inherit;';
    wrap.innerHTML = '<div style="width:min(420px,92vw);padding:28px 26px 24px;border-radius:16px;background:#1e1f22;border:1px solid rgba(255,255,255,.14);box-shadow:0 20px 60px rgba(0,0,0,.6);text-align:center;color:#f2f3f5;">'
      + '<div id="bp3LangAskTitle" style="font-size:20px;font-weight:800;margin-bottom:6px;">เลือกภาษา / Choose language</div>'
      + '<div style="font-size:13px;color:#b5bac1;margin-bottom:20px;">เปลี่ยนได้ทุกเมื่อที่ปุ่ม TH/EN เหนือไอคอนเฟือง<br>You can change it any time with the TH/EN button above the gear icon</div>'
      + '<div style="display:flex;gap:12px;justify-content:center;flex-wrap:wrap;">'
      + '<button type="button" data-lang="th" style="flex:1 1 150px;min-height:52px;border-radius:12px;border:2px solid #5865f2;background:#5865f2;color:#fff;font-size:17px;font-weight:800;cursor:pointer;">ภาษาไทย</button>'
      + '<button type="button" data-lang="en" style="flex:1 1 150px;min-height:52px;border-radius:12px;border:2px solid rgba(255,255,255,.25);background:transparent;color:#f2f3f5;font-size:17px;font-weight:800;cursor:pointer;">English</button>'
      + '</div></div>';
    wrap.addEventListener('click', function (e) {
      var t = e.target && e.target.closest && e.target.closest('button[data-lang]');
      if (!t) return;
      try { localStorage.removeItem('bp3_lang_ask'); localStorage.setItem('bp3_first_setup', 'ask'); } catch (er) {}
      wrap.remove();
      setLang(t.getAttribute('data-lang'));
      window.dispatchEvent(new Event('bp3:first-setup'));   // first_setup.js shows its button in the live chat
    });
    document.body.appendChild(wrap);
    try { wrap.querySelector('button[data-lang="th"]').focus(); } catch (e) {}
  }
  listeners.push(paintToggle);

  /* ---- OBS pages (Overlay, Dock, chat pages) have their own browser storage: the app tells them its language ---- */
  var isMainApp = function () { return !isPopout() && !!document.getElementById('btnRailSettings'); };
  var shared = null;
  function shareLang() {
    if (!isMainApp() || shared === lang) return;
    shared = lang;
    try { fetch('/api/ui-lang', {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify({lang: lang})}).then(function (r) { return r.text(); }).catch(function () {}); } catch (e) {}
    try { if (window.BP3Transport) window.BP3Transport.publish('UI_LANG', {lang: lang}); } catch (e) {}
  }
  listeners.push(shareLang);
  function followApp() {
    if (isMainApp() || isPopout()) return;
    var ask = function () {
      try { fetch('/api/ui-lang', {cache: 'no-store'}).then(function (r) { return r.json(); }).then(function (d) { if (d && (d.lang === 'en' || d.lang === 'th') && d.lang !== lang) setLang(d.lang); }).catch(function () {}); } catch (e) {}
    };
    ask();
    // pages with the live event relay switch at once; the others check now and then
    window.addEventListener('bp3:remote-event', function (e) {
      var it = e && e.detail;
      if (it && it.event === 'UI_LANG' && it.payload) setLang(it.payload.lang === 'en' ? 'en' : 'th');
    });
    setTimeout(function () { if (!window.BP3Transport) setInterval(ask, 15000); }, 3000);
  }

  var setupUi = function () { addToggle(); askLanguage(); followApp(); shareLang(); };
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', setupUi, {once: true}); else setupUi();

  if (lang === 'en') {
    document.documentElement.lang = 'en';
    // English start: hide the page until it is swapped (never longer than 3 s), so Thai does not flash
    var css = document.createElement('style');
    css.id = 'bp3-i18n-wait';
    css.textContent = 'body{opacity:0!important}';
    (document.head || document.documentElement).appendChild(css);
    var reveal = function () { var c = document.getElementById('bp3-i18n-wait'); if (c) c.remove(); };
    setTimeout(reveal, 3000);
    var go = function () { loadDict(function () { if (lang === 'en') { applyAll(); startObserver(); } reveal(); notify(); }); };
    if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', go, {once: true}); else go();
  }
})();
