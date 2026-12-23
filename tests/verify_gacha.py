"""Gacha widget. Parts: server (command, cooldown, plays per day and the bot message, queue, odds, own fortunes), page (real chat from the main window to the OBS page,
queue, empty screen, own texts, picture, English), composer (add, still machine, every setting, test button).
usage: python tests/verify_gacha.py server|page|composer [picture folder]   (page and composer: after npm run build)"""
import collections, json, os, random, re, sys, tempfile, threading, time, urllib.request
from pathlib import Path
sys.dont_write_bytecode = True; sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT)); os.chdir(ROOT); os.environ['BP3_TEST_ISOLATE'] = '1'
part = sys.argv[1]; shots = Path(sys.argv[2]) if len(sys.argv) > 2 else None; res = []
def check(n, ok, d=''):
    res.append(bool(ok)); print(('PASS ' if ok else 'FAIL ') + n + (f'  [{d}]' if d != '' and not ok else ''), flush=True)
def finish(): print('ALL PASS' if all(res) else 'SOME FAILED'); sys.stdout.flush(); os._exit(0 if all(res) else 1)

if part == 'server':
    import gacha_widget as G
    now = [100.0]; out = []; w = {'id': 'g', 'type': 'gacha', 'gcCmd': '!gacha, หมุน กาชา'}; lay = {'pages': [{'widgets': [w]}]}
    g = G.Gacha(lambda: lay, out.append, lambda: now[0], random.Random(1)); n = [0]
    def say(text, user='a', **k):
        n[0] += 1; before = len(out); g.on_chat({'event': 'CHAT_MESSAGE', 'payload': {'id': k.pop('id', n[0]), 'username': user, 'platform_key': 'twitch', 'text': text, **k}}); return len(out) - before
    check('command starts it', say('!gacha') == 1 and out[-1]['payload']['name'] == 'a')
    check('capitals, spaces and words after it are fine', say('  !GACHA please ', 'b') == 1); check('Thai command with a space', say('หมุน  กาชา', 'c') == 1)
    check('other text does not', say('!gachax', 'd') + say('ลอง !gacha', 'd') + say('gacha', 'd') + say('', 'd') == 0)
    check('same viewer must wait 30 s', say('!gacha', 'A') == 0); check('same name on another platform is another viewer', say('!gacha', 'a', platform_key='kick') == 1)
    now[0] += 31; check('and can play again after it', say('!gacha') == 1); check('one message counted once', say('!gacha', 'e', id=n[0]) == 0)
    check('demo and hidden messages are ignored', say('!gacha', 'f', demo=True) + say('!gacha', 'f', hide_from_overlay=True) == 0)
    w['hidden'] = True; now[0] += 2; check('hidden widget does not play', say('!gacha', 'g') == 0); del w['hidden']; now[0] += 1000
    got = sum(say('!gacha', f'u{i}') for i in range(60)); check('a flood of viewers stops at about 20 waiting', 20 <= got <= 21, got)
    now[0] += 1000; check('free again later, also for one left out', say('!gacha', 'u59') == 1)
    c = collections.Counter(g.draw(w)['tier'] for _ in range(5000)); check('equal chances by default', all(850 < c[i] < 1150 for i in range(5)), c)
    w['gcOdds'] = [0, 0, 100, 0, 0]; check('chances are followed', {g.draw(w)['tier'] for _ in range(300)} == {2}); w['gcOdds'] = [0] * 5; check('all zero = equal', len({g.draw(w)['tier'] for _ in range(200)}) == 5)
    w.update(gcOdds=[1, 0, 0, 0, 0], gcTitles=['เฮงสุด'], gcTexts=[['ก', 'ข', 'ค']]); d = [g.draw(w) for _ in range(6)]
    check('own name and descriptions, none twice before all were used', {x['title'] for x in d} == {'เฮงสุด'} and {x['text'] for x in d[:3]} == {'ก', 'ข', 'ค'} == {x['text'] for x in d[3:]}, d)
    del w['gcTexts']; w['id'] = 'new'; d = [g.draw(w) for _ in range(100)]; check('ready-made: 100 different ones in a row', len({x['seed'] for x in d}) == 100 and d[0]['text'] is None and all(1 <= x['number'] <= 99 for x in d))
    for bad in ({'gcOdds': 'x'}, {'gcOdds': [None, 'a']}, {'gcTexts': 5}, {'gcTexts': [None, 3]}, {'gcTitles': {}}, {'gcHold': 'x', 'gcCool': None}, {'gcCmd': 7}): g.draw({'id': 'z', **bad}); G.commands(bad)
    check('broken settings do not stop it', True)
    lay2 = G.Gacha(lambda: 1 / 0, out.append); lay2.on_chat({'event': 'CHAT_MESSAGE', 'payload': {'id': 1, 'username': 'x', 'text': 'hi'}}); check('an error never reaches chat', True)
    # plays per day: 3 unless changed, kept over a restart, told once by the bot
    d0 = Path(tempfile.mkdtemp(prefix='bp3-gacha-day-')); f = d0 / 'gacha_daily.json'; day = ['2026-01-01']; told = []; sent_ok = [True]; w3 = {'id': 'd', 'type': 'gacha', 'gcCool': 0}; lay3 = {'pages': [{'widgets': [w3]}]}
    def tell(*a): told.append(a); return sent_ok[0]
    def make(): return G.Gacha(lambda: lay3, out.append, lambda: now[0], random.Random(1), notify=tell, path_fn=lambda: f, today=lambda: day[0])
    def many(k, user='Mali', plat='twitch'):
        global g
        c = 0
        for _ in range(k): now[0] += 100; c += say('!gacha', user, platform_key=plat)
        time.sleep(.15); return c
    g = make(); check('3 plays a day by default', many(3) == 3 and not told); check('the 4th shows nothing and the bot tells the viewer', many(1) == 0 and told == [('twitch', 'Mali', 3)], told)
    check('told only once, still nothing on screen', many(4) == 0 and len(told) == 1, told); check('other viewers and platforms have their own 3', many(5, 'Nok') == 3 and many(5, 'Mali', 'kick') == 3)
    t = f.read_text(encoding='utf-8'); check('names are not written in the file', 'mali' not in t.lower() and 'nok' not in t.lower() and len(json.loads(t)['plays']) == 3, t)
    g = make(); check('closing the app does not start the count again', many(2) == 0); day[0] = '2026-01-02'; told.clear(); check('next day: 3 again', many(4) == 3 and len(told) == 1, told)
    w3['gcDailyMax'] = 5; check('own number of times', many(5) == 2); w3['gcDaily'] = False; check('switched off: no limit', many(9) == 9); del w3['gcDaily']; w3['gcDailyMax'] = 1
    sent_ok[0] = False; told.clear(); many(1, 'x'); many(2, 'x'); check('bot not connected: tried again at the next command', len(told) == 2, told); sent_ok[0] = True
    told.clear(); w3['gcCool'] = 9999; many(1, 'y'); check('at the limit the wait time does not hide the message', many(1, 'y') == 0 and len(told) == 1, told); w3['gcCool'] = 0
    f.write_text('{broken'); g = make(); check('a broken file does not stop it', many(1, 'z') == 1); g = G.Gacha(lambda: lay3, out.append, lambda: now[0], path_fn=lambda: f / 'no' / 'x', today=lambda: day[0]); check('nor one that cannot be written', many(1, 'z') == 1)
    n0 = len(told); [G.daily_limit({'gcDailyMax': v}) for v in (None, 'x', [], float('nan'))]; g = make(); [g.test('d', 'tester') for _ in range(5)]; check('the test button is not counted', len(told) == n0 and g.plays == {})
    # the real bot, with a stand-in for the Twitch connection
    import launch_dev as L
    class C: can_send = is_connected = True; bot_username = 'mybot'
    c = C(); c.sent = []; c.send_message = lambda x: (c.sent.append(x), True)[1]; br = L.chat_bridge; br._clients['twitch'] = c
    br.bot.configure({'enabled': False, 'platforms': ['twitch']}); check('bot switched off: nothing sent', not L._gacha_used_up('twitch', 'Mali', 3) and not c.sent)
    br.bot.configure({'enabled': True, 'platforms': ['twitch']}); br.translator.target_lang = 'th'; check('bot sends it in Thai', L._gacha_used_up('twitch', 'Mali', 3) and c.sent == ['@Mali คุณทำนายครบ 3 ครั้งของวันนี้แล้ว ไว้วันหลังค่อยมาทำนายใหม่นะ'], c.sent)
    br.translator.target_lang = 'en'; L._gacha_used_up('twitch', 'a\r\nQUIT', 3); check('English app: English; a name cannot add a line', '\n' not in c.sent[1] and c.sent[1].startswith("@a QUIT You've used all 3") and not re.search('[ก-๙]', c.sent[1]), c.sent)
    check('nothing for a platform without a bot', not L._gacha_used_up('youtube', 'Mali', 3)); br.set_bot_blocklist(['mali'], []) if hasattr(br, 'set_bot_blocklist') else br._bot_blocked_names.add('mali'); L._gacha_used_up('twitch', 'Mali', 3); check('a viewer blocked from the bot gets no answer', len(c.sent) == 2)
    check('the app uses it', L.gacha.notify is L._gacha_used_up and Path(L.gacha.path_fn()).name == 'gacha_daily.json')
    calls = [0]
    def slow(): calls[0] += 1; return lay
    g2 = G.Gacha(slow, out.append); [g2.on_chat({'event': 'CHAT_MESSAGE', 'payload': {'id': i, 'username': 'x', 'text': 'hello'}}) for i in range(3000)]; check('a chat burst reads the layout once a second', calls[0] <= 3, calls)
    finish()

import launch_dev
from http.server import ThreadingHTTPServer
from playwright.sync_api import sync_playwright
tmp = Path(tempfile.mkdtemp(prefix='bp3-gacha-')); launch_dev.LAYOUT_FILE = str(tmp / 'l.json'); launch_dev._LAYOUT_CACHE = None
def layout(*ws): launch_dev.save_layout({'activePageId': 'p', 'pages': [{'id': 'p', 'name': 'p', 'widgets': list(ws)}]})
layout({'id': 'g', 'type': 'gacha', 'x': 560, 'y': 172, 'width': 800, 'height': 736, 'gcCmd': '!gacha', 'gcHold': 1, 'gcOdds': [100, 100, 100, 100, 0] if part == 'composer' else [100, 0, 0, 0, 0]})
srv = ThreadingHTTPServer(('127.0.0.1', 0), launch_dev.QuietHandler); threading.Thread(target=srv.serve_forever, daemon=True).start()
B = f'http://127.0.0.1:{srv.server_port}'; errors = []
def saved(): return json.loads(urllib.request.urlopen(B + '/api/composer/layout').read())['pages'][0]['widgets']
F = "document.querySelector('.gc-host iframe')"
READ = f"()=>{{const f={F};if(!f||!f.contentDocument)return null;const d=f.contentDocument,s=d.getElementById('gacha-stage');if(!s||s.hidden)return null;const q=i=>d.getElementById('gacha-'+i).textContent;return {{name:q('name-text'),title:q('title'),text:q('message-text'),num:q('number'),cls:s.className,sign:q('sign'),theme:s.dataset.gachaTheme,img:s.dataset.gachaImage,mimg:(d.getElementById('gacha-machine-image').getAttribute('href')||'').slice(0,20)}}}}"
def until(pg, js, t=15000):
    try: pg.wait_for_function(js, timeout=t); return True
    except Exception: return False
REVEAL = f"()=>{{const f={F};return f&&f.contentDocument?.getElementById('gacha-stage')?.classList.contains('gacha-reveal')}}"
GONE = f"()=>!{F}"
def pic(pg, n, el=None):
    if shots: shots.mkdir(parents=True, exist_ok=True); (el or pg).screenshot(path=str(shots / n))
with sync_playwright() as p:
    br = p.chromium.launch(channel='msedge'); ctx = br.new_context(viewport={'width': 1920, 'height': 1080})
    ctx.add_init_script("try{localStorage.setItem('bp3_master_tts','false')}catch(e){}")
    ctx.on('page', lambda g: g.on('pageerror', lambda e: errors.append(str(e)[:200])))
    app = ctx.new_page(); app.goto(B + '/index.html'); app.wait_for_function("typeof openToolWindow==='function' && typeof injectIncomingChat==='function'"); app.wait_for_timeout(2500)
    if part == 'page':
        obs = br.new_context(viewport={'width': 1920, 'height': 1080}); obs.on('page', lambda g: g.on('pageerror', lambda e: errors.append(str(e)[:200])))   # OBS has its own browser storage
        o = obs.new_page(); o.goto(B + '/overlay.html'); o.wait_for_timeout(3000)
        o.add_style_tag(content='html{background:#3a4256!important}')
        check('nothing on screen while waiting, not even a frame', o.evaluate(f"()=>!!document.querySelector('.gc-host')&&!{F}"))
        say = lambda u, t: app.evaluate("([u,t])=>injectIncomingChat({username:u,platform:'Twitch',platform_key:'twitch',text:t})", [u, t])
        check('the command is not read aloud, normal chat is', until(app, "()=>BP3Gacha.isCommand('!gacha')", 5000) and app.evaluate("isInteractionCommandForTts('!gacha x')") and not app.evaluate("BP3Gacha.isCommand('สวัสดี')"))
        say('เม้ง<b>x</b>', 'สวัสดี'); say('เม้ง<b>x</b>', '!gacha'); say('คนที่สอง', '!gacha')
        check('chat command opens it on the OBS page', until(o, REVEAL)); a = o.evaluate(READ) or {}
        check('viewer name as plain text', a.get('name') == 'เม้ง<b>x</b> หมุนกาชา', a); check('level and a ready-made fortune', a.get('title') == 'โชคดีมาก' and len(a.get('text', '')) > 20 and re.fullmatch(r'หมายเลข \d\d', a.get('num', '')), a)
        o.wait_for_timeout(700); pic(o, 'obs_result.png')
        r = o.evaluate(f"()=>{{const f={F},h=f.parentElement.getBoundingClientRect(),b=f.getBoundingClientRect(),c=f.contentDocument.querySelector('.gacha-card').getBoundingClientRect(),k=b.width/f.contentWindow.innerWidth;return [b.left+c.left*k-h.left,b.top+c.top*k-h.top,h.right-(b.left+c.right*k),h.bottom-(b.top+c.bottom*k),c.width*k/h.width]}}")
        check('the result sits inside the widget box and fills it', min(r[:4]) >= -1 and r[4] > .7, r)
        ok = until(o, f"()=>{F}?.contentDocument?.getElementById('gacha-name-text')?.textContent.startsWith('คนที่สอง')"); check('second viewer plays after the first', ok)
        until(o, REVEAL); b = o.evaluate(READ) or {}; check('with a different fortune', b.get('text') and b['text'] != a.get('text'), b)
        check('screen empty and frame gone at the end', until(o, GONE)); check('no animation left', o.evaluate("document.getAnimations().filter(x=>x.effect?.target?.closest?.('.gc-host')).length") == 0)
        import base64
        png = base64.b64decode('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8DwHwAFBQIAX8jx0gAAAABJRU5ErkJggg==')
        url = json.loads(urllib.request.urlopen(urllib.request.Request(B + '/api/playroom/import', png, {'Content-Type': 'application/octet-stream', 'X-Filename': 'a.png'})).read())['url']
        layout({'id': 'g', 'type': 'gacha', 'x': 300, 'y': 300, 'width': 500, 'height': 400, 'gcCmd': 'หมุน', 'gcHold': 1, 'gcOdds': [0, 0, 0, 0, 9], 'gcTheme': 'gaming', 'gcSign': 'ตู้ของฉัน', 'gcImg': url, 'gcImgs': [None, None, None, None, url],
                'gcTitles': [None, None, None, None, 'เกลือสุด ๆ'], 'gcTexts': [None, None, None, None, ['ที่' * 100]], 'gcTFont': 'Itim', 'gcTColor': '#ff0000', 'gcTStroke': True})
        app.evaluate("fetch('/api/overlay/events',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({event:'CANVAS_LAYOUT_SAVED',payload:{}})})"); o.wait_for_timeout(2500)
        say('ใหม่', 'หมุน'); check('changed command works without a reload', until(o, f"()=>{F}?.contentDocument?.getElementById('gacha-stage')?.className.includes('gacha-shift')"))
        a = o.evaluate(READ) or {}; pic(o, 'obs_custom_machine.png'); check('own style, machine name and picture', a.get('theme') == 'gaming' and a.get('sign') == 'ตู้ของฉัน' and a.get('mimg', '').startswith('data:image/png'), a)
        until(o, REVEAL); o.wait_for_timeout(700); a = o.evaluate(READ) or {}; pic(o, 'obs_custom_result.png'); check('own result name, description and picture', a.get('title') == 'เกลือสุด ๆ' and a.get('text') == 'ที่' * 100 and a.get('img') == 'true', a)
        s = o.evaluate(f"()=>{{const d={F}.contentDocument,t=d.getElementById('gacha-text'),m=d.getElementById('gacha-message-text'),c=getComputedStyle(m);return [m.scrollHeight<=t.clientHeight,c.color,c.fontFamily,c.webkitTextStrokeWidth]}}")
        check('long text fits; own font, colour and stroke', s[0] and s[1] == 'rgb(255, 0, 0)' and 'Itim' in s[2] and s[3] == '4px', s)
        layout(); app.evaluate("fetch('/api/overlay/events',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({event:'CANVAS_LAYOUT_SAVED',payload:{}})})"); check('widget deleted while playing: gone at once', until(o, "()=>!document.querySelector('.gc-host')", 5000))
        layout({'id': 'g', 'type': 'gacha', 'x': 560, 'y': 172, 'width': 800, 'height': 736, 'gcHold': 1, 'gcTheme': 'floral'}); app.evaluate("BP3I18N.setLang('en')"); app.wait_for_timeout(1000); o.reload(); o.wait_for_timeout(3000); o.add_style_tag(content='html{background:#3a4256!important}')
        app.wait_for_timeout(1200); say('Sam', '!gacha'); until(o, REVEAL); o.wait_for_timeout(700); a = o.evaluate(READ) or {}; pic(o, 'obs_english.png')
        check('English app: everything in English', a.get('name') == 'Sam spins the gacha' and a.get('num', '').startswith('No. ') and not re.search('[ก-๙]', json.dumps(a, ensure_ascii=False)), a)
    else:
        with app.expect_popup() as info: app.evaluate("openToolWindow('composer')")
        c = info.value; c.set_viewport_size({'width': 1920, 'height': 1000}); c.wait_for_load_state('domcontentloaded'); c.wait_for_timeout(2500)
        ST = f"()=>{F}?.contentDocument?.getElementById('gacha-stage')?.className==='gacha-still'"
        check('Composer shows the machine standing still', until(c, ST)); pic(c, 'composer.png')
        n0 = len(saved()); c.evaluate("document.querySelector('.btn-add-widget[data-widget-type=gacha]').click()"); c.click('#composerConfirmModal button:has-text("ยืนยันเพิ่มซ้ำ")'); c.wait_for_timeout(3000); check('toolbar button adds one', len([w for w in saved() if w['type'] == 'gacha']) == 2 and n0 == 1)
        layout_g = "ComposerStudio.selectWidget('g');ComposerStudio.openWidgetSettings('g')"; c.evaluate(layout_g); c.wait_for_timeout(700)
        op = lambda k: (c.evaluate("k=>{const s=document.querySelector(`[data-gc-sec=${k}]`);if(!s.classList.contains('open'))s.querySelector('[data-gc-acc]').click()}", k), c.wait_for_timeout(200))
        op('cmd'); c.fill('#gcCmd', ' !spin ,  หมุน '); c.press('#gcCmd', 'Tab'); c.fill('#gcCool', '10'); c.press('#gcCool', 'Tab'); c.fill('#gcHold', '99'); c.press('#gcHold', 'Tab'); pic(c, 'set_cmd.png')
        check('limit per day: on and 3 to begin with', c.is_checked('#gcDaily') and c.input_value('#gcDailyMax') == '3' and c.is_enabled('#gcDailyMax'))
        c.fill('#gcDailyMax', '0'); c.press('#gcDailyMax', 'Tab'); a = c.input_value('#gcDailyMax'); c.fill('#gcDailyMax', '7'); c.press('#gcDailyMax', 'Tab'); c.uncheck('#gcDaily'); check('0 becomes 1; off greys the number out', a == '1' and c.is_disabled('#gcDailyMax'), a)
        op('style'); c.click('#gcTheme [data-v=gaming]'); c.wait_for_timeout(300); c.fill('#gcSign', 'ตู้ทดสอบ'); c.press('#gcSign', 'Tab')
        check('canvas follows style and name', until(c, f"()=>[...document.querySelectorAll('.gc-host iframe')].some(f=>f.contentDocument?.getElementById('gacha-sign')?.textContent==='ตู้ทดสอบ'&&f.contentDocument.getElementById('gacha-stage').dataset.gachaTheme==='gaming')", 6000))
        with c.expect_file_chooser() as fc: c.click('#gcImgPick')
        fc.value.set_files(str(ROOT / 'src/favicon.png')); check('picture on the machine', until(c, "()=>[...document.querySelectorAll('.gc-host iframe')].some(f=>f.contentDocument?.getElementById('gacha-machine-image')?.getAttribute('href'))", 8000)); c.wait_for_timeout(400); pic(c, 'set_style.png')
        op('fortune'); c.click('#gcTiers [data-t="4"]'); c.wait_for_timeout(300); c.fill('#gcTitle', 'เกลือ'); c.press('#gcTitle', 'Tab'); 
        c.click('#gcEdit'); RW = '#gcList .gc-row textarea'; until(c, f"()=>document.querySelectorAll('{RW}').length===100", 9000); first = c.locator(RW).first.input_value(); second = c.locator(RW).nth(1).input_value()
        check('all 100 ready-made texts are listed', c.locator(RW).count() == 100 and len(first) > 20 and '100' in c.inner_text('#gcCount'), c.inner_text('#gcCount'))
        c.locator(RW).nth(1).focus(); c.press(f'{RW} >> nth=1', 'Tab'); c.wait_for_timeout(700); check('looking without changing stores nothing', not (next(w for w in saved() if w['id'] == 'g').get('gcTexts')))
        c.locator(RW).nth(0).click(); c.keyboard.press('Control+End'); c.keyboard.type(' แก้แล้ว'); c.wait_for_timeout(300); pic(c, 'set_fortune_list.png'); c.wait_for_timeout(3000)   # saved while still typing in the box
        l = next(w for w in saved() if w['id'] == 'g')['gcTexts'][4]; check('editing a ready-made text saves the whole list', len(l) == 100 and l[0] == first + ' แก้แล้ว' and l[1] == second, l[:2])
        c.click('#gcAdd'); c.keyboard.type('ของฉันเอง'); c.keyboard.press('Enter'); c.locator('#gcList .gc-row button').nth(2).click(); c.wait_for_timeout(2500); l = next(w for w in saved() if w['id'] == 'g')['gcTexts'][4]
        check('add one, delete one', len(l) == 100 and l[0] == 'ของฉันเอง' and l[1] == first + ' แก้แล้ว' and second not in l, l[:3])
        # an update puts new program files in place and starts again: the layout is read from disk through the same code
        launch_dev._LAYOUT_CACHE = None; w = next(w for p in launch_dev.get_layout()['pages'] for w in p['widgets'] if w['id'] == 'g'); check('kept after a restart', w['gcTexts'][4] == l)
        c.reload(); c.wait_for_timeout(3000); c.evaluate(layout_g); c.wait_for_timeout(700); op('fortune'); check('panel says edited', c.evaluate("()=>{document.querySelector('#gcTiers [data-t=\"4\"]').click();return document.getElementById('gcOwn').textContent}") == 'แก้ไขแล้ว'); c.click('#gcEdit'); until(c, f"()=>document.querySelectorAll('{RW}').length===100", 9000)
        check('the edited list is shown again after a restart', c.locator(RW).first.input_value() == 'ของฉันเอง')
        c.evaluate("()=>{const d=new DataTransfer();d.setData('text','หนึ่ง\\n\\n  สอง  ');const a=document.querySelector('#gcList textarea');a.closest('.gc-list').querySelectorAll('.gc-row').forEach((r,i)=>i&&r.remove());a.value='';a.dispatchEvent(new ClipboardEvent('paste',{clipboardData:d,bubbles:true,cancelable:true}))}"); c.wait_for_timeout(300)
        n1 = len(saved()); c.click('#gcDlgTabs [data-t="0"]'); check('tab opens another result, still ready-made', c.locator(RW).count() == 100 and c.is_disabled('#gcTextsReset')); c.focus('#gcDone'); c.keyboard.press('Delete'); c.wait_for_timeout(300)
        c.click('#gcDlgTabs [data-t="4"]'); check('and back: own texts are there', c.locator(RW).count() == 2 and c.locator(RW).nth(1).input_value() == 'สอง')
        c.keyboard.press('Escape'); c.wait_for_timeout(500); check('Esc closes only this page; Delete in it never removes the widget', c.locator('#gcDlg').count() == 0 and c.locator('#gcEdit').is_visible() and len(saved()) == n1 and c.evaluate("()=>ComposerStudio.state.pages.flatMap(p=>p.widgets).some(w=>w.id==='g')"))
        c.evaluate("()=>{const r=document.getElementById('gcOdd');r.value=80;r.dispatchEvent(new Event('input',{bubbles:true}));r.dispatchEvent(new Event('change',{bubbles:true}))}"); c.wait_for_timeout(300); pic(c, 'set_fortune.png')
        check('share of each result shown', c.inner_text('#gcPct4') == '17%' and c.inner_text('#gcTiers [data-t="4"]').startswith('เกลือ'), c.inner_text('#gcTiers'))   # 80 of 480
        c.wait_for_timeout(2500); g = next(w for w in saved() if w['id'] == 'g')
        check('everything saved', g['gcCmd'] == '!spin, หมุน' and g['gcDaily'] is False and g['gcDailyMax'] == 7 and g['gcCool'] == 10 and g['gcHold'] == 30 and g['gcTheme'] == 'gaming' and g['gcSign'] == 'ตู้ทดสอบ' and g['gcImg'].startswith('/playroom-media/') and g['gcTitles'][4] == 'เกลือ' and g['gcTexts'][4] == ['หนึ่ง', 'สอง'] and g['gcOdds'][4] == 80, g)
        op('cmd'); c.fill('#gcHold', '1'); c.press('#gcHold', 'Tab'); op('fortune'); c.click('#gcTestT')
        T = "()=>[...document.querySelectorAll('.gc-host iframe')].some(f=>{const d=f.contentDocument;return d&&d.getElementById('gacha-title').textContent==='เกลือ'&&['หนึ่ง','สอง'].includes(d.getElementById('gacha-message-text').textContent)})"
        check('test button plays that result in the Composer', until(c, T)); c.wait_for_timeout(4800); pic(c, 'composer_test.png')
        check('and the machine stands again', until(c, "()=>[...document.querySelectorAll('.gc-host iframe')].every(f=>f.contentDocument.getElementById('gacha-stage').className==='gacha-still')"))
        kept = launch_dev.get_layout().get('widgetMemory', {}).get('gacha', {}); check('own texts are also kept apart from the widget', kept.get('gcTexts', [None] * 5)[4] == ['หนึ่ง', 'สอง'], kept)
        c.evaluate("document.querySelector('.btn-add-widget[data-widget-type=gacha]').click()"); c.click('#composerConfirmModal button:has-text("ยืนยันเพิ่มซ้ำ")'); c.wait_for_timeout(2500); nw = saved()
        check('a Gacha added later starts with them', nw and any(w['type'] == 'gacha' and w['id'] != 'g' and (w.get('gcTexts') or [None] * 5)[4] == ['หนึ่ง', 'สอง'] for w in nw)); c.evaluate(layout_g); c.wait_for_timeout(700); op('fortune')
        c.click('#gcTierReset'); c.wait_for_timeout(400); c.evaluate("()=>[...document.querySelectorAll('button')].filter(b=>b.textContent.trim()==='ใช้ชุดเดิม').pop()?.click()"); c.wait_for_timeout(2500); g = next(w for w in saved() if w['id'] == 'g'); check('back to the ready-made set', not g.get('gcTexts') and not g.get('gcTitles'), g)
        c.evaluate("()=>localStorage.setItem('bp3_lang','en')"); c.reload(); c.wait_for_timeout(3000); c.evaluate(layout_g); c.wait_for_timeout(900)
        op('cmd'); check('limit setting kept, switch back on', not c.is_checked('#gcDaily') and c.input_value('#gcDailyMax') == '7'); c.check('#gcDaily'); c.wait_for_timeout(300); pic(c, 'set_cmd_english.png'); check('back on works', c.is_enabled('#gcDailyMax')); op('fortune'); c.click('#gcEdit'); until(c, "()=>document.querySelectorAll('#gcList .gc-row').length===36", 9000); pic(c, 'dlg_english.png'); d = c.inner_text('#gcDlg') + ' '.join(c.evaluate("()=>[...document.querySelectorAll('#gcDlg textarea')].map(a=>a.value)")); check('fortunes page in English', not re.search('[ก-๙]', d), re.findall('[ก-๙ ]+', d)[:4]); c.click('#gcDone')
        t = c.evaluate("()=>[...document.querySelectorAll('[data-gc-sec]')].map(s=>s.textContent).join(' ').replace(/เสี่ยงดวง\\S*|ตู้ทดสอบ|หมุน/g,'')"); left = set(re.findall('[ก-๙][ก-๙ ]*', t)); check('settings in English', not left, left)
    check('no page errors', not errors, errors[:3]); br.close()
finish()
