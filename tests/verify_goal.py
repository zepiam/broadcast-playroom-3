"""Goal widget (goal_bar): a bar towards a donation goal (EasyDonate / Hiwdo) or a subscriber goal (Twitch / Kick subs,
YouTube members, gift subs optional).
Server: running totals per source (real events only: no tests, demos, doubles, or other event types), saved in the test
folder and read back; the owner's own goal_counts.json is never touched.
OBS page: amounts from the chosen sources since each goal's starting point plus its starting amount, unit before / after,
percent, goal reached, a new event arriving live (the bar slides once to its new width), all 76 styles drawn and looking
different, the 3 text layouts, the text look (font, colour, stroke, shadow), the owner's words never translated, no
never-ending animations.
Composer: the toolbar button (a new goal starts counting now), the 4 folding cards, every setting saved, ↺ start again.
usage: python tests/verify_goal.py"""
import hashlib, io, json, os, sys, tempfile, threading, urllib.request
from pathlib import Path
sys.dont_write_bytecode = True; sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT)); os.chdir(ROOT)
os.environ['BP3_TEST_ISOLATE'] = '1'
import launch_dev
from http.server import ThreadingHTTPServer
from playwright.sync_api import sync_playwright
from dialog_helper import auto_answer
root_counts = ROOT / 'goal_counts.json'
root_before = root_counts.read_bytes() if root_counts.exists() else None
tmp = Path(tempfile.mkdtemp(prefix='bp3-goal-'))
launch_dev.LAYOUT_FILE = str(tmp / 'layout.json'); launch_dev._LAYOUT_CACHE = None
OE = launch_dev.overlay_events
OE._goal = None   # start from this test folder's (empty) totals
src = (ROOT / 'src' / 'composer_studio.js').read_text(encoding='utf-8')
blk = src[src.index('const GL_STYLES = ['):src.index('];', src.index('const GL_STYLES = ['))]
import re
STYLES = re.findall(r"\['([a-z0-9]+)', '", blk)
res, errors = [], []
def check(name, ok, detail=''):
    res.append(bool(ok)); print(('PASS ' if ok else 'FAIL ') + name + (f'  [{detail}]' if detail else ''), flush=True)
def alert(ident, **p):
    OE.publish({'event': 'EVENT_ALERT', 'id': ident, 'payload': {'id': ident, **p}})
def save(widgets):
    launch_dev._LAYOUT_CACHE = None
    launch_dev.save_layout({'activePageId': 'p', 'pages': [{'id': 'p', 'name': 'p', 'widgets': widgets}]})
def layout_widgets():
    return json.loads(urllib.request.urlopen(B + '/api/composer/layout').read())['pages'][0]['widgets']
# ── server side ──
alert('d1', event='donation', platform='easydonate', username='a', amount=1000)
alert('d1', event='donation', platform='easydonate', username='a', amount=1000)          # the same event twice
alert('h1', event='donation', platform='easydonate', source='hiwdo', username='b', amount=500)
alert('t1', event='donation', platform='easydonate', username='c', amount=999, test=True)
alert('t2', event='sub', platform='twitch', username='d', demo=True)
alert('s1', event='sub', platform='twitch', username='e')
alert('g1', event='giftsub', platform='kick', username='f', count=5)
alert('m1', event='sub', platform='youtube', username='g')
alert('m2', event='giftsub', platform='youtube', username='h', count=3)
alert('b1', event='bits', platform='twitch', username='i', amount=500)
alert('x1', event='superchat', platform='youtube', username='j', amount=300)
c0 = OE.goal_counts()
check('server counts each source: EasyDonate, Hiwdo, subs and gift subs per platform', c0 == {'easydonate': 1000, 'hiwdo': 500, 'twitch_sub': 1, 'twitch_gift': 0, 'kick_sub': 0, 'kick_gift': 5, 'youtube_sub': 1, 'youtube_gift': 3}, str(c0))
saved = json.loads((tmp / 'goal_counts.json').read_text(encoding='utf-8'))
OE._goal = None
check('totals saved in the test folder and read back after a restart', saved == c0 and OE.goal_counts() == c0)
srv = ThreadingHTTPServer(('127.0.0.1', 0), launch_dev.QuietHandler); threading.Thread(target=srv.serve_forever, daemon=True).start()
B = f'http://127.0.0.1:{srv.server_port}'
check('totals readable at /api/goal-counts', json.loads(urllib.request.urlopen(B + '/api/goal-counts').read()) == c0)
W = lambda i, **k: {'id': i, 'type': 'goal_bar', 'x': 0, 'y': 0, 'width': 800, 'height': 110, **k}
with sync_playwright() as p:
    br = p.chromium.launch(channel='msedge')
    ctx = br.new_context(viewport={'width': 1920, 'height': 1080})
    ctx.route('https://**/*', lambda r: r.abort())
    ctx.add_init_script("try{localStorage.setItem('bp3_master_tts','false')}catch(e){}")
    ctx.on('page', lambda pg: pg.on('pageerror', lambda e: errors.append(str(e)[:200])))
    app = ctx.new_page(); app.goto(B + '/index.html'); app.wait_for_function("typeof openToolWindow==='function'"); app.wait_for_timeout(1500)
    # ── OBS page ──
    save([W('d', y=0, goalKind='donate', goalTarget=5000, goalStart=500, goalBase={}),
          W('h', y=120, goalKind='donate', goalTarget=1000, goalSrc={'easydonate': False}, goalBase={}),
          W('s', y=240, goalKind='subs', goalTarget=20, goalBase={}),
          W('n', y=360, goalKind='subs', goalTarget=20, goalGifts=False, goalSrc={'kick': False}, goalBase={}),
          W('b', y=480, goalKind='donate', goalTarget=100, goalBase={'easydonate': 1000, 'hiwdo': 500}),
          W('r', y=600, goalKind='subs', goalTarget=10, goalUnit='คน', goalBase={}),
          W('z', y=720, goalKind='donate', goalTarget=100, goalBase=None)])
    o = ctx.new_page(); o.goto(B + '/overlay.html'); o.wait_for_function("document.querySelectorAll('.gl-host').length===7", timeout=15000); o.wait_for_timeout(1200)
    GET = "id=>{const h=document.querySelector('.gl-host[data-gl=\"'+id+'\"]');const q=s=>{const e=h.querySelector(s);return e&&e.textContent};return {nums:q('.gl-nums'),pct:q('.gl-pct'),title:q('.gl-title'),w:h.querySelector('.gl-fill').dataset.w,done:h.querySelector('.gl-box').classList.contains('gl-done')}}"
    g = {k: o.evaluate(GET, k) for k in 'dhsnbrz'}
    check('donation goal: EasyDonate + Hiwdo + starting amount, ฿ before the number', g['d']['nums'] == '฿2,000 / ฿5,000' and g['d']['pct'] == '(40%)' and g['d']['w'] == '40.00%' and g['d']['title'] == 'เป้าหมายโดเนท', str(g['d']))
    check('a source switched off is not counted (Hiwdo only)', g['h']['nums'] == '฿500 / ฿1,000' and g['h']['pct'] == '(50%)', str(g['h']))
    check('sub goal: Twitch + Kick + YouTube subs and gift subs, unit after the number', g['s']['nums'] == '10 / 20 ซับ' and g['s']['title'] == 'เป้าหมายซับ', str(g['s']))
    check('gift subs off and Kick off: only Twitch and YouTube subs', g['n']['nums'] == '2 / 20 ซับ', str(g['n']))
    check('a goal counts only what came in after its starting point', g['b']['nums'] == '฿0 / ฿100' and g['b']['w'] == '0.00%', str(g['b']))
    check('goal reached: full bar, marked done, the reached text instead of the percent', g['r']['done'] and g['r']['w'] == '100.00%' and g['r']['pct'] == 'ครบเป้าแล้ว 🎉' and g['r']['nums'] == '10 / 10 คน', str(g['r']))
    check('a goal with no starting point yet shows only its starting amount on OBS', g['z']['nums'] == '฿0 / ฿100', str(g['z']))
    # a new donation arrives while OBS is open
    alert('d9', event='donation', platform='easydonate', username='k', amount=1500)
    o.wait_for_function("document.querySelector('.gl-host[data-gl=\"d\"] .gl-pct').textContent==='(70%)'", timeout=40000)
    mid = o.evaluate("parseFloat(document.querySelector('.gl-host[data-gl=\"d\"] .gl-fill').getBoundingClientRect().width)")
    o.wait_for_timeout(1300)
    end = o.evaluate("(()=>{const f=document.querySelector('.gl-host[data-gl=\"d\"] .gl-fill');return {w:f.getBoundingClientRect().width,track:f.parentElement.getBoundingClientRect().width,tr:getComputedStyle(f).transitionDuration}})()")
    check('a new donation arrives live: the bar slides once to its new width', abs(end['w'] / end['track'] - 0.70) < 0.01 and mid < end['w'] and end['tr'] != '0s', f"{mid:.0f} -> {end}")
    loops = o.evaluate("document.getAnimations().filter(a=>a.effect&&a.effect.getTiming().iterations===Infinity).map(a=>[a.animationName,a.effect.getTiming().duration,a.effect.getKeyframes().every(k=>Object.keys(k).filter(x=>!['offset','easing','composite','computedOffset'].includes(x)).join()==='transform')])")
    check('the only thing that loops is the soft shine, once every 7 s, one per bar, moving only (transform)', len(loops) == 7 and all(l == ['gl-shine', 7000, True] for l in loops), str(loops[:2]))
    pause = o.evaluate("(()=>{const k=document.getAnimations().find(a=>a.animationName==='gl-shine').effect.getKeyframes();return k.map(x=>[x.offset,x.transform])})()")
    check('the shine sweeps in the first 20% (1.4 s) then rests until the next round', [round(p[0], 2) for p in pause] == [0, 0.2, 1] and pause[1][1] == pause[2][1], str(pause))
    # Windows "animation effects" off makes the browser ask for reduced motion: the shine has its own switch, so it keeps going
    o.emulate_media(reduced_motion='reduce'); o.wait_for_timeout(300)
    rm = o.evaluate("document.getAnimations().filter(a=>a.animationName==='gl-shine').length")
    o.emulate_media(reduced_motion='no-preference')
    check('with Windows animation effects off (reduced motion) the shine still runs: its own switch decides', rm == 7, str(rm))
    # all 76 styles, name / summary placement, the text look
    PLACES = [{}, {'goalTitlePos': 'inside', 'goalTitleAlign': 'center', 'goalSumPos': 'inside', 'goalSumAlign': 'right'},
              {'goalTitleAlign': 'center', 'goalSumPos': 'below', 'goalSumAlign': 'left', 'goalShowPct': False}]
    hashes = []
    for c0 in range(len(STYLES) - (len(STYLES) - 1) % 20 - 1, -1, -20):   # 20 at a time (one 1080 px screen); the first batch is drawn last, the checks below read it
        ws = [W(f'x{i}', x=(i % 2) * 960, y=((i - c0) // 2) * 105, width=900, height=100, goalStyle=STYLES[i], goalBase={}, goalTarget=4000, goalTitle=STYLES[i], **PLACES[i % 3]) for i in range(c0, min(c0 + 20, len(STYLES)))]
        if c0 == 0: ws[0].update(goalFont='Orbitron', goalColor='#ff00aa', goalStroke=True, goalStrokeW=2, goalStrokeC='#112233', goalShadow=True, goalShadowB=6, goalShadowC='#445566', goalSize=30)
        save(ws)
        o.goto(B + '/overlay.html'); o.wait_for_function(f"document.querySelectorAll('.gl-host').length==={len(ws)}", timeout=15000); o.wait_for_timeout(800)
        o.evaluate("(()=>{const s=document.createElement('style');s.textContent='html,body{background:#00ff00!important}';document.head.append(s)})()"); o.wait_for_timeout(200)
        for i in range(c0, min(c0 + 20, len(STYLES))):
            bb = o.evaluate(f"(()=>{{const r=document.querySelector('.gl-host[data-gl=\"x{i}\"] .gl-track').getBoundingClientRect();return {{x:r.x,y:r.y,width:r.width,height:r.height}}}})()")
            hashes.append(hashlib.md5(o.screenshot(clip={'x': bb['x'] + 20, 'y': bb['y'], 'width': 400, 'height': max(8, bb['height'])})).hexdigest())
    lay = o.evaluate("[0,1,2].map(i=>{const b=document.querySelector('.gl-host[data-gl=\"x'+i+'\"]');const at=e=>e?[...['gl-head','gl-in','gl-foot']].find(c=>e.closest('.'+c))+'/'+e.parentElement.className:'-';return [at(b.querySelector('.gl-title')),at(b.querySelector('.gl-sum')),!!b.querySelector('.gl-pct'),!!b.querySelector('.gl-nums')]})")
    check(f'all {len(STYLES)} bar styles drawn and each looks different', len(STYLES) == 76 and len(set(hashes)) == 76, f'{len(set(hashes))} different')
    check('goal name and summary each go above, inside or below the bar, left / centre / right; % can be turned off',
          lay == [['gl-head/gl-sl', 'gl-head/gl-sr', True, True], ['gl-in/gl-sc', 'gl-in/gl-sr', True, True], ['gl-head/gl-sc', 'gl-foot/gl-sl', False, True]], str(lay))
    al = o.evaluate("(()=>{const r=s=>document.querySelector('.gl-host[data-gl=\"x2\"] '+s).getBoundingClientRect(),t=r('.gl-title'),k=r('.gl-track'),m=r('.gl-sum');return {mid:Math.abs((t.left+t.right)/2-(k.left+k.right)/2),left:m.left-k.left,below:m.top-k.bottom}})()")
    check('centre is in the middle of the bar, left starts at the bar, below sits under it', al['mid'] < 3 and abs(al['left']) < 12 and al['below'] >= 0, str(al))
    tl = o.evaluate("(()=>{const b=document.querySelector('.gl-host[data-gl=\"x0\"] .gl-box'),c=getComputedStyle(b);return {ff:c.fontFamily,col:c.color,st:c.webkitTextStroke||c.getPropertyValue('-webkit-text-stroke-color')+' '+c.getPropertyValue('-webkit-text-stroke-width'),sh:c.textShadow,fs:c.fontSize,link:!!document.getElementById('bp3font-Orbitron')}})()")
    check("text look: owner's font, colour, size, stroke and shadow (font loaded)", tl['ff'].startswith('Orbitron') and tl['col'] == 'rgb(255, 0, 170)' and tl['fs'] == '30px' and '4px' in tl['st'] and 'rgb(68, 85, 102)' in tl['sh'] and tl['link'], str(tl))
    # English mode never changes the owner's words
    save([W('e', goalTitle='เป้าหมายโดเนท', goalBase={})])
    o.goto(B + '/overlay.html'); o.wait_for_function("!!document.querySelector('.gl-title')", timeout=15000); o.wait_for_timeout(300)
    o.evaluate("BP3I18N.setLang('en')"); o.wait_for_timeout(1200)
    t_en = o.evaluate("document.querySelector('.gl-title').textContent")
    o.evaluate("BP3I18N.setLang('th')"); o.wait_for_timeout(500)
    check("English mode keeps the owner's goal name as typed", t_en == 'เป้าหมายโดเนท', t_en)
    o.close()
    # ── Composer ──
    save([])
    with app.expect_popup() as info: app.evaluate("openToolWindow('composer')")
    cp = info.value; cp.wait_for_load_state('domcontentloaded'); cp.set_viewport_size({'width': 1500, 'height': 1000}); cp.wait_for_timeout(2500)
    auto_answer(cp, lambda m, k: True)
    grp = cp.evaluate("(()=>{const b=document.querySelector('.btn-add-widget[data-widget-type=\"goal_bar\"]');return b&&b.closest('.comp-wgroup').querySelector('.comp-wgroup-lab').textContent})()")
    check('Goal button in the events group', grp == 'อีเวนต์', str(grp))
    cp.click('.btn-add-widget[data-widget-type="goal_bar"]'); cp.wait_for_timeout(2800)
    w = [x for x in layout_widgets() if x['type'] == 'goal_bar']
    cur = OE.goal_counts()
    check('a new goal starts counting now (its starting point = the totals at that moment)', len(w) == 1 and w[0].get('goalBase') == cur, str(w and w[0].get('goalBase')))
    gid = w[0]['id']
    cp.evaluate(f"ComposerStudio.selectWidget('{gid}'); ComposerStudio.openWidgetSettings('{gid}')"); cp.wait_for_timeout(900)
    def opn(key):
        cp.evaluate("k=>{const s=document.querySelector('[data-gl-sec=\"'+k+'\"]');if(!s.classList.contains('open'))s.querySelector('[data-gl-acc]').click()}", key); cp.wait_for_timeout(200)
    acc = cp.evaluate("[...document.querySelectorAll('.mk-sec[data-gl-sec]')].map(x=>[x.dataset.glSec,x.classList.contains('open')])")
    check('4 folding cards, the goal card open first', acc == [['goal', True], ['style', False], ['text', False], ['tone', False]], str(acc))
    check('the new goal shows 0 on the canvas', cp.evaluate(f"document.querySelector('#widget-{gid} .gl-nums').textContent") == '฿0 / ฿5,000')
    cp.click('#glKind [data-gl-kind="subs"]'); cp.wait_for_timeout(500)
    srcs = cp.evaluate("[...document.querySelectorAll('[data-gl-src]')].map(x=>x.dataset.glSrc)")
    check('sub goal: Twitch, Kick, YouTube and the gift subs switch; title and unit follow', srcs == ['twitch', 'kick', 'youtube'] and cp.evaluate("!!document.getElementById('glGifts')")
          and cp.evaluate(f"document.querySelector('#widget-{gid} .gl-title').textContent") == 'เป้าหมายซับ' and cp.evaluate(f"document.querySelector('#widget-{gid} .gl-nums').textContent") == '0 / 100 ซับ', str(srcs))
    cp.locator('label:has([data-gl-src="kick"])').click(); cp.wait_for_timeout(300)
    cp.locator('label:has(#glGifts)').click(); cp.wait_for_timeout(300)
    cp.fill('#glTarget', '50'); cp.dispatch_event('#glTarget', 'change'); cp.wait_for_timeout(300)
    cp.fill('#glStart', '7'); cp.dispatch_event('#glStart', 'change'); cp.wait_for_timeout(300)
    check('target and starting amount show on the canvas', cp.evaluate(f"document.querySelector('#widget-{gid} .gl-nums').textContent") == '7 / 50 ซับ' and cp.evaluate("document.getElementById('glNow').textContent").endswith('14%'))
    opn('style')
    # owner: 13 pages ran out of the panel. Now ‹ 1 … around-current … 13 › on one row inside the panel
    PG = "(()=>{const p=document.getElementById('glPager'),r=p.getBoundingClientRect(),box=p.parentElement.getBoundingClientRect();const vis=[...p.children].filter(x=>getComputedStyle(x).display!=='none');return {txt:vis.map(x=>x.textContent.trim()),inside:[...p.children].every(x=>{const q=x.getBoundingClientRect();return q.width===0||(q.left>=box.left-1&&q.right<=box.right+1)}),rows:new Set(vis.map(x=>{const q=x.getBoundingClientRect();return Math.round((q.top+q.bottom)/2/8)})).size,cur:p.querySelector('.pi-page-btn.active').textContent}})()"
    a0 = cp.evaluate(PG)
    cp.click('#glPager .pi-page-nav:last-child'); cp.wait_for_timeout(200)
    a1 = cp.evaluate(PG); shown1 = cp.evaluate("[...document.querySelectorAll('#glStyleGrid [data-gl-style]')].filter(t=>t.style.display!=='none').map(t=>t.dataset.glPage)")
    cp.click('#glPager [data-gl-goto="12"]'); cp.wait_for_timeout(200)
    a2 = cp.evaluate(PG)
    for _ in range(3): cp.click('#glPager .pi-page-nav:first-child'); cp.wait_for_timeout(150)
    a3 = cp.evaluate(PG)
    check('long style pager: ‹ › arrows, first and last page, the pages around the current one, one row inside the panel; arrows and numbers move the page',
          a0['txt'] == ['‹', '1', '2', '3', '4', '…', '13', '›'] and a0['inside'] and a0['rows'] == 1 and a1['cur'] == '2' and set(shown1) == {'1'}
          and a2['cur'] == '13' and a2['txt'] == ['‹', '1', '…', '10', '11', '12', '13', '›'] and a3['cur'] == '10' and a3['txt'] == ['‹', '1', '…', '9', '10', '11', '…', '13', '›'] and a3['inside'],
          f'{a0} {a1["cur"]} {shown1[:2]} {a2} {a3}')
    cp.evaluate("document.querySelector('#glPager [data-gl-goto=\"0\"]').click()"); cp.wait_for_timeout(200)
    cp.click('#glPager [data-gl-goto="2"]'); cp.wait_for_timeout(200)
    cp.click('[data-gl-style="sakura"]'); cp.wait_for_timeout(400)
    opn('style')
    tiles_shine = cp.evaluate("document.querySelectorAll('#glStyleGrid .gl-shine').length")
    shine_def = cp.evaluate(f"!!document.querySelector('#widget-{gid} .gl-shine')")
    cp.locator('label:has([data-gl-show="Shine"])').click(); cp.wait_for_timeout(300)
    shine_on = cp.evaluate(f"!!document.querySelector('#widget-{gid} .gl-shine')")
    cp.evaluate("(()=>{const e=document.getElementById('glBarH');e.value=40;e.dispatchEvent(new Event('input'));e.dispatchEvent(new Event('change'))})()")
    opn('text')
    cp.fill('#glTitle', 'ซับครบ 50 เล่นเกมผี'); cp.dispatch_event('#glTitle', 'change')
    cp.locator('label:has([data-gl-show="Pct"])').click(); cp.wait_for_timeout(200)
    for sid, v in (('glTitlePos', 'inside'), ('glTitleAlign', 'center'), ('glSumPos', 'below'), ('glSumAlign', 'left')):
        cp.click(f'#{sid} [data-gl-v="{v}"]'); cp.wait_for_timeout(150)
    cp.fill('#glUnit', 'คน'); cp.dispatch_event('#glUnit', 'change')
    cp.fill('#glDone', 'เย้!'); cp.dispatch_event('#glDone', 'change')
    cp.select_option('#glTFont', 'Bungee'); cp.wait_for_timeout(200)
    cp.locator('label:has(#glTStroke)').click(); cp.wait_for_timeout(200)
    cp.evaluate("(()=>{const e=document.getElementById('glSize');e.value=30;e.dispatchEvent(new Event('input'));e.dispatchEvent(new Event('change'))})()")
    fg = cp.evaluate("[...document.querySelectorAll('#glTFont optgroup')].map(g=>g.children.length)")
    opn('tone')
    cp.click('#glTones [data-gl-tone="3"]'); cp.wait_for_timeout(2800)
    w = [x for x in layout_widgets() if x['id'] == gid][0]
    keys = ('goalKind', 'goalSrc', 'goalGifts', 'goalTarget', 'goalStart', 'goalStyle', 'goalTitlePos', 'goalTitleAlign', 'goalSumPos', 'goalSumAlign', 'goalBarH', 'goalTitle', 'goalShowPct', 'goalShowShine', 'goalUnit', 'goalDoneText', 'goalFont', 'goalStroke', 'goalSize', 'goalA1', 'goalA2')
    sv = {k: w.get(k) for k in keys}
    check('every setting saved', sv == {'goalKind': 'subs', 'goalSrc': {'kick': False}, 'goalGifts': False, 'goalTarget': 50, 'goalStart': 7, 'goalStyle': 'sakura', 'goalTitlePos': 'inside', 'goalTitleAlign': 'center', 'goalSumPos': 'below', 'goalSumAlign': 'left', 'goalBarH': 40,
          'goalTitle': 'ซับครบ 50 เล่นเกมผี', 'goalShowPct': False, 'goalShowShine': False, 'goalUnit': 'คน', 'goalDoneText': 'เย้!', 'goalFont': 'Bungee', 'goalStroke': True, 'goalSize': 30, 'goalA1': '#fb923c', 'goalA2': '#f43f5e'}, str(sv))
    check('shine on by default, the switch turns it off; the style tiles in the panel never shine', shine_def and tiles_shine == 0 and not shine_on, f'default {shine_def}, tiles {tiles_shine}, after off {shine_on}')
    check('font list has the Thai and the English gaming groups', len(fg) == 2 and fg[1] >= 15, str(fg))
    cv = cp.evaluate(f"(()=>{{const b=document.querySelector('#widget-{gid} .gl-box');return {{cls:b.className,tin:!!b.querySelector('.gl-track .gl-in .gl-sc .gl-title'),sbl:!!b.querySelector('.gl-foot .gl-sl .gl-sum'),title:b.querySelector('.gl-title').textContent,pct:!!b.querySelector('.gl-pct'),shine:!!b.querySelector('.gl-shine'),ff:getComputedStyle(b).fontFamily}}}})()")
    check('the canvas follows: style, name in the bar centred, summary below left, percent hidden, font', 'gl-s-sakura' in cv['cls'] and cv['tin'] and cv['sbl'] and cv['title'] == 'ซับครบ 50 เล่นเกมผี' and not cv['pct'] and not cv['shine'] and cv['ff'].startswith('Bungee'), str(cv))
    # flat bar (owner): a switch, then a line-thickness slider 2-20 px; words set inside the bar sit above it
    opn('style')
    cp.locator('label:has(#glCompact)').click(); cp.wait_for_timeout(500)
    ui = cp.evaluate("[!!document.getElementById('glLineH'), !document.getElementById('glBarH'), glLineH.min, glLineH.max, glLineH.value, glLineReset.disabled]")
    cp.evaluate("(()=>{const e=document.getElementById('glLineH');e.value=3;e.dispatchEvent(new Event('input'));e.dispatchEvent(new Event('change'))})()"); cp.wait_for_timeout(2800)
    fb = cp.evaluate(f"(()=>{{const b=document.querySelector('#widget-{gid} .gl-box');const t=b.querySelector('.gl-track');return {{cmp:b.classList.contains('gl-compact'),h:Math.round(t.getBoundingClientRect().height/ (t.getBoundingClientRect().height?1:1)),css:getComputedStyle(t).height,inTrack:!!t.querySelector('.gl-title'),head:!!b.querySelector('.gl-head .gl-title')}}}})()")
    w = [x for x in layout_widgets() if x['id'] == gid][0]
    check('flat bar: switch shows a 2-20 px thickness slider instead of the height, a 3 px line, the name moves from inside the bar to above it, saved',
          ui == [True, True, '2', '20', '6', True] and fb['cmp'] and fb['css'] == '3px' and not fb['inTrack'] and fb['head'] and w.get('goalCompact') is True and w.get('goalLineH') == 3, f'{ui} {fb} {w.get("goalCompact")} {w.get("goalLineH")}')
    cp.click('#glLineReset'); cp.wait_for_timeout(600)
    cp.locator('label:has(#glCompact)').click(); cp.wait_for_timeout(2800)
    w = [x for x in layout_widgets() if x['id'] == gid][0]
    check('↺ thickness back to 6 px; switching flat off brings the bar height (40 px) and the name inside the bar back', 'goalLineH' not in w and 'goalCompact' not in w and w.get('goalBarH') == 40
          and cp.evaluate(f"!!document.querySelector('#widget-{gid} .gl-track .gl-title')"), str({k: w.get(k) for k in ('goalLineH', 'goalCompact', 'goalBarH')}))
    opn('tone')
    cp.click('#glResetTone'); cp.wait_for_timeout(300)
    opn('goal')
    alert('s2', event='sub', platform='twitch', username='l'); cp.wait_for_timeout(200)
    cp.click('#glReset'); cp.wait_for_timeout(2800)
    w = [x for x in layout_widgets() if x['id'] == gid][0]
    check('↺ start again: starting point moves to now, starting amount 0; ↺ colours back to the style', w.get('goalBase') == OE.goal_counts() and w.get('goalStart') == 0 and not w.get('goalA1') and not w.get('goalA2'), str((w.get('goalBase'), w.get('goalStart'))))
    check('no page errors', not errors, '; '.join(errors[:3]))
    br.close()
check("the owner's own goal_counts.json is untouched", (root_counts.read_bytes() if root_counts.exists() else None) == root_before)
print('ALL PASS' if all(res) else 'SOME FAILED')
srv.shutdown(); os._exit(0 if all(res) else 1)
