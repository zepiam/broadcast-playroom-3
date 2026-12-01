"""Randomizer styles Card Roll / Elimination / Spotlight (and the reworked wheel):
the highlighted choice is the drawn result, nothing animates forever, no frame work after the result
(idle GPU), calm mode jumps to the result, the overlay removes itself, and 1 / 6 / 200 choices all work."""
import os, sys, threading
from pathlib import Path
sys.dont_write_bytecode = True; sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT)); os.chdir(ROOT)
import launch_dev
from http.server import ThreadingHTTPServer
from playwright.sync_api import sync_playwright
srv = ThreadingHTTPServer(('127.0.0.1', 0), launch_dev.QuietHandler); threading.Thread(target=srv.serve_forever, daemon=True).start()
B = f'http://127.0.0.1:{srv.server_port}'
res, errors = [], []
def check(name, ok, detail=''):
    res.append(bool(ok)); print(('PASS ' if ok else 'FAIL ') + name + (f'  [{detail}]' if detail else ''), flush=True)
SIX = ['ร้องเพลง 1 เพลง', 'แจกคีย์เกม', 'ทำท่าตลก', 'ตอบคำถาม', 'เล่นต่อ 1 ชม.', 'ดื่มน้ำ']
MANY = [f'ตัวเลือกที่ {i} ' + ('ยาวมากเป็นพิเศษสำหรับทดสอบการตัดคำ' if i % 17 == 0 else '') for i in range(1, 201)]
HIGHLIGHT = {'cards': ".bp3rz-cardx[style*='scale(1.1)']", 'elim': ".bp3rz-tile:not(.out)", 'list': '.bp3rz-lrow.win'}
with sync_playwright() as p:
    br = p.chromium.launch(); ctx = br.new_context(viewport={'width': 1280, 'height': 900}); ctx.route('https://**/*', lambda r: r.abort())
    ctx.route(B + '/__rz.html', lambda r: r.fulfill(status=200, content_type='text/html', body='<!doctype html><html><body style="margin:0;background:#333"><script src="/randomizer_visual.js"></script></body></html>'))
    page = ctx.new_page(); page.on('pageerror', lambda e: errors.append(str(e)[:200])); page.goto(B + '/__rz.html'); page.wait_for_function('window.BP3RandomizerVisual')
    page.evaluate("()=>{const r=window.requestAnimationFrame.bind(window);window.__raf=0;window.requestAnimationFrame=f=>{window.__raf++;return r(f)}}")
    check('picker offers wheel (default) and the 4 others', page.evaluate("BP3RandomizerVisual.STYLES.map(s=>s.id).join()") == 'wheel,reel,cards,elim,list')
    check('unknown style still falls back to the wheel', page.evaluate("BP3RandomizerVisual.normalize({}).style") == 'wheel')
    for style in ['cards', 'elim', 'list', 'wheel']:
        for label, items, win in [('6 choices', SIX, 2), ('200 long choices', MANY, 136), ('1 choice', ['คนเดียว'], 0)]:
            for calm in (False, True):
                tag = f'{style} / {label}' + (' / calm' if calm else '')
                page.evaluate("([items,style,win,calm])=>{window.__done=false;window.__c&&window.__c.destroy();window.__c=BP3RandomizerVisual.create(document.body,{items,winnerIndex:win,title:'สุ่มกิจกรรม',settings:{style,color_theme:'neon',spin_duration:2,duration:6,reduce_motion:calm}},{onDone:()=>{window.__done=true}}).show().start()}", [items, style, win, calm])
                try: page.wait_for_function('window.__done', timeout=8000); done = True
                except Exception: done = False
                page.wait_for_timeout(700)
                want = items[win].strip()
                shown = page.evaluate("document.querySelector('.bp3rz-winner-name')?.textContent.trim()")
                hl = None
                if style in HIGHLIGHT:
                    hl = page.evaluate("s=>[...document.querySelectorAll(s)].map(e=>e.textContent.trim())", HIGHLIGHT[style])
                ok_hl = style not in HIGHLIGHT or (hl and all(x == want for x in hl) and len(hl) == 1)
                page.wait_for_timeout(2000)   # the confetti burst is finite (about 2 s)
                inf = page.evaluate("document.getAnimations().filter(a=>a.effect.getTiming().iterations===Infinity).length")
                r0 = page.evaluate('window.__raf'); page.wait_for_timeout(600); r1 = page.evaluate('window.__raf')
                anims = page.evaluate("document.getAnimations().filter(a=>a.playState==='running').length")
                check(f'{tag}: result {want[:24]!r} shown and highlighted', done and shown == want and ok_hl, f'shown={shown!r} highlight={hl}')
                check(f'{tag}: idle after the result (no frames, no endless animation)', inf == 0 and r1 == r0 and anims == 0, f'inf={inf} raf+={r1 - r0} running={anims}')
                page.wait_for_function("!document.querySelector('.bp3rz-root')", timeout=9000)
    # a spin on a stage built for a different winner: the wheel's labels must not read upside down at the end
    page.evaluate("()=>{window.__done=false;window.__c=BP3RandomizerVisual.create(document.body,{items:%s,winnerIndex:4,settings:{style:'wheel',spin_duration:1.5,duration:3}},{onDone:()=>{window.__done=true}}).show().start()}" % SIX)
    page.wait_for_function('window.__done', timeout=6000)
    upside = page.evaluate("""()=>[...document.querySelectorAll('.bp3rz-root svg text[data-fs]')].filter(t=>{const m=t.getScreenCTM();const ang=Math.atan2(m.b,m.a)*180/Math.PI;return Math.abs(ang)>120}).map(t=>t.textContent)""")
    check('wheel: no label upside down when it stops', not upside, upside)
    check('no page errors', not errors, '; '.join(errors[:3]))
    br.close()
srv.shutdown()
print('ALL PASS' if all(res) else 'SOME FAILED'); os._exit(0 if all(res) else 1)
