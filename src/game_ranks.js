// Ranks of competitive games for the Game Result widget (v3.177). One game per session (chosen when a new day starts);
// a rank is one index into that game's ladder, lowest first, -1 = not ranked yet. The emblems are drawn here (our own
// shapes in each tier's colour), never the games' artwork. Loaded by the overlay, the Composer, the Dock and the log page.
(function () {
  'use strict';
  // div: how the divisions inside a tier are written. 'n+' 1→n, 'n-' n→1, 'r-' roman IV→I, 'r+' roman I→IV, 's+' ★1→★n
  // (div2: a different way for the tiers that need it, e.g. Tekken's God of Destruction I→VII). Ladders from late 2026.
  // tiers: [name, colour, divisions (0 = none), top (a leaderboard tier)]
  const G = (id, name, shape, div, pts, tiers, div2) => ({ id, name, shape, div, pts, tiers, div2 });
  const GAMES = [
    G('valorant', 'VALORANT', 'gem', 'n+', 'RR', [['Iron', '#7c7f86', 3], ['Bronze', '#b7793e', 3], ['Silver', '#c9d1d9', 3], ['Gold', '#e8b54a', 3], ['Platinum', '#3fb7c4', 3], ['Diamond', '#c58cf2', 3], ['Ascendant', '#2fa86b', 3], ['Immortal', '#d6455d', 3], ['Radiant', '#fff3a8', 0, 1]]),
    G('cs2', 'Counter-Strike 2', 'badge', '', '', [['Silver I', '#9aa4ad'], ['Silver II', '#9aa4ad'], ['Silver III', '#9aa4ad'], ['Silver IV', '#9aa4ad'], ['Silver Elite', '#a9b3bc'], ['Silver Elite Master', '#b8c2cb'], ['Gold Nova I', '#d9b44a'], ['Gold Nova II', '#d9b44a'], ['Gold Nova III', '#d9b44a'], ['Gold Nova Master', '#e6c25a'], ['Master Guardian I', '#5b8fd6'], ['Master Guardian II', '#5b8fd6'], ['Master Guardian Elite', '#6a9ce0'], ['Distinguished Master Guardian', '#7aa8e8'], ['Legendary Eagle', '#c7cfd8'], ['Legendary Eagle Master', '#d5dce4'], ['Supreme Master First Class', '#b06cd6'], ['The Global Elite', '#e8c25a', 0, 1]]),
    G('cs2premier', 'CS2 Premier', 'octa', '', 'CS Rating', [['0 – 4,999', '#b0c3d9'], ['5,000 – 9,999', '#8cc6ff'], ['10,000 – 14,999', '#6a7dff'], ['15,000 – 19,999', '#c166ff'], ['20,000 – 24,999', '#f03cff'], ['25,000 – 29,999', '#eb4b4b'], ['30,000+', '#ffd700', 0, 1]]),
    G('apex', 'Apex Legends', 'crest', 'r-', 'RP', [['Rookie', '#8a7f74', 4], ['Bronze', '#a86a3d', 4], ['Silver', '#b9c2c9', 4], ['Gold', '#e2b13c', 4], ['Platinum', '#4fb3c9', 4], ['Diamond', '#4f8fe8', 4], ['Master', '#a24be0'], ['Apex Predator', '#d6343a', 0, 1]]),
    G('overwatch', 'Overwatch', 'round', 'n-', '', [['Bronze', '#9c6b3f', 5], ['Silver', '#c3c9cf', 5], ['Gold', '#e6be5a', 5], ['Platinum', '#b7d3e0', 5], ['Emerald', '#2fbf71', 5], ['Diamond', '#6fa8ff', 5], ['Master', '#e0e7ef', 5], ['Grandmaster', '#9b6bff', 5], ['Champion', '#ff9f2a', 5], ['Top 500', '#ffd84a', 0, 1]]),
    G('sf6', 'Street Fighter 6', 'shield', 's+', 'LP', [['Rookie', '#9aa0a6', 5], ['Iron', '#6d6f73', 5], ['Bronze', '#b0703c', 5], ['Silver', '#c8d0d8', 5], ['Gold', '#f0c24b', 5], ['Platinum', '#5fd0d8', 5], ['Diamond', '#9b7bff', 5], ['Master', '#e44b8d'], ['High Master', '#ff7a3c'], ['Grand Master', '#e83b3b'], ['Ultimate Master', '#8a2be2'], ['Legend', '#ffd84a', 0, 1]]),
    G('tekken8', 'TEKKEN 8', 'spade', '', '', [['Beginner', '#9aa0a6'], ['1st Dan', '#9aa0a6'], ['2nd Dan', '#9aa0a6'], ['Fighter', '#4fc3d9'], ['Strategist', '#4fc3d9'], ['Combatant', '#4fc3d9'], ['Brawler', '#59b85a'], ['Ranger', '#59b85a'], ['Cavalry', '#59b85a'], ['Warrior', '#e8c53a'], ['Assailant', '#e8c53a'], ['Dominator', '#e8c53a'], ['Vanquisher', '#e8842a'], ['Destroyer', '#e8842a'], ['Eliminator', '#e8842a'], ['Garyu', '#d8403a'], ['Shinryu', '#d8403a'], ['Tenryu', '#d8403a'], ['Mighty Ruler', '#8e4fd6'], ['Flame Ruler', '#8e4fd6'], ['Battle Ruler', '#8e4fd6'], ['Fujin', '#3a6fe0'], ['Raijin', '#3a6fe0'], ['Kishin', '#3a6fe0'], ['Bushin', '#3a6fe0'], ['Tekken King', '#e0b040'], ['Tekken Emperor', '#e0b040'], ['Tekken God', '#f3dc8a'], ['Tekken God Supreme', '#f3dc8a'], ['God of Destruction', '#fff1c0', 7], ['God of Destruction ∞', '#fff7da', 0, 1]], 'r+'),
    G('rov', 'RoV', 'shield', 'r-', '★', [['Bronze', '#a86b3c', 3], ['Silver', '#b8c3cc', 3], ['Gold', '#e6b440', 4], ['Platinum', '#47c0c9', 4], ['Diamond', '#5a8cff', 5], ['Commander', '#b05ee0', 5], ['Conqueror', '#e8463c'], ['Overlord Conqueror', '#ff7a2a'], ['Supreme Conqueror', '#ffb020'], ['Immortal Conqueror', '#ffe27a', 0, 1]]),
    G('mlbb', 'Mobile Legends', 'crest', 'r-', '★', [['Warrior', '#8b7a5a', 3], ['Elite', '#9bb0b8', 3], ['Master', '#e0b85a', 4], ['Grandmaster', '#c98a3a', 5], ['Epic', '#3fa86a', 5], ['Legend', '#d7a23a', 5], ['Mythic', '#9a4fe0'], ['Mythical Honor', '#b45cff'], ['Mythical Glory', '#ff9a2a'], ['Mythical Immortal', '#ff4b4b', 0, 1]]),
    G('lol', 'League of Legends', 'hex', 'r-', 'LP', [['Iron', '#5e5759', 4], ['Bronze', '#8c5a3c', 4], ['Silver', '#9aa4af', 4], ['Gold', '#c89b3c', 4], ['Platinum', '#4e9996', 4], ['Emerald', '#2aa86a', 4], ['Diamond', '#576bce', 4], ['Master', '#9d48e0'], ['Grandmaster', '#cd4545'], ['Challenger', '#f4c874', 0, 1]]),
    G('wildrift', 'Wild Rift', 'hex', 'r-', '', [['Iron', '#5e5759', 4], ['Bronze', '#8c5a3c', 4], ['Silver', '#9aa4af', 4], ['Gold', '#c89b3c', 4], ['Platinum', '#4e9996', 4], ['Emerald', '#2aa86a', 4], ['Diamond', '#576bce', 4], ['Master', '#9d48e0'], ['Grandmaster', '#cd4545'], ['Challenger', '#f4c874'], ['Sovereign', '#ffe9a8', 0, 1]]),
    G('rivals', 'Marvel Rivals', 'gem', 'r-', '', [['Bronze', '#a8703f', 3], ['Silver', '#b9c4cc', 3], ['Gold', '#e8b94a', 3], ['Platinum', '#58c7c7', 3], ['Diamond', '#5a8bff', 3], ['Grandmaster', '#a256e8', 3], ['Celestial', '#ff7ad1', 3], ['Eternity', '#e84a4a'], ['One Above All', '#ffd95a', 0, 1]]),
    G('r6', 'Rainbow Six Siege X', 'badge', 'r-', 'RP', [['Copper', '#9b3d2a', 5], ['Bronze', '#a86d3f', 5], ['Silver', '#b5bec6', 5], ['Gold', '#e3b746', 5], ['Platinum', '#3fbfb8', 5], ['Emerald', '#28b56a', 5], ['Diamond', '#a77bf0', 5], ['Champion', '#d8265f', 0, 1]]),
    G('rocketleague', 'Rocket League', 'octa', 'r+', '', [['Bronze', '#a5683a', 3], ['Silver', '#c0c6cc', 3], ['Gold', '#e3b23c', 3], ['Platinum', '#5fc8e0', 3], ['Diamond', '#3d6fe0', 3], ['Champion', '#9b59e0', 3], ['Grand Champion', '#e0404a', 3], ['Supersonic Legend', '#f2f2f2', 0, 1]]),
    G('dota2', 'Dota 2', 'round', 's+', 'MMR', [['Herald', '#7a8a6a', 5], ['Guardian', '#8fa0a8', 5], ['Crusader', '#4f9a8a', 5], ['Archon', '#5a8fd0', 5], ['Legend', '#b8a04a', 5], ['Ancient', '#d0884a', 5], ['Divine', '#c060e0', 5], ['Immortal', '#e8c060', 0, 1]]),
    G('pubg', 'PUBG: Battlegrounds', 'badge', 'r-', 'RP', [['Bronze', '#a86f45', 4], ['Silver', '#b8c0c8', 4], ['Gold', '#e2b84a', 4], ['Platinum', '#4fbfb3', 4], ['Crystal', '#7fe0ff', 4], ['Diamond', '#5f7fff', 4], ['Master', '#b45ce8'], ['Survivor', '#ff5a3a', 0, 1]]),
    G('pubgm', 'PUBG Mobile', 'shield', 'r-', '', [['Bronze', '#a8703f', 5], ['Silver', '#b8c2cc', 5], ['Gold', '#e6b84a', 5], ['Platinum', '#4fc0c8', 5], ['Diamond', '#6a9cff', 5], ['Crown', '#b05ce8', 5], ['Ace', '#e84a4a'], ['Ace Master', '#ff7a2a'], ['Ace Dominator', '#ffb52a'], ['Conqueror', '#ffe07a', 0, 1]]),
    G('freefire', 'Free Fire', 'spade', 'r+', 'RP', [['Bronze', '#a86b3c', 3], ['Silver', '#b8c4cc', 3], ['Gold', '#e6b440', 4], ['Platinum', '#47c8d0', 5], ['Diamond', '#6f7dff', 5], ['Heroic', '#e8403a'], ['Elite Heroic', '#e8403a'], ['Master', '#ff8a1f'], ['Elite Master', '#ff8a1f'], ['Grandmaster', '#ffd23f', 0, 1]]),
    G('fortnite', 'Fortnite', 'gem', 'r+', '', [['Bronze', '#a8703f', 3], ['Silver', '#b8c4cc', 3], ['Gold', '#e8b84a', 3], ['Platinum', '#5fd0e0', 3], ['Diamond', '#4a7cff', 3], ['Elite', '#c9c9c9', 3], ['Champion', '#ff6a2a', 3], ['Unreal', '#b26bff', 0, 1]]),
    G('deadlock', 'Deadlock', 'octa', 'r+', '', [['Initiate', '#8a7a6a', 6], ['Seeker', '#a0703a', 6], ['Alchemist', '#4fa87a', 6], ['Arcanist', '#4f9ad0', 6], ['Ritualist', '#8a5ad0', 6], ['Emissary', '#d05a8a', 6], ['Archon', '#e0a03a', 6], ['Oracle', '#d0403a', 6], ['Phantom', '#6a4fe0', 6], ['Ascendant', '#e8d07a', 6], ['Eternus', '#f4f4f4', 6, 1]])
  ];
  const ROMAN = ['', 'I', 'II', 'III', 'IV', 'V', 'VI', 'VII', 'VIII', 'IX', 'X'];
  const divLabel = (style, k, n) => style === 'n-' ? String(n - k) : style === 'r-' ? ROMAN[n - k] : style === 'r+' ? ROMAN[k + 1] : style === 's+' ? '★' + (k + 1) : String(k + 1);
  const cache = {};
  // the owner's own games (Custom game page): { id: 'cg…', name, ranks: [{ id, name, div }] } lowest first, one machine each.
  // A rank's picture is 't<rank id>'; without one only its name shows (no icon).
  let CUSTOM = [];
  const all = () => CUSTOM.concat(GAMES);
  function setCustom(list) {
    const next = Array.isArray(list) ? list.filter(g => g && /^cg[\w-]+$/.test(g.id) && Array.isArray(g.ranks)).map(g => ({ id: g.id, name: String(g.name || 'Custom game'), custom: true, ranks: g.ranks })) : [];
    if (JSON.stringify(next) === JSON.stringify(CUSTOM)) return false;
    CUSTOM.forEach(g => { delete cache[g.id]; }); next.forEach(g => { delete cache[g.id]; });
    CUSTOM = next; return true;
  }
  function customSteps(g) {
    const out = [], n = g.ranks.length;
    g.ranks.forEach((r, ri) => {
      const d = r.div >= 2 ? r.div : 0, f = n > 1 ? ri / (n - 1) : 1;
      if (!d) out.push({ tier: r.id, name: r.name, div: '', label: r.name, color: '#9ca3af', f, top: false, custom: true });
      else for (let k = 0; k < d; k++) out.push({ tier: r.id, name: r.name, div: String(k + 1), label: r.name + ' ' + (k + 1), color: '#9ca3af', f, top: false, custom: true });
    });
    return out;
  }
  function steps(gid) {
    if (cache[gid]) return cache[gid];
    const cg = CUSTOM.find(x => x.id === gid); if (cg) return (cache[gid] = customSteps(cg));
    const g = GAMES.find(x => x.id === gid); if (!g) return [];
    const out = [], nt = g.tiers.length;
    g.tiers.forEach((t, ti) => {
      const n = t[2] || 0, f = nt > 1 ? ti / (nt - 1) : 1;
      if (!n) out.push({ tier: ti, name: t[0], div: '', label: t[0], color: t[1], f, top: !!t[3] });
      else for (let k = 0; k < n; k++) { const d = divLabel(g.div2 || g.div, k, n); out.push({ tier: ti, name: t[0], div: d, label: t[0] + ' ' + d, color: t[1], f, top: !!t[3] }); }
    });
    return (cache[gid] = out);
  }
  const game = (gid) => all().find(x => x.id === gid) || null;
  const step = (gid, i) => (i >= 0 && steps(gid)[i]) || null;
  const label = (gid, i) => { const s = step(gid, i); return s ? s.label : 'Unranked'; };
  // colour helpers
  const hex = (c) => { const m = /^#?([0-9a-f]{6})$/i.exec(c || ''); const n = m ? parseInt(m[1], 16) : 0x888888; return [n >> 16, (n >> 8) & 255, n & 255]; };
  const mix = (c, to, a) => { const x = hex(c), y = hex(to); return '#' + x.map((v, i) => Math.round(v + (y[i] - v) * a).toString(16).padStart(2, '0')).join(''); };
  // our own emblem shapes (viewBox -6 -6 60 60): each game keeps one shape so ranks never look mixed
  const SHAPES = {
    shield: 'M24 3L41 9.5V23c0 10-7 17.6-17 21.5C14 40.6 7 33 7 23V9.5z',
    hex: 'M24 2.5L42.5 13v22L24 45.5 5.5 35V13z',
    gem: 'M24 2L45 24 24 46 3 24z',
    badge: 'M7 5h34v25L24 45 7 30z',
    octa: 'M16.5 3h15L45 16.5v15L31.5 45h-15L3 31.5v-15z',
    crest: 'M24 2l16 8-2.5 25L24 46 10.5 35 8 10z',
    round: 'M24 3a21 21 0 110 42 21 21 0 010-42z',
    spade: 'M24 2c9 8 19 14 19 25a9 9 0 01-15 6.7L30 45H18l2-11.3A9 9 0 015 27C5 16 15 10 24 2z'
  };
  const SYMS = [
    'M16 25l8-6 8 6v4l-8-6-8 6z',
    'M16 21l8-6 8 6v4l-8-6-8 6zM16 29l8-6 8 6v4l-8-6-8 6z',
    'M16 17l8-6 8 6v4l-8-6-8 6zM16 25l8-6 8 6v4l-8-6-8 6zM16 33l8-6 8 6v4l-8-6-8 6z',
    'M24 13l9 11-9 11-9-11z',
    'M24 12l3.3 7 7.7.9-5.7 5.2 1.6 7.6L24 29l-6.9 3.7 1.6-7.6-5.7-5.2 7.7-.9z',
    'M24 9l4 8.6 9.4 1-7 6.4 2 9.3L24 29.6l-8.4 4.7 2-9.3-7-6.4 9.4-1z'
  ];
  const WING = 'M6 16C1 15-2 12-4 9c0 6 2 10 5 12-3 0-5-1-6-2 1 5 4 8 9 9-2 1-4 1-6 1 3 3 7 4 9 3z';
  // the owner's own pictures (Composer > Game Result > รูป Rank ของตัวเอง): { game: { key: version } }, one machine each.
  // key 's<step>' wins over 't<tier>'; 'u0' = Unranked. Without one, our own drawing.
  let IMGS = {};
  function imgKey(gid, i) {
    const m = IMGS[gid]; if (!m) return '';
    if (i < 0) return m.u0 != null ? 'u0' : '';
    const s = step(gid, i); if (!s) return '';
    return m['s' + i] != null ? 's' + i : m['t' + s.tier] != null ? 't' + s.tier : '';
  }
  const imgUrl = (gid, k) => `/api/rank-img/file?g=${encodeURIComponent(gid)}&k=${k}&v=${IMGS[gid][k]}`;
  function setImgs(m, games) {
    const next = m && typeof m === 'object' ? m : {};
    const gch = games !== undefined && setCustom(games);
    if (!gch && JSON.stringify(next) === JSON.stringify(IMGS)) return;
    IMGS = next;
    try { window.dispatchEvent(new CustomEvent('bp3:rank-imgs')); } catch (_) {}
  }
  function loadImgs() {
    if (!/^https?:$/.test(location.protocol)) return Promise.resolve();
    return fetch('/api/rank-img', { cache: 'no-store' }).then(r => r.json()).then(d => { if (d && d.imgs) setImgs(d.imgs, d.games); }).catch(() => {});
  }
  loadImgs();
  window.addEventListener('bp3:remote-event', (e) => { const d = e.detail || {}; if (d.event === 'RANK_IMG_UPDATE' && d.payload) setImgs(d.payload.imgs, d.payload.games); });
  // pages that get no live events (the Dock) look again now and then, and when shown
  setInterval(() => { if (!document.hidden) loadImgs(); }, 60000);
  document.addEventListener('visibilitychange', () => { if (!document.hidden) loadImgs(); });
  function emblem(gid, i, cls) {
    const ik = imgKey(gid, i);
    if (ik) return `<svg class="${cls || 'rk-emb'}" viewBox="-6 -7 60 60" aria-hidden="true"><image href="${imgUrl(gid, ik)}" x="-6" y="-7" width="60" height="60" preserveAspectRatio="xMidYMid meet"/></svg>`;
    const g = game(gid);
    if (g && g.custom) return '';   // the owner's own game without a picture: the rank name alone
    return drawn(gid, i, cls);
  }
  // our own drawing of a rank
  function drawn(gid, i, cls) {
    const g = game(gid), s = step(gid, i);
    const c = s ? s.color : '#6b7280', dark = mix(c, '#000000', .5), light = mix(c, '#ffffff', .55);
    const shape = SHAPES[(g && g.shape) || 'shield'] || SHAPES.shield, f = s ? s.f : 0;
    const sym = s ? SYMS[Math.min(SYMS.length - 1, Math.round(f * (SYMS.length - 1)))] : '';
    let o = '';
    if (s && f >= .55) o += `<path d="${WING}" fill="${light}" stroke="${dark}" stroke-width="1.2"/><path d="${WING}" transform="matrix(-1 0 0 1 48 0)" fill="${light}" stroke="${dark}" stroke-width="1.2"/>`;
    o += `<path d="${shape}" fill="${c}" stroke="${dark}" stroke-width="2.2" stroke-linejoin="round"/>`;
    o += `<path d="${shape}" transform="translate(24 24) scale(.72) translate(-24 -24)" fill="${dark}" opacity=".55"/>`;
    o += s ? `<path d="${sym}" fill="${light}"/>` : `<path d="M20 20a4 4 0 118 0c0 3-4 3-4 6M24 31v1" fill="none" stroke="#d1d5db" stroke-width="2.6" stroke-linecap="round"/>`;
    if (s && (f >= .85 || s.top)) o += `<path d="M14 4L16 -4 20.5 1 24 -6 27.5 1 32 -4 34 4z" fill="#ffd966" stroke="${dark}" stroke-width="1.2" stroke-linejoin="round"/>`;
    return `<svg class="${cls || 'rk-emb'}" viewBox="-6 -7 60 60" aria-hidden="true">${o}</svg>`;
  }
  const esc = (v) => String(v == null ? '' : v).replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
  // <option>s of one game's ladder, highest first (the list is long; the top is what most people look for)
  function options(gid, sel) {
    const st = steps(gid); let html = `<option value="-1"${sel < 0 ? ' selected' : ''}>Unranked</option>`, tier = -1, open = false;
    for (let i = st.length - 1; i >= 0; i--) {
      const s = st[i];
      if (s.tier !== tier) { if (open) html += '</optgroup>'; html += `<optgroup label="${esc(s.name)}">`; open = true; tier = s.tier; }
      html += `<option value="${i}"${i === sel ? ' selected' : ''}>${esc(s.label)}</option>`;
    }
    return html + (open ? '</optgroup>' : '');
  }
  // ── type-to-search game picker (the list is long): a box to type in, the games that match below it ──
  const ALIAS = {
    valorant: 'valo vl วาโล วาโลแรนท์', cs2: 'cs cs2 csgo counter strike เคาเตอร์ ซีเอส', cs2premier: 'cs cs2 premier counter strike พรีเมียร์ ซีเอส',
    apex: 'apex legends เอเพ็กซ์', overwatch: 'ow ow2 โอเวอร์วอช', sf6: 'sf sf6 street fighter สตรีทไฟท์เตอร์', tekken8: 'tekken tk เทคเค่น',
    rov: 'rov aov arena of valor realm of valor ร็อฟ โรฟ', mlbb: 'ml mlbb mobile legends bang bang โมบาย เอ็มแอล', lol: 'lol league of legends ลีก',
    wildrift: 'wr wild rift lol mobile ไวลด์ริฟ', rivals: 'mr marvel rivals มาร์เวล', r6: 'r6 rainbow six siege เรนโบว์',
    rocketleague: 'rl rocket league ร็อคเก็ต', dota2: 'dota dota2 โดต้า', pubg: 'pubg battlegrounds พับจี', pubgm: 'pubg mobile pubgm พับจีโมบาย',
    freefire: 'ff free fire ฟีฟาย ฟรีฟาย', fortnite: 'fn fortnite ฟอร์ทไนท์', deadlock: 'deadlock เดดล็อก'
  };
  const norm = (v) => String(v || '').toLowerCase().replace(/[\s\-:_.'’]/g, '');
  function findGames(q) {
    const n = norm(q); if (!n) return all();
    const score = (g) => { const nm = norm(g.name), al = String(ALIAS[g.id] || '').split(' ').map(norm);
      return nm.startsWith(n) ? 0 : al.some(a => a.startsWith(n)) ? 1 : nm.includes(n) ? 2 : al.some(a => a.includes(n)) || norm(ALIAS[g.id]).includes(n) ? 3 : 9; };
    return all().map(g => [g, score(g)]).filter(x => x[1] < 9).sort((a, b) => a[1] - b[1]).map(x => x[0]);
  }
  function pickerCss() {
    if (document.getElementById('rkGpCss')) return;
    const st = document.createElement('style'); st.id = 'rkGpCss';
    st.textContent = `.rk-gp{position:relative;flex:1;min-width:0}.rk-gp-in{width:100%;box-sizing:border-box;padding:6px 28px 6px 9px;border-radius:7px;border:1px solid rgba(255,255,255,.18);background:rgba(0,0,0,.35);color:inherit;font:inherit;font-size:13px;outline:none}
.rk-gp-in:focus{border-color:#38bdf8}.rk-gp::after{content:'🔍';position:absolute;right:8px;top:50%;transform:translateY(-50%);font-size:11px;opacity:.6;pointer-events:none}
.rk-gp-list{position:absolute;left:0;right:0;top:calc(100% + 3px);z-index:50;max-height:240px;overflow-y:auto;background:#151a24;border:1px solid rgba(255,255,255,.18);border-radius:8px;box-shadow:0 8px 20px rgba(0,0,0,.5);padding:3px}
.rk-gp-list[hidden]{display:none}.rk-gp-it{display:flex;align-items:center;gap:7px;width:100%;padding:5px 7px;border:0;border-radius:6px;background:none;color:#e5e7eb;font:inherit;font-size:13px;text-align:left;cursor:pointer}
.rk-gp-it svg{width:22px;height:22px;flex:none}.rk-gp-own{width:22px;flex:none;text-align:center;font-size:14px}.rk-gp-it.on,.rk-gp-it:hover{background:rgba(56,189,248,.18)}.rk-gp-it.sel{font-weight:700}.rk-gp-none{padding:7px;font-size:12px;opacity:.6}
.rk-cfg{display:flex;flex-direction:column;gap:7px;font-size:12.5px}.rk-cfg-step{display:flex;align-items:center;gap:6px;font-weight:700;margin-top:2px}
.rk-cfg-n{display:inline-grid;place-items:center;width:18px;height:18px;border-radius:50%;background:rgba(56,189,248,.25);color:#7dd3fc;font-size:11px}
.rk-cfg-own{align-self:flex-start;font:inherit;font-size:12px;padding:4px 10px;border-radius:7px;border:1px dashed rgba(148,163,184,.5);background:none;color:inherit;cursor:pointer;opacity:.85}.rk-cfg-own:hover{opacity:1;border-color:#38bdf8}
.rk-cfg-row{display:flex;align-items:center;gap:5px}.rk-cfg-emb{width:28px;height:28px;flex:none}.rk-cfg-who{flex:none;max-width:80px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;font-size:12px}
.rk-cfg-pick{flex:1 1 0;min-width:0;font:inherit;font-size:12.5px;padding:4px 6px;border-radius:7px;border:1px solid rgba(148,163,184,.4);background:rgba(15,23,42,.85);color:inherit}
.rk-cfg-row button{flex:none;font:inherit;font-size:11px;padding:4px 7px;border-radius:7px;border:1px solid rgba(148,163,184,.4);background:rgba(15,23,42,.6);color:inherit;cursor:pointer}.rk-cfg-row button:disabled{opacity:.35;cursor:default}
.rk-modal-bg{position:fixed;inset:0;z-index:2147483600;display:flex;align-items:center;justify-content:center;background:rgba(0,0,0,.6)}
.rk-modal{width:min(360px,92vw);box-sizing:border-box;padding:16px;border-radius:12px;background:#151a24;border:1px solid rgba(251,191,36,.5);box-shadow:0 12px 32px rgba(0,0,0,.6);color:#e5e7eb;font-size:13px;display:flex;flex-direction:column;gap:8px}
.rk-modal-t{font-weight:800;font-size:15px}.rk-modal-x{font-weight:600;color:#fde68a}.rk-modal-sub{font-size:12px;opacity:.75}
.rk-modal-btns{display:flex;gap:8px;justify-content:flex-end;margin-top:6px}.rk-modal-btns button{font:inherit;font-size:13px;padding:7px 14px;border-radius:8px;border:1px solid rgba(148,163,184,.4);background:rgba(15,23,42,.7);color:inherit;cursor:pointer}
.rk-modal-btns .rk-modal-yes{border-color:#f59e0b;background:rgba(245,158,11,.25);color:#fde68a;font-weight:700}`;
    document.head.appendChild(st);
  }
  const pickerHtml = (cls) => `<div class="rk-gp ${cls || ''}"><input type="text" class="rk-gp-in" autocomplete="off" autocorrect="off" spellcheck="false" placeholder="พิมพ์ชื่อเกม..." aria-label="ค้นหาเกม"><div class="rk-gp-list" hidden></div></div>`;
  // root: the .rk-gp element; onPick(gid) when a game is picked
  function bindPicker(root, sel, onPick) {
    pickerCss();
    const inp = root.querySelector('.rk-gp-in'), list = root.querySelector('.rk-gp-list');
    let cur = sel, hits = [], hi = 0;
    const show = (q) => {
      hits = findGames(q); hi = 0;
      list.innerHTML = hits.length ? hits.map((g, i) => `<button type="button" class="rk-gp-it${i === hi ? ' on' : ''}${g.id === cur ? ' sel' : ''}" data-g="${g.id}" tabindex="-1">${emblem(g.id, steps(g.id).length - 1, 'rk-gp-emb') || '<span class="rk-gp-own">🛠</span>'}<span>${esc(g.name)}</span></button>`).join('')
        : '<div class="rk-gp-none">ไม่พบเกม</div>';
      list.hidden = false;
    };
    const mark = () => list.querySelectorAll('.rk-gp-it').forEach((b, i) => { b.classList.toggle('on', i === hi); if (i === hi) b.scrollIntoView({ block: 'nearest' }); });
    const pick = (gid) => { if (!game(gid)) return; cur = gid; inp.value = game(gid).name; list.hidden = true; root.dataset.g = gid; onPick && onPick(gid); };
    inp.value = game(sel) ? game(sel).name : ''; root.dataset.g = sel || '';
    inp.addEventListener('focus', () => { inp.select(); show(''); });
    inp.addEventListener('input', () => show(inp.value));
    inp.addEventListener('keydown', (e) => {
      if (e.key === 'ArrowDown' || e.key === 'ArrowUp') { e.preventDefault(); if (list.hidden) show(inp.value); else if (hits.length) { hi = (hi + (e.key === 'ArrowDown' ? 1 : hits.length - 1)) % hits.length; mark(); } }
      else if (e.key === 'Enter') { e.preventDefault(); if (hits[hi]) { pick(hits[hi].id); inp.blur(); } }
      else if (e.key === 'Escape') { list.hidden = true; inp.value = game(cur) ? game(cur).name : ''; inp.blur(); }
    });
    list.addEventListener('mousedown', (e) => e.preventDefault());   // keep the box focused while clicking an item
    list.addEventListener('click', (e) => { const b = e.target.closest('[data-g]'); if (b) { pick(b.dataset.g); inp.blur(); } });
    inp.addEventListener('blur', () => setTimeout(() => { list.hidden = true; inp.value = game(cur) ? game(cur).name : ''; }, 120));
  }
  const gameOptions = (sel) => all().map(g => `<option value="${g.id}"${g.id === sel ? ' selected' : ''}>${esc(g.name)}</option>`).join('');
  // the "new day" panel (Dock and Composer): show the rank or not, which game, and the rank each counter starts at.
  // keys: [{ k: '' or a role id, name }]. go(rankBody) is called with what to send as { action: 'reset', rank }.
  // 🔄 เริ่มวันใหม่: only the day's numbers go to the history; the rank stays as it is (set in the Rank section)
  function resetPanel(root, st, keys, go, cancel) {
    const rk = (st && st.rank) || {}, on = !!(rk.on && game(rk.game));
    root.innerHTML = `<div class="rk-reset">
        <div class="rk-reset-t">🔄 เริ่มวันใหม่</div>
        <div class="rk-reset-sub">ยอดวันนี้จะเก็บลงประวัติ แล้วเริ่มนับใหม่จากศูนย์</div>
        ${on ? `<div class="rk-reset-hint">Rank ${esc(game(rk.game).name)} ไปต่อจากตอนนี้</div>` : ''}
        <div class="rk-reset-btns"><button type="button" class="rk-cancel">ยกเลิก</button><button type="button" class="rk-go">เริ่มวันใหม่</button></div>
      </div>`;
    root.querySelector('.rk-cancel').addEventListener('click', () => cancel && cancel());
    root.querySelector('.rk-go').addEventListener('click', () => go());
  }
  // a small question box in the page (never the browser's own popup); resolves true for yes
  function askModal(o) {
    pickerCss();
    return new Promise((done) => {
      const bg = document.createElement('div'); bg.className = 'rk-modal-bg';
      bg.innerHTML = `<div class="rk-modal" role="dialog" aria-modal="true"><div class="rk-modal-t">${esc(o.title)}</div><div class="rk-modal-x">${esc(o.text)}</div>${o.sub ? `<div class="rk-modal-sub">${esc(o.sub)}</div>` : ''}
        <div class="rk-modal-btns"><button type="button" class="rk-modal-no">${esc(o.no)}</button><button type="button" class="rk-modal-yes">${esc(o.yes)}</button></div></div>`;
      const end = (v) => { document.removeEventListener('keydown', key, true); bg.remove(); done(v); };
      const key = (e) => { if (e.key === 'Escape') { e.preventDefault(); e.stopPropagation(); end(false); } };
      bg.addEventListener('click', (e) => { if (e.target === bg) end(false); });
      bg.querySelector('.rk-modal-no').addEventListener('click', () => end(false));
      bg.querySelector('.rk-modal-yes').addEventListener('click', () => end(true));
      document.addEventListener('keydown', key, true);
      document.body.appendChild(bg); bg.querySelector('.rk-modal-no').focus();
    });
  }
  // 🏅 Rank: 1) show it or not  2) which game (search box)  3) the rank now (per role in Role mode)
  // post(body) sends to /api/game-result and gives back the new state; the panel then draws itself again
  function setupPanel(root, st, keys, post) {
    pickerCss();
    const draw = (st) => {
      const rk = (st && st.rank) || {}, gid = game(rk.game) ? rk.game : '', on = !!(rk.on && gid);
      const curOf = (k) => rk.cur && rk.cur[k] != null ? rk.cur[k] : -1;
      root.innerHTML = `<div class="rk-cfg">
          <label class="rk-reset-chk"><input type="checkbox" class="rk-cfg-on"${on ? ' checked' : ''}><span>แสดง Rank</span></label>
          <div class="rk-cfg-step"><span class="rk-cfg-n">1</span><span>เกมที่เล่น</span></div>
          ${pickerHtml('rk-cfg-game')}
          <button type="button" class="rk-cfg-own" title="ตั้งชื่อเกมเอง สร้าง Rank และใส่รูปเอง">🛠 สร้างเกมของตัวเอง</button>
          ${gid ? `<div class="rk-cfg-step"><span class="rk-cfg-n">2</span><span>Rank ตอนนี้</span></div>
          ${keys.map(x => { const c = curOf(x.k), last = steps(gid).length - 1;
            return `<div class="rk-cfg-row" data-k="${esc(x.k)}">${emblem(gid, c, 'rk-cfg-emb')}${x.name ? `<span class="rk-cfg-who">${esc(x.name)}</span>` : ''}<select class="rk-cfg-pick">${options(gid, c)}</select>`
              + `<button type="button" class="rk-cfg-dn" title="แร๊งลง"${c < 0 ? ' disabled' : ''}>▼</button><button type="button" class="rk-cfg-up" title="แร๊งขึ้น"${c >= last ? ' disabled' : ''}>▲</button></div>`; }).join('')}
          ${on ? '' : '<div class="rk-reset-hint">ติ๊ก "แสดง Rank" เพื่อให้ขึ้นบนจอ</div>'}` : '<div class="rk-reset-hint">พิมพ์ชื่อเกมแล้วเลือก จากนั้นเลือก Rank ตอนนี้ของคุณ</div>'}
        </div>`;
      const send = (b) => Promise.resolve(post(b)).then(n => { if (n && n.rank) draw(n); });
      root.querySelector('.rk-cfg-on').addEventListener('change', (e) => {
        if (e.target.checked && !gid) { e.target.checked = false; root.querySelector('.rk-gp-in').focus(); return; }
        send({ action: 'rank_cfg', on: e.target.checked });
      });
      root.querySelector('.rk-cfg-own').addEventListener('click', () => {
        const x = window.open('/rank_games.html', 'bp3_rank_games', 'width=880,height=820,menubar=no,toolbar=no,status=no,resizable=yes'); try { x && x.focus(); } catch (_) {}
      });
      bindPicker(root.querySelector('.rk-cfg-game'), gid, (g) => {
        if (g === gid) return;
        // the numbers right now (this panel may have been drawn before the last Win / Lose)
        fetch('/api/game-result', { cache: 'no-store' }).then(r => r.json()).catch(() => st).then((now) => {
        now = now && now.rank ? now : st;
        const w = (now && now.wins) || 0, l = (now && now.losses) || 0;
        if (!gid || !(w || l)) { send({ action: 'rank_cfg', game: g, on: true }); return; }
        // games were played today: another game means starting the count again, so ask first
        askModal({ title: `เปลี่ยนเกมเป็น ${game(g).name}?`, text: 'หากเปลี่ยนเกม จะต้องรีเซ็ตคะแนนทั้งหมด',
          sub: `ยอดวันนี้ ${w}W ${l}L จะเก็บลงประวัติ แล้วเริ่มนับใหม่จากศูนย์`, yes: 'ใช่ เปลี่ยนเกม', no: 'ไม่ใช่' })
          .then(ok => { if (ok) send({ action: 'reset', rank: { on: true, game: g, cur: {} } }); else draw(now); });
        });
      });
      root.querySelectorAll('.rk-cfg-row').forEach(r => {
        const k = r.dataset.k, sel = r.querySelector('select');
        const set = (i) => send({ action: 'rank_cfg', cur: { [k]: i } });
        sel.addEventListener('change', () => set(Number(sel.value)));
        r.querySelector('.rk-cfg-dn').addEventListener('click', () => set(Math.max(-1, Number(sel.value) - 1)));
        r.querySelector('.rk-cfg-up').addEventListener('click', () => set(Number(sel.value) + 1));
      });
    };
    draw(st);
  }
  // the owner's picture for one key: a 250 x 250 WebP made here in the browser (the picture fits inside, the rest stays clear)
  function makeWebp(file) {
    return new Promise((ok, bad) => {
      if (!file || !/^image\//.test(file.type || '')) { bad(new Error('not a picture')); return; }
      const url = URL.createObjectURL(file), im = new Image();
      im.onload = () => {
        try {
          const c = document.createElement('canvas'); c.width = c.height = 250;
          const k = Math.min(250 / im.naturalWidth, 250 / im.naturalHeight), w = im.naturalWidth * k, h = im.naturalHeight * k;
          const x = c.getContext('2d'); x.imageSmoothingQuality = 'high'; x.drawImage(im, (250 - w) / 2, (250 - h) / 2, w, h);
          const d = c.toDataURL('image/webp', 0.9);
          URL.revokeObjectURL(url);
          if (!/^data:image\/webp/.test(d)) bad(new Error('webp not supported')); else ok(d);
        } catch (e) { URL.revokeObjectURL(url); bad(e); }
      };
      im.onerror = () => { URL.revokeObjectURL(url); bad(new Error('cannot read the picture')); };
      im.src = url;
    });
  }
  const imgPost = (body) => fetch('/api/rank-img', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) })
    .then(r => r.json()).then(d => { if (d && d.imgs) setImgs(d.imgs); if (d && d.error) throw new Error(d.error); return d; });
  const uploadImg = (gid, key, file) => makeWebp(file).then(data => imgPost({ action: 'set', g: gid, k: key, data }));
  const deleteImg = (gid, key) => imgPost({ action: 'del', g: gid, k: key });
  const hasImg = (gid, key) => !!(IMGS[gid] && IMGS[gid][key] != null);
  const imgCount = (gid) => Object.keys(IMGS[gid] || {}).length;
  // the owner's own games: save one (no id = a new one) or delete one (its pictures go too)
  const gamesPost = (body) => fetch('/api/rank-games', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) })
    .then(r => r.json()).then(d => { if (d && d.error) throw new Error(d.error); if (d && d.games) setImgs(d.imgs || IMGS, d.games); return d; });
  const saveGame = (g) => gamesPost({ action: 'save', game: g });
  const deleteGame = (id) => gamesPost({ action: 'del', id });
  const customGames = () => CUSTOM.slice();
  window.BP3Ranks = { GAMES, game, steps, step, label, emblem, drawn, options, gameOptions, findGames, pickerHtml, bindPicker, resetPanel, setupPanel, askModal, loadImgs, uploadImg, deleteImg, hasImg, imgCount, imgUrl, saveGame, deleteGame, customGames, makeWebp };
})();
