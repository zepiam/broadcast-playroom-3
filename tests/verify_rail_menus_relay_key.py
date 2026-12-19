"""Owner reports 2026-12-19:
1. Right-click a Settings section to pin it to the left rail did nothing: in the Settings pop-out the right-click menu
   opened under the window (z-index 999999 vs 100000), so its items could not be clicked.
2. Main page left rail: right-click to hide a button did nothing (no menu). Now: right-click a rail button -> hide;
   right-click an empty part of the rail -> bring hidden buttons back; kept after reload.
3. Relay: after hide / show the stream key looked gone. The key was kept, but a saved key showed only as faint dots.
   Now a saved key says so in words, ✕ asks before deleting, and a key typed but not saved goes with the hide.
usage: python tests/verify_rail_menus_relay_key.py"""
import sys, os, json, threading, tempfile
from pathlib import Path
ROOT = str(Path(__file__).resolve().parents[1]); sys.path.insert(0, ROOT); os.chdir(ROOT)
os.environ['BP3_TEST_ISOLATE'] = '1'; os.environ['BP3_DEV_SERVE_SRC'] = '1'
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
import launch_dev
from http.server import ThreadingHTTPServer
from playwright.sync_api import sync_playwright
results, errors = [], []
def check(name, ok, info=''):
    results.append(bool(ok)); print(('PASS ' if ok else 'FAIL ') + name + (f'  [{info}]' if info != '' else ''), flush=True)
tmp = Path(tempfile.mkdtemp(prefix='bp3-rail-')); launch_dev.LAYOUT_FILE = str(tmp / 'layout.json'); launch_dev._LAYOUT_CACHE = None
R = launch_dev.relay; R.set_enabled(True); R.chat_connected = lambda p: True
srv = ThreadingHTTPServer(('127.0.0.1', 0), launch_dev.QuietHandler); threading.Thread(target=srv.serve_forever, daemon=True).start()
B = f'http://127.0.0.1:{srv.server_port}'
row = lambda tid: next(t for t in R.public()['targets'] if t['id'] == tid)
# every item of the open right-click menu: is it the top element at its centre (clickable)?
CLICKABLE = """(()=>{const m=document.getElementById('topbarContextMenu');if(!m||!m.classList.contains('show'))return null;
  return [...m.querySelectorAll('.context-menu-item')].map(b=>{const r=b.getBoundingClientRect();const t=document.elementFromPoint(r.left+r.width/2,r.top+r.height/2);return !!(t&&t.closest('#topbarContextMenu'))})})()"""
PINNED = "[...document.querySelectorAll('#railSortable .pinned-setting')].map(e=>e.dataset.pinKey)"
VISIBLE = "(id=>{const e=document.getElementById(id);return !!e&&getComputedStyle(e).display!=='none'})"
with sync_playwright() as p:
    b = p.chromium.launch(channel='msedge'); ctx = b.new_context(viewport={'width': 1400, 'height': 900})
    ctx.route('https://**/*', lambda r: r.abort())
    ctx.on('page', lambda pg: pg.on('pageerror', lambda e: errors.append(str(e)[:200])))
    ctx.add_init_script("try{if(!sessionStorage.getItem('t0')){sessionStorage.setItem('t0','1');localStorage.setItem('bp3_master_tts','false');localStorage.setItem('bp3_auto_popout_windows','true');localStorage.removeItem('bp3_rail_hidden')}}catch(e){}")
    m = ctx.new_page(); m.goto(B + '/index.html'); m.wait_for_function("typeof openToolWindow==='function'"); m.wait_for_timeout(3500)

    # ── 1. Settings pop-out: pin by right-click ──
    with m.expect_popup() as info: m.evaluate("openToolWindow('settings')")
    sp = info.value; sp.wait_for_load_state('domcontentloaded'); sp.wait_for_timeout(3000)
    sp.locator('#nav-sec-tts').click(button='right'); sp.wait_for_timeout(500)
    cl = sp.evaluate(CLICKABLE)
    check('Settings pop-out: right-click menu opens on top, every item clickable', cl and all(cl), str(cl))
    sp.locator('#topbarContextMenu .context-menu-item', has_text='ปักหมุด').click(timeout=5000); sp.wait_for_timeout(1500)
    check('"ปักหมุด" pins the section to the main window rail', 'tts' in m.evaluate(PINNED), str(m.evaluate(PINNED)))
    sp.locator('#nav-sec-tts').click(button='right'); sp.wait_for_timeout(500)
    check('right-click again offers unpin', sp.locator('#topbarContextMenu .context-menu-item', has_text='ยกเลิกการปักหมุด').count() == 1)
    sp.evaluate('hideContextMenu()'); sp.wait_for_timeout(300)
    m.locator('#railSortable .pinned-setting[data-pin-key="tts"]').click(button='right'); m.wait_for_timeout(500)
    cl = m.evaluate(CLICKABLE)
    check('pinned rail button: right-click menu clickable', cl and all(cl), str(cl))
    m.locator('#topbarContextMenu .context-menu-item').filter(has_text='ยกเลิก').first.click(timeout=5000); m.wait_for_timeout(1000)
    check('unpin from the rail removes it', 'tts' not in m.evaluate(PINNED))
    # the in-app Settings window (pop-outs off) too
    m.evaluate("localStorage.setItem('bp3_auto_popout_windows','false');window._autoPopoutWindows=false;try{_autoPopoutWindows=false}catch(e){}")
    m.evaluate("openToolWindow('settings')"); m.wait_for_timeout(1500)
    nav = m.locator('#win-settings #nav-sec-tts')
    if nav.is_visible():
        nav.click(button='right'); m.wait_for_timeout(500); cl = m.evaluate(CLICKABLE)
        check('in-app Settings window: right-click menu clickable', cl and all(cl), str(cl))
        m.locator('#topbarContextMenu .context-menu-item', has_text='ปักหมุด').click(timeout=5000); m.wait_for_timeout(800)
        check('in-app Settings window: pin works', 'tts' in m.evaluate(PINNED))
        m.evaluate("unpinSettingsSection('tts')"); m.evaluate("closeToolWindow('settings')"); m.wait_for_timeout(500)
    else:
        check('in-app Settings window opens', False, 'nav not visible')
    m.mouse.click(700, 500)

    # ── 2. Left rail: right-click hide / bring back ──
    check('rail: Composer button shown at start', m.evaluate(VISIBLE + "('btnRailComposer')"))
    m.locator('#btnRailComposer').click(button='right'); m.wait_for_timeout(500)
    cl = m.evaluate(CLICKABLE)
    check('rail button: right-click opens a hide menu', cl == [True] and 'ซ่อนปุ่มนี้' in m.locator('#topbarContextMenu').inner_text(), str(cl))
    m.locator('#topbarContextMenu .context-menu-item', has_text='ซ่อนปุ่มนี้').click(); m.wait_for_timeout(500)
    check('"ซ่อนปุ่มนี้" hides the Composer button', not m.evaluate(VISIBLE + "('btnRailComposer')"))
    m.reload(); m.wait_for_function("typeof openToolWindow==='function'"); m.wait_for_timeout(3000)
    check('still hidden after reload', not m.evaluate(VISIBLE + "('btnRailComposer')"))
    box = m.locator('.discord-server-rail').bounding_box()
    m.mouse.click(box['x'] + box['width'] / 2, box['y'] + box['height'] - 160, button='right'); m.wait_for_timeout(500)
    txt = m.locator('#topbarContextMenu').inner_text() if m.evaluate(CLICKABLE) else ''
    if 'Composer' not in txt:   # the spot hit a button; use the empty space under the rail items
        m.evaluate("(()=>{const r=document.querySelector('.discord-server-rail');r.dispatchEvent(new MouseEvent('contextmenu',{bubbles:true,cancelable:true,clientX:30,clientY:innerHeight-200}))})()"); m.wait_for_timeout(500)
        txt = m.locator('#topbarContextMenu').inner_text()
    check('right-click empty rail: lists the hidden button to bring back', 'คืนค่าปุ่มที่ซ่อนอยู่' in txt and 'Composer' in txt, txt[:80])
    m.locator('#topbarContextMenu [data-rail-show="composer"]').click(); m.wait_for_timeout(500)
    check('bring back shows the Composer button again', m.evaluate(VISIBLE + "('btnRailComposer')"))
    m.evaluate("(()=>{const r=document.querySelector('.discord-server-rail');r.dispatchEvent(new MouseEvent('contextmenu',{bubbles:true,cancelable:true,clientX:30,clientY:innerHeight-200}))})()"); m.wait_for_timeout(400)
    check('nothing hidden: menu says so', 'ไม่มีปุ่มที่ซ่อนอยู่' in m.locator('#topbarContextMenu').inner_text())
    m.mouse.click(700, 500)
    m.evaluate("window._oc=[];const _o=window.openToolWindow;window.openToolWindow=function(n){_oc.push(n);}")
    m.locator('#btnRailComposer').click(); m.wait_for_timeout(500)
    check('left-click on a rail button still opens its tool', 'composer' in m.evaluate("_oc"), str(m.evaluate("_oc")))
    m.locator('#card-youtube').click(button='right'); m.wait_for_timeout(400)
    check('platform card right-click menu still works', 'ซ่อนแพลตฟอร์มนี้' in m.locator('#topbarContextMenu').inner_text() and all(m.evaluate(CLICKABLE)))
    m.evaluate('hideContextMenu()')

    # ── 3. Relay stream key ──
    rl = ctx.new_page(); rl.goto(B + '/index.html?popout=relay'); rl.wait_for_timeout(3500)
    card = lambda tid: rl.locator(f'#rlTargets [data-id={tid}]')
    btn = lambda tid: card(tid).locator('[data-act=savekey]')
    st = lambda tid: btn(tid).evaluate("b=>[b.textContent.trim(),b.disabled,b.classList.contains('rl-key-ok')]")
    check('no key: the Save button reads "บันทึก" and is off', st('youtube') == ['บันทึก', True, False], str(st('youtube')))
    card('youtube').locator('[data-f=key]').fill('live_abc_yt'); rl.wait_for_timeout(200)
    check('typing turns the Save button on', st('youtube') == ['บันทึก', False, False], str(st('youtube')))
    rl.keyboard.press('Tab'); rl.wait_for_timeout(1000)
    check('leaving the box does not save on its own (the button is the apply step)', not row('youtube')['has_key'])
    rl.wait_for_timeout(2500)
    check('a typed key stays in the box across list redraws', card('youtube').locator('[data-f=key]').input_value() == 'live_abc_yt')
    btn('youtube').click(); rl.wait_for_timeout(1200)
    check('Save stores the key and the button turns into ✔', row('youtube')['has_key'] and R.cfg['targets']['youtube'].get('key') == 'live_abc_yt' and st('youtube') == ['✔', True, True], str(st('youtube')))
    card('tiktok').locator('[data-f=key]').fill('live_abc_tt'); rl.keyboard.press('Enter'); rl.wait_for_timeout(1200)
    check('Enter in the box saves too, ✔ shown', row('tiktok')['has_key'] and st('tiktok')[0] == '✔')
    card('youtube').locator('[data-act=hide]').click(); rl.wait_for_timeout(1000)
    rl.locator('#rlHiddenTray [data-unhide="youtube"]').click(); rl.wait_for_timeout(1200)
    check('hide then show: key kept and the button still shows ✔', row('youtube')['has_key'] and st('youtube')[0] == '✔')
    card('youtube').locator('[data-act=reveal]').click(); rl.wait_for_timeout(700)
    check('👁 shows the saved key, the button stays ✔ (nothing new to save)', card('youtube').locator('[data-f=key]').input_value() == 'live_abc_yt' and st('youtube')[0] == '✔')
    card('youtube').locator('[data-act=reveal]').click(); rl.wait_for_timeout(300)
    # typed, not saved, hide pressed by keyboard (no click, so no blur before it)
    k = card('kick').locator('[data-f=key]'); k.fill('live_abc_kick')
    rl.evaluate("document.querySelector('#rlTargets [data-id=kick] [data-act=hide]').click()"); rl.wait_for_timeout(1200)
    check('key typed but not saved goes with the hide', row('kick')['hidden'] and row('kick')['has_key'] and R.cfg['targets']['kick'].get('key') == 'live_abc_kick')
    rl.locator('#rlHiddenTray [data-unhide="kick"]').click(timeout=5000); rl.wait_for_timeout(1200)
    check('kick shown again with its key (✔)', row('kick')['has_key'] and not row('kick')['hidden'] and st('kick')[0] == '✔')
    card('youtube').locator('[data-act=clearkey]').click(); rl.wait_for_timeout(400)
    mod = rl.locator('.rl-modal')
    check('✕ asks before deleting the key, key still there', mod.count() == 1 and 'ลบสตรีมคีย์' in mod.inner_text() and row('youtube')['has_key'])
    mod.locator('button', has_text='ยกเลิก').click(); rl.wait_for_timeout(500)
    check('cancel keeps the key', row('youtube')['has_key'] and rl.locator('.rl-modal').count() == 0)
    card('youtube').locator('[data-act=clearkey]').click(); rl.wait_for_timeout(400)
    rl.locator('.rl-modal button', has_text='ลบสตรีมคีย์').click(); rl.wait_for_timeout(1000)
    check('confirm deletes it, the button is back to "บันทึก"', not row('youtube')['has_key'] and st('youtube')[0] == 'บันทึก')
    SH = Path(sys.argv[1]) if len(sys.argv) > 1 else tmp; SH.mkdir(parents=True, exist_ok=True)
    card('kick').locator('[data-f=key]').fill('typing'); rl.wait_for_timeout(200)
    try: card('kick').screenshot(path=str(SH / 'relay_key_typing.png')); card('tiktok').screenshot(path=str(SH / 'relay_key_saved.png'))
    except Exception: pass
    check('no page errors', not errors, '; '.join(errors[:3]))
    b.close()
srv.shutdown()
print('ALL PASS' if all(results) else 'SOME FAILED'); os._exit(0 if all(results) else 1)
