"""Composer top bar: the add-widget buttons sit in 4 labelled groups (chat, events, media, decor). At window widths
1920 / 1500 / 1280 / 1024 every visible button is fully on screen (narrow windows wrap the groups onto a second line
instead of hiding buttons off the right edge), one row at 1920. The chat ▾ menu opens fully visible and adds a chat;
the other buttons still add their widget; the group names turn English in English mode.
usage: python tests/verify_composer_toolbar.py"""
import json, os, sys, tempfile, threading, urllib.request
from pathlib import Path
sys.dont_write_bytecode = True; sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT)); os.chdir(ROOT)
os.environ['BP3_TEST_ISOLATE'] = '1'
import launch_dev
from http.server import ThreadingHTTPServer
from playwright.sync_api import sync_playwright
tmp = Path(tempfile.mkdtemp(prefix='bp3-tb-'))
launch_dev.LAYOUT_FILE = str(tmp / 'layout.json'); launch_dev._LAYOUT_CACHE = None
launch_dev.save_layout({'activePageId': 'p', 'pages': [{'id': 'p', 'name': 'p', 'widgets': []}]})
srv = ThreadingHTTPServer(('127.0.0.1', 0), launch_dev.QuietHandler); threading.Thread(target=srv.serve_forever, daemon=True).start()
B = f'http://127.0.0.1:{srv.server_port}'
res, errors = [], []
def check(name, ok, detail=''):
    res.append(bool(ok)); print(('PASS ' if ok else 'FAIL ') + name + (f'  [{detail}]' if detail else ''), flush=True)
def widgets():
    return json.loads(urllib.request.urlopen(B + '/api/composer/layout').read())['pages'][0]['widgets']
BAR = """(()=>{const bar=document.getElementById('compAddWidgetsGroup');const vis=[...bar.querySelectorAll('.btn-add-widget')].filter(b=>getComputedStyle(b).display!=='none');
  const off=vis.filter(b=>{const r=b.getBoundingClientRect();return r.left<0||r.right>innerWidth+0.5||r.width===0});
  const tops=[];vis.map(b=>b.getBoundingClientRect().top).sort((x,y)=>x-y).forEach(t=>{if(!tops.length||t-tops[tops.length-1]>8)tops.push(t)});
  return {groups:[...bar.querySelectorAll(':scope > .comp-wgroup')].map(g=>[g.querySelector('.comp-wgroup-lab').textContent,[...g.querySelectorAll('.btn-add-widget')].filter(b=>getComputedStyle(b).display!=='none').length]),
          n:vis.length,off:off.length,rows:tops.length}})()"""
with sync_playwright() as p:
    br = p.chromium.launch(channel='msedge')
    ctx = br.new_context(viewport={'width': 1920, 'height': 1080})
    ctx.route('https://**/*', lambda r: r.abort())
    ctx.add_init_script("try{localStorage.setItem('bp3_master_tts','false')}catch(e){}")
    ctx.on('page', lambda pg: pg.on('pageerror', lambda e: errors.append(str(e)[:200])))
    app = ctx.new_page(); app.goto(B + '/index.html'); app.wait_for_timeout(2500)
    with app.expect_popup() as info: app.evaluate("openToolWindow('composer')")
    c = info.value; c.wait_for_load_state('domcontentloaded'); c.wait_for_timeout(2500)
    for wd in (1920, 1500, 1280, 1024):
        c.set_viewport_size({'width': wd, 'height': 900}); c.wait_for_timeout(500)
        r = c.evaluate(BAR)
        if wd == 1920:
            check('4 labelled groups: chat, events, media, decor', [g[0] for g in r['groups']] == ['แชท', 'อีเวนต์', 'สื่อ', 'ตกแต่ง'] and all(g[1] >= 2 for g in r['groups']), str(r['groups']))
            check('all buttons on one row at 1920', r['rows'] == 1 and r['off'] == 0 and r['n'] >= 16, str(r))
        else:
            check(f'every button fully on screen at {wd}', r['off'] == 0 and r['n'] >= 16 and r['rows'] <= 2, str(r))
    c.set_viewport_size({'width': 1280, 'height': 900}); c.wait_for_timeout(400)
    c.click('#btnCompAddChatMenu'); c.wait_for_timeout(400)
    m = c.evaluate("(()=>{const m=document.getElementById('compChatDropdownMenu');const r=m.getBoundingClientRect();const items=[...m.querySelectorAll('.comp-chat-menu-item')];const last=items[items.length-1].getBoundingClientRect();const hit=document.elementFromPoint(last.x+last.width/2,last.y+last.height/2);return {shown:getComputedStyle(m).display!=='none',h:Math.round(r.height),lastHit:!!(hit&&m.contains(hit))}})()")
    check('chat ▾ menu opens fully visible (its last item can be clicked)', m['shown'] and m['h'] > 100 and m['lastHit'], str(m))
    c.click('#compChatDropdownMenu .comp-chat-menu-item[data-chat-mode="default"]'); c.wait_for_timeout(2800)
    check('chat menu adds a chat', any(w['type'] == 'chat' for w in widgets()), str([w['type'] for w in widgets()]))
    for t in ('mask', 'clock', 'popup_info'):
        c.click(f'.btn-add-widget[data-widget-type="{t}"]'); c.wait_for_timeout(1200)
    c.wait_for_timeout(2000)
    ts = [w['type'] for w in widgets()]
    check('buttons in each group still add their widget', all(t in ts for t in ('mask', 'clock', 'popup_info')), str(ts))
    c.evaluate("BP3I18N.setLang('en')"); c.wait_for_timeout(1000)
    en = c.evaluate("[...document.querySelectorAll('#compAddWidgetsGroup .comp-wgroup-lab')].map(x=>x.textContent)")
    c.evaluate("BP3I18N.setLang('th')"); c.wait_for_timeout(500)
    c.evaluate("BP3I18N.setLang('en')"); c.set_viewport_size({'width': 1920, 'height': 900}); c.wait_for_timeout(900); r = c.evaluate(BAR)
    check('English mode: one row at 1920 too', r['rows'] == 1 and r['off'] == 0, str(r))
    c.evaluate("BP3I18N.setLang('th')")
    for size in ('large', 'xlarge'):
        c.evaluate('s=>BP3UiText.setMode(s)', size); c.wait_for_timeout(800); r = c.evaluate(BAR)
        check(f'text size {size}: every button still on screen', r['off'] == 0 and r['n'] >= 16, str(r))
    c.evaluate("BP3UiText.setMode('normal')"); c.set_viewport_size({'width': 1280, 'height': 900}); c.wait_for_timeout(600)
    check('group names in English mode', en == ['Chat', 'Events', 'Media', 'Decor'], str(en))
    # copy-OBS-link and save buttons: a notice, a short bounce, the result on the button; nothing keeps moving
    ctx.grant_permissions(['clipboard-read', 'clipboard-write'], origin=B)
    c.click('#btnCompCopyObs'); c.wait_for_timeout(250)
    cp1 = c.evaluate("(()=>{const t=document.querySelector('.comp-toast'),b=document.getElementById('btnCompCopyObs');return {toast:t&&t.textContent,btn:b.textContent.trim(),pop:b.classList.contains('comp-btn-pop'),anim:b.getAnimations().map(a=>a.animationName)}})()")
    clip = c.evaluate("navigator.clipboard.readText()")
    check('copy OBS link: the link is on the clipboard, a notice shows it, the button bounces and says copied',
          clip.endswith('/?p=1') and cp1['toast'] and 'คัดลอกลิงก์ OBS หน้า 1 แล้ว' in cp1['toast'] and clip in cp1['toast'] and cp1['btn'] == '✅ คัดลอกแล้ว' and cp1['pop'] and 'comp-btn-pop' in cp1['anim'], str((clip, cp1)))
    c.wait_for_timeout(3200)
    cp2 = c.evaluate("(()=>{const b=document.getElementById('btnCompCopyObs');return {toast:document.querySelectorAll('.comp-toast').length,btn:b.textContent.trim(),loops:document.getAnimations().filter(a=>a.effect&&a.effect.getTiming().iterations===Infinity).length}})()")
    check('the notice goes away by itself and the button text comes back; nothing loops', cp2['toast'] == 0 and 'ลิงก์ OBS' in cp2['btn'] and cp2['loops'] == 0, str(cp2))
    c.click('#btnCompSave'); c.wait_for_timeout(700)
    sv = c.evaluate("(()=>{const b=document.getElementById('btnCompSave');return {btn:b.textContent.trim(),pop:b.classList.contains('comp-btn-pop')}})()")
    check('save button bounces once and says saved', sv['btn'] == '✅ บันทึกแล้ว' and sv['pop'], str(sv))
    press = c.evaluate("(()=>{const s=[...document.styleSheets].flatMap(x=>{try{return [...x.cssRules]}catch(e){return []}}).find(r=>r.selectorText==='.composer-btn-tool:active');return s&&s.style.transform})()")
    check('buttons dip a little while pressed', press == 'scale(0.94)', str(press))
    c.evaluate("BP3I18N.setLang('en')"); c.wait_for_timeout(800)
    c.click('#btnCompCopyObs'); c.wait_for_timeout(250)
    en2 = c.evaluate("[document.querySelector('.comp-toast').textContent, document.getElementById('btnCompCopyObs').textContent.trim()]")
    c.evaluate("BP3I18N.setLang('th')"); c.wait_for_timeout(500)
    check('the notice and button are in English in English mode', 'OBS link for page 1 copied' in en2[0] and en2[1] == '✅ Copied', str(en2))
    check('no page errors', not errors, '; '.join(errors[:3]))
    br.close()
print('ALL PASS' if all(res) else 'SOME FAILED')
srv.shutdown(); os._exit(0 if all(res) else 1)
