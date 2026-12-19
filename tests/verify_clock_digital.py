"""Clock widget, style "ตัวเลขดิจิทัล" (nx-digital): plain seven-segment digits with options (colour, colour fade, glow,
shadow, outline, faint unlit segments, thickness, slant, seconds, 12-hour, blinking colon, background box) and 12 presets.
Checks the OBS page draws the right segments and keeps time, every option shows, the options block appears only for this
style, presets and fields are saved, and nothing animates forever.
usage: python tests/verify_clock_digital.py"""
import datetime, json, os, sys, tempfile, threading, urllib.request
from pathlib import Path
sys.dont_write_bytecode = True; sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT)); os.chdir(ROOT)
os.environ['BP3_TEST_ISOLATE'] = '1'
import launch_dev
from http.server import ThreadingHTTPServer
from playwright.sync_api import sync_playwright
SEG = {' ': '', '0': 'abcdef', '1': 'bc', '2': 'abdeg', '3': 'abcdg', '4': 'bcfg', '5': 'acdfg', '6': 'acdefg', '7': 'abc', '8': 'abcdefg', '9': 'abcdfg'}
tmp = Path(tempfile.mkdtemp(prefix='bp3-digital-'))
launch_dev.LAYOUT_FILE = str(tmp / 'layout.json'); launch_dev._LAYOUT_CACHE = None
base = {'type': 'clock', 'clockMode': 'style', 'clockStyle': 'nx-digital'}
launch_dev.save_layout({'activePageId': 'p', 'pages': [{'id': 'p', 'name': 'p', 'widgets': [
    {**base, 'id': 'plain', 'x': 0, 'y': 0, 'width': 400, 'height': 140},
    {**base, 'id': 'full', 'x': 0, 'y': 300, 'width': 700, 'height': 160, 'dgSeconds': True, 'dgHour12': True, 'dgBlink': True, 'dgGlow': 70,
     'dgGlowColor': '#22d3ee', 'dgGradient': True, 'dgColor': '#ffffff', 'dgColor2': '#ff0000', 'dgGhost': 20, 'dgBg': True, 'dgBgColor': '#102030',
     'dgBgOpacity': 50, 'dgRadius': 20, 'dgBorder': 3, 'dgBorderColor': '#ff00ff', 'dgSkew': 10, 'dgOutline': 2, 'dgOutlineColor': '#000000', 'dgThick': 14},
    {**base, 'id': 'tiny', 'x': 900, 'y': 0, 'width': 60, 'height': 200},
    {'type': 'clock', 'id': 'other', 'x': 900, 'y': 400, 'width': 300, 'height': 300, 'clockMode': 'style', 'clockStyle': 'nx-analog'}]}]})
srv = ThreadingHTTPServer(('127.0.0.1', 0), launch_dev.QuietHandler); threading.Thread(target=srv.serve_forever, daemon=True).start()
B = f'http://127.0.0.1:{srv.server_port}'
res, errors = [], []
def check(name, ok, detail=''):
    res.append(bool(ok)); print(('PASS ' if ok else 'FAIL ') + name + (f'  [{detail}]' if detail else ''), flush=True)
def layout_widget(wid):
    lay = json.loads(urllib.request.urlopen(B + '/api/composer/layout').read())
    return [w for w in lay['pages'][0]['widgets'] if w['id'] == wid][0]
READ = """(id)=>{const ink=(root)=>{let L=1e9,T=1e9,R=-1e9,B=-1e9;const add=q=>{if(!q||q.width<0.5||q.height<0.5)return;L=Math.min(L,q.left);T=Math.min(T,q.top);R=Math.max(R,q.right);B=Math.max(B,q.bottom)};const clr=x=>!x||x==='transparent'||/rgba\\([^)]*,\\s*0\\)$/.test(x);root.querySelectorAll('*').forEach(e=>{const c=getComputedStyle(e);if(c.display==='none'||c.visibility==='hidden'||(+c.opacity<0.02&&!e.getAnimations().length))return;if(e instanceof SVGElement){if(!(e instanceof SVGSVGElement)&&!['g','defs','stop','linearGradient','radialGradient','clipPath','mask','filter'].includes(e.tagName))add(e.getBoundingClientRect());return}if(!clr(c.backgroundColor)||c.backgroundImage!=='none'||['Top','Right','Bottom','Left'].some(k=>parseFloat(c['border'+k+'Width'])>0&&!clr(c['border'+k+'Color'])))add(e.getBoundingClientRect());for(const n of e.childNodes)if(n.nodeType===3&&n.textContent.trim()){const g=document.createRange();g.selectNodeContents(n);add(g.getBoundingClientRect())}});return {left:L,top:T,right:R,bottom:B,width:R-L,height:B-T}};const r=document.querySelector('.composer-widget[data-id="'+id+'"] .nxc-digital');if(!r)return null;
  const digits=[...r.querySelectorAll('svg[data-dg]')].map(s=>[...s.querySelectorAll('path.on')].map(p=>p.dataset.s).sort().join(''));
  const w=r.closest('.composer-widget').getBoundingClientRect(),b=ink(r);const row=r.querySelector('.nx-dg-row'),box=r.querySelector('.nx-dg-box');
  const on=r.querySelector('path.on'),off=r.querySelector('path.off');
  return {digits,cols:r.querySelectorAll('.nx-dg-col').length,dim:r.querySelectorAll('.nx-dg-col.dim').length,ampm:(r.querySelector('.nx-dg-ampm')||{}).textContent||'',
   inside:b.left>=w.left-1&&b.top>=w.top-1&&b.right<=w.right+1&&b.bottom<=w.bottom+1,fill:Math.round(100*Math.max(b.width/w.width,b.height/w.height)),
   filter:getComputedStyle(row).filter,transform:getComputedStyle(row).transform,bg:getComputedStyle(box).backgroundColor,border:getComputedStyle(box).borderTopColor+' '+getComputedStyle(box).borderTopWidth,
   radius:getComputedStyle(box).borderTopLeftRadius,onFill:on?getComputedStyle(on).fill:'',stroke:on?getComputedStyle(on).stroke+' '+getComputedStyle(on).strokeWidth:'',offOp:off?getComputedStyle(off).opacity:'',
   anims:r.getAnimations({subtree:true}).length}}"""
def segs(s): return [''.join(sorted(SEG[ch])) for ch in s]
with sync_playwright() as p:
    br = p.chromium.launch(channel='msedge'); ctx = br.new_context(viewport={'width': 1920, 'height': 1080})
    ctx.route('https://**/*', lambda r: r.continue_() if 'fonts.g' in r.request.url else r.abort())
    ctx.add_init_script("try{localStorage.setItem('bp3_master_tts','false')}catch(e){}")
    ctx.on('page', lambda pg: pg.on('pageerror', lambda e: errors.append(str(e)[:200])))
    app = ctx.new_page(); app.goto(B + '/index.html'); app.wait_for_function("typeof openToolWindow==='function'"); app.wait_for_timeout(1500)
    o = ctx.new_page(); o.clock.set_fixed_time(datetime.datetime(2026, 12, 5, 22, 49, 6)); o.goto(B + '/overlay.html'); o.wait_for_timeout(4000)
    a = o.evaluate(READ, 'plain')
    check('plain digital clock: 22:49 drawn segment by segment', a and a['digits'] == segs('2249') and a['cols'] == 1, str(a and a['digits']))
    check('defaults: white, soft shadow, no glow, no box, unlit segments hidden', a['onFill'] == 'rgb(255, 255, 255)' and 'drop-shadow' in a['filter'] and a['filter'].count('drop-shadow') == 1 and a['bg'] == 'rgba(0, 0, 0, 0)' and a['offOp'] == '0', str({k: a[k] for k in ('onFill', 'filter', 'bg', 'offOp')}))
    f = o.evaluate(READ, 'full')
    check('12-hour with seconds: 10:49:06 PM', f['digits'] == segs('104906'), str(f['digits']))
    check('AM/PM label and two colons', f['ampm'] == 'PM' and f['cols'] == 2, str((f['ampm'], f['cols'])))
    check('colour fade fills the digits from the gradient', 'url(' in f['onFill'] and 'nxdg-full' in f['onFill'], f['onFill'])
    check('glow adds two glow shadows in the glow colour, plus the shadow', f['filter'].count('drop-shadow') == 3 and 'rgb(34, 211, 238)' in f['filter'], f['filter'])
    check('outline and faint unlit segments', f['stroke'].startswith('rgb(0, 0, 0) 4.4') and f['offOp'] == '0.2', f['stroke'] + ' / ' + f['offOp'])
    check('background box: colour at 50%, rounded, border colour', f['bg'] == 'rgba(16, 32, 48, 0.5)' and f['border'].startswith('rgb(255, 0, 255)') and f['radius'] != '0px', f['bg'] + ' ' + f['border'] + ' ' + f['radius'])
    check('slant tilts the digits', f['transform'] not in ('none', ''), f['transform'])
    check('blinking colon: bright on an even second', f['dim'] == 0, str(f['dim']))
    for wid in ('plain', 'full', 'tiny'):
        r = o.evaluate(READ, wid)
        check(f'{wid}: fits inside its box and fills one side', r['inside'] and r['fill'] >= 90, str((r['inside'], r['fill'])))
    check('no never-ending animation', a['anims'] == 0 and f['anims'] == 0)
    o.clock.set_fixed_time(datetime.datetime(2026, 12, 6, 7, 5, 59)); o.wait_for_timeout(2200)
    a2, f2 = o.evaluate(READ, 'plain'), o.evaluate(READ, 'full')
    check('time moves: 07:05 on the plain clock', a2['digits'] == segs('0705'), str(a2['digits']))
    check('time moves: 7:05:59 AM, first digit blank, colon dim on an odd second', f2['digits'] == segs(' 70559') and f2['ampm'] == 'AM' and f2['dim'] == 2, str((f2['digits'], f2['ampm'], f2['dim'])))
    # Composer settings
    with app.expect_popup() as info: app.evaluate("openToolWindow('composer')")
    c = info.value; c.wait_for_load_state('domcontentloaded'); c.wait_for_timeout(2500)
    c.evaluate("ComposerStudio.selectWidget('other'); ComposerStudio.openWidgetSettings('other')"); c.wait_for_timeout(900)
    shown = lambda: c.evaluate("(()=>{const b=document.getElementById('compClockDigitalBox');return !!b && getComputedStyle(b).display!=='none'})()")
    check('options block hidden for another style', not shown())
    first = c.evaluate("[...document.querySelectorAll('#compClockStyle optgroup')][0].querySelector('option').textContent")
    check('the digital style is first in ✨ ดีไซน์ใหม่', first == 'ตัวเลขดิจิทัล', first)
    c.select_option('#compClockStyle', 'nx-digital'); c.wait_for_timeout(700)
    check('choosing ตัวเลขดิจิทัล shows the options and draws it', shown() and c.evaluate("!!document.querySelector('#widget-other .nxc-digital')"))
    names = c.evaluate("[...document.querySelectorAll('.nx-dg-preset-name')].map(n=>n.textContent)")
    check('12 presets, each with its own small preview', len(names) == 12 and c.evaluate("document.querySelectorAll('.nx-dg-preset .nxc-digital').length") == 12, str(names))
    c.click('[data-dg-preset="1"]'); c.wait_for_timeout(700)
    v = c.evaluate("({glow:document.getElementById('compDgGlow').value,lbl:document.getElementById('compDgGlowVal').textContent,bg:document.getElementById('compDgBg').checked,col:document.getElementById('compDgColor').value})")
    check('preset นีออนฟ้า fills the fields', v == {'glow': '75', 'lbl': '75%', 'bg': True, 'col': '#a5f3fc'}, str(v))
    c.locator('label:has(#compDgSeconds)').click(); c.wait_for_timeout(500)
    check('seconds switch: preview shows 6 digits', c.evaluate("document.querySelectorAll('#widget-other .nxc-digital svg[data-dg]').length") == 6)
    c.fill('#compDgSkew', '7'); c.dispatch_event('#compDgSkew', 'input'); c.wait_for_timeout(300)
    c.fill('#compDgColor', '#ff8800'); c.dispatch_event('#compDgColor', 'input'); c.wait_for_timeout(2800)
    w = layout_widget('other')
    check('preset, switch, slider and colour saved to the layout', w.get('clockStyle') == 'nx-digital' and w.get('dgGlow') == 75 and w.get('dgBg') is True and w.get('dgSeconds') is True and w.get('dgSkew') == 7 and w.get('dgColor') == '#ff8800',
          str({k: w.get(k) for k in ('clockStyle', 'dgGlow', 'dgBg', 'dgSeconds', 'dgSkew', 'dgColor')}))
    o.wait_for_timeout(2500)
    oc = o.evaluate("(()=>{const r=document.querySelector('.composer-widget[data-id=\"other\"] .nxc-digital');return r?{n:r.querySelectorAll('svg[data-dg]').length,fill:getComputedStyle(r.querySelector('path.on')).fill}:null})()")
    check('OBS page follows the saved options', oc == {'n': 6, 'fill': 'rgb(255, 136, 0)'}, str(oc))
    c.select_option('#compClockStyle', 'nx-flip'); c.wait_for_timeout(500)
    check('switching to another style hides the options again', not shown())
    check('no page errors', not errors, '; '.join(errors[:3]))
    br.close()
srv.shutdown()
print('ALL PASS' if all(res) else 'SOME FAILED'); os._exit(0 if all(res) else 1)
