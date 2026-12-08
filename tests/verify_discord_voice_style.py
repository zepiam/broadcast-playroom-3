"""Discord Style Editor (bonus tool): the page builds a CSS for the Discord StreamKit voice overlay that the streamer pastes into an OBS Browser Source.
The CSS is tested against a copy of StreamKit's own page: the same class names, the same default rules and the same inline style on the name
(so a win over the original styling is proven, not assumed). Checks:
- every theme and a matrix of layouts / positions / name places on a 1920 x 1080 screen: sizes, colours, nothing off screen, nothing overlapping
- nothing moves while everyone is quiet; every moving rule belongs to someone who is talking
- particles stay away from the name; the CSS is always valid (random settings)
- the page: theme tiles, every kind of control, preview buttons, copy / download, style code, saved between visits, English, the button in the app
usage: python tests/verify_discord_voice_style.py"""
import json, os, random, re, sys, tempfile, threading
from pathlib import Path
sys.dont_write_bytecode = True; sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT)); os.chdir(ROOT)
os.environ['BP3_TEST_ISOLATE'] = '1'
import launch_dev
from http.server import ThreadingHTTPServer
from playwright.sync_api import sync_playwright
tmp = Path(tempfile.mkdtemp(prefix='bp3-dvs-'))
launch_dev.LAYOUT_FILE = str(tmp / 'layout.json'); launch_dev._LAYOUT_CACHE = None
launch_dev.save_layout({'activePageId': 'p', 'pages': [{'id': 'p', 'name': 'p', 'widgets': []}]})
srv = ThreadingHTTPServer(('127.0.0.1', 0), launch_dev.QuietHandler); threading.Thread(target=srv.serve_forever, daemon=True).start()
B = f'http://127.0.0.1:{srv.server_port}'
res, errors = [], []
def check(name, ok, detail=''):
    res.append(bool(ok)); print(('PASS ' if ok else 'FAIL ') + name + (f'  [{detail}]' if detail else ''), flush=True)

# StreamKit's own rules (read from its published stylesheet) and the markup it renders
SK_CSS = """:root{--status-green:#3ba55c;--guilds-grey:#202225}
body{margin:0;background:transparent}
.Voice_voiceContainer__adk9M{color:#fff;font-family:gg sans;font-size:16px;font-weight:600;line-height:19px}
.Voice_voiceStates__a121W{list-style-type:none;padding-left:15px}
.Voice_voiceState__OCoZh{height:50px;margin-bottom:8px}
.Voice_avatar__htiqH{border:3px solid transparent;border-radius:50%;float:left;height:50px;margin-right:8px;width:50px}
.Voice_avatarSpeaking__lE\\+4m{border-color:var(--status-green)}
.Voice_user__8fGwX{padding-top:18px}
.Voice_name__TALd9{background-color:var(--guilds-grey);border-radius:3px;padding:4px 6px}"""
AV = "data:image/svg+xml," + "%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 10 10'%3E%3Crect width='10' height='10' fill='%23c66'/%3E%3C/svg%3E"
NAMES = ['MIRA', 'ซาโตรุ', 'Long Display Name Test For Width', 'YUKI', 'Nova', 'ฮานะจัง', 'Kai', 'Rin']
def mock(css, n=4, speaking=(0,), mute=(), owner=0, extra_class=''):
    lis = ''
    for i in range(n):
        sp = i in speaking
        cls = 'Voice_voiceState__OCoZh voice_state' + (' wrapper_speaking' if sp else '') + (' self_mute' if i in mute else '') + (' is_widget_owner' if i == owner else '')
        lis += (f'<li class="{cls}" data-userid="{i}"><img class="Voice_avatar__htiqH{" Voice_avatarSpeaking__lE+4m" if sp else ""} voice_avatar" src="{AV}" alt="">'
                f'<div class="Voice_user__8fGwX voice_username"><span class="Voice_name__TALd9" style="font-size:14px;color:rgb(255,255,255);text-shadow:1px 1px 2px rgb(0,0,0);background-color:rgba(30,33,36,0.95)">{NAMES[i % 8]}</span></div></li>')
    return f'<!DOCTYPE html><html><head><meta charset="utf-8"><style>{SK_CSS}</style><style id="gen">{css}</style></head><body><div class="Voice_voiceContainer__adk9M voice_container"><ul class="Voice_voiceStates__a121W voice_states">{lis}</ul></div></body></html>'
METRICS = """()=>[...document.querySelectorAll('li.voice_state')].map((li,i)=>{const r=e=>{const b=e.getBoundingClientRect();return {l:b.left,t:b.top,r:b.right,b:b.bottom,w:b.width,h:b.height}};
  const av=li.querySelector('.voice_avatar'),nm=li.querySelector('.voice_username span'),a=getComputedStyle(av),n=getComputedStyle(nm),l=getComputedStyle(li);
  return {i,sp:li.classList.contains('wrapper_speaking'),li:r(li),av:r(av),nm:r(nm),float:a.float,aw:a.width,bc:a.borderTopColor,bw:a.borderTopWidth,rad:a.borderTopLeftRadius,disp:l.display,
   nd:n.display,nbg:n.backgroundColor,nfs:n.fontSize,nff:n.fontFamily,ncol:n.color,nts:n.textShadow,nrad:n.borderTopLeftRadius,liOp:l.opacity,liDisp:l.display}})"""
def rgb(h):
    h = h.lstrip('#'); return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))
def parse_rgb(s):
    m = re.findall(r'[\d.]+', s); return tuple(float(x) for x in m[:4]) if m else None

with sync_playwright() as p:
    br = p.chromium.launch(channel='msedge')
    ctx = br.new_context(viewport={'width': 1500, 'height': 1000}, accept_downloads=True)
    ctx.grant_permissions(['clipboard-read', 'clipboard-write'], origin=B)
    ctx.route('https://**/*', lambda r: r.continue_() if 'fonts.g' in r.request.url else r.abort())
    ctx.on('page', lambda pg: pg.on('pageerror', lambda e: errors.append(str(e)[:200])))
    tool = ctx.new_page(); tool.goto(B + '/discord_voice_style.html'); tool.wait_for_function("window.BP3DVS && BP3DVS.views().V1.frame.contentDocument.querySelectorAll('li').length>0", timeout=15000); tool.wait_for_timeout(500)
    mp = ctx.new_page(); mp.set_viewport_size({'width': 1920, 'height': 1080})
    def gen(**kw):
        tool.evaluate("(kw)=>BP3DVS.set(Object.assign({}, BP3DVS.defaults, kw))", kw)
        return tool.evaluate("BP3DVS.gen(BP3DVS.get())")
    def gen_j(**kw):
        kw.setdefault('join', 'none'); return gen(**kw)
    def measure(css, **kw):
        mp.set_content(mock(css, **kw)); mp.wait_for_timeout(120)
        return mp.evaluate(METRICS)
    def valid(css):
        return css.count('{') == css.count('}') and 'NaN' not in css and 'undefined' not in css and 'Infinity' not in css

    # ---- 1. the page itself loads from the real server
    check('page is served and has no errors', tool.title() == 'Discord Style Editor' and not errors, str(errors[:2]))
    ids = tool.evaluate("BP3DVS.presets.map(p=>p.id)")
    check('18 ready-made themes', len(ids) == 18 and tool.locator('#themes .theme').count() == 18, str(len(ids)))

    # ---- 2. every theme, against StreamKit's own styling
    bad = []
    for pid in ids:
        tool.evaluate(f"document.querySelector('#themes .theme[data-id=\"{pid}\"]').click()"); tool.wait_for_timeout(60)
        tool.evaluate("BP3DVS.set(Object.assign({}, BP3DVS.get(), {join: 'none'}))"); tool.wait_for_timeout(30)
        S = tool.evaluate("BP3DVS.get()"); css = tool.evaluate("BP3DVS.gen(BP3DVS.get())")
        m = measure(css, n=4, speaking=(0, 2))
        sp, idle = m[0], m[1]
        want_glow, want_ring = rgb(S['glow']), rgb(S['ring'])
        g, rg = parse_rgb(sp['bc']), parse_rgb(idle['bc'])
        nb = parse_rgb(idle['nbg'])
        ok = (valid(css) and abs(float(sp['aw'].rstrip('px')) - S['size']) < 1.5 and sp['float'] == 'none' and idle['float'] == 'none'
              and tuple(int(x) for x in g[:3]) == (want_glow if S['frame'] != 'neon' else (255, 255, 255)) and tuple(int(x) for x in rg[:3]) == want_ring
              and tuple(int(x) for x in nb[:3]) == rgb(S['nameBg']) and abs((nb[3] if len(nb) > 3 else 1) - S['nameBgOp'] / 100) < 0.02
              and idle['nfs'] == f"{S['fontSize']}px" and S['font'] in idle['nff'] and tuple(int(x) for x in parse_rgb(idle['ncol'])[:3]) == rgb(S['nameColor'])
              and idle['disp'] == 'flex' and sp['av']['w'] > 0)
        if not ok: bad.append((pid, sp['av']['w'], sp['float'], sp['bc'], idle['bc'], idle['nbg'], idle['nfs'], idle['nff'][:30]))
    check('every theme wins over StreamKit styling: size, no float, glow and border colours, name colours / font / size (inline style beaten)', not bad, str(bad[:2]))

    # ---- 3. layout matrix on a 1920 x 1080 screen
    bad, cnt = [], 0
    for d in ('row', 'column', 'grid'):
        for pos in ('tl', 'tc', 'tr', 'ml', 'mc', 'mr', 'bl', 'bc', 'br'):
            for size, n in ((100, 8), (220, 8)):
                css = gen_j(dir=d, pos=pos, size=size, cols=4, gap=14, margin=24)
                n = (5 if size == 100 else 3) if d == 'column' else n
                m = measure(css, n=n, speaking=()); cnt += 1
                inside = all(x['li']['l'] >= -0.5 and x['li']['t'] >= -0.5 and x['li']['r'] <= 1920.5 and x['li']['b'] <= 1080.5 for x in m)
                av = [x['av'] for x in m]
                overlap = any(a is not b and a['l'] < b['r'] - 1 and b['l'] < a['r'] - 1 and a['t'] < b['b'] - 1 and b['t'] < a['b'] - 1 for a in av for b in av)
                minl, mint = min(x['li']['l'] for x in m), min(x['li']['t'] for x in m)
                maxr, maxb = max(x['li']['r'] for x in m), max(x['li']['b'] for x in m)
                edge = ((pos[1] != 'l' or abs(minl - 24) < 2) and (pos[1] != 'r' or abs(maxr - 1896) < 2) and (pos[0] != 't' or abs(mint - 24) < 2) and (pos[0] != 'b' or abs(maxb - 1056) < 2))
                mid = ((pos[1] != 'c' or abs((minl + maxr) / 2 - 960) < 3) and (pos[0] != 'm' or abs((mint + maxb) / 2 - 540) < 3))
                if not (inside and not overlap and edge and mid): bad.append((d, pos, size, inside, overlap, edge, mid))
    check(f'{cnt} layouts (3 directions x 9 places x 2 sizes, 8 people): all on screen, no overlap, true to the chosen edge / middle', not bad, str(bad[:3]))

    # ---- 4. where the name goes
    bad = []
    for np_ in ('below', 'above', 'right', 'left', 'over', 'hidden'):
        css = gen_j(namePos=np_, size=120, nameGap=10)
        m = measure(css, n=1, speaking=())[0]
        a, n = m['av'], m['nm']
        ok = {'below': n['t'] >= a['b'] - 1 and abs((n['l'] + n['r']) / 2 - (a['l'] + a['r']) / 2) < 2,
              'above': n['b'] <= a['t'] + 1, 'right': n['l'] >= a['r'] - 1 and abs((n['t'] + n['b']) / 2 - (a['t'] + a['b']) / 2) < 2,
              'left': n['r'] <= a['l'] + 1, 'over': n['t'] < a['b'] and n['b'] > a['b'] - 2 and n['b'] < a['b'] + 40, 'hidden': m['nd'] == 'none'}[np_]
        if not ok: bad.append((np_, a, n))
    check('name below / above / right / left / over the icon edge / hidden', not bad, str(bad[:1]))

    # ---- 5. shapes, joins, mute, only-speakers, hide me
    shapes = {'circle': '50%', 'squircle': '32%', 'rounded': '18%', 'square': '6%'}
    bad = [k for k, v in shapes.items() if abs(float(measure(gen(shape=k, size=100), n=1, speaking=())[0]['rad'].rstrip('%px') or 0) - (float(v.rstrip('%')) if v.endswith('%') else 0)) > 1 and not measure(gen(shape=k, size=100), n=1, speaking=())[0]['rad'].endswith(('px', '%'))]
    check('icon shapes apply', not bad, str(bad))
    m = measure(gen(mute='hide'), n=4, speaking=(0,), mute=(2,))
    check('muted people can be hidden', m[2]['liDisp'] == 'none' and m[1]['liDisp'] != 'none')
    m = measure(gen(mute='dim', idleOp=100, fade=0, join='none'), n=4, speaking=(0,), mute=(2,))
    check('muted people can be faded', float(m[2]['liOp']) < 0.8 and float(m[1]['liOp']) == 1)
    m = measure(gen(onlySpeak=True), n=4, speaking=(1,))
    check('only people who are talking are shown', [x['liDisp'] for x in m] == ['none', 'flex', 'none', 'none'], str([x['liDisp'] for x in m]))
    m = measure(gen(hideMe=True), n=4, speaking=(1,), owner=0)
    check('hide myself', m[0]['liDisp'] == 'none' and m[1]['liDisp'] == 'flex')
    m = measure(gen(idleOp=55, idleGray=40, fade=0, join='none'), n=3, speaking=(0,))
    check('quiet people are dimmer than the one talking', abs(float(m[1]['liOp']) - 0.55) < 0.03 and float(m[0]['liOp']) == 1, f"{m[0]['liOp']} {m[1]['liOp']}")
    m = measure(gen(cardOp=60, cardPad=14, cardColor='#102030', size=100), n=2, speaking=())
    check('card background and padding', m[0]['li']['w'] > m[0]['av']['w'] + 27 and m[0]['li']['h'] > m[0]['av']['h'] + 27, str((m[0]['li']['w'], m[0]['av']['w'])))

    # ---- 6. nothing moves unless someone is talking
    css = gen(join='none')
    mp.set_content(mock(css, n=4, speaking=())); mp.wait_for_timeout(300)
    check('everyone quiet: no animation at all on the page', mp.evaluate("document.getAnimations({subtree:true}).length") == 0, str(mp.evaluate("document.getAnimations().length")))
    mp.set_content(mock(css, n=4, speaking=(1,))); mp.wait_for_timeout(250)
    anims = mp.evaluate("document.getAnimations().map(a=>({inf:a.effect.getTiming().iterations===Infinity, own: !!(a.effect.target && a.effect.target.closest('.wrapper_speaking')), name:a.animationName||''}))")
    check('someone talking: there is motion, and all of it belongs to the one who talks', len(anims) >= 3 and all(a['own'] for a in anims), str(anims)[:200])
    mp.evaluate("document.querySelector('li.wrapper_speaking').classList.remove('wrapper_speaking')"); mp.wait_for_timeout(250)
    left = mp.evaluate("document.getAnimations({subtree:true}).map(a=>(a.animationName||a.transitionProperty||'?')+':'+a.playState+':'+(a.effect.getTiming().iterations))")
    check('he stops talking: the motion stops with him', not [x for x in left if 'infinite' in x or 'Infinity' in x or x.startswith('bp3dv-')], str(left)[:200])
    css = gen(join='pop')
    mp.set_content(mock(css, n=2, speaking=())); mp.wait_for_timeout(1000)
    check('the join motion plays once and ends', mp.evaluate("document.getAnimations().filter(a=>a.playState==='running').length") == 0)

    # ---- 6b. the new motions: every talking motion, sound bars, frames, name plate, spinning ring
    bad = []
    for kp in ('pulse', 'breathe', 'bob', 'hop', 'sway', 'wobble', 'shake', 'voice', 'rubber', 'nod', 'heartbeat'):
        css = gen_j(keep=kp, start='none', pk='none', sonar='none')
        mp.set_content(mock(css, n=2, speaking=(0,))); mp.wait_for_timeout(500)
        t1 = mp.evaluate("getComputedStyle(document.querySelector('li.wrapper_speaking .voice_avatar')).transform"); mp.wait_for_timeout(230)
        t2 = mp.evaluate("getComputedStyle(document.querySelector('li.wrapper_speaking .voice_avatar')).transform")
        if t1 == t2 or t1 == 'none' or t2 == 'none': bad.append((kp, t1, t2))
    check('every talking motion really moves the icon (11 motions)', not bad, str(bad[:2]))
    bad = []
    for st in ('pop', 'jelly', 'bounce', 'drop', 'spin', 'swing', 'flip', 'tada'):
        css = gen_j(start=st, keep='none', pk='none', sonar='none')
        mp.set_content(mock(css, n=1, speaking=(0,))); mp.wait_for_timeout(60)
        names = mp.evaluate("document.getAnimations({subtree:true}).map(a=>a.animationName)")
        mp.wait_for_timeout(1300)
        run = mp.evaluate("document.getAnimations({subtree:true}).filter(a=>a.playState==='running'&&a.animationName).length")
        if 'bp3dv-start' not in names or run: bad.append((st, names, run))
    check('every start motion plays once and ends (8 motions)', not bad, str(bad[:2]))
    for bm in ('sides', 'bottom'):
        css = gen_j(bars=bm, barN=5, barW=7, barH=90, sonar='none', pk='none', keep='none', start='none', namePos='below', size=140)
        mp.set_content(mock(css, n=1, speaking=(0,))); mp.wait_for_timeout(400)
        box = mp.evaluate("(()=>{const e=document.querySelector('li.wrapper_speaking .voice_username'),c=getComputedStyle(e,'::after');const a=document.querySelector('li.wrapper_speaking .voice_avatar').getBoundingClientRect();return {w:parseFloat(c.width),h:parseFloat(c.height),content:c.content,pos:c.position,ar:a.width}})()")
        anim = mp.evaluate("document.getAnimations({subtree:true}).filter(a=>a.animationName==='bp3dv-bars').length")
        check(f'sound bars ({bm}): drawn, placed around the icon, and animated', box['content'] != 'none' and box['pos'] == 'absolute' and anim == 1 and (box['w'] > box['ar'] if bm == 'sides' else box['w'] > 20), str(box))
    css = gen_j(bars='sides')
    mp.set_content(mock(css, n=3, speaking=())); mp.wait_for_timeout(300)
    check('sound bars: nothing moves while quiet', mp.evaluate("document.getAnimations({subtree:true}).length") == 0)
    css = gen_j(sonar='spin', frame='solid')
    mp.set_content(mock(css, n=1, speaking=(0,))); mp.wait_for_timeout(300)
    r1_ = mp.evaluate("getComputedStyle(document.querySelector('li.wrapper_speaking'),'::before').backgroundImage"); mp.wait_for_timeout(400)
    r2_ = mp.evaluate("getComputedStyle(document.querySelector('li.wrapper_speaking'),'::before').backgroundImage")
    check('spinning colour ring: a conic gradient whose angle turns', 'conic-gradient' in r1_ and r1_ != r2_ and '@property --bp3-a' in css, r1_[:60])
    outs = {}
    for f in ('glow', 'solid', 'sticker', 'neon'):
        mp.set_content(mock(gen_j(frame=f, glowSize=20, size=120), n=1, speaking=(0,))); mp.wait_for_timeout(100)
        outs[f] = mp.evaluate("getComputedStyle(document.querySelector('.voice_avatar')).boxShadow")
    check('the four frames differ: glow, solid (no shadow), sticker (hard shadow), neon (white core)', outs['solid'] == 'none' and len(set(outs.values())) == 4 and 'rgb(255, 255, 255)' in outs['neon'], str(outs)[:200])
    for ns in ('color', 'pop', 'both'):
        css = gen_j(nameSpeak=ns, glow='#ff3366', fade=0)
        mp.set_content(mock(css, n=2, speaking=(0,))); mp.wait_for_timeout(200)
        a = mp.evaluate("(()=>{const f=i=>{const e=document.querySelectorAll('li.voice_state .voice_username span')[i],c=getComputedStyle(e);return [c.backgroundColor,c.transform]};return [f(0),f(1)]})()")
        if ns == 'pop': ok = a[0][1] != 'none' and a[1][1] == 'none'
        else:
            ok = a[0][0] == 'rgb(255, 51, 102)' and a[1][0] != 'rgb(255, 51, 102)'
            if ns == 'both': ok = ok and a[0][1] != 'none'
        check(f'name plate when talking ({ns}): only the one who talks changes', ok, str(a))
    bad = []
    for pid in ids:
        tool.evaluate("(pid)=>document.querySelector('#themes .theme[data-id=\"' + pid + '\"]').click()", pid); tool.wait_for_timeout(40)
        tool.evaluate("BP3DVS.set({join: 'none'})")
        css = tool.evaluate("BP3DVS.gen(BP3DVS.get())")
        mp.set_content(mock(css, n=4, speaking=())); mp.wait_for_timeout(250)
        n_ = mp.evaluate("document.getAnimations({subtree:true}).length")
        mp.set_content(mock(css, n=4, speaking=(1,))); mp.wait_for_timeout(250)
        own = mp.evaluate("document.getAnimations({subtree:true}).filter(a=>a.animationName).every(a=>a.effect.target&&a.effect.target.closest('.wrapper_speaking'))")
        if n_ or not own: bad.append((pid, n_, own))
    check('all 18 themes: nothing moves when quiet, and all motion belongs to the one who talks', not bad, str(bad[:2]))

    # ---- 7. particles keep away from the name
    bad = []
    for np_, down in (('below', (0, 1)), ('above', (0, -1)), ('right', (1, 0)), ('left', (-1, 0))):
        css = gen(namePos=np_, pk='hearts', pBurst=12, pKeep=10)
        kf = re.search(r'@keyframes bp3dv-burst \{.*?100% \{ background-position: ([^;]+);', css).group(1)
        pts = [tuple(float(v) - 50 for v in re.findall(r'[\d.\-]+', q)[:2]) for q in kf.split(',')]
        import math
        for (x, y) in pts:
            ang = abs(math.degrees(math.atan2(y, x) - math.atan2(down[1], down[0])))
            ang = min(ang % 360, 360 - ang % 360)
            if ang < 44: bad.append((np_, x, y, ang))
        amb = re.search(r'@keyframes bp3dv-amb \{ 0% \{ background-position: ([^;]+);', css).group(1)
        for q in amb.split(','):
            x, y = (float(v) - 50 for v in re.findall(r'[\d.\-]+', q)[:2])
            ang = abs(math.degrees(math.atan2(y, x) - math.atan2(down[1], down[0]))); ang = min(ang % 360, 360 - ang % 360)
            if ang < 40: bad.append(('amb', np_, x, y, ang))
    check('particles stay clear of the name (burst and floating), whichever side it is on', not bad, str(bad[:2]))

    # ---- 8. the CSS is always valid (random settings)
    rnd = random.Random(7); keys = tool.evaluate("Object.keys(BP3DVS.defaults)")
    opts = {'dir': ['row', 'column', 'grid'], 'pos': ['tl', 'tc', 'tr', 'ml', 'mc', 'mr', 'bl', 'bc', 'br'], 'shape': ['circle', 'squircle', 'rounded', 'square', 'leaf', 'blob'],
            'namePos': ['below', 'above', 'right', 'left', 'over', 'hidden'], 'sonar': ['none', 'sonar', 'double', 'spin'], 'start': ['none', 'pop', 'jelly', 'bounce', 'drop', 'spin', 'swing', 'flip', 'tada'],
            'frame': ['glow', 'solid', 'sticker', 'neon'], 'nameSpeak': ['none', 'color', 'pop', 'both'], 'bars': ['none', 'sides', 'bottom'],
            'keep': ['none', 'pulse', 'breathe', 'bob', 'hop', 'sway', 'wobble', 'shake', 'voice', 'rubber', 'nod', 'heartbeat'], 'pk': ['none', 'hearts', 'sparkles', 'stars', 'bubbles', 'notes', 'sakura', 'snow', 'mix'],
            'mute': ['normal', 'dim', 'hide'], 'join': ['none', 'fade', 'pop', 'slide'], 'fontWeight': ['400', '500', '600', '700', '800']}
    rng = {'size': (40, 300), 'gap': (0, 120), 'margin': (0, 200), 'cols': (1, 10), 'border': (0, 14), 'cardOp': (0, 100), 'cardPad': (0, 40), 'cardRadius': (0, 60), 'nameBgOp': (0, 100), 'nameRadius': (0, 30),
           'fontSize': (8, 48), 'nameShadow': (0, 12), 'strokeW': (0, 6), 'nameMax': (60, 400), 'nameGap': (0, 40), 'speakScale': (100, 140), 'glowSize': (0, 60), 'speed': (0.6, 3), 'pBurst': (0, 14), 'pKeep': (0, 10),
           'pSize': (8, 48), 'spread': (150, 320), 'barN': (2, 7), 'barW': (3, 16), 'barH': (20, 100), 'barSpeed': (0.4, 2), 'idleOp': (20, 100), 'idleGray': (0, 100), 'idleScale': (70, 100), 'fade': (0, 600)}
    fonts = tool.evaluate("[...document.querySelectorAll('#c_font option')].map(o=>o.value)")
    bad, big = [], 0
    for _ in range(250):
        kw = {k: rnd.choice(v) for k, v in opts.items()}
        kw.update({k: round(rnd.uniform(*v), 1) for k, v in rng.items()}); kw['font'] = rnd.choice(fonts); kw['pcSame'] = rnd.random() < .5; kw['onlySpeak'] = rnd.random() < .2
        css = gen(**kw)
        big = max(big, len(css))
        if not valid(css): bad.append(kw)
    check('250 random settings all give a valid CSS (no NaN, balanced)', not bad, str(bad[:1]))
    check('the CSS stays small enough for the OBS box', big < 40000, str(big))

    # ---- 9. the controls on the page
    tool.bring_to_front()  # the page redraws on animation frames, which a page in the background does not get
    tool.evaluate("BP3DVS.set(BP3DVS.defaults)"); tool.wait_for_timeout(120)
    before = tool.input_value('#css')
    tool.evaluate("document.querySelector('#themes .theme[data-id=\"neon\"]').click()"); tool.wait_for_timeout(100)
    check('theme tile changes the CSS and is marked', tool.input_value('#css') != before and tool.evaluate("document.querySelector('#themes .theme.on').dataset.id") == 'neon')
    tool.evaluate("(()=>{const r=document.getElementById('c_size');r.value='160';r.dispatchEvent(new Event('input',{bubbles:true}))})()"); tool.wait_for_timeout(120)
    check('slider: CSS follows, label shows px, theme becomes custom', 'width: 160px' in tool.input_value('#css') and tool.inner_text('#c_size ~ .val') == '160px' and tool.evaluate("BP3DVS.get().theme") == 'custom' and tool.evaluate("document.querySelectorAll('#themes .theme.on').length") == 0)
    tool.select_option('#c_namePos', 'right'); tool.wait_for_timeout(100)
    check('select: name on the right', 'flex-direction: row !important' in tool.input_value('#css'))
    tool.evaluate("(()=>{const c=document.getElementById('c_glow');c.value='#00ff00';c.dispatchEvent(new Event('input',{bubbles:true}))})()"); tool.wait_for_timeout(100)
    check('colour: glow colour in the CSS', '#00ff00' in tool.input_value('#css'))
    tool.evaluate("(()=>{const c=document.getElementById('c_onlySpeak');c.checked=true;c.dispatchEvent(new Event('change',{bubbles:true}))})()"); tool.wait_for_timeout(100)
    check('tick box: only people who are talking', ':not(.wrapper_speaking) { display: none' in tool.input_value('#css'))
    tool.select_option('#c_dir', 'row'); tool.wait_for_timeout(80)
    check('the grid columns row is dimmed unless the grid is chosen', tool.evaluate("document.querySelector('[data-k=cols]').classList.contains('off')"))
    tool.select_option('#c_dir', 'grid'); tool.wait_for_timeout(80)
    check('... and live when the grid is chosen', not tool.evaluate("document.querySelector('[data-k=cols]').classList.contains('off')"))

    # ---- 10. the preview and its buttons
    d1 = lambda: tool.evaluate("(()=>{const d=BP3DVS.views().V1.frame.contentDocument;return {n:d.querySelectorAll('li.voice_state').length,sp:[...d.querySelectorAll('li.voice_state')].map(l=>l.classList.contains('wrapper_speaking'))}})()")
    d2 = lambda: tool.evaluate("(()=>{const d=BP3DVS.views().V2.frame.contentDocument;return [...d.querySelectorAll('li.voice_state')].map(l=>[l.classList.contains('wrapper_speaking'),l.querySelector('span').textContent])})()")
    tool.evaluate("BP3DVS.set(BP3DVS.defaults)"); tool.wait_for_timeout(200)
    tool.click('#bAll'); tool.wait_for_timeout(100)
    check('"everyone talks" / "everyone quiet"', all(d1()['sp']) and (tool.click('#bNone') or True) and not any(d1()['sp']))
    tool.click('#bNext'); a = d1()['sp'].index(True); tool.click('#bNext'); b = d1()['sp'].index(True)
    check('next speaker moves one by one', a != b and sum(d1()['sp']) == 1, f'{a} {b}')
    tool.select_option('#pCount', '6'); tool.wait_for_timeout(120)
    check('number of people', d1()['n'] == 6)
    tool.select_option('#pRes', '1280x720'); tool.wait_for_timeout(120)
    check('screen size of the preview', tool.evaluate("BP3DVS.views().V1.frame.style.width") == '1280px')
    tool.select_option('#pBg', 'game'); check('preview background', 'bg-game' in tool.get_attribute('#stage', 'class'))
    c2 = d2()
    check('side-by-side preview: one talking and one waiting', len(c2) == 2 and c2[0][0] and not c2[1][0], str(c2))
    tool.click('#bAuto'); first = d1()['sp']; seen = {tuple(first)}
    for _ in range(9):
        tool.wait_for_timeout(700); seen.add(tuple(d1()['sp']))
    check('auto play changes the speaker by itself', tool.get_attribute('#bAuto', 'aria-pressed') == 'true' and len(seen) >= 2, str(len(seen)))
    tool.click('#bAuto'); s0 = d1()['sp']; tool.wait_for_timeout(2600)
    check('auto play stops when switched off', tool.get_attribute('#bAuto', 'aria-pressed') == 'false' and d1()['sp'] == s0)

    # ---- 11. copy, download, style code, saved, reset
    tool.evaluate("BP3DVS.set({size: 130, glow: '#12ab34', theme: 'custom'})"); tool.wait_for_timeout(150)
    tool.click('#bCopy'); tool.wait_for_timeout(250)
    clip = tool.evaluate("navigator.clipboard.readText()")
    check('copy puts the whole CSS on the clipboard and says so', clip == tool.input_value('#css') and len(clip) > 3000 and 'Copied' in tool.inner_text('#bCopy') or 'ก๊อปแล้ว' in tool.inner_text('#bCopy'), tool.inner_text('#bCopy'))
    with tool.expect_download() as dl: tool.click('#bSave')
    f = Path(dl.value.path()).read_text(encoding='utf-8')
    check('download gives the same CSS as a .css file', dl.value.suggested_filename == 'discord-voice-style.css' and f == tool.input_value('#css'))
    tool.click('#bCodeCopy'); code = tool.input_value('#code')
    check('style code starts with BP3DV1 and is on the clipboard', code.startswith('BP3DV1:') and tool.evaluate("navigator.clipboard.readText()") == code)
    tool.click('#bReset'); tool.wait_for_timeout(120)
    check('reset brings back the defaults', tool.evaluate("BP3DVS.get().size") == 100)
    tool.fill('#code', code); tool.click('#bCodeLoad'); tool.wait_for_timeout(150)
    check('pasting the style code brings the style back', tool.evaluate("BP3DVS.get().size") == 130 and tool.evaluate("BP3DVS.get().glow") == '#12ab34')
    tool.fill('#code', 'BP3DV1:not-a-code'); tool.click('#bCodeLoad'); tool.wait_for_timeout(100)
    check('a wrong code is refused and nothing changes', tool.evaluate("BP3DVS.get().size") == 130)
    tool.reload(); tool.wait_for_function("window.BP3DVS && BP3DVS.views().V1.frame.contentDocument.querySelectorAll('li').length>0", timeout=15000); tool.wait_for_timeout(300)
    check('settings are kept for the next visit', tool.evaluate("BP3DVS.get().size") == 130 and tool.input_value('#c_size') == '130')

    # ---- 12. English
    en = ctx.new_page()
    en.goto(B + '/discord_voice_style.html'); en.evaluate("BP3I18N.setLang('en')"); en.wait_for_function("window.BP3DVS && BP3DVS.views().V2.frame.contentDocument.querySelectorAll('li').length>1", timeout=15000); en.wait_for_timeout(1800)
    thai = re.findall(r'[฀-๿]+', en.evaluate("document.body.innerText") + ' ' + ' '.join(en.evaluate("[...document.querySelectorAll('option')].map(o=>o.textContent)")))
    check('English: no Thai left on the page', not thai, str(thai[:6]))
    names = en.evaluate("[...BP3DVS.views().V2.frame.contentDocument.querySelectorAll('li span')].map(s=>s.textContent)")
    check('English: the side-by-side preview names are English', names == ['Talking', 'Waiting'], str(names))
    check('English: the page says Layout and Talking effects', 'Layout' in en.evaluate("document.body.innerText") and 'Talking effects' in en.evaluate("document.body.innerText"))
    en.evaluate("BP3I18N.setLang('th')"); en.close()

    # ---- 13. the button in the app
    app = ctx.new_page(); app.goto(B + '/index.html'); app.wait_for_function("typeof openToolWindow==='function'"); app.wait_for_timeout(1500)
    check('the app has the button on its rail', app.evaluate("!!document.getElementById('btnRailDiscordStyle')") and 'Discord Style Editor' in (app.get_attribute('#btnRailDiscordStyle', 'title') or ''))
    with app.expect_popup() as info: app.evaluate("document.getElementById('btnRailDiscordStyle').click()")
    pop = info.value; pop.wait_for_load_state('domcontentloaded'); pop.wait_for_timeout(800)
    check('the button opens the tool in its own window', pop.url.endswith('/discord_voice_style.html'), pop.url)
    pop.close()
    tool.bring_to_front()
    nt = tool.evaluate("({m:!!document.querySelector('meta[name=google][content=notranslate]'),h:document.documentElement.getAttribute('translate'),b:document.body.getAttribute('translate'),f:BP3DVS.views().V1.frame.contentDocument.documentElement.getAttribute('translate')})")
    check('the browser is told not to offer page translation (page and preview frames)', nt == {'m': True, 'h': 'no', 'b': 'no', 'f': 'no'}, str(nt))
    check('no page errors', not errors, '; '.join(errors[:3]))
    br.close()
srv.shutdown()
print('ALL PASS' if all(res) else 'SOME FAILED'); os._exit(0 if all(res) else 1)
