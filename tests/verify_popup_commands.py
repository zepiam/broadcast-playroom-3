"""Popup Info pictures and chat commands (merged with Replie, 2026-12-27).
On the OBS page: a command shows in the Popup Info bar with its own theme and goes before a timed message, which comes
back; the same command is never in line twice, others wait their turn; a picture never leaves the screen at any slider
position and size; a timed picture; the chosen entrance and exit; a page without Popup Info; a lost connection; an old
Replie command looks as before; nothing animates forever.
In the settings: the two tabs, a command made, renamed, given a theme and a picture, kept in the app; ▶ and the sliders
reach OBS; an old command changed and put back; the Replie window. The browser test button is gone.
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
      '!old':{enabled:true,cooldown:0,text:'แบบเดิม',legacyPayload:{duration_sec:4,ticker:{enabled:true,text:'แบบเดิม',title:'หัว',layout:'bottom_ticker',pos_x:50,pos_y:88},image:{enabled:false}}}}))}catch(e){}""")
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
    chat('!old'); check('an old Replie command looks as before', until(r, "document.querySelector('.replie-wrapper')&&document.body.innerText.includes('แบบเดิม')") and r.evaluate(BAR) is None); r.close()
    # ── the settings ──
    cp = ctx.new_page(); cp.set_viewport_size({'width': 1600, 'height': 950}); cp.goto(B + '/index.html?popout=composer'); cp.wait_for_timeout(2300)
    check('the browser test button is gone', cp.locator('#btnCompTestBrowser').count() == 0 and cp.locator('#btnCompSave').count() == 1)
    cp.evaluate("[...document.querySelectorAll('dialog[open]')].forEach(e=>e.remove());ComposerStudio.selectWidget('a');ComposerStudio.openWidgetSettings('a')"); cp.wait_for_timeout(600)
    cp.click('[data-pi-tab="chat"]'); check('the chat command tab lists every command', cp.locator('#piCmdPane .pc-card').count() == 3 and not cp.locator('#piMsgList').is_visible())
    cp.click('#pcAdd'); name = cp.locator('.pc-card.open [data-pc-f="name"]'); name.fill('มี เว้นวรรค'); name.press('Tab'); e1 = cp.inner_text('.pc-card.open .pc-err')
    name.fill('!Rules'); name.press('Tab'); e2 = cp.inner_text('.pc-card.open .pc-err'); name.fill('!ตาราง'); name.press('Tab')
    check('a name with a space or already used is refused', bool(e1) and bool(e2) and e1 != e2, (e1, e2))
    cp.fill('.pc-card.open [data-pc-f="label"]', 'ตาราง'); cp.fill('.pc-card.open [data-pc-f="text"]', 'จันทร์ พุธ ศุกร์')
    cp.locator('.pc-card.open label:has([data-pc-f="same"])').click(); cp.locator('.pc-card.open .pc-themes [data-pi-goto="1"]').click(); cp.locator('.pc-card.open [data-pi-style="gold"]').scroll_into_view_if_needed()
    vis = cp.locator('.pc-card.open .pi-style-tile:visible'); check('its own themes open, ten to a page', vis.count() == 10, vis.count()); vis.nth(6).click(); style = cp.get_attribute('.pc-card.open .pi-style-tile.active', 'data-pi-style')
    if SHOTS: cp.locator('.pc-card.open').screenshot(path=SHOTS + '/cmd_text.png')
    cp.click('.pc-card.open [data-pi-kind="both"]')
    png = tmp / 'pic.png'; from PIL import Image; im = Image.new('RGB', (640, 360), '#e11d74')
    from PIL import ImageDraw, ImageFont
    dr = ImageDraw.Draw(im); dr.rectangle((0, 250, 640, 360), fill='#7c1d5a'); f = lambda n: ImageFont.truetype('C:/Windows/Fonts/leelawdb.ttf', n)
    dr.text((320, 125), 'ตารางไลฟ์', font=f(84), fill='white', anchor='mm'); dr.text((320, 305), 'จันทร์ พุธ ศุกร์ 2 ทุ่ม', font=f(42), fill='#ffe4f1', anchor='mm'); im.save(png)
    with cp.expect_file_chooser() as fc: cp.click('.pc-card.open [data-pp-pick]')
    fc.value.set_files(str(png)); ok = until(cp, "(()=>{const i=document.querySelector('.pc-card.open .pi-mini img');return i&&!i.hidden&&i.naturalWidth===640})()")
    check('a picture chosen from the computer shows in the small screen', ok)
    slide = lambda f, v: cp.evaluate("([f,v])=>{const i=document.querySelector('.pc-card.open [data-pp='+f+']');i.value=v;i.dispatchEvent(new Event('input',{bubbles:true}))}", [f, v])
    slide('x', 90); check('moving a slider shows it on the Composer canvas', until(cp, "!!document.querySelector('#composerCanvasStage .pi-pic')", 3000))
    cp.select_option('.pc-card.open [data-pp="picIn"]', 'flip'); cp.wait_for_timeout(400)
    saved = app.evaluate("window._replieCommands['!ตาราง']")
    check('all of it is kept, and the main window has it', saved and saved['pi']['style'] == style and saved['pi']['x'] == 90 and saved['pi']['picIn'] == 'flip' and saved['pi']['img'] and saved['text'] == 'จันทร์ พุธ ศุกร์', saved)
    obs.bring_to_front(); cp.evaluate("document.querySelector('.pc-card.open [data-pc=test]').click()")
    check('▶ puts the bar and the picture on OBS', until(obs, f"({BAR}||{{}}).mid==='cmd:!ตาราง'&&!!document.querySelector('.pi-pic')"))
    if SHOTS: obs.wait_for_timeout(700); obs.evaluate("document.getElementById('obsCanvasStage').style.setProperty('background','linear-gradient(135deg,#1f3a4d,#3b2a5c)','important')"); obs.screenshot(path=SHOTS + '/both.png')
    l0 = obs.evaluate(PIC)['l']; slide('x', 5); check('a slider moves the picture that is up on OBS', until(obs, f"({PIC}||{{l:1e9}}).l<{l0 - 300}", 3000))
    if SHOTS: cp.bring_to_front(); cp.locator('.pc-card.open').screenshot(path=SHOTS + '/cmd_pic.png')
    inf = obs.evaluate("document.getAnimations().filter(a=>a.effect.target&&a.effect.target.closest('.pi-live,.pi-pic')&&a.effect.getTiming().iterations===Infinity).length"); check('nothing animates forever', inf == 0, inf)
    # an old command changed and put back
    cp.click('.pc-card[data-cmd="!old"] [data-pc="toggle"]'); cp.click('[data-pc="convert"]'); c1 = cp.evaluate("structuredClone(_replieCommands['!old'])"); cp.click('[data-pc="revert"]'); c2 = cp.evaluate("_replieCommands['!old']")
    check('an old command can be changed and put back unharmed', c1['pi']['text'] == 'แบบเดิม' and not c1.get('legacyPayload') and 'pi' not in c2 and c2['legacyPayload']['ticker']['title'] == 'หัว', (c1, c2))
    cp.click('.pc-card[data-cmd="!discord"] [data-pc="del"]'); cp.click('[data-pc="yes"]'); check('delete asks first, then removes', app.evaluate("!('!discord' in _replieCommands)"))
    cp.click('[data-pi-tab="time"]'); cp.click('#piMsgList [data-pi-kind="image"]'); check('a timed message can be a picture too', cp.locator('#piMsgList .pi-pic-box').first.is_visible() and not cp.locator('#piMsgList .pi-in-text').first.is_visible())
    if SHOTS: cp.locator('[data-pi-pane="time"] .comp-card-section').first.screenshot(path=SHOTS + '/timed_set.png')
    # ── the Replie window ──
    rp = ctx.new_page(); rp.goto(B + '/index.html?popout=replie'); rp.wait_for_timeout(1500)
    check('the Replie window lists them all', rp.locator('#rpList .rp-item').count() == 3 and 'Popup Info' in rp.inner_text('#rpList'))
    rp.click('[data-edit="!ตาราง"]'); check('edit opens the same card', rp.locator('#popupCommandDialog [data-pc-f="text"]').input_value() == 'จันทร์ พุธ ศุกร์')
    if SHOTS: rp.screenshot(path=SHOTS + '/replie.png')
    rp.click('#popupCommandDialog .pc-dlg-head button'); rp.click('#btnRpNew'); rp.wait_for_selector('#popupCommandDialog'); rp.click('#popupCommandDialog .pc-dlg-head button'); rp.wait_for_timeout(300)
    check('a new command left empty is not kept', rp.locator('#rpList .rp-item').count() == 3)
    rp.click('[data-edit="!old"]'); check('an old command opens its own dialog', rp.locator('#replieCommandEditor').is_visible())
    check('no page errors', not errors, errors[:3]); br.close()
print(f'{sum(res)}/{len(res)}', 'ALL PASS' if all(res) else 'SOME FAILED', flush=True); os._exit(0 if all(res) else 1)
