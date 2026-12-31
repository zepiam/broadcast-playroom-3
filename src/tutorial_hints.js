/* The ways into the Tutorial window: every element with data-tu-hint="<place>" opens the page about that place.
   A place is linked to a topic and page by their ids, which never change on men9ch.com. When a published page lists the place
   itself (its "spots"), that page wins, so the owner can move a link without an app update.
   A ? shows only when its page is really in the tutorial kept on this PC; the general buttons (data-tu-open) always show. */
(function () {
  'use strict';
  const W = { text: 't_wbrjxuw0/p_h1h381l3', popup_info: 't_sp5u18q6/p_2fpmpuln', event_list: 't_gbvgpioa/p_ok8f098p', event_alert: 't_o7b77b29/p_x92klgk9', goal_bar: 't_jwqcu2n3/p_x6v1ofd8', emote_party: 't_924363yg/p_1x4e0wpp',
    viewer: 't_0ppm1sjh/p_vvzy4uh0', now_playing: 't_watguo0k/p_cplttmtt', image: 't_hd8os3pa/p_hpo9d4v3', video: 't_5swtwhiq/p_89b11j8r', webcam: 't_upchtn66/p_4fkdh1xl', avatar: 't_6xp6nl2y/p_e0surup2', alert: 't_w4ego14t/p_pxfwbkjb',
    mask: 't_huenf1zp/p_kciqw34u', input_display: 't_9famb3ug/p_h53t0kao', game_result: 't_sd25hzba/p_xrw7ohju', speedrun: 't_m0kcb82b/p_7xse2odm', gacha: 't_1bnn7932/p_i58wun66', audio_wave: 't_mx75787f/p_oojk5lsj', clock: 't_hzkyfr7o/p_30wefh0g',
    chat: 't_la18j66l/p_pub3yl1w', 'chat.danmaku': 't_la18j66l/p_fjt9avgg', 'chat.balloon': 't_la18j66l/p_16v4cbus', 'chat.character': 't_la18j66l/p_9kznuedr' };
  const LINKS = {
    'home.platforms': 't_xk2uwbak/p_gyry0moa', 'home.rail': 't_asdx0b6t/p_7qeyohap',
    'win.voice-settings': 't_8nf4ed2e/p_ekmzgi0b', 'voice.rvc': 't_8nf4ed2e/p_vsji2e52', 'voice.pitch': 't_8nf4ed2e/p_ok5zq0ej', 'voice.position': 't_8nf4ed2e/p_04o4b4k2',
    'win.relay': 't_68vfpfa5/p_s110x0go', 'relay.deck': 't_68vfpfa5/p_d3kz7ty2', 'win.stream-summary': 't_s7k2mq9d/p_a4r8vw3n', 'win.user-manager': 't_5u9ug7xr/p_6v77isgj', 'win.author-profile': 't_5u9ug7xr/p_diu86isr', 'win.randomizer': 't_z5fhamsa/p_qkxrl9ct',
    'win.game-overlay': 't_i16kd0jr/p_zpyivbvp', 'win.tts-recorder': 't_1obmcubz/p_s4okpxhb',
    'win.ask': 't_w5561xaj/p_cc5vrimk', 'ask.look': 't_w5561xaj/p_37ozfxcq', 'ask.history': 't_w5561xaj/p_fr4pejxx',
    'win.alerts': 't_o7b77b29/p_yesmhd9u', 'alerts.donations': 't_4shdu26r/p_pz0kyrw5', 'alerts.followers': 't_vf6yv7v4/p_4xya0rrz',
    'win.composer': 't_v29sdfnj/p_x5ntvng7', 'composer.pages': 't_v29sdfnj/p_m42gm9wd', 'composer.layers': 't_v29sdfnj/p_9kpsatcm',
    'settings.platforms': 't_xk2uwbak/p_gyry0moa', 'settings.tts': 't_8nf4ed2e/p_ekmzgi0b', 'settings.obs': 't_li33w9bk/p_ig31lsjd', 'settings.docks': 't_nkyhi033/p_drewglv9', 'settings.chatbot': 't_85vpiq48/p_pxm9v4sm',
    'settings.ng': 't_k6mw2lwx/p_9e5jl6zj', 'settings.block': 't_k6mw2lwx/p_q9jwx831', 'settings.networking': 't_o5us5a4u/p_dn31jyhz',
    'settings.replace': 't_cmgpecgk/p_u4rdm7jj', 'settings.secret': 't_odjn12sj/p_ttyfytqd', 'settings.defender': 't_2qsovznk/p_9m1qgdr0',
    ...Object.fromEntries(Object.entries(W).map(([k, v]) => ['widget.' + k, v])) };
  const WANT = 'bp3_tutorial_want', REV = 'bp3_tutorial_rev', LABEL = 'อธิบายส่วนนี้';
  const popout = (() => { try { return new URLSearchParams(location.search).get('popout'); } catch (_) { return null; } })();
  let where = {};

  function read(doc) {
    const pages = new Map(), own = {};
    (doc ? doc.sections : []).forEach(s => s.topics.forEach(t => t.pages.forEach(p => { pages.set(p.id, t.id); (p.spots || []).forEach(x => { own[x] = [t.id, p.id]; }); })));
    where = {};
    for (const [spot, link] of Object.entries(LINKS)) {
      const [t, p] = link.split('/');
      if (pages.get(p) === t) where[spot] = [t, p];
      else if ([...pages.values()].includes(t)) where[spot] = [t, ''];   // the page was removed, the topic is still there
    }
    Object.assign(where, own);
    let css = document.getElementById('tuHintShown');
    if (!css) { css = document.createElement('style'); css.id = 'tuHintShown'; document.head.append(css); }
    const names = Object.keys(where).filter(x => /^[a-z0-9_.-]+$/i.test(x));
    css.textContent = names.length ? names.map(x => `[data-tu-hint="${x}"]`).join(',') + '{display:inline-flex !important}' : '';
  }
  async function ask(path) { try { const r = await fetch(path, { cache: 'no-store' }); if (r.ok) read((await r.json()).doc); } catch (_) {} }

  function open(spot) {
    const to = spot && where[spot];
    if (to) {
      const want = { topic: to[0], page: to[1], at: Date.now() };
      try { localStorage.setItem(WANT, JSON.stringify(want)); } catch (_) {}   // an open Tutorial window hears this at once, a new one reads it when it starts
      window.dispatchEvent(new CustomEvent('bp3:tutorial-want', { detail: want }));   // the Tutorial inside this same window
    }
    // from a tool window: let the main window open it, or closing that tool would close the Tutorial too
    let host = window; try { if (window.opener && !window.opener.closed && window.opener.openToolWindow) host = window.opener; } catch (_) {}
    if (host.openToolWindow) host.openToolWindow('tutorial');
  }
  window.BP3Tutorial = { open, where: () => ({ ...where }) };

  /* capture phase, so a ? inside a clickable header does only its own thing */
  document.addEventListener('click', (e) => {
    const b = e.target.closest && e.target.closest('[data-tu-hint],[data-tu-open]'); if (!b) return;
    e.preventDefault(); e.stopPropagation(); if (window.hideContextMenu && b.closest('.context-menu, #topbarContextMenu')) window.hideContextMenu();
    open(b.getAttribute('data-tu-hint'));
  }, true);
  window.addEventListener('storage', (e) => { if (e.key === REV) ask('/api/tutorial'); });

  function start() {
    document.querySelectorAll('.settings-section-pane[id^="sec-"]').forEach(pane => {
      const spot = 'settings.' + pane.id.slice(4), title = pane.querySelector('.settings-section-title'); if (LINKS[spot] && title) title.append(make(spot));
    });
    ask('/api/tutorial');
    // the main window asks the site once per start, after the app has settled; it tells the other windows when something came
    if (!popout && document.getElementById('btnRailSettings')) setTimeout(() => ask('/api/tutorial?refresh=1').then(() => { try { localStorage.setItem(REV, String(Date.now())); } catch (_) {} }), 6000);
  }
  function make(spot) { const b = document.createElement('button'); b.type = 'button'; b.className = 'tu-hint'; b.textContent = '?'; b.title = LABEL; b.setAttribute('aria-label', LABEL); b.setAttribute('data-tu-hint', spot); return b; }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', start); else start();
})();
