"""Popup Info pictures and chat commands (merged with Replie, 2026-12-27).
On the OBS page: a command shows in the Popup Info bar with its own theme and goes before a timed message, which comes
back; the same command is never in line twice, others wait their turn; a picture never leaves the screen at any slider
position and size; a timed picture; the chosen entrance and exit; a page without Popup Info; a lost connection; a command from before
the move to Popup Info (changed over by itself); a command looks like a timed message; nothing animates forever.
In the settings: the two tabs, a command made, renamed, given a theme and a picture, kept in the app; ▶ and the sliders
reach OBS; both tabs share one card layout and one set of look settings; the settings window behind the rail button and the Composer, both ways.
usage: python tests/verify_popup_commands.py [folder for pictures]"""
import json, os, sys, tempfile, threading, time
from pathlib import Path
sys.dont_write_bytecode = True; sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT)); os.chdir(ROOT)
tmp = Path(tempfile.mkdtemp(prefix='bp3-popupcmd-'))
os.environ.update(BP3_TEST_ISOLATE='1', BP3_DATA_DIR=str(tmp))
import launch_dev
from http.server import ThreadingHTTPServer
from playwright.sync_api import sync_playwright
launch_dev.LAYOUT_FILE = str(tmp / 'layout.json'); launch_dev._LAYOUT_CACHE = None
SHOTS = sys.argv[1] if len(sys.argv) > 1 else None
svg = lambda w, h, c, t: "data:image/svg+xml;utf8," + f"<svg xmlns='http://www.w3.org/2000/svg' width='{w}' height='{h}'><rect width='100%' height='100%' rx='18' fill='{c}'/><text x='50%' y='54%' font-size='{h // 5}' font-family='Kanit' text-anchor='middle' fill='white'>{t}</text></svg>".replace('#', '%23')
WIDE, TALL = svg(800, 450, '#e11d74', 'ตารางไลฟ์'), svg(300, 900, '#0f766e', 'สูง')
def pi(**k): return {'id': 'a', 'type': 'popup_info', 'x': 300, 'y': 900, 'width': 1000, 'height': 64, 'piDuration': 8, 'piStyle': 'pop', 'piAnimIn': 'fade', 'piAnimOut': 'fade', **k}
MSG = {'id': 'm1', 'label': 'ประกาศ', 'text': 'ข้อความตามเวลา', 'every': 10, 'on': True}
launch_dev.save_layout({'activePageId': 'p', 'pages': [
    {'id': 'p', 'name': 'p', 'widgets': [pi(piMessages=[MSG])]},
    {'id': 'q', 'name': 'q', 'widgets': [pi(id='b', piMessages=[{'id': 'g1', 'label': '', 'text': '', 'every': 1, 'on': True, 'kind': 'image', 'img': WIDE, 'x': 100, 'y': 0, 'size': 30, 'picIn': 'wipe', 'picOut': 'zoom'}])]},
    {'id': 'r', 'name': 'r', 'widgets': []}]})
srv = ThreadingHTTPServer(('127.0.0.1', 0), launch_dev.QuietHandler); threading.Thread(target=srv.serve_forever, daemon=True).start()
B = f'http://127.0.0.1:{srv.server_port}'
res, errors = [], []
def check(name, ok, detail=''):
    res.append(bool(ok)); print(('PASS ' if ok else 'FAIL ') + name + (f'  [{detail}]' if detail != '' and not ok else ''), flush=True)
BAR = "(()=>{const b=document.querySelector('.pi-host .pi-live:not([data-leaving])');return b?{mid:b.dataset.mid,text:b.querySelector('.pi-msg').textContent,label:(b.querySelector('.pi-label')||{}).textContent,cls:b.querySelector('.pi-bar').className}:null})()"
PIC = "(()=>{const b=document.querySelector('.pi-pic'),s=document.getElementById('obsCanvasStage');if(!b)return null;return {key:b.dataset.key,l:b.offsetLeft,t:b.offsetTop,w:b.offsetWidth,h:b.offsetHeight,W:s.offsetWidth,H:s.offsetHeight}})()"
def until(pg, js, ms=6000):
    try: pg.wait_for_function(js, timeout=ms); return True
    except Exception: return False
with sync_playwright() as p:
    br = p.chromium.launch(channel='msedge'); ctx = br.new_context(viewport={'width': 1920, 'height': 1080})
    ctx.route('https://**/*', lambda r: r.continue_() if 'fonts.g' in r.request.url else r.abort())
    ctx.add_init_script("""try{localStorage.setItem('bp3_master_tts','false');if(!localStorage.getItem('bp3_replie_commands'))localStorage.setItem('bp3_replie_commands',JSON.stringify({
      '!rules':{enabled:true,cooldown:0,pi:{kind:'text',label:'กฎ',text:'คุยกันสุภาพ',style:'sticky',dur:4}},
      '!discord':{enabled:true,cooldown:60,pi:{kind:'text',label:'',text:'ลิงก์อยู่ใต้คลิป',style:'',dur:4}},
      '!old':{enabled:true,cooldown:0,text:'แบบเดิม',legacyPayload:{duration_sec:4,ticker:{enabled:true,text:'แบบเดิม',title:'หัว',layout:'bottom_ticker',pos_x:50,pos_y:88},image:{enabled:true,image_url:'/assets/legacy_character.png',pos_x:15,pos_y:88,scale:.5,anim_in:'slide-left',anim_out:'zoom'}}},
      '!simple':{text:'ง่ายๆ',imageUrl:'',enabled:false}}))}catch(e){}""")
    ctx.on('page', lambda pg: pg.on('pageerror', lambda e: errors.append(str(e)[:200])))
    app = ctx.new_page(); app.goto(B + '/index.html'); app.wait_for_function("typeof checkRealReplieCommand==='function'&&window.BP3PopupCommands"); app.wait_for_timeout(1200)
    chat = lambda t: app.evaluate("t=>checkRealReplieCommand({text:t,username:'viewer'},'viewer')", t)
    obs = ctx.new_page(); obs.goto(B + '/?p=1'); 
    check('the timed message shows by itself', until(obs, f"({BAR}||{{}}).mid==='m1'"))
    # ── chat commands ──
    t0 = time.time(); chat('!rules'); ok = until(obs, f"({BAR}||{{}}).mid==='cmd:!rules'", 5000); b = obs.evaluate(BAR) or {}
    check('a command goes before the timed message', ok and time.time() - t0 < 4, round(time.time() - t0, 1))
    check('with its own text, label and theme', b.get('text') == 'คุยกันสุภาพ' and 'กฎ' in (b.get('label') or '') and 'pi-s-sticky' in b.get('cls', ''), b)
    chat('!rules'); chat('!discord'); chat('!discord')
    check('the next command waits, then shows with the Popup Info theme', until(obs, f"({BAR}||{{}}).mid==='cmd:!discord'", 8000) and 'pi-s-pop' in obs.evaluate(BAR)['cls'])
    check('the timed message comes back afterwards, no command twice', until(obs, f"(()=>{{const b={BAR};return b&&!b.mid.startsWith('cmd:!disc')}})()", 9000) and obs.evaluate(BAR)['mid'] == 'm1', obs.evaluate(BAR))
    # ── pictures never leave the screen ──
    bad = []
    for img in (WIDE, TALL):
        for x, y, size in ((0, 0, 40), (100, 100, 40), (100, 0, 100), (0, 100, 100), (50, 50, 100), (100, 100, 10), (999, -50, 500)):
            obs.evaluate("([img,x,y,size])=>BP3PopupInfo.command({cmd:'!t',test:true,duration:5,pi:{kind:'image',img,x,y,size,picIn:'fade',picOut:'fade'}})", [img, x, y, size])
            obs.wait_for_function("document.querySelectorAll('.pi-pic').length===1"); obs.wait_for_timeout(40); g = obs.evaluate(PIC)
            if g['l'] < 0 or g['t'] < 0 or g['l'] + g['w'] > g['W'] + 1 or g['t'] + g['h'] > g['H'] + 1 or g['w'] < 20: bad.append((x, y, size, g))
            if (x, size) == (100, 40) and (abs(g['l'] + g['w'] - g['W']) > 1 or abs(g['t'] + g['h'] - g['H']) > 1): bad.append(('corner', g))
    check('pictures stay whole on the screen at every slider position and size', not bad, bad[:2])
    over = obs.evaluate("""async()=>{const out=[];for(const k of ['zoom','pop']){BP3PopupInfo.command({cmd:'!t',test:true,duration:5,pi:{kind:'image',img:document.querySelector('.pi-pic img').src,x:100,y:100,size:60,picIn:k}});
      await new Promise(r=>setTimeout(r,60));const e=document.querySelector('.pi-pic'),a=e.getAnimations()[0];a.pause();for(let t=0;t<=550;t+=50){a.currentTime=t;const r=e.getBoundingClientRect();if(r.right>1921||r.bottom>1081||r.left<-1||r.top<-1)out.push([k,t])}}return out}""")
    check('growing entrances do not push it over the edge either', not over, over)
    obs.evaluate("BP3PopupInfo.dismiss()"); check('dismiss takes the picture away', until(obs, "!document.querySelector('.pi-pic')", 2500))
    # ── a timed picture, its own page ──
    q = ctx.new_page(); q.goto(B + '/?p=2'); ok = until(q, "!!document.querySelector('.pi-pic')")
    kf = q.evaluate("(()=>{const e=document.querySelector('.pi-pic');return e&&e.getAnimations().map(a=>JSON.stringify(a.effect.getKeyframes())).join()})()") or ''
    g = q.evaluate(PIC) or {}
    check('a timed picture shows, top right, with the chosen entrance', ok and 'inset' in kf and g['t'] == 0 and abs(g['l'] + g['w'] - g['W']) <= 1, (kf[:80], g))
    if SHOTS: q.wait_for_timeout(700); q.screenshot(path=SHOTS + '/timed.png')
    check('no empty bar comes with it', q.evaluate(BAR) is None)
    out = until(q, "(()=>{const e=document.querySelector('.pi-pic');return e&&e.getAnimations().some(a=>a.effect.getTiming().direction==='reverse'&&JSON.stringify(a.effect.getKeyframes()).includes('scale(0.6)'))})()", 9000)
    check('and leaves with the chosen exit', out and until(q, "!document.querySelector('.pi-pic')", 2000)); q.close()
    # ── no Popup Info on the page, and a page opened late ──
    r = ctx.new_page(); r.goto(B + '/?p=3'); r.wait_for_timeout(1500); chat('!rules')
    check('a page without Popup Info still shows the command', until(r, f"({BAR}||{{}}).mid==='cmd:!rules'")); 
    late = ctx.new_page(); late.goto(B + '/?p=3'); check('a page opened a moment later joins in', until(late, f"({BAR}||{{}}).mid==='cmd:!rules'", 4000))
    check('and it goes away cleanly', until(r, "!document.getElementById('piCmdFallback')", 9000) and until(late, "!document.getElementById('piCmdFallback')", 9000)); late.close()
    c = app.evaluate("_replieCommands['!old']"); v = c['pi']
    check('an old command is changed over by itself: text, label, picture, place, size, time, animations', c['text'] == 'แบบเดิม' and 'legacyPayload' not in c and c['before']['legacyPayload']['ticker']['title'] == 'หัว' and (v['kind'], v['text'], v['label'], v['x'], v['y'], v['size'], v['dur'], v['picIn'], v['picOut']) == ('both', 'แบบเดิม', 'หัว', 15, 88, 20, 4, 'slide-right', 'zoom'), c)
    check('one switched off stays off, one without a set time keeps its 4 s', app.evaluate("_replieCommands['!simple'].enabled===false&&_replieCommands['!simple'].pi.dur===4&&_replieCommands['!simple'].pi.text==='ง่ายๆ'"))
    chat('!old'); check('it shows as a Popup Info bar with its picture, nothing of the old look', until(r, f"({BAR}||{{}}).mid==='cmd:!old'&&!!document.querySelector('.pi-pic')&&!document.querySelector('.replie-wrapper')"))
    g = r.evaluate("(()=>{const b=document.getElementById('piCmdFallback'),e=b&&b.querySelector('.pi-bar');return e&&[b.offsetLeft,b.offsetTop,b.offsetWidth,b.offsetHeight,e.classList.contains('pi-s-pop'),!!e.querySelector('.pi-clock')]})()")
    check('on a page without the widget it stands and looks as on the page that has it', g == [300, 900, 1000, 64, True, True], g); r.close()
    # ── the settings ──
    cp = ctx.new_page(); cp.set_viewport_size({'width': 1600, 'height': 950}); cp.goto(B + '/index.html?popout=composer'); cp.wait_for_timeout(2300)
    check('the browser test button is gone', cp.locator('#btnCompTestBrowser').count() == 0 and cp.locator('#btnCompSave').count() == 1)
    cp.evaluate("[...document.querySelectorAll('dialog[open]')].forEach(e=>e.remove());ComposerStudio.selectWidget('a');ComposerStudio.openWidgetSettings('a')"); cp.wait_for_timeout(600)
    cp.click('[data-pi-tab="chat"]'); check('the chat command tab lists every command', cp.locator('#piCmdPane .pc-card').count() == 4 and not cp.locator('#piMsgList').is_visible())
    shape = "(sel)=>{const c=document.querySelector(sel),t=c.querySelector('.pi-msg-top');return [c.classList.contains('pi-msg-card'),getComputedStyle(c).padding,getComputedStyle(c).borderRadius,!!t.querySelector('.cwc-switch'),t.querySelectorAll('.pi-in-label').length>0,t.querySelectorAll('.pi-btn').length,!!c.querySelector('textarea.pi-in-text'),c.querySelectorAll('[data-pi-kind]').length,!!c.querySelector('.pi-pic-box .pi-grab')]}"
    a, b = cp.evaluate(shape, '#piMsgList .pi-msg-card'), cp.evaluate(shape, '#piCmdPane .pc-card'); check('a command card is laid out like a timed message', a == b and all(a), (a, b))
    LOOK = ['#piStyleGrid', '#piLabelMode', '#piClock', '#piCountdown', '#piAnimIn', '#piAnimOut', '#piSpeed', '#piScale', '#piAlign', '#piFont']
    check('style, label, clock and display settings show in the chat tab too, once', all(cp.locator(x).count() == 1 and cp.locator(x).is_visible() for x in LOOK) and not cp.locator('#piDuration').is_visible() and not cp.locator('#piStartAll').is_visible())
    if SHOTS: cp.locator('#piCmdPane').screenshot(path=SHOTS + '/cards_chat.png')
    cp.evaluate("document.querySelector('.pc-card[data-cmd=\"!discord\"] [data-pc=test]').click()"); until(cp, "!!document.querySelector('#composerCanvasStage .pi-live')")
    cp.select_option('#piLabelMode', 'time'); cp.select_option('#piClock', 'datetime'); cp.select_option('#piFont', 'Mali')
    look = "(()=>{const b=document.querySelector('%s .pi-live:not([data-leaving]) .pi-bar');return b&&[b.className,b.style.fontFamily,b.style.fontSize,[...b.querySelectorAll('[data-pi-time]')].map(e=>e.dataset.piTime).join()]})()"
    check('a change is taken over by a command that is up', until(cp, f"({look % '#composerCanvasStage'}||[]).slice(1).join('|').includes('Mali')&&({look % '#composerCanvasStage'}||[])[3]==='time,datetime'", 2500), cp.evaluate(look % '#composerCanvasStage'))
    cp.wait_for_timeout(1200); obs.bring_to_front(); cp.evaluate("document.querySelector('.pc-card[data-cmd=\"!discord\"] [data-pc=test]').click()"); until(obs, f"({BAR}||{{}}).mid==='cmd:!discord'"); one = obs.evaluate(look % '.pi-host')
    obs.evaluate("BP3PopupInfo.dismiss()"); obs.wait_for_timeout(600); cp.evaluate("document.querySelector('#piMsgList [data-pi-act=test]').click()"); until(obs, f"({BAR}||{{}}).mid==='m1'"); two = obs.evaluate(look % '.pi-host')
    check('on OBS a command and a timed message look the same', one and one == two, (one, two)); cp.bring_to_front()
    cp.select_option('#piLabelMode', 'text'); cp.select_option('#piClock', 'time'); cp.wait_for_timeout(300)
    cp.click('#pcAdd'); name = cp.locator('.pc-card:last-of-type [data-pc-f="name"]'); name.fill('มี เว้นวรรค'); name.press('Tab'); e1 = cp.inner_text('.pc-card:last-of-type .pc-err')
    name.fill('!Rules'); name.press('Tab'); e2 = cp.inner_text('.pc-card:last-of-type .pc-err'); name.fill('!ตาราง'); name.press('Tab')
    check('a name with a space or already used is refused', bool(e1) and bool(e2) and e1 != e2, (e1, e2))
    cp.fill('.pc-card:last-of-type [data-pc-f="label"]', 'ตาราง'); cp.fill('.pc-card:last-of-type [data-pc-f="text"]', 'จันทร์ พุธ ศุกร์')
    cp.locator('.pc-card:last-of-type label:has([data-pc-f="same"])').click(); cp.locator('.pc-card:last-of-type .pc-themes [data-pi-goto="1"]').click(); cp.locator('.pc-card:last-of-type [data-pi-style="gold"]').scroll_into_view_if_needed()
    vis = cp.locator('.pc-card:last-of-type .pi-style-tile:visible'); check('its own themes open, ten to a page', vis.count() == 10, vis.count()); vis.nth(6).click(); style = cp.get_attribute('.pc-card:last-of-type .pi-style-tile.active', 'data-pi-style')
    if SHOTS: cp.locator('.pc-card:last-of-type').screenshot(path=SHOTS + '/cmd_text.png')
    cp.click('.pc-card:last-of-type [data-pi-kind="both"]')
    png = tmp / 'pic.png'; from PIL import Image; im = Image.new('RGB', (640, 360), '#e11d74')
    from PIL import ImageDraw, ImageFont
    dr = ImageDraw.Draw(im); dr.rectangle((0, 250, 640, 360), fill='#7c1d5a'); f = lambda n: ImageFont.truetype('C:/Windows/Fonts/leelawdb.ttf', n)
    dr.text((320, 125), 'ตารางไลฟ์', font=f(84), fill='white', anchor='mm'); dr.text((320, 305), 'จันทร์ พุธ ศุกร์ 2 ทุ่ม', font=f(42), fill='#ffe4f1', anchor='mm'); im.save(png)
    with cp.expect_file_chooser() as fc: cp.click('.pc-card:last-of-type [data-pp-pick]')
    fc.value.set_files(str(png)); ok = until(cp, "(()=>{const i=document.querySelector('.pc-card:last-of-type .pi-mini img');return i&&!i.hidden&&i.naturalWidth===640})()")
    check('a picture chosen from the computer shows in the small screen', ok)
    slide = lambda f, v: cp.evaluate("([f,v])=>{const i=document.querySelector('.pc-card:last-of-type [data-pp='+f+']');i.value=v;i.dispatchEvent(new Event('input',{bubbles:true}))}", [f, v])
    slide('x', 90); check('moving a slider shows it on the Composer canvas', until(cp, "!!document.querySelector('#composerCanvasStage .pi-pic')", 3000))
    cp.select_option('.pc-card:last-of-type [data-pp="picIn"]', 'flip'); cp.wait_for_timeout(400)
    saved = app.evaluate("window._replieCommands['!ตาราง']")
    check('all of it is kept, and the main window has it', saved and saved['pi']['style'] == style and saved['pi']['x'] == 90 and saved['pi']['picIn'] == 'flip' and saved['pi']['img'] and saved['text'] == 'จันทร์ พุธ ศุกร์', saved)
    obs.bring_to_front(); cp.evaluate("document.querySelector('.pc-card:last-of-type [data-pc=test]').click()")
    check('▶ puts the bar and the picture on OBS', until(obs, f"({BAR}||{{}}).mid==='cmd:!ตาราง'&&!!document.querySelector('.pi-pic')"))
    if SHOTS: obs.wait_for_timeout(700); obs.evaluate("document.getElementById('obsCanvasStage').style.setProperty('background','linear-gradient(135deg,#1f3a4d,#3b2a5c)','important')"); obs.screenshot(path=SHOTS + '/both.png')
    l0 = obs.evaluate(PIC)['l']; slide('x', 5); check('a slider moves the picture that is up on OBS', until(obs, f"({PIC}||{{l:1e9}}).l<{l0 - 300}", 3000))
    # the picture in the small screen: drag it, resize it by a corner
    cp.bring_to_front(); G = "(()=>{const g=document.querySelector('.pc-card:last-of-type .pi-grab').getBoundingClientRect(),m=document.querySelector('.pc-card:last-of-type .pi-mini').getBoundingClientRect();return {l:g.left,t:g.top,r:g.right,b:g.bottom,ml:m.left,mt:m.top,mr:m.right,mb:m.bottom}})()"
    P = "(()=>{const p=window._replieCommands['!ตาราง'].pi;return {x:p.x,y:p.y,size:p.size}})()"
    def drag(x0, y0, x1, y1): cp.mouse.move(x0, y0); cp.mouse.down(); cp.mouse.move((x0 + x1) / 2, (y0 + y1) / 2, steps=4); cp.mouse.move(x1, y1, steps=4); cp.mouse.up(); cp.wait_for_timeout(350)
    slide('x', 50); slide('y', 50); slide('size', 40); cp.locator('.pc-card:last-of-type .pi-mini').scroll_into_view_if_needed(); cp.wait_for_timeout(200)
    check('a title says the small screen is the Overlay', 'Overlay' in cp.locator('.pc-card:last-of-type .pi-mini-title').inner_text())
    a = cp.evaluate(G); drag((a['l'] + a['r']) / 2, (a['t'] + a['b']) / 2, (a['l'] + a['r']) / 2 - 40, (a['t'] + a['b']) / 2 + 20); b = cp.evaluate(G); v = cp.evaluate(P)
    check('dragging the picture moves it with the mouse, same size', abs(b['l'] - a['l'] + 40) < 2 and abs(b['t'] - a['t'] - 20) < 2 and abs((b['r'] - b['l']) - (a['r'] - a['l'])) < 1 and v['size'] == 40, (a, b, v))
    check('the sliders follow', cp.evaluate("['x','y'].map(f=>+document.querySelector('.pc-card:last-of-type [data-pp='+f+']').value)") == [round(v['x']), round(v['y'])], v)
    o = obs.evaluate(PIC); check('and so does the picture on OBS', until(obs, f"(()=>{{const q={PIC};return q&&Math.abs(q.l/(q.W-q.w)*100-{v['x']})<1}})()", 4000), (o, v))
    for c, ox, oy, fx, fy in (('se', 30, 17, 'l', 't'), ('nw', 25, 14, 'r', 'b'), ('ne', 30, -17, 'l', 'b'), ('sw', 20, -11, 'r', 't')):
        a = cp.evaluate(G); x, y = a['l' if 'w' in c else 'r'], a['t' if 'n' in c else 'b']; drag(x, y, x + ox, y + oy); b = cp.evaluate(G); w0, w1 = a['r'] - a['l'], b['r'] - b['l']; want = w0 + (-ox if 'w' in c else ox)
        check(f'corner {c}: resizes with the mouse, the opposite corner stays, shape kept', abs(w1 - want) < 3 and abs(b[fx] - a[fx]) < 2 and abs(b[fy] - a[fy]) < 2 and abs(w1 / (b['b'] - b['t']) - 640 / 360) < .03, (a, b, want))
    for c, x, y in (('se', 3000, 3000), ('nw', -3000, -3000)):
        a = cp.evaluate(G); drag(a['r' if c == 'se' else 'l'], a['b' if c == 'se' else 't'], x, y); b = cp.evaluate(G)
        check(f'corner {c} pulled far out stops at the edge of the screen', b['l'] >= b['ml'] - 1 and b['t'] >= b['mt'] - 1 and b['r'] <= b['mr'] + 1 and b['b'] <= b['mb'] + 1 and b['r'] - b['l'] > a['r'] - a['l'], (a, b))
    slide('size', 30); a = cp.evaluate(G); drag((a['l'] + a['r']) / 2, (a['t'] + a['b']) / 2, 5000, 5000); v = cp.evaluate(P); check('dragged past the edge it stays on the screen', v['x'] == 100 and v['y'] == 100, v)
    a = cp.evaluate(G); drag(a['l'], a['t'], a['r'] + 200, a['b'] + 200); check('it cannot be made smaller than 10%', cp.evaluate(P)['size'] == 10, cp.evaluate(P))
    check('no picture frame is left busy', cp.locator('.pi-grab.busy').count() == 0); slide('x', 80); slide('y', 70); slide('size', 45)
    if SHOTS: cp.bring_to_front(); cp.locator('.pc-card:last-of-type').screenshot(path=SHOTS + '/cmd_pic.png')
    inf = obs.evaluate("document.getAnimations().filter(a=>a.effect.target&&a.effect.target.closest('.pi-live,.pi-pic')&&a.effect.getTiming().iterations===Infinity).length"); check('nothing animates forever', inf == 0, inf)
    cp.click('.pc-card[data-cmd="!discord"] [data-pc="del"]'); cp.click('.pc-card[data-cmd="!discord"] [data-pc="yes"]'); check('delete asks first, then removes', app.evaluate("!('!discord' in _replieCommands)"))
    cp.click('[data-pi-tab="time"]'); cp.click('#piMsgList [data-pi-kind="image"]'); check('a timed message can be a picture too', cp.locator('#piMsgList .pi-pic-box').first.is_visible() and not cp.locator('#piMsgList .pi-in-text').first.is_visible())
    vis = lambda *s: [cp.locator(x).is_visible() for x in s]
    check('only pictures: the settings of the text bar are put away, show time stays', vis('#piStyleGrid', '#piLabelMode', '#piAnimIn', '#piFont', '#piMsgList [data-pi-f="label"]') == [False] * 5 and vis('#piDuration', 'label:has(#piStartAll)') == [True] * 2)
    if SHOTS: cp.locator('#piBarBox').screenshot(path=SHOTS + '/time_pic_only.png')
    cp.click('[data-pi-tab="chat"]'); check('the chat tab still has a text command, so they show there', all(vis('#piStyleGrid', '#piLabelMode', '#piAnimIn')))
    kinds = cp.evaluate("[...document.querySelectorAll('#piCmdPane .pc-card')].map(c=>c.dataset.kind)")
    for i in range(len(kinds)): cp.locator('#piCmdPane .pc-card').nth(i).locator('[data-pi-kind="image"]').click()
    check('every command a picture: nothing is left below the list', vis('#piStyleGrid', '#piLabelMode', '#piAnimIn', '#piScale', '#piDuration') == [False] * 5)
    if SHOTS: cp.locator('#piCmdPane .pc-card').last.screenshot(path=SHOTS + '/cmd_pic_only.png')
    cp.click('#pcAdd'); check('a new command with text brings them back', until(cp, "document.querySelector('#piStyleGrid').offsetParent!==null", 2000))
    sw = cp.locator('.pc-card:last-of-type label:has([data-pc="on"])'); sw.click(); check('switched off it does not count', until(cp, "document.querySelector('#piStyleGrid').offsetParent===null", 2000))
    cp.click('.pc-card:last-of-type [data-pc="del"]'); cp.click('.pc-card:last-of-type [data-pc="yes"]')
    for i, k in enumerate(kinds): cp.locator('#piCmdPane .pc-card').nth(i).locator(f'[data-pi-kind="{k}"]').click()
    cp.click('[data-pi-tab="time"]'); cp.click('#piMsgList [data-pi-kind="both"]'); check('text and picture together: they show', all(vis('#piStyleGrid', '#piLabelMode', '#piAnimIn')))
    if SHOTS: cp.locator('[data-pi-pane="time"] .comp-card-section').first.screenshot(path=SHOTS + '/timed_set.png')
    # ── the settings in their own window, behind the rail button; the Composer (cp) is still open on the same widget ──
    with app.expect_popup() as info: app.click('#btnRailPopupInfo')
    rp = info.value; rp.wait_for_selector('#popupInfoBody #piMsgList'); rp.wait_for_timeout(600)
    check('the rail button opens the Popup Info settings, no Replie button is left', 'popout=popup-info' in rp.url and app.locator('#btnRailReplie, #win-replie').count() == 0)
    same = "(sel)=>{const e=document.querySelector(sel);return e.type==='checkbox'?e.checked:e.value}"
    check('it shows the page on screen, the other page can be picked', rp.locator('#piWinPick option').count() == 2 and rp.locator('#piMsgList').get_attribute('data-pi-id') == 'a')
    ids = rp.evaluate("['piMsgList','piDuration','piCmdPane'].map(i=>document.querySelectorAll('#'+i).length)"); check('each field is in the window once', ids == [1, 1, 1], ids)
    set_ = "([sel,v])=>{const e=document.querySelector(sel);e.focus();if(e.type==='checkbox'){e.click();return}e.value=v;e.dispatchEvent(new Event(e.tagName==='SELECT'?'change':'input',{bubbles:true}));e.blur()}"
    bad = []
    for sel, a, b2 in (('#piDuration', '33', '21'), ('#piSpeed', '150', '90'), ('#piAnimIn', 'zoom', 'fade'), ('#piClock', 'none', 'time'), ('#piLabelMode', 'date', 'text'), ('#piAlign', 'right', 'left'), ('#piScale', '150', '100'), ('#piMsgList [data-pi-f="label"]', 'ข่าว', 'แจ้ง'), ('#piMsgList [data-pi-f="every"]', '7', '9')):
        for frm, to, v in ((rp, cp, a), (cp, rp, b2)):
            frm.evaluate(set_, [sel, v])
            if not until(to, f"(()=>{{const e=document.querySelector({json.dumps(sel)});return e&&e.value==={json.dumps(v)}}})()", 4000): bad.append((sel, 'window' if frm is rp else 'composer', v, to.evaluate(same, sel)))
    check('every setting changed in one shows in the other, both ways', not bad, bad)
    rp.click('#piStyleGrid [data-pi-style]:not(.active) >> nth=2'); st = rp.evaluate("document.querySelector('#piStyleGrid .active').dataset.piStyle")
    check('a theme too, and OBS gets it', until(cp, f"document.querySelector('#piStyleGrid .active')?.dataset.piStyle==={json.dumps(st)}", 4000) and any(w.get('piStyle') == st for w in json.loads(Path(launch_dev.LAYOUT_FILE).read_text(encoding='utf-8'))['pages'][0]['widgets']))
    rp.click('#piAddMsg'); n = rp.locator('#piMsgList [data-pi-row]').count(); check('a message added here appears there', n == 2 and until(cp, "document.querySelectorAll('#piMsgList [data-pi-row]').length===2", 4000), n)
    rp.locator('#piMsgList [data-pi-act="del"]').last.click(); check('and is deleted there', until(cp, "document.querySelectorAll('#piMsgList [data-pi-row]').length===1", 4000))
    if SHOTS: rp.set_viewport_size({'width': 620, 'height': 820}); rp.screenshot(path=SHOTS + '/win_time.png')
    rp.click('[data-pi-tab="chat"]'); cp.click('[data-pi-tab="chat"]'); check('the chat commands are the same list', rp.locator('#piCmdPane .pc-card').count() == 4)
    rp.click('#pcAdd'); rp.fill('.pc-card:last-of-type [data-pc-f="name"]', '!ใหม่'); rp.press('.pc-card:last-of-type [data-pc-f="name"]', 'Tab'); rp.fill('.pc-card:last-of-type [data-pc-f="text"]', 'มาจากปุ่มซ้าย'); rp.wait_for_timeout(500)
    check('a command made here is in the Composer and works from chat', until(cp, "!!document.querySelector('.pc-card[data-cmd=\"!ใหม่\"]')", 4000) and app.evaluate("_replieCommands['!ใหม่'].pi.text") == 'มาจากปุ่มซ้าย')
    if SHOTS: rp.screenshot(path=SHOTS + '/win_chat.png')
    rp.select_option('#piWinPick', 'b'); check('the picked page is the one that is set', rp.locator('#piMsgList').get_attribute('data-pi-id') == 'b')
    # no Popup Info anywhere: commands still work, one press adds the widget
    cp.close(); rp.evaluate("(async()=>{const s=ComposerStudio.state;s.pages.forEach(p=>{p.widgets=p.widgets.filter(w=>w.type!=='popup_info')});await ComposerStudio.saveState(true)})()"); rp.reload(); rp.wait_for_selector('#piWinAdd')
    check('without the widget: the commands are there and an add button', rp.locator('#piCmdPane .pc-card').count() == 5)
    if SHOTS: rp.screenshot(path=SHOTS + '/win_none.png')
    rp.click('#piWinAdd'); check('adding it opens its settings', until(rp, "!!document.querySelector('#popupInfoBody #piMsgList')") and rp.evaluate("document.querySelectorAll('#piMsgList').length") == 1)
    check('no page errors', not errors, errors[:3]); br.close()
print(f'{sum(res)}/{len(res)}', 'ALL PASS' if all(res) else 'SOME FAILED', flush=True); os._exit(0 if all(res) else 1)
