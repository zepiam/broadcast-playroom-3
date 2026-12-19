"""Owner requests 2026-12-18:
1. Relay while the platform list is in compact mode (48 px icon cards): the relay text row is hidden, the card keeps its
   size, a corner dot shows the stream state; the normal list still shows the row.
2. YouTube and MyLive chat waits for the live room to open: while waiting (connect pressed, not connected yet) the relay
   counts their chat as on, shows "แชทรอห้องไลฟ์เปิด" and lets the switch turn on with no chat-first box.
   Other platforms (Twitch) still need a connected chat. Pressing disconnect ends the waiting.
3. Input Display saved sets: save / use / save over / rename / delete in the Composer, an edit by hand clears the lit
   set, and the Dock shows one button per set that switches the widget on OBS at once.
usage: python tests/verify_relay_compact_wait_id_sets.py [screenshot folder]"""
import sys, os, json, threading, tempfile, time, urllib.request
from pathlib import Path
ROOT = str(Path(__file__).resolve().parents[1]); sys.path.insert(0, ROOT); os.chdir(ROOT)
os.environ['BP3_TEST_ISOLATE'] = '1'; os.environ['BP3_DEV_SERVE_SRC'] = '1'
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
import launch_dev
from chat_bridge import chat_bridge
from http.server import ThreadingHTTPServer
from playwright.sync_api import sync_playwright
results, errors = [], []
def check(name, ok, info=''):
    results.append(bool(ok)); print(('PASS ' if ok else 'FAIL ') + name + (f'  [{info}]' if info != '' else ''), flush=True)
tmp = Path(tempfile.mkdtemp(prefix='bp3-rcw-'))
SHOTS = Path(sys.argv[1]) if len(sys.argv) > 1 else tmp; SHOTS.mkdir(parents=True, exist_ok=True)
launch_dev.LAYOUT_FILE = str(tmp / 'layout.json'); launch_dev._LAYOUT_CACHE = None
PAD = {'id': 'idw', 'type': 'input_display', 'title': 'Input Display', 'x': 100, 'y': 600, 'width': 520, 'height': 340, 'z': 1,
       'idLayout': 'pad', 'idPad': 'xbox', 'idStyle': 'pk_camo'}
launch_dev.save_layout({'activePageId': 'p', 'pages': [{'id': 'p', 'name': 'p', 'widgets': [PAD]}]})
def saved_w():
    launch_dev._LAYOUT_CACHE = None
    return [w for w in json.loads(urllib.request.urlopen(B + '/api/composer/layout').read())['pages'][0]['widgets'] if w['id'] == 'idw'][0]

# ── 2. backend: waiting chat ──
def wait_on(p):
    with chat_bridge._lock:
        chat_bridge._reconnect[p] = {'token': object(), 'target': 'chan', 'attempts': 0, 'timer': None}
        chat_bridge._statuses.setdefault(p, {}).update(connected=False, status='⏳ รอห้องไลฟ์')
def wait_off(p):
    with chat_bridge._lock:
        chat_bridge._reconnect.pop(p, None)
        chat_bridge._statuses.setdefault(p, {}).update(connected=False, status='ยังไม่เชื่อมต่อ')
R = launch_dev.relay
R.set_enabled(True)
R.save_settings({'targets': {'youtube': {'key': 'yk', 'enabled': False}, 'mylive': {'key': 'mk', 'enabled': False}, 'twitch': {'key': 'tk', 'enabled': False}}})
row = lambda tid: next(t for t in R.public()['targets'] if t['id'] == tid)
check('nothing pressed: YouTube chat is off', not row('youtube')['chat_connected'] and not row('youtube')['chat_waiting'])
wait_on('youtube'); wait_on('mylive'); wait_on('twitch')
check('chat_bridge.is_waiting: connect pressed, not connected yet', chat_bridge.is_waiting('youtube') and chat_bridge.is_waiting('mylive'))
check('YouTube waiting: counts as chat on, marked waiting', row('youtube')['chat_connected'] and row('youtube')['chat_waiting'])
check('MyLive waiting: counts as chat on, marked waiting', row('mylive')['chat_connected'] and row('mylive')['chat_waiting'])
check('Twitch "waiting" does not count: still needs a connected chat', not row('twitch')['chat_connected'] and not row('twitch')['chat_waiting'])
R.save_settings({'targets': {'youtube': {'enabled': True}}})
check('YouTube switched on while waiting: ready to stream (no "no_chat")', row('youtube')['enabled'] and row('youtube')['skip'] == '', row('youtube')['skip'])
with chat_bridge._lock: chat_bridge._statuses['youtube']['connected'] = True
check('room opened, chat connected: no longer "waiting"', row('youtube')['chat_connected'] and not row('youtube')['chat_waiting'] and not chat_bridge.is_waiting('youtube'))
wait_off('youtube')
check('disconnect pressed: YouTube chat is off again', not row('youtube')['chat_connected'] and row('youtube')['skip'] == 'no_chat', row('youtube')['skip'])
R.save_settings({'targets': {'youtube': {'enabled': False}}}); wait_on('youtube')

srv = ThreadingHTTPServer(('127.0.0.1', 0), launch_dev.QuietHandler); threading.Thread(target=srv.serve_forever, daemon=True).start()
B = f'http://127.0.0.1:{srv.server_port}'
FAKE = {'targets': 3, 'live': 1, 'level': 'warn', 'out_bitrate': 6000, 'targets_state': {
    'kick': {'state': 'live', 'server': 'fra', 'bitrate': 6000, 'uptime': 75}, 'youtube': {'state': 'stopped_here'}, 'twitch': {'state': 'reconnecting', 'down_for': 4}}}
with sync_playwright() as p:
    b = p.chromium.launch(channel='msedge'); ctx = b.new_context(viewport={'width': 1400, 'height': 900})
    ctx.route('https://**/*', lambda r: r.abort())
    ctx.on('page', lambda pg: pg.on('pageerror', lambda e: errors.append(str(e)[:200])))
    ctx.add_init_script("try{if(!sessionStorage.getItem('t0')){sessionStorage.setItem('t0','1');localStorage.setItem('bp3_hidden_platforms','[]');localStorage.setItem('bp3_master_tts','false');localStorage.setItem('bp3_auto_popout_windows','false')}}catch(e){}")
    main = ctx.new_page()
    main.route('**/api/relay/compact*', lambda r: r.fulfill(status=200, content_type='application/json', body=json.dumps(FAKE)))
    main.goto(B + '/index.html'); main.wait_for_function("typeof openToolWindow==='function'"); main.wait_for_timeout(4000)

    # ── 1. compact platform list ──
    main.wait_for_function("!!document.querySelector('#card-kick > .plat-relay-row')", timeout=15000)
    check('normal list: the relay row shows under the card title', main.evaluate("getComputedStyle(document.querySelector('#card-kick > .plat-relay-row')).display!=='none'"))
    main.evaluate("document.querySelector('.col-sidebar').classList.add('sidebar-compact')"); main.wait_for_timeout(600)
    INFO = """k=>{const c=document.getElementById('card-'+k);if(!c)return null;const r=c.getBoundingClientRect(),row=c.querySelector(':scope > .plat-relay-row'),b=getComputedStyle(c,'::before');
      return {w:Math.round(r.width),h:Math.round(r.height),row:row?getComputedStyle(row).display:'none',dot:b.content!=='none'&&b.content!=='normal'?b.backgroundColor:'',
      over:[...c.querySelectorAll('*')].some(e=>{if(getComputedStyle(e).display==='none'||!e.getClientRects().length)return false;const q=e.getBoundingClientRect();return q.width>0&&(q.bottom>r.bottom+1||q.top<r.top-1||q.left<r.left-1||q.right>r.right+1)})}}"""
    for size in ('normal', 'large', 'xlarge'):
        main.evaluate(f"BP3UiText.setMode('{size}')"); main.wait_for_timeout(400)
        st = {k: main.evaluate(INFO, k) for k in ('kick', 'youtube', 'twitch')}
        check(f'compact, text {size}: cards stay 48x48, no relay text row, nothing spills out (%s)' % st,
              all(v and v['w'] == 48 and v['h'] == 48 and v['row'] == 'none' and not v['over'] for v in st.values()))
        try: main.locator('#platformsContainer').screenshot(path=str(SHOTS / f'compact_{size}.png'))
        except Exception: pass
    st = {k: main.evaluate(INFO, k) for k in ('kick', 'youtube', 'twitch')}
    check('compact: streaming card has a red corner dot, reconnecting a yellow one, stopped none (%s)' % {k: v['dot'] for k, v in st.items()},
          st['kick']['dot'] == 'rgb(239, 68, 68)' and st['twitch']['dot'] == 'rgb(234, 179, 8)' and st['youtube']['dot'] == '')
    main.evaluate("BP3UiText.setMode('normal');document.querySelector('.col-sidebar').classList.remove('sidebar-compact')")

    # ── 2. relay window: YouTube waiting ──
    rl = ctx.new_page(); rl.goto(B + '/index.html?popout=relay'); rl.wait_for_timeout(3500)
    card = rl.locator('#rlTargets [data-id=youtube]')
    check('relay window: YouTube shows "แชทรอห้องไลฟ์เปิด"', 'แชทรอห้องไลฟ์เปิด' in card.inner_text(), card.inner_text()[:120])
    card.locator('input[data-f=enabled]').evaluate('e=>e.click()'); rl.wait_for_timeout(1200)
    check('YouTube switch turns on while waiting, no chat-first box', rl.locator('.rl-modal').count() == 0 and row('youtube')['enabled'])
    tw = rl.locator('#rlTargets [data-id=twitch] input[data-f=enabled]')
    if tw.count():
        tw.evaluate('e=>e.click()'); rl.wait_for_timeout(600)
        check('Twitch with chat not connected: the chat-first box still shows', rl.locator('.rl-modal').count() == 1 and not row('twitch')['enabled'])
        rl.keyboard.press('Escape'); rl.wait_for_timeout(300)
    rl.close()

    # ── 3. Input Display sets ──
    with main.expect_popup() as info: main.evaluate("openToolWindow('composer')")
    c = info.value; c.wait_for_load_state('domcontentloaded'); c.set_viewport_size({'width': 1500, 'height': 1000}); c.wait_for_timeout(2500)
    c.evaluate("ComposerStudio.openWidgetSettings('idw')"); c.wait_for_timeout(900)
    c.evaluate("document.querySelector('[data-id-acc-sec=\"sets\"]').click()"); c.wait_for_timeout(300)
    check('settings: a "ชุดที่บันทึกไว้" section with a name box and a save button', c.locator('#idSetName').count() == 1 and c.locator('#idSetAdd').count() == 1)
    c.locator('#idSetName').fill('จอย'); c.locator('#idSetAdd').click(); c.wait_for_timeout(900)
    w = saved_w()
    check('save: set "จอย" stored with the look, place and size, and lit', len(w.get('idSets', [])) == 1 and w['idSets'][0]['name'] == 'จอย'
          and w['idSets'][0]['cfg'].get('idLayout') == 'pad' and w['idSets'][0]['cfg'].get('width') == 520 and w.get('idSetOn') == w['idSets'][0]['id'], str(w.get('idSets')))
    pad_id = w['idSets'][0]['id']
    c.evaluate("document.querySelector('[data-id-acc-sec=\"layout\"]').click()"); c.wait_for_timeout(300)
    c.evaluate("document.querySelector('#idLayout [data-id-v=\"fps\"]').click()"); c.wait_for_timeout(900)
    w = saved_w()
    check('an edit by hand: the widget changes and no set is lit any more', w.get('idLayout') == 'fps' and 'idSetOn' not in w)
    c.evaluate("(()=>{const w=ComposerStudio.getActivePage().widgets.find(x=>x.id==='idw');w.x=900;w.y=40;w.width=640;w.height=260;w.idStyle='neon';ComposerStudio.renderCanvasWidgets();ComposerStudio.saveState(true)})()"); c.wait_for_timeout(600)
    c.evaluate("ComposerStudio.openWidgetSettings('idw')"); c.wait_for_timeout(600)
    c.evaluate("document.querySelector('[data-id-acc-sec=\"sets\"]').click()"); c.wait_for_timeout(300)
    c.locator('#idSetName').fill('คีย์บอร์ด'); c.keyboard.press('Enter'); c.wait_for_timeout(900)
    w = saved_w(); kb_id = w['idSets'][-1]['id']
    check('second set "คีย์บอร์ด" saved by Enter, with its own place and size', len(w['idSets']) == 2 and w['idSets'][1]['cfg'].get('idLayout') == 'fps' and w['idSets'][1]['cfg'].get('x') == 900 and w.get('idSetOn') == kb_id)
    c.locator(f'[data-id-set-use="{pad_id}"]').click(); c.wait_for_timeout(900)
    w = saved_w()
    check('use "จอย": the controller look, place and size come back', w.get('idLayout') == 'pad' and w.get('idStyle') == 'pk_camo' and w['x'] == 100 and w['width'] == 520 and w.get('idSetOn') == pad_id, str({k: w.get(k) for k in ('idLayout', 'idStyle', 'x', 'width')}))
    check('the canvas widget moved and resized with it', c.evaluate("(()=>{const e=document.getElementById('widget-idw');return e&&parseFloat(e.style.width)===520})()"))
    c.locator(f'[data-id-set-ren="{kb_id}"]').click(); c.wait_for_timeout(200); c.keyboard.press('Control+A'); c.keyboard.type('คีย์บอร์ดเมาส์'); c.keyboard.press('Enter'); c.wait_for_timeout(800)
    check('rename a set', [x['name'] for x in saved_w()['idSets']] == ['จอย', 'คีย์บอร์ดเมาส์'] and not c.is_closed())
    c.locator(f'[data-id-set-ren="{kb_id}"]').click(); c.wait_for_timeout(200); c.keyboard.press('Escape'); c.wait_for_timeout(500)
    check('Esc while renaming keeps the name and the Composer open', not c.is_closed() and saved_w()['idSets'][1]['name'] == 'คีย์บอร์ดเมาส์')

    # Dock
    d = ctx.new_page(); d.set_viewport_size({'width': 420, 'height': 900}); d.goto(B + '/dock.html'); d.wait_for_timeout(3500)
    d.wait_for_function("document.querySelectorAll('.id-set-btn').length===2", timeout=20000)
    names = d.evaluate("[...document.querySelectorAll('.id-set-btn')].map(b=>[b.textContent,b.classList.contains('active')])")
    check('Dock: one button per set, English name by kind, the one on screen lit (%s)' % names, names == [['Controller', True], ['M+KB', False]])
    sec = d.locator('#mod_input_display')
    check('Dock: "🎮 Input Display" section shows (2 sets saved)', sec.is_visible())
    kinds = d.evaluate("[...document.querySelectorAll('#idSetsDock .id-dock-btn')].map(b=>[b.querySelector('.id-dock-name').textContent,b.dataset.kind,!!b.querySelector('svg'),b.classList.contains('active')])")
    check('Dock section: one big button per set with a controller / keyboard icon, on-screen set lit (%s)' % kinds, kinds == [['Controller', 'pad', True, True], ['M+KB', 'keyboard', True, False]])
    try: sec.screenshot(path=str(SHOTS / 'dock_id_section.png'))
    except Exception: pass
    o = ctx.new_page(); o.goto(B + '/overlay.html'); o.wait_for_function("!!document.querySelector('.id-host')", timeout=20000); o.wait_for_timeout(1000)
    check('OBS page shows the controller', o.evaluate("document.querySelector('.id-host').dataset.idLayout") == 'pad')
    d.locator('.id-set-btn', has_text='M+KB').click()
    ok = False
    for _ in range(40):
        o.wait_for_timeout(250)
        if o.evaluate("(document.querySelector('.id-host')||{dataset:{}}).dataset.idLayout") == 'fps': ok = True; break
    check('Dock button: OBS switches to the keyboard within seconds', ok)
    w = saved_w()
    check('Dock button: saved layout has the keyboard set lit, with its place', w.get('idSetOn') == kb_id and w.get('x') == 900 and w.get('idLayout') == 'fps')
    c.wait_for_timeout(500)
    check('the open Composer follows (no stale copy to save over it)', c.evaluate("ComposerStudio.getActivePage().widgets.find(x=>x.id==='idw').idSetOn") == kb_id)
    d.wait_for_timeout(3000)
    names = d.evaluate("[...document.querySelectorAll('.id-set-btn')].map(b=>[b.textContent,b.classList.contains('active')])")
    check('Dock: the lit button follows (%s)' % names, names == [['Controller', False], ['M+KB', True]])
    check('Dock section: the lit big button follows', d.evaluate("[...document.querySelectorAll('#idSetsDock .id-dock-btn')].map(b=>b.classList.contains('active'))") == [False, True])
    # arcade set: third set saved from an arcade look; the big button switches it on OBS
    c.evaluate("(()=>{const w=ComposerStudio.getActivePage().widgets.find(x=>x.id==='idw');w.idLayout='pad';w.idPad='arcade';ComposerStudio.renderCanvasWidgets();ComposerStudio.saveState(true)})()"); c.wait_for_timeout(600)
    c.evaluate("ComposerStudio.openWidgetSettings('idw')"); c.wait_for_timeout(600)
    if not c.locator('#idSetName').is_visible(): c.evaluate("document.querySelector('[data-id-acc-sec=\"sets\"]').click()"); c.wait_for_timeout(300)
    c.locator('#idSetName').fill('อาเขต'); c.locator('#idSetAdd').click(); c.wait_for_timeout(1000)
    d.wait_for_timeout(3500)
    kinds = d.evaluate("[...document.querySelectorAll('#idSetsDock .id-dock-btn')].map(b=>b.dataset.kind)")
    check('arcade set gets the arcade stick icon (%s)' % kinds, kinds == ['pad', 'keyboard', 'arcade'])
    d.locator('#idSetsDock .id-dock-btn', has_text='M+KB').click()
    ok = False
    for _ in range(40):
        o.wait_for_timeout(250)
        if o.evaluate("(document.querySelector('.id-host')||{dataset:{}}).dataset.idLayout") == 'fps': ok = True; break
    check('big Dock button switches OBS to the keyboard set', ok)
    d.locator('#idSetsDock .id-dock-btn', has_text='Arcade').click(); d.wait_for_timeout(2500)
    check('big Dock button switches to the arcade set', saved_w().get('idPad') == 'arcade' and saved_w().get('idLayout') == 'pad')
    try: d.locator('#mod_input_display').screenshot(path=str(SHOTS / 'dock_id_section_3.png'))
    except Exception: pass
    # right-click a big button: Rename (owner: several keyboard sets need their own names)
    NAMES = "[...document.querySelectorAll('#idSetsDock .id-dock-btn .id-dock-name')].map(e=>e.textContent)"
    d.locator('#idSetsDock .id-dock-btn', has_text='M+KB').click(button='right'); d.wait_for_timeout(300)
    check('right-click a Dock button: menu with Rename', d.locator('#idDockMenu button', has_text='Rename').is_visible())
    d.locator('#idDockMenu button', has_text='Rename').click(); d.wait_for_timeout(200)
    d.keyboard.press('Control+A'); d.keyboard.type('KB Valorant'); d.keyboard.press('Enter'); d.wait_for_timeout(2500)
    kbset = [x for x in saved_w()['idSets'] if x['name'] == 'คีย์บอร์ดเมาส์'][0]
    check('Rename saves the Dock name, the Composer set name stays', kbset.get('dockName') == 'KB Valorant' and d.evaluate(NAMES) == ['Controller', 'KB Valorant', 'Arcade'], str(d.evaluate(NAMES)))
    check('renaming did not switch the set', saved_w().get('idPad') == 'arcade')
    check('the open Composer copy has the Dock name too', [x.get('dockName') for x in c.evaluate("ComposerStudio.getActivePage().widgets.find(x=>x.id==='idw').idSets")][1] == 'KB Valorant')
    d.locator('#idSetsDock .id-dock-btn', has_text='Arcade').click(button='right'); d.locator('#idDockMenu button', has_text='Rename').click(); d.wait_for_timeout(200)
    d.keyboard.type('xx'); d.keyboard.press('Escape'); d.wait_for_timeout(1500)
    check('Esc cancels a rename', d.evaluate(NAMES) == ['Controller', 'KB Valorant', 'Arcade'] and 'dockName' not in saved_w()['idSets'][2])
    # ⚙ panel: rename and drag to reorder
    d.locator('#idSetsGear').click(); d.wait_for_timeout(300)
    rows = d.locator('#idSetsManage .id-dm-row')
    check('⚙ opens a panel with one row per set', rows.count() == 3 and d.evaluate("[...document.querySelectorAll('#idSetsManage .id-dm-name')].map(e=>e.value||e.placeholder)") == ['Controller', 'KB Valorant', 'Arcade'])
    inp = rows.nth(0).locator('.id-dm-name'); inp.fill('PS5 Pad'); inp.press('Enter'); d.wait_for_timeout(2500)
    check('⚙ rename saves', saved_w()['idSets'][0].get('dockName') == 'PS5 Pad' and d.evaluate(NAMES)[0] == 'PS5 Pad', str(d.evaluate(NAMES)))
    rows.nth(2).locator('.id-dm-grip').drag_to(rows.nth(0), target_position={'x': 20, 'y': 3}); d.wait_for_timeout(2500)
    order = [x.get('dockName') or x['name'] for x in saved_w()['idSets']]
    check('⚙ drag moves Arcade to the top: saved order and Dock buttons follow (%s)' % order, order == ['อาเขต', 'PS5 Pad', 'KB Valorant'] and d.evaluate(NAMES) == ['Arcade', 'PS5 Pad', 'KB Valorant'], str(d.evaluate(NAMES)))
    try: d.locator('#mod_input_display').screenshot(path=str(SHOTS / 'dock_id_manage.png'))
    except Exception: pass
    d.locator('#idSetsManage .id-dm-done').click(); d.wait_for_timeout(300)
    check('Done closes the panel', not d.locator('#idSetsManage').is_visible())
    c.wait_for_timeout(500)
    check('Composer sets list follows the new order', c.evaluate("ComposerStudio.getActivePage().widgets.find(x=>x.id==='idw').idSets.map(x=>x.name)") == ['อาเขต', 'จอย', 'คีย์บอร์ดเมาส์'])
    d.locator('#idSetsDock .id-dock-btn', has_text='KB Valorant').click(button='right'); d.locator('#idDockMenu button', has_text='Default name').click(); d.wait_for_timeout(2500)
    check('Default name puts the English kind name back', d.evaluate(NAMES) == ['Arcade', 'PS5 Pad', 'M+KB'], str(d.evaluate(NAMES)))
    try: d.locator('.id-set-bar').first.screenshot(path=str(SHOTS / 'dock_sets.png'))
    except Exception: pass
    c.evaluate("ComposerStudio.openWidgetSettings('idw')"); c.wait_for_timeout(600)
    if not c.locator('#idSets').is_visible(): c.evaluate("document.querySelector('[data-id-acc-sec=\"sets\"]').click()"); c.wait_for_timeout(300)
    try: c.locator('[data-id-sec="sets"]').screenshot(path=str(SHOTS / 'composer_sets.png'))
    except Exception: pass
    for size in ('large', 'xlarge'):
        c.evaluate(f"(window.BP3UiText||(window.opener&&window.opener.BP3UiText)).setMode('{size}')"); c.wait_for_timeout(400)
        over = c.evaluate("""(()=>{const sec=document.querySelector('[data-id-sec="sets"]');const r=sec.getBoundingClientRect();
          return [...sec.querySelectorAll('button,input')].filter(e=>e.getClientRects().length).some(e=>{const q=e.getBoundingClientRect();return q.right>r.right+1||q.left<r.left-1})})()""")
        fs = c.evaluate("parseFloat(getComputedStyle(document.querySelector('.id-set-use')).fontSize)")
        check(f'Composer sets at text {size}: text really bigger ({fs}px) and nothing pokes out of the section', fs > 13.5 and not over)
        try: c.locator('[data-id-sec="sets"]').screenshot(path=str(SHOTS / f'composer_sets_{size}.png'))
        except Exception: pass
    c.evaluate("(window.BP3UiText||(window.opener&&window.opener.BP3UiText)).setMode('normal')")
    c.locator(f'[data-id-set-del="{pad_id}"]').click(); c.wait_for_timeout(800)
    check('delete a set; names and order kept by the Composer save', [x['name'] for x in saved_w()['idSets']] == ['อาเขต', 'คีย์บอร์ดเมาส์'] and saved_w()['idSets'][0].get('dockName') is None)
    d.wait_for_timeout(3000)
    check('Dock drops the deleted set', d.evaluate("document.querySelectorAll('.id-set-btn').length") == 2)
    c.locator('[data-id-set-del]').first.click(); c.wait_for_timeout(800); d.wait_for_timeout(3000)
    check('only 1 set left: the Input Display section hides', not d.locator('#mod_input_display').is_visible())
    check('no page errors', not errors, '; '.join(errors[:3]))
    b.close()
srv.shutdown()
print('ALL PASS' if all(results) else 'SOME FAILED'); os._exit(0 if all(results) else 1)
