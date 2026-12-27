"""Speech bubbles of Character Chat: twelve looks; same for all, by character or random; the pointer over the head.
usage: python tests/verify_chat_bubbles.py [picture folder] (after npm run build)"""
import os, sys, tempfile, threading
from http.server import ThreadingHTTPServer
from pathlib import Path
sys.dont_write_bytecode = True; sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT)); os.chdir(ROOT)
tmp = Path(tempfile.mkdtemp(prefix='bp3-char-')); os.environ.update(BP3_TEST_ISOLATE='1', BP3_DATA_DIR=str(tmp), BP3_EDITION='lite')
SHOTS = Path(sys.argv[1]) if len(sys.argv) > 1 else None
from playwright.sync_api import sync_playwright
import launch_dev as L, playroom_media
playroom_media.playroom_media.root = tmp / 'uploads'
L.LAYOUT_FILE = str(tmp / 'layout.json'); L._LAYOUT_CACHE = None
L.save_layout({'activePageId': 'one', 'pages': [{'id': 'one', 'widgets': [{'id': 'cc', 'type': 'chat', 'chatMode': 'character', 'width': 1200, 'height': 500, 'x': 100, 'y': 100, 'character_hide_after': 60}]}]})
srv = ThreadingHTTPServer(('127.0.0.1', 0), L.QuietHandler); threading.Thread(target=srv.serve_forever, daemon=True).start(); B = f'http://127.0.0.1:{srv.server_port}'
res, errs = [], []
def check(n, ok, d=''): res.append(bool(ok)); print(('PASS ' if ok else 'FAIL ') + n + (f'  [{d}]' if d != '' and not ok else ''), flush=True)
with sync_playwright() as p:
    b = p.chromium.launch(channel='msedge'); ctx = b.new_context(viewport={'width': 1500, 'height': 950}, locale='th-TH')
    ctx.on('page', lambda q: q.on('pageerror', lambda e: errs.append(str(e))))
    pg = ctx.new_page(); pg.goto(B + '/index.html'); pg.wait_for_timeout(800)
    obs = ctx.new_page(); obs.goto(B + '/composer.html'); frame = obs.frame_locator('#legacyChat_cc'); frame.locator('#chat').wait_for(state='attached')
    def studio():
        with pg.expect_popup() as pop: pg.locator('#btnRailComposer').click()
        w = pop.value; w.set_default_timeout(8000); w.wait_for_load_state(); w.locator('.composer-layer-item[data-id="cc"] .btn-layer-setting').click(); w.locator('.chr').wait_for(); return w, w.locator('.chr')
    st, card = studio()
    def until(page, js, arg=None, ms=5000):
        try: page.wait_for_function(js, arg=arg, timeout=ms); return True
        except Exception: return False
    def say(user, text, platform='Twitch', **more): pg.evaluate('m=>injectIncomingChat(m)', dict({'username': user, 'platform': platform, 'platform_key': platform.lower(), 'text': text, 'event': 'message'}, **more))
    def shown(user):
        obs.wait_for_timeout(350)
        return frame.locator('#chat').evaluate("(c,u)=>{const s=[...c.querySelectorAll('.char-slot')].filter(x=>x._message?.username===u).pop(),i=s?.querySelector('.char-img');return i?new URL(i.src).pathname:''}", user)
    st.evaluate("(()=>{const r=document.querySelector('.chr-card:not(.chr-default) .chr-head input');r.value=30;r.dispatchEvent(new Event('input'));r.dispatchEvent(new Event('change'))})()"); check('the head marker is saved', until(pg, "[...BP3ChatCharacters.entries()].some(e=>e.head===.3)"))
    # speech bubble: looks, and the pointer over the head
    POINT = """c=>{const s=[...c.querySelectorAll('.char-slot')].filter(x=>x._message?.username==='Look').pop(),i=s.querySelector('.char-img'),b=s.querySelector('.char-bubble'),r=i.getBoundingClientRect(),q=b.getBoundingClientRect(),g=getComputedStyle(b);
      return {off:Math.abs(q.left+parseFloat(b.style.getPropertyValue('--arrow-left'))-(r.left+r.width*Number(i.dataset.head))),look:b.dataset.look,bg:g.backgroundImage,colour:getComputedStyle(b.querySelector('.bubble-text')).color,paper:getComputedStyle(b,'::before').borderImageSource}}"""
    look = lambda: (obs.wait_for_timeout(900), frame.locator('#chat').evaluate(POINT))[1]
    st.locator('.chr-look').first.wait_for()
    LOOKS = {'white': (15, 23, 42), 'retro': (255, 255, 255), 'scroll': (59, 36, 18), 'fantasy': (246, 239, 220), 'novel': (244, 245, 251), 'pocket': (48, 54, 61), 'lcd': (38, 54, 31), 'scifi': (227, 237, 245), 'farm': (75, 47, 23), 'stone': (255, 255, 255), 'manga': (27, 27, 31), 'pastel': (107, 67, 80)}
    check('twelve looks, white first', st.evaluate("[...document.querySelectorAll('.chr-look')].map(b=>b.dataset.bubble+b.getAttribute('aria-pressed'))") == [k + str(k == 'white').lower() for k in LOOKS])
    TAIL = "()=>{const b=[...document.querySelectorAll('.char-bubble')].pop(),g=getComputedStyle(b),a=getComputedStyle(b,'::after');return [g.overflow,parseFloat(a.bottom)<0]}"
    for k, colour in (('retro', 'rgb(255, 255, 255)'), ('scroll', 'rgb(59, 36, 18)'), ('white', 'rgb(15, 23, 42)')):
        st.locator(f'.chr-look[data-bubble={k}]').click(); obs.wait_for_timeout(2500)
        for text in ('hi', 'a long message that goes on and on so that the bubble is wide and has to wrap onto another line'):
            say('Look', text); shown('Look'); got = look(); check(f'{k}: the pointer is over the head', got['look'] == k and got['off'] <= 1.5, got)
        check(f'{k}: own background and readable text', got['colour'] == colour and ('gradient' in got['bg']) == (k == 'retro') and ('scroll.png' in got['paper']) == (k == 'scroll'), got)
    say('Look', 'hello')
    for k in list(LOOKS)[3:]:
        st.locator(f'.chr-look[data-bubble={k}]').click(); obs.wait_for_timeout(1300); got = look()
        check(f'{k}: shown, pointer over the head, readable text', got['look'] == k and got['off'] <= 1.5 and got['colour'] == 'rgb(%d, %d, %d)' % LOOKS[k], got)
        tail = obs.query_selector('#legacyChat_cc').content_frame().evaluate(TAIL); check(f'{k}: the pointer is not cut off', tail == ['visible', True], tail)
    st.locator('.chr-look[data-bubble=scroll]').click(); st.wait_for_timeout(500)
    check('the look is saved', until(st, "document.querySelector('.chr-look.on').dataset.bubble==='scroll'") and [w for w in L.get_layout()['pages'][0]['widgets'] if w['id'] == 'cc'][0].get('character_bubble_style') == 'scroll')
    st.locator('.chr-mode[data-mode=job]').click(); st.wait_for_timeout(500)
    check('by character: a choice under each picture', st.locator('.chr-pick').count() == st.locator('.chr-card:not(.chr-add)').count())
    if SHOTS: card.screenshot(path=str(SHOTS / 'byjob.png'))
    pick = st.locator('.chr-card:not(.chr-default) .chr-pick').first; first = st.locator('.chr-name').first.input_value()
    for want in ('retro', 'white', 'scroll'):
        st.locator('.chr-card:not(.chr-default) .chr-pick').first.select_option(want); obs.wait_for_timeout(2300); say('Look', '{jobchange:%s}' % first); say('Look', 'hello'); got = look()
        check(f'by character: {want}', got['look'] == want and got['off'] <= 1.5 and got['colour'] == {'retro': 'rgb(255, 255, 255)', 'white': 'rgb(15, 23, 42)', 'scroll': 'rgb(59, 36, 18)'}[want], got)
    say('Look', '{jobchange:reset}'); say('Look', 'hello'); check('by character: no pick follows the default card', look()['look'] == 'white')
    st.locator('.chr-mode[data-mode=random]').click(); obs.wait_for_timeout(2500)
    for n in range(24): say(f'R{n}', 'x')
    obs.wait_for_timeout(700); seen = frame.locator('#chat').evaluate("c=>[...c.querySelectorAll('.char-slot')].map(s=>s.querySelector('.char-bubble').dataset.look)"); 
    check('random: more than one look at once', len(set(seen)) > 1, seen)
    say('R23', 'again'); obs.wait_for_timeout(300); last = "c=>[...c.querySelectorAll('.char-slot')].filter(s=>s._message?.username==='R23').pop().querySelector('.char-bubble').dataset.look"; one = frame.locator('#chat').evaluate(last); say('R23', 'and again'); obs.wait_for_timeout(300); check('random: a figure keeps its look while on screen', one == frame.locator('#chat').evaluate(last))
    st.locator('.chr-mode[data-mode=same]').click(); obs.wait_for_timeout(2300); say('Look', 'hi'); check('back to one look for all', look()['look'] == 'scroll')
    if SHOTS: st.locator('.chr-looks').scroll_into_view_if_needed(); st.screenshot(path=str(SHOTS / 'looks.png'))
    # desktop game overlay page: the same looks, by character and all alike
    game = ctx.new_page(); game.goto(B + '/legacy_game_chat.html'); game.wait_for_timeout(700)
    got = game.evaluate("""async()=>{applyConfig({...config,character_mode:true,character_bubble_mode:'job',character_bubble_style:'white'});const out=[];
      for(const [i,l] of ['retro','scroll','nonsense'].entries()){BP3LegacyChatReceive({event:'CHAT_MESSAGE',payload:{id:i+1,username:'G'+i,text:'hello there',character_image:'/assets/jobs/ranger.webm',character_head:.6,character_look:l}});await new Promise(r=>setTimeout(r,900));
       const s=charSlots.at(-1).el,m=s.querySelector('.char-img').getBoundingClientRect(),b=s.querySelector('.char-bubble');out.push([b.dataset.look,Math.abs(b.getBoundingClientRect().left+parseFloat(b.style.getPropertyValue('--arrow-left'))-m.left-m.width*.6)<1.5]);}return out}""")
    check('game overlay: look by character, pointer over the head', got == [['retro', True], ['scroll', True], ['white', True]], got)
    tail = game.evaluate(TAIL); check('game overlay: the pointer is not cut off', tail == ['visible', True], tail)
    import game_chat_settings as G
    allowed = [G.update({}, 'character', 'character_bubble_style', k) for k in LOOKS]; check('game overlay settings accept every look', all(k in str(a) for k, a in zip(LOOKS, allowed)))
    s = G.update(G.update({}, 'character', 'character_bubble_style', 'scroll'), 'character', 'character_bubble_mode', 'random'); s = G.update(s, 'character', 'mode', None); c = G.snapshot(s)['config']
    check('game overlay settings reach its page', (c.get('character_bubble_style'), c.get('character_bubble_mode')) == ('scroll', 'random'), c.get('character_bubble_style'))
    check('no page errors', not errs, errs[:3]); b.close()
srv.shutdown(); print('ALL PASS' if all(res) else 'SOME FAILED', len(res)); os._exit(0 if all(res) else 1)
