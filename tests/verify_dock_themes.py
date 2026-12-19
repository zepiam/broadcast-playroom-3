"""Dock colour themes (v3.168): Default keeps the old BP3 look exactly; 7 more follow OBS Studio's own themes.

Checks, on the built Dock (dist/), plus a Default-look comparison on src/ against the pre-theme dock.html:
  - the ⚙️ drawer lists 8 theme buttons, Default is active on a fresh Dock
  - each theme changes the page/card/text colours to that OBS theme, and no old slate colour is left on screen
  - text stays readable (contrast) in every theme, including OBS Light and System
  - the choice survives a reload, and another open Dock follows it
  - Default renders every element with the same colours as the Dock before themes existed
usage: BP3_TEST_ISOLATE=1 python tests/verify_dock_themes.py [before-dock.html] [screenshot folder]"""
import os, sys, tempfile, threading
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT)); os.chdir(ROOT)
os.environ['BP3_TEST_ISOLATE'] = '1'
import launch_dev
from http.server import ThreadingHTTPServer
from playwright.sync_api import sync_playwright

BEFORE = sys.argv[1] if len(sys.argv) > 1 and sys.argv[1] not in ('', '-') else None
SHOTS = Path(sys.argv[2]) if len(sys.argv) > 2 else None
if SHOTS: SHOTS.mkdir(parents=True, exist_ok=True)
tmp = Path(tempfile.mkdtemp(prefix='bp3dkth_'))
launch_dev.LAYOUT_FILE = str(tmp / 'layout.json'); launch_dev._LAYOUT_CACHE = None
res = []
def check(name, ok, info=''):
    res.append(bool(ok)); print(('PASS ' if ok else 'FAIL ') + name + (f'  [{info}]' if info else ''), flush=True)

srv = ThreadingHTTPServer(('127.0.0.1', 0), launch_dev.QuietHandler); threading.Thread(target=srv.serve_forever, daemon=True).start()
B = f'http://127.0.0.1:{srv.server_port}'
THEMES = {  # page background, card background, main text (from OBS Studio frontend/data/themes, Yami + variants)
    'default': ('rgb(8, 13, 26)', 'rgb(17, 26, 46)', 'rgb(248, 250, 252)'),
    'yami': ('rgb(39, 42, 51)', 'rgb(50, 53, 64)', 'rgb(255, 255, 255)'),
    'classic': ('rgb(58, 57, 58)', 'rgb(70, 69, 70)', 'rgb(255, 255, 255)'),
    'grey': ('rgb(47, 47, 47)', 'rgb(57, 57, 57)', 'rgb(255, 255, 255)'),
    'light': ('rgb(229, 229, 229)', 'rgb(236, 236, 236)', 'rgb(10, 10, 10)'),
    'acri': ('rgb(24, 24, 25)', 'rgb(40, 40, 42)', 'rgb(255, 255, 255)'),
    'rachni': ('rgb(35, 38, 41)', 'rgb(42, 46, 50)', 'rgb(255, 255, 255)'),
    'system': ('rgb(240, 240, 240)', 'rgb(255, 255, 255)', 'rgb(0, 0, 0)'),
}
SLATE = ['rgb(8, 13, 26)', 'rgb(17, 26, 46)', 'rgb(30, 41, 59)', 'rgb(51, 65, 85)', 'rgb(148, 163, 184)', 'rgb(15, 23, 42)',
         'rgb(22, 32, 50)', 'rgb(40, 53, 72)', 'rgb(100, 116, 139)', 'rgb(203, 213, 225)', 'rgb(56, 189, 248)']
# every visible element: its own colours, plus text contrast against the nearest solid background behind it
SCAN = r"""() => {
  const lum = (c) => { const m = c.match(/[\d.]+/g); if (!m) return null; const [r,g,b] = m.slice(0,3).map(v => { v = v/255; return v <= .03928 ? v/12.92 : Math.pow((v+.055)/1.055, 2.4); }); return .2126*r+.7152*g+.0722*b; };
  const alpha = (c) => { const m = c.match(/[\d.]+/g); return m && m.length > 3 ? +m[3] : 1; };
  const bgOf = (el) => { for (let e = el; e; e = e.parentElement) { const b = getComputedStyle(e).backgroundColor; if (alpha(b) > .6) return b; } return getComputedStyle(document.body).backgroundColor; };
  const out = { slate: [], low: [], n: 0 };
  for (const el of document.querySelectorAll('body *')) {
    const r = el.getBoundingClientRect(); if (!r.width || !r.height || r.bottom < 0 || r.top > innerHeight) continue;
    const cs = getComputedStyle(el); if (cs.visibility === 'hidden' || +cs.opacity < .2) continue;
    if (el.closest('svg') && el.tagName.toLowerCase() !== 'svg') continue;
    out.n++;
    const id = el.tagName.toLowerCase() + (el.id ? '#' + el.id : '') + (el.className && typeof el.className === 'string' ? '.' + el.className.split(' ')[0] : '');
    for (const [k, v] of [['bg', cs.backgroundColor], ['border', cs.borderTopWidth !== '0px' ? cs.borderTopColor : ''], ['color', cs.color]])
      if (v && alpha(v) > .2) out.slate.push([id, k, v.replace(/rgba\(([^,]+,[^,]+,[^,]+),[^)]*\)/, 'rgb($1)')]);
    const own = [...el.childNodes].some(n => n.nodeType === 3 && n.data.trim().length > 1);
    // the empty-chat placeholder is meant to be faint (same in the old look)
    if (own && alpha(cs.color) > .5 && el.id !== 'liveChatEmpty') {
      const a = lum(cs.color), b = lum(bgOf(el)); if (a === null || b === null) continue;
      const ratio = (Math.max(a,b) + .05) / (Math.min(a,b) + .05);
      if (ratio < 3) out.low.push([id, el.textContent.trim().slice(0, 24), cs.color, bgOf(el), Math.round(ratio*100)/100]);
    }
  }
  return out;
}"""
STYLES = r"""() => [...document.querySelectorAll('body *')].map(el => { const cs = getComputedStyle(el);
  return [el.tagName, el.id, cs.backgroundColor, cs.color, cs.borderTopColor, cs.borderBottomColor, cs.boxShadow].join('|'); })"""

with sync_playwright() as p:
    br = p.chromium.launch(channel='msedge'); ctx = br.new_context(viewport={'width': 380, 'height': 1000})
    d = ctx.new_page(); d.goto(B + '/dock.html'); d.wait_for_timeout(2500)
    btns = d.eval_on_selector_all('#dockThemeList .dk-theme-btn', 'bs => bs.map(b => [b.dataset.theme, b.textContent.trim(), b.classList.contains("active")])')
    check('drawer lists 8 themes: Default + 7 OBS themes', [b[0] for b in btns] == list(THEMES), btns)
    check('fresh Dock starts on Default (the current look)', any(b[0] == 'default' and b[2] for b in btns) and d.evaluate('!document.documentElement.hasAttribute("data-dock-theme")'))
    for th, (pg, cd, tx) in THEMES.items():
        d.evaluate("() => document.getElementById('settingsDrawer').classList.add('open')")
        d.click(f'#dockThemeList .dk-theme-btn[data-theme="{th}"]'); d.wait_for_timeout(250)
        got = d.evaluate("() => [getComputedStyle(document.body).backgroundColor, getComputedStyle(document.querySelector('.section-card:not([style*=\"display: none\"])')).backgroundColor, getComputedStyle(document.body).color, localStorage.getItem('bp_dock_theme'), document.querySelector('.dk-theme-btn.active')?.dataset.theme]")
        check(f'{th}: page, card and text colours match', got[:3] == [pg, cd, tx] and got[3] == th and got[4] == th, got)
        if SHOTS: d.screenshot(path=str(SHOTS / f'dock_{th}.png'))
        d.evaluate("() => document.getElementById('settingsDrawer').classList.remove('open')"); d.wait_for_timeout(150)
        if SHOTS: d.screenshot(path=str(SHOTS / f'dock_{th}_closed.png'))
        # pinned link: one row "📌 หน้า: [page name]" in place of the dropdown; scene/source in the tooltip; no ⚡ Dynamic badge
        pin = d.evaluate("""() => { _sceneOverlay = { scene_name: 'MASK 16:9' };
          renderOverlaySceneBar({ is_pinned: true, display_page_name: 'หน้า 2', source_name: 'MASK' });
          const b = document.getElementById('boxOverlayPinned'); b.scrollIntoView({ block: 'center' });
          const f = document.getElementById('txtPinnedPageName'), r = f.getBoundingClientRect();
          const pinned = { shown: getComputedStyle(b).display === 'flex', name: f.textContent, tip: b.title, h: Math.round(r.height),
                           dropdownHidden: getComputedStyle(document.getElementById('barOverlayPage')).display === 'none', badge: !!document.getElementById('badgeDynamicMode') };
          renderOverlaySceneBar({ is_pinned: false });
          const sel = document.getElementById('selOverlayPage').getBoundingClientRect();
          pinned.selH = Math.round(sel.height); pinned.autoShown = getComputedStyle(document.getElementById('barOverlayPage')).display === 'flex' && getComputedStyle(b).display === 'none';
          renderOverlaySceneBar({ is_pinned: true, display_page_name: 'หน้า 2', source_name: 'MASK' });
          return pinned; }""")
        check(f'{th}: pinned link shows the page name in one row like the dropdown; auto shows the dropdown; no Dynamic badge',
              pin['shown'] and pin['name'] == 'หน้า 2' and 'MASK 16:9' in pin['tip'] and pin['dropdownHidden'] and not pin['badge'] and pin['autoShown'] and abs(pin['h'] - pin['selH']) <= 3, pin)
        if SHOTS and th in ('default', 'light'):
            d.locator('#boxOverlayPinned').screenshot(path=str(SHOTS / f'pin_{th}.png'))
        # text on a solid colour button stays white in every theme (a light theme must not turn it black)
        fills = d.evaluate("""() => [['button','cover-btn-composer'],['button','replie-card-btn is-looping'],['button','replie-card-btn is-active-launch'],
            ['button','replie-card-btn is-scheduled'],['button','replie-demo-btn is-loop-all'],['button','btn-ask-quick'],['button','ask-confirm-btn-ok'],
            ['button','ask-mode-btn active'],['button','btn-confirm']].map(([t, c]) => { const e = document.createElement(t); e.className = c; e.textContent = 'x';
            document.body.appendChild(e); const col = getComputedStyle(e).color; e.remove(); return c + '=' + col; }).filter(x => !x.endsWith('rgb(255, 255, 255)'))""")
        check(f'{th}: white text kept on coloured buttons', not fills, fills)
        sc = d.evaluate(SCAN)
        if th != 'default':
            left = sorted({f'{i} {k} {v}' for i, k, v in sc['slate'] if v in SLATE})
            check(f'{th}: no old slate colours left on screen ({sc["n"]} parts)', not left, left[:8])
        check(f'{th}: all text readable (contrast 3:1 or better)', not sc['low'], sc['low'][:6])
    # keeps the choice across a reload, and a second Dock follows a change
    d.evaluate("() => document.getElementById('settingsDrawer').classList.add('open')"); d.click('#dockThemeList .dk-theme-btn[data-theme="rachni"]')
    d.reload(); d.wait_for_timeout(2000)
    check('theme kept after reload', d.evaluate('document.documentElement.getAttribute("data-dock-theme")') == 'rachni')
    d2 = ctx.new_page(); d2.goto(B + '/dock.html'); d2.wait_for_timeout(1500)
    d.evaluate("() => document.getElementById('settingsDrawer').classList.add('open')"); d.click('#dockThemeList .dk-theme-btn[data-theme="light"]'); d2.wait_for_timeout(500)
    check('another open Dock follows the change', d2.evaluate('document.documentElement.getAttribute("data-dock-theme")') == 'light')
    d.click('#dockThemeList .dk-theme-btn[data-theme="default"]'); d2.wait_for_timeout(500)
    check('back to Default removes the theme everywhere', d.evaluate('!document.documentElement.hasAttribute("data-dock-theme")') and d2.evaluate('!document.documentElement.hasAttribute("data-dock-theme")'))
    # "Match OBS": the backend reads OBS's own settings file; the Dock follows it
    import json as _j, urllib.request as _u
    fake = tmp / 'appdata'; (fake / 'obs-studio').mkdir(parents=True)
    os.environ['APPDATA'] = str(fake)
    api = lambda: _j.loads(_u.urlopen(B + '/api/obs_theme').read())
    check('no OBS settings: nothing found', api().get('found') is False and api().get('theme') is None, api())
    (fake / 'obs-studio' / 'global.ini').write_text('[General]\nCurrentTheme3=Acri\n', encoding='utf-8')
    check('older OBS (global.ini CurrentTheme3=Acri) read as acri', api().get('theme') == 'acri', api())
    import time as _t; _t.sleep(0.05)
    (fake / 'obs-studio' / 'user.ini').write_text('\ufeff[General]\nX=1\n\n[Appearance]\nFontScale=10\nTheme=com.obsproject.Yami.Grey\n', encoding='utf-8')
    check('OBS 30+ (user.ini [Appearance] Theme=...Yami.Grey) read as grey', api().get('theme') == 'grey' and api().get('name') == 'Grey', api())
    for raw, want in [('com.obsproject.Yami.Original', 'yami'), ('com.obsproject.Yami.Classic', 'classic'), ('com.obsproject.Yami.Light', 'light'),
                      ('com.obsproject.Yami.Rachni', 'rachni'), ('com.obsproject.System', 'system'), ('com.someone.MyTheme', None)]:
        _t.sleep(0.05); (fake / 'obs-studio' / 'user.ini').write_text(f'[Appearance]\nTheme={raw}\n', encoding='utf-8')
        check(f'{raw} read as {want}', api().get('theme') == want, api())
    _t.sleep(0.05); (fake / 'obs-studio' / 'user.ini').write_text('[Appearance]\nTheme=com.obsproject.Yami.Acri\n', encoding='utf-8')
    d.evaluate("() => document.getElementById('settingsDrawer').classList.add('open')")
    d.click('#dockThemeList .dk-theme-btn[data-theme="classic"]')
    d.check('#dockThemeFollow'); d.wait_for_timeout(600)
    got = d.evaluate("() => [document.documentElement.getAttribute('data-dock-theme'), document.getElementById('dockThemeObsNote').textContent, document.getElementById('dockThemeObsNote').hidden, localStorage.getItem('bp_dock_theme')]")
    check('tick "match OBS": Dock switches to OBS Acri and says so, own pick kept', got == ['acri', 'ธีมของ OBS: Acri', False, 'classic'], got)
    if SHOTS: d.screenshot(path=str(SHOTS / 'dock_follow.png'))
    d2.wait_for_timeout(800)
    check('the other open Dock follows OBS too', d2.evaluate("document.documentElement.getAttribute('data-dock-theme')") == 'acri')
    _t.sleep(0.05); (fake / 'obs-studio' / 'user.ini').write_text('[Appearance]\nTheme=com.obsproject.Yami.Light\n', encoding='utf-8')
    d.evaluate("() => syncObsTheme()"); d.wait_for_timeout(600)
    check('OBS theme changed to Light: Dock follows on its next check', d.evaluate("document.documentElement.getAttribute('data-dock-theme')") == 'light')
    d.reload(); d.wait_for_timeout(2000)
    check('still following after reload', d.evaluate("[document.documentElement.getAttribute('data-dock-theme'), document.getElementById('dockThemeFollow').checked]") == ['light', True])
    _t.sleep(0.05); (fake / 'obs-studio' / 'user.ini').write_text('[Appearance]\nTheme=com.someone.MyTheme\n', encoding='utf-8')
    d.evaluate("() => syncObsTheme()"); d.wait_for_timeout(600)
    got = d.evaluate("() => [document.documentElement.getAttribute('data-dock-theme'), document.getElementById('dockThemeObsNote').textContent]")
    check('unknown OBS theme: Dock keeps its last theme and says it was not found', got == ['light', 'หาธีมของ OBS ไม่เจอ ใช้ธีมที่เลือกไว้'], got)
    d.evaluate("() => document.getElementById('settingsDrawer').classList.add('open')")
    d.click('#dockThemeList .dk-theme-btn[data-theme="rachni"]'); d.wait_for_timeout(300)
    got = d.evaluate("() => [document.documentElement.getAttribute('data-dock-theme'), document.getElementById('dockThemeFollow').checked, localStorage.getItem('bp_dock_theme_follow'), localStorage.getItem('bp_dock_theme')]")
    check('picking a theme by hand turns "match OBS" off', got == ['rachni', False, None, 'rachni'], got)
    d.check('#dockThemeFollow'); d.wait_for_timeout(300); d.uncheck('#dockThemeFollow'); d.wait_for_timeout(300)
    check('untick "match OBS": back to the chosen theme', d.evaluate("document.documentElement.getAttribute('data-dock-theme')") == 'rachni')
    br.close()

    if BEFORE:  # Default must look exactly as before: compare every element's colours, old dock.html vs new, both from src/
        br = p.chromium.launch(channel='msedge')
        def styles(html):
            c = br.new_context(viewport={'width': 380, 'height': 1000}); pg = c.new_page()
            if html: pg.route('**/dock.html', lambda r: r.fulfill(status=200, content_type='text/html; charset=utf-8', body=html))
            pg.goto(B + '/dock.html'); pg.wait_for_timeout(2500)
            pg.evaluate("() => document.querySelectorAll('#dockThemeList, .dk-theme-lab, .dk-theme-follow, #dockThemeObsNote, #boxOverlayPinned, #badgeDynamicMode').forEach(e => e.remove())")
            st = pg.evaluate(STYLES); c.close(); return st
        old = styles(Path(BEFORE).read_text(encoding='utf-8')); new = styles((ROOT / 'src' / 'dock.html').read_text(encoding='utf-8'))
        diff = [(a, b) for a, b in zip(old, new) if a != b]
        check(f'Default looks exactly like before ({len(new)} parts compared)', len(old) == len(new) and not diff, diff[:5] or (len(old), len(new)))
        br.close()
srv.shutdown()
print(f'\n{sum(res)}/{len(res)} passed'); sys.exit(0 if all(res) else 1)
