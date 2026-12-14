"""Event List widget: supporters on the OBS screen (latest events newest first, or Top Supporters by a running total).
Checks the server keeps its own list (real events only, no tests or demos, no doubles), saves it in the test folder and
reads it back, the clear / sample actions and their guards; on the OBS page the rows, order, event filter, top ranking,
plain style, horizontal layout, a new event arriving live, the timed rounds with the countdown line, nothing shown when
empty, and no never-ending animations; in the Composer the toolbar button and every setting being saved.
usage: python tests/verify_event_list.py"""
import datetime, json, os, sys, tempfile, threading, urllib.request, urllib.error
from pathlib import Path
sys.dont_write_bytecode = True; sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT)); os.chdir(ROOT)
os.environ['BP3_TEST_ISOLATE'] = '1'
import launch_dev
from overlay_events import OverlayEvents
from http.server import ThreadingHTTPServer
from playwright.sync_api import sync_playwright
root_list = ROOT / 'event_list.json'
root_before = root_list.read_bytes() if root_list.exists() else None
tmp = Path(tempfile.mkdtemp(prefix='bp3-eventlist-'))
launch_dev.LAYOUT_FILE = str(tmp / 'layout.json'); launch_dev._LAYOUT_CACHE = None
OE = launch_dev.overlay_events
OE._el = None   # start from this test folder's (empty) list
res, errors = [], []
def check(name, ok, detail=''):
    res.append(bool(ok)); print(('PASS ' if ok else 'FAIL ') + name + (f'  [{detail}]' if detail else ''), flush=True)
def alert(ident, **p):
    OE.publish({'event': 'EVENT_ALERT', 'id': ident, 'payload': {'id': ident, **p}})
# ── server side ──
alert('d1', event='donation', platform='easydonate', username='พี่ใจดี', amount=500, text='สู้ๆ ครับ')
alert('s1', event='superchat', platform='youtube', username='คุณมะลิ', amount=300, amountText='฿300.00')
alert('g1', event='giftsub', platform='twitch', username='สายเปย์', count=5)
alert('f1', event='follow', platform='twitch', username='ผู้ติดตามหนึ่ง')
alert('d2', event='donation', platform='easydonate', username='พี่ใจดี', amount=1000)
alert('x1', event='donation', platform='easydonate', username='ทดสอบ', amount=99, test=True)
alert('x2', event='sub', platform='twitch', username='เดโม่', demo=True)
alert('d2', event='donation', platform='easydonate', username='พี่ใจดี', amount=1000)   # the same event twice
alert('b1', event='bits', platform='twitch', username='สายเชียร์', amount=1500)
alert('r1', event='raid', platform='twitch', username='เพื่อนสตรีมเมอร์', viewers=30)
alert('n1', event='viewers', platform='twitch', username='ไม่ใช่อีเวนต์')
data = OE.event_list()
names = [r['username'] for r in data['recent']]
check('newest first; tests, demos, doubles and other events left out', names == ['เพื่อนสตรีมเมอร์', 'สายเชียร์', 'พี่ใจดี', 'ผู้ติดตามหนึ่ง', 'สายเปย์', 'คุณมะลิ', 'พี่ใจดี'], str(names))
tot = {t['name']: t for t in data['totals']}
check('running totals per viewer', tot['พี่ใจดี']['donate'] == 1500 and tot['พี่ใจดี']['times'] == 2 and tot['คุณมะลิ']['donate'] == 300 and tot['สายเปย์']['gift'] == 5 and tot['สายเชียร์']['bits'] == 1500,
      str({k: (v['donate'], v['gift'], v['bits'], v['times']) for k, v in tot.items()}))
saved = tmp / 'event_list.json'
check('saved next to the layout of this run (test folder), not the project folder', saved.is_file() and json.loads(saved.read_text(encoding='utf-8'))['recent'][0]['id'] == 'r1'
      and (root_list.read_bytes() if root_list.exists() else None) == root_before)
again = OverlayEvents(); again.event_list_path = lambda: saved
check('read back after a restart', [r['id'] for r in again.event_list()['recent']] == [r['id'] for r in data['recent']])
srv = ThreadingHTTPServer(('127.0.0.1', 0), launch_dev.QuietHandler); threading.Thread(target=srv.serve_forever, daemon=True).start()
B = f'http://127.0.0.1:{srv.server_port}'
def post(body, origin=None):
    req = urllib.request.Request(B + '/api/event-list', data=json.dumps(body).encode(), headers={'Content-Type': 'application/json', **({'Origin': origin} if origin else {})}, method='POST')
    try: return urllib.request.urlopen(req).status, json.loads(urllib.request.urlopen(req).read()) if False else None
    except urllib.error.HTTPError as e: return e.code, None
def post_json(body):
    req = urllib.request.Request(B + '/api/event-list', data=json.dumps(body).encode(), headers={'Content-Type': 'application/json'}, method='POST')
    return json.loads(urllib.request.urlopen(req).read())
g = json.loads(urllib.request.urlopen(B + '/api/event-list').read())
check('GET /api/event-list gives the list', len(g['recent']) == 7 and len(g['totals']) == 6)
check('other web sites cannot change it', post({'action': 'clear'}, 'https://evil.example')[0] == 403 and len(OE.event_list()['recent']) == 7)
check('unknown action refused', post({'action': 'nope'})[0] == 400)
d = post_json({'action': 'samples'})
check('sample names added and marked', sum(1 for r in d['recent'] if r.get('sample')) == 6 and len(d['recent']) == 13)
d = post_json({'action': 'clear-samples'})
check('remove sample names keeps the real ones', len(d['recent']) == 7 and not any(r.get('sample') for r in d['recent']) and len(d['totals']) == 6)
# ── OBS page ──
launch_dev.save_layout({'activePageId': 'p', 'pages': [{'id': 'p', 'name': 'p', 'widgets': [
    {'id': 'a', 'type': 'event_list', 'x': 0, 'y': 0, 'width': 600, 'height': 300, 'elCount': 3, 'elStyle': 'glass', 'elTitle': 'ขอบคุณครับ'},
    {'id': 'b', 'type': 'event_list', 'x': 0, 'y': 400, 'width': 1200, 'height': 80, 'elMode': 'top', 'elTopBy': 'donate', 'elCount': 10, 'elStyle': 'plain', 'elLayout': 'horizontal', 'elTitleOn': False},
    {'id': 'c', 'type': 'event_list', 'x': 700, 'y': 0, 'width': 500, 'height': 300, 'elTypes': {'donation': False, 'superchat': False, 'sub': False, 'giftsub': False, 'bits': False, 'balloon': False, 'raid': False},
     'elFields': {'icon': True, 'type': True, 'amount': True, 'platform': True, 'message': True, 'time': True, 'rank': True}},
    {'id': 'e', 'type': 'event_list', 'x': 1300, 'y': 0, 'width': 400, 'height': 200, 'elTypes': {k: k == 'balloon' for k in ('donation', 'superchat', 'sub', 'giftsub', 'bits', 'balloon', 'raid', 'follow')}},
    {'id': 't', 'type': 'event_list', 'x': 1300, 'y': 600, 'width': 500, 'height': 300, 'elShow': 'timed', 'elEvery': 1, 'elDuration': 5, 'elProgress': True, 'elProgressLook': 'gaming', 'elCount': 2, 'elAnimIn': 'fade', 'elAnimOut': 'fade'}]}]})
ROWS = """(id)=>{const h=document.querySelector('.composer-widget[data-id="'+id+'"] .el-host');if(!h)return null;const b=h.querySelector('.el-box');
  if(!b||b.classList.contains('el-off')||getComputedStyle(b).display==='none')return {shown:false};
  return {shown:true,cls:b.className,title:(b.querySelector('.el-title')||{}).textContent||null,bg:getComputedStyle(b).backgroundColor,img:getComputedStyle(b).backgroundImage,
    rows:[...b.querySelectorAll('.el-row')].map(r=>({name:r.querySelector('.el-name').textContent,ic:(r.querySelector('.el-ic')||{}).textContent||'',what:(r.querySelector('.el-what')||{}).textContent||'',
      amt:(r.querySelector('.el-amt')||{}).textContent||'',plat:(r.querySelector('.el-plat')||{}).textContent||'',time:(r.querySelector('.el-time')||{}).textContent||'',msg:(r.querySelector('.el-msg')||{}).textContent||'',rank:(r.querySelector('.el-rank')||{}).textContent||''})),
    line:!!b.querySelector('.pi-progress'),dir:getComputedStyle(b.querySelector('.el-rows')).flexDirection}}"""
ANIMS = """(()=>{const a=[...document.querySelectorAll('.el-host')].flatMap(h=>h.getAnimations({subtree:true}));return {n:a.length,inf:a.filter(x=>x.effect&&x.effect.getTiming().iterations===Infinity).length}})()"""
with sync_playwright() as p:
    br = p.chromium.launch(channel='msedge'); ctx = br.new_context(viewport={'width': 1920, 'height': 1080})
    ctx.route('https://**/*', lambda r: r.continue_() if 'fonts.g' in r.request.url else r.abort())
    ctx.add_init_script("try{localStorage.setItem('bp3_master_tts','false')}catch(e){}")
    ctx.on('page', lambda pg: pg.on('pageerror', lambda e: errors.append(str(e)[:200])))
    app = ctx.new_page(); app.goto(B + '/index.html'); app.wait_for_function("typeof openToolWindow==='function'"); app.wait_for_timeout(1500)
    o = ctx.new_page(); o.goto(B + '/overlay.html'); o.wait_for_timeout(4500)
    a = o.evaluate(ROWS, 'a')
    check('latest 3 names, newest first, with the title', a and a['shown'] and [r['name'] for r in a['rows']] == ['เพื่อนสตรีมเมอร์', 'สายเชียร์', 'พี่ใจดี'] and a['title'] == 'ขอบคุณครับ', str(a))
    check('icon, event type and amount on each row', [(r['ic'], r['what'], r['amt']) for r in a['rows']] == [('🚀', 'Raid', '30 คน'), ('💎', 'Bits', '1,500'), ('💰', 'โดเนท', '฿1,000')], str([(r['ic'], r['what'], r['amt']) for r in a['rows']]))
    check('glass style box, vertical', 'el-s-glass' in a['cls'] and a['dir'] == 'column' and 'gradient' in a['img'], str((a['cls'], a['dir'], a['img'][:30])))
    b = o.evaluate(ROWS, 'b')
    check('Top Supporters by donation total, ranked', b['shown'] and [(r['rank'], r['name'], r['amt']) for r in b['rows']] == [('1', 'พี่ใจดี', '฿1,500'), ('2', 'คุณมะลิ', '฿300')], str(b.get('rows')))
    check('plain style: no box, horizontal, no title', 'el-s-plain' in b['cls'] and b['bg'] == 'rgba(0, 0, 0, 0)' and b['img'] == 'none' and b['dir'] == 'row' and b['title'] is None, str((b['bg'], b['dir'], b['title'])))
    c = o.evaluate(ROWS, 'c')
    check('event filter: follows only, with platform, time and every field', c['shown'] and len(c['rows']) == 1 and c['rows'][0]['name'] == 'ผู้ติดตามหนึ่ง' and c['rows'][0]['plat'] == 'Twitch' and c['rows'][0]['time'] == 'เมื่อครู่', str(c.get('rows')))
    e = o.evaluate(ROWS, 'e')
    check('nothing to show: the widget stays empty and see-through', e and not e['shown'], str(e))
    alert('live1', event='superchat', platform='youtube', username='คนมาใหม่', amount=50, amountText='฿50.00', text='สวัสดีครับ')
    o.wait_for_timeout(3000)
    a = o.evaluate(ROWS, 'a'); b = o.evaluate(ROWS, 'b')
    check('a new event shows up on top by itself', [r['name'] for r in a['rows']][:2] == ['คนมาใหม่', 'เพื่อนสตรีมเมอร์'] and a['rows'][0]['what'] == 'Super Chat', str([r['name'] for r in a['rows']]))
    check('Top Supporters takes the new total in', [r['name'] for r in b['rows']] == ['พี่ใจดี', 'คุณมะลิ', 'คนมาใหม่'], str([r['name'] for r in b['rows']]))
    an = o.evaluate(ANIMS)
    check('no never-ending animation', an['inf'] == 0, str(an))
    o.close()
    # timed rounds on a controlled clock
    o = ctx.new_page(); o.clock.install(time=datetime.datetime(2026, 12, 5, 21, 0, 0)); o.goto(B + '/overlay.html'); o.wait_for_timeout(4500)
    t = o.evaluate(ROWS, 't')
    check('in rounds: shown at start with 2 names and the countdown line', t['shown'] and len(t['rows']) == 2 and t['line'], str(t))
    an = o.evaluate(ANIMS)
    check('gaming countdown line runs a finite number of rounds', an['inf'] == 0 and an['n'] >= 2, str(an))
    o.clock.fast_forward(5000); o.wait_for_timeout(1200)
    check('after the show time it goes away', not o.evaluate(ROWS, 't')['shown'])
    o.clock.fast_forward(30000); o.wait_for_timeout(800)
    check('not back before the minute is up', not o.evaluate(ROWS, 't')['shown'])
    o.clock.fast_forward(31000); o.wait_for_timeout(1000)
    check('back after a minute', o.evaluate(ROWS, 't')['shown'])
    o.clock.fast_forward(6000); o.wait_for_timeout(1200)
    check('gone again', not o.evaluate(ROWS, 't')['shown'])
    alert('live2', event='donation', platform='easydonate', username='โดเนทสด', amount=20)
    for _ in range(6):
        o.clock.fast_forward(600); o.wait_for_timeout(500)
        t = o.evaluate(ROWS, 't')
        if t['shown']: break
    check('a new event brings it up at once', t['shown'] and t['rows'][0]['name'] == 'โดเนทสด', str(t))
    o.close()
    # ── Composer settings ──
    with app.expect_popup() as info: app.evaluate("openToolWindow('composer')")
    cp = info.value; cp.wait_for_load_state('domcontentloaded'); cp.wait_for_timeout(2500)
    lbl = cp.evaluate("(()=>{const b=document.querySelector('.btn-add-widget[data-widget-type=\"event_list\"]');return b?[b.querySelector('.comp-widget-icon').textContent,(b.querySelector('.comp-widget-label')||{}).textContent]:null})()")
    check('toolbar button 📋 Event List', lbl == ['📋', 'Event List'], str(lbl))
    ed = cp.evaluate("[...document.querySelectorAll('#widget-a .el-name')].map(n=>n.textContent)")
    check('editor canvas draws the real names', ed[:1] == ['โดเนทสด'], str(ed))
    cp.evaluate("ComposerStudio.selectWidget('a'); ComposerStudio.openWidgetSettings('a')"); cp.wait_for_timeout(900)
    vis = lambda sel: cp.evaluate(f"(()=>{{const n=document.querySelector('{sel}');return !!n && getComputedStyle(n).display!=='none'}})()")
    tiles = cp.evaluate("(()=>{const t=[...document.querySelectorAll('#elStyleGrid .el-style-tile')];return {n:t.length,shown:t.filter(x=>x.style.display!=='none').length,boxes:document.querySelectorAll('#elStyleGrid .el-box').length}})()")
    check('16 style tiles with live previews, 8 on a page', tiles == {'n': 16, 'shown': 8, 'boxes': 16}, str(tiles))
    check('8 event and 7 row-field choices', cp.evaluate("document.querySelectorAll('[data-el-type]').length") == 8 and cp.evaluate("document.querySelectorAll('[data-el-field]').length") == 7)
    check('stored count shown', '9 รายการ' in cp.evaluate("document.getElementById('elDataCount').textContent"), cp.evaluate("document.getElementById('elDataCount').textContent"))
    check('timed options hidden while always on; plain colours hidden for glass', not vis('#elTimedBox') and not vis('#elPlainBox') and not vis('#elTopByRow'))
    cp.select_option('#elMode', 'top'); cp.wait_for_timeout(300)
    check('Top mode shows "rank by" and hides the event choices', vis('#elTopByRow') and not vis('#elTypesBox'))
    cp.select_option('#elTopBy', 'gift'); cp.wait_for_timeout(200)
    cp.select_option('#elMode', 'recent'); cp.wait_for_timeout(200)
    cp.locator('label.el-chip:has([data-el-type="raid"])').click(); cp.wait_for_timeout(200)
    cp.locator('label.el-chip:has([data-el-field="message"])').click(); cp.wait_for_timeout(200)
    cp.fill('#elCount', '7'); cp.dispatch_event('#elCount', 'input'); cp.wait_for_timeout(200)
    BOX = "[...document.querySelectorAll('#widget-a .el-box')].map(b=>b.className.split(' ').find(c=>c.startsWith('el-s-')))"
    seen = []
    for st in ('neon', 'paper', 'glass'):
        cp.evaluate("(s)=>document.querySelector('#elStyleGrid [data-el-style=\"'+s+'\"]').click()", st); cp.wait_for_timeout(400)
        seen.append(cp.evaluate(BOX))
    check('picking a box style changes the preview on the Composer canvas at once (v3.145)', seen == [['el-s-neon'], ['el-s-paper'], ['el-s-glass']], str(seen))
    cp.click('#elPager [data-el-goto="1"]'); cp.wait_for_timeout(200)
    cp.click('[data-el-style="minimal"]'); cp.wait_for_timeout(200)
    cp.click('#elPager [data-el-goto="0"]'); cp.wait_for_timeout(200)
    cp.click('[data-el-style="plain"]'); cp.wait_for_timeout(300)
    check('plain style shows its colour choices', vis('#elPlainBox'))
    cp.fill('#elNameColor', '#ff8800'); cp.dispatch_event('#elNameColor', 'input')
    cp.select_option('#elLayout', 'horizontal'); cp.select_option('#elAlign', 'right')
    cp.select_option('#elShow', 'timed'); cp.wait_for_timeout(300)
    check('timed shows its options', vis('#elTimedBox'))
    cp.fill('#elEvery', '12'); cp.dispatch_event('#elEvery', 'input')
    cp.locator('label:has(#elProgress)').click(); cp.wait_for_timeout(200)
    cp.fill('#elTitle', 'Top ของเรา'); cp.dispatch_event('#elTitle', 'input'); cp.wait_for_timeout(2800)
    w = [x for x in json.loads(urllib.request.urlopen(B + '/api/composer/layout').read())['pages'][0]['widgets'] if x['id'] == 'a'][0]
    got = {k: w.get(k) for k in ('elMode', 'elTopBy', 'elCount', 'elStyle', 'elNameColor', 'elLayout', 'elAlign', 'elShow', 'elEvery', 'elProgress', 'elTitle')}
    check('settings saved', got == {'elMode': 'recent', 'elTopBy': 'gift', 'elCount': 7, 'elStyle': 'plain', 'elNameColor': '#ff8800', 'elLayout': 'horizontal', 'elAlign': 'right', 'elShow': 'timed', 'elEvery': 12, 'elProgress': True, 'elTitle': 'Top ของเรา'}, str(got))
    check('event and field ticks saved', (w.get('elTypes') or {}).get('raid') is False and (w.get('elFields') or {}).get('message') is True, str((w.get('elTypes'), w.get('elFields'))))
    check('with real names: no empty notice, no example label', not cp.evaluate("!!document.getElementById('elEmptyNote') || !!document.querySelector('#widget-a .el-sample-note')"))
    cp.click('#elAddSamples'); cp.wait_for_timeout(1200)
    check('➕ sample names: stored list grows', 'ตัวอย่าง 6' in cp.evaluate("document.getElementById('elDataCount').textContent") and sum(1 for r in OE.event_list()['recent'] if r.get('sample')) == 6)
    cp.click('#elClearSamples'); cp.wait_for_timeout(1200)
    check('🧹 removes only the samples', not any(r.get('sample') for r in OE.event_list()['recent']) and len(OE.event_list()['recent']) == 9)
    cp.click('#elClearAll'); cp.wait_for_timeout(400)
    check('🗑 first press only asks', len(OE.event_list()['recent']) == 9 and 'ยืนยัน' in cp.evaluate("document.getElementById('elClearAll').textContent"))
    cp.click('#elClearAll'); cp.wait_for_timeout(1200)
    check('🗑 second press clears everything', OE.event_list() == {'recent': [], 'totals': []})
    cp.wait_for_timeout(600)
    note = cp.evaluate("[!!document.getElementById('elEmptyNote'), (document.querySelector('#widget-a .el-sample-note')||{}).textContent||'']")
    check('empty list: the settings say it will not show on OBS yet, the canvas marks its names as an example (v3.145+)', note[0] and 'อีเวนต์จริง' in note[1], str(note))
    cp.evaluate("window._toasts=[];const f=window.showToast;window.showToast=(m)=>{window._toasts.push(m);if(f)f(m)}")
    cp.click('.btn-add-widget[data-widget-type="event_list"]'); cp.wait_for_timeout(500)
    if cp.evaluate("!!document.getElementById('btnComposerConfirmOk') && getComputedStyle(document.getElementById('composerConfirmModal')).display!=='none'"): cp.click('#btnComposerConfirmOk'); cp.wait_for_timeout(500)
    toasts = cp.evaluate("window._toasts")
    check('adding an Event List while the list is empty says it shows on OBS once a real event comes in', any('อีเวนต์จริง' in str(t) for t in (toasts or [])), str(toasts))
    check('no page errors', not errors, '; '.join(errors[:3]))
    br.close()
srv.shutdown()
check('the project folder list was never touched', (root_list.read_bytes() if root_list.exists() else None) == root_before)
print('ALL PASS' if all(res) else 'SOME FAILED'); os._exit(0 if all(res) else 1)
