"""ASK overlay designs and the new frame/bar/color options.
- ASK window: the design select reaches the overlay config; a design locks the frame and bar selects.
- overlay.html (dist): every design in every placement (side columns, top/bottom band, floating box, compact,
  thin strip top/bottom), voting and ended: the panel stays on the 1920x1080 screen, every choice shows its
  key, text and votes at a readable size, the winner is marked, nothing loops forever, no page errors.
- the new frames, bars and color themes render without errors.
usage: python tests/verify_ask_designs.py"""
import os, sys, tempfile, threading
from pathlib import Path
sys.dont_write_bytecode = True; sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT)); os.chdir(ROOT)
os.environ['BP3_TEST_ISOLATE'] = '1'
import launch_dev
from http.server import ThreadingHTTPServer
from playwright.sync_api import sync_playwright
tmp = Path(tempfile.mkdtemp(prefix='bp3-askdes-'))
launch_dev.LAYOUT_FILE = str(tmp / 'layout.json'); launch_dev._LAYOUT_CACHE = None
launch_dev.save_layout({'activePageId': 'p', 'pages': [{'id': 'p', 'widgets': []}]})
srv = ThreadingHTTPServer(('127.0.0.1', 0), launch_dev.QuietHandler); threading.Thread(target=srv.serve_forever, daemon=True).start()
B = f'http://127.0.0.1:{srv.server_port}'
res, errors = [], []
def check(name, ok, detail=''):
    res.append(bool(ok)); print(('PASS ' if ok else 'FAIL ') + name + (f'  [{detail}]' if detail else ''), flush=True)

DESIGNS = ['cols', 'rings', 'receipt', 'share', 'board', 'notes']
PLACES = [('vright', None), ('vleft', None), ('hband', 'top'), ('hband', 'bottom'), ('minimal', None), ('lite', None), ('strip', 'top'), ('strip', 'bottom')]
POLL = "(o)=>{const v=[46,31,18,5],t=['Valorant','ROV / Garena','Just Chatting คุยกับคนดู','Minecraft สร้างบ้าน'];window.BP3LegacyAsk.render(null);window.BP3LegacyAsk.render({active:true,phase:o.phase,question:'สตรีมวันนี้ เล่นเกมอะไรต่อดีครับ?',choices:t.map((x,i)=>({label:'ABCD'[i],text:x,votes:v[i]})),totalVotes:100,remainingSec:o.phase==='ended'?null:42,durationSec:60,realtime:true,widget:Object.assign({ask_anim_in:'none',ask_anim_out:'none',ask_countdown_style:'both'},o.w)})}"
MEASURE = """()=>{const p=document.querySelector('.ask-panel');if(!p)return null;const r=p.getBoundingClientRect();
 const ch=[...p.querySelectorAll('.ask-choice')].map(c=>{const l=c.querySelector('.ask-choice-label').getBoundingClientRect(),n=c.querySelector('.ask-choice-count'),k=c.querySelector('.ask-choice-key');
   const nr=n?n.getBoundingClientRect():{width:0,height:0},kr=k.getBoundingClientRect(),cr=c.getBoundingClientRect();
   return {lw:l.width,lh:l.height,nw:nr.width,nh:nr.height,kw:kr.width,kh:kr.height,cw:cr.width,ch:cr.height,win:c.classList.contains('winner'),pct:c.dataset.pct||null,
     fs:parseFloat(getComputedStyle(c.querySelector('.ask-choice-label')).fontSize)}});
 const w=document.querySelector('.widget.type-ask');
 return {x:r.left,y:r.top,w:r.width,h:r.height,ch,cls:w.className,inf:document.getAnimations().filter(a=>a.effect&&a.effect.getTiming().iterations===Infinity).length}}"""

with sync_playwright() as p:
    br = p.chromium.launch(channel='msedge')
    ctx = br.new_context(viewport={'width': 1300, 'height': 860}); ctx.route('https://**/*', lambda r: r.abort())
    ctx.on('page', lambda pg: pg.on('pageerror', lambda e: errors.append(str(e)[:200])))
    # ASK window: design select -> config, locks frame/bar
    page = ctx.new_page(); page.goto(B + '/index.html'); page.wait_for_function("typeof openToolWindow==='function'"); page.wait_for_timeout(1200)
    with page.expect_popup() as info: page.evaluate("openToolWindow('ask')")
    ask = info.value; ask.wait_for_load_state('domcontentloaded'); ask.wait_for_timeout(1500)
    ask.evaluate("switchAskTab(2)"); ask.wait_for_timeout(300)
    opts = ask.evaluate("[...document.querySelectorAll('#askDesignSelect option')].map(o=>o.value)")
    check('design select lists the six designs', opts == ['none'] + DESIGNS, str(opts))
    newopt = ask.evaluate("({t:[...document.querySelectorAll('#askColorThemeSelect option')].map(o=>o.value),b:[...document.querySelectorAll('#askBarStyleSelect option')].map(o=>o.value),f:[...document.querySelectorAll('#askFrameStyleSelect option')].map(o=>o.value)})")
    check('new colors, bars and frames are offered', all(x in newopt['t'] for x in ['sand', 'matcha', 'lavender', 'ink', 'tealcoral', 'plum'])
          and all(x in newopt['b'] for x in ['fillcard', 'knob', 'arrow', 'hatch', 'pixels', 'comet'])
          and all(x in newopt['f'] for x in ['bracket', 'brutal', 'header', 'pixel', 'stitch', 'photo']))
    ask.select_option('#askDesignSelect', 'rings'); ask.wait_for_timeout(300)
    st = ask.evaluate("({d:getAskTab2Config().ask_design,bar:document.getElementById('askBarStyleSelect').disabled,frame:document.getElementById('askFrameStyleSelect').disabled,note:!document.getElementById('akDesignNote').hidden})")
    check('choosing a design goes into the overlay config and locks frame and bar', st == {'d': 'rings', 'bar': True, 'frame': True, 'note': True}, str(st))
    ask.select_option('#askDesignSelect', 'none'); ask.wait_for_timeout(300)
    check('back to standard unlocks them', ask.evaluate("!document.getElementById('askBarStyleSelect').disabled && getAskTab2Config().ask_design==='none'"))
    ask.close()
    # overlay page: every design x placement x phase
    ov = ctx.new_page(); ov.set_viewport_size({'width': 1920, 'height': 1080}); ov.goto(B + '/overlay.html'); ov.wait_for_function("!!window.BP3LegacyAsk", timeout=10000); ov.wait_for_timeout(800)
    bad, loops = [], 0
    for des in DESIGNS + ['none']:
        for mode, anchor in PLACES:
            for phase in ('voting', 'ended'):
                w = {'ask_layout': mode, 'ask_theme': 'violet', 'ask_design': des, 'ask_bar_style': 'classic', 'ask_frame_style': 'classic', 'ask_min_width': 420, 'ask_strip_w': 1500}
                if anchor: w['ask_anchor'] = anchor
                ov.evaluate(POLL, {'phase': phase, 'w': w}); ov.wait_for_timeout(120)
                m = ov.evaluate(MEASURE)
                tag = f'{des}/{mode}{"-" + anchor if anchor else ""}/{phase}'
                if not m: bad.append(tag + ': no panel'); continue
                loops += m['inf']
                if ('ask-design-' + des) not in m['cls']: bad.append(tag + ': design class missing')
                if m['x'] < -1 or m['y'] < -1 or m['x'] + m['w'] > 1921 or m['y'] + m['h'] > 1081: bad.append(f'{tag}: off screen {m["x"]:.0f},{m["y"]:.0f},{m["w"]:.0f}x{m["h"]:.0f}')
                for i, c in enumerate(m['ch']):
                    if c['lw'] < 8 or c['lh'] < 8 or c['fs'] < 9: bad.append(f'{tag}: choice {i} text squashed {c}')
                    if c['nw'] < 4 or c['nh'] < 8: bad.append(f'{tag}: choice {i} votes hidden')
                    if c['kw'] < 8 or c['kh'] < 8: bad.append(f'{tag}: choice {i} key hidden')
                    if c['pct'] is None: bad.append(f'{tag}: choice {i} has no share')
                if phase == 'ended' and sum(1 for c in m['ch'] if c['win']) != 1: bad.append(tag + ': winner not marked')
    check('every design in every placement: on screen, key/text/votes readable, winner marked', not bad, '; '.join(bad[:6]) + (f' (+{len(bad) - 6})' if len(bad) > 6 else ''))
    check('no endless animation in any design', loops == 0, str(loops))
    # the new frames / bars / colors with the standard design
    bad2 = []
    for kind, vals in (('ask_frame_style', ['bracket', 'brutal', 'header', 'pixel', 'stitch', 'photo']), ('ask_bar_style', ['fillcard', 'knob', 'arrow', 'hatch', 'pixels', 'comet']), ('ask_theme', ['sand', 'matcha', 'lavender', 'ink', 'tealcoral', 'plum', 'coffee', 'synthwave'])):
        for v in vals:
            for mode in ('vright', 'minimal', 'strip'):
                w = {'ask_layout': mode, 'ask_theme': 'violet', 'ask_design': 'none', 'ask_bar_style': 'classic', 'ask_frame_style': 'classic', 'ask_min_width': 420, kind: v}
                ov.evaluate(POLL, {'phase': 'voting', 'w': w}); ov.wait_for_timeout(60)
                m = ov.evaluate(MEASURE)
                if not m or any(c['lw'] < 8 for c in m['ch']) or m['inf']: bad2.append(f'{kind}={v}/{mode}')
    check('new frames, bars and colors render (side column, box, strip)', not bad2, ', '.join(bad2[:8]))
    cols = ov.evaluate("(()=>{const out={};for(const t of ['violet','coffee','synthwave']){const w=document.querySelector('.widget.type-ask');w.className=w.className.replace(/ask-theme-\S+/,'ask-theme-'+t);out[t]=getComputedStyle(w).getPropertyValue('--ask-bg').trim();}return out})()")
    check('coffee and synthwave have their own colors (not violet)', len(set(cols.values())) == 3, str(cols))
    check('no page errors', not errors, '; '.join(errors[:3]))
    br.close()
srv.shutdown()
print('ALL PASS' if all(res) else 'SOME FAILED'); os._exit(0 if all(res) else 1)
