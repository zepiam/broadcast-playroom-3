"""Viewers pick their own picture in Character Chat: settings in the widget, chat commands, OBS page, viewer window.
usage: python tests/verify_chat_characters.py [picture folder] (after npm run build)"""
import base64, io, os, sys, tempfile, threading
from http.server import ThreadingHTTPServer
from pathlib import Path
sys.dont_write_bytecode = True; sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT)); os.chdir(ROOT)
tmp = Path(tempfile.mkdtemp(prefix='bp3-char-')); os.environ.update(BP3_TEST_ISOLATE='1', BP3_DATA_DIR=str(tmp), BP3_EDITION='lite')
SHOTS = Path(sys.argv[1]) if len(sys.argv) > 1 else None
from PIL import Image, ImageDraw
from playwright.sync_api import sync_playwright
import launch_dev as L, playroom_media
playroom_media.playroom_media.root = tmp / 'uploads'
L.LAYOUT_FILE = str(tmp / 'layout.json'); L._LAYOUT_CACHE = None
L.save_layout({'activePageId': 'one', 'pages': [{'id': 'one', 'widgets': [{'id': 'cc', 'type': 'chat', 'chatMode': 'character', 'width': 1200, 'height': 500, 'x': 100, 'y': 100, 'character_hide_after': 60}]}]})
srv = ThreadingHTTPServer(('127.0.0.1', 0), L.QuietHandler); threading.Thread(target=srv.serve_forever, daemon=True).start(); B = f'http://127.0.0.1:{srv.server_port}'
res, errs = [], []
def check(n, ok, d=''): res.append(bool(ok)); print(('PASS ' if ok else 'FAIL ') + n + (f'  [{d}]' if d != '' and not ok else ''), flush=True)
def figure(name, color):
    im = Image.new('RGBA', (240, 400)); d = ImageDraw.Draw(im); d.ellipse((60, 10, 180, 130), fill='#ffe0c4'); d.rounded_rectangle((50, 130, 190, 300), 30, fill=color); d.rectangle((75, 300, 110, 390), fill='#333'); d.rectangle((130, 300, 165, 390), fill='#333')
    out = io.BytesIO(); im.save(out, 'PNG'); return {'name': name, 'mimeType': 'image/png', 'buffer': out.getvalue()}
RECORD = """async type=>{if(!MediaRecorder.isTypeSupported(type))return '';const c=document.createElement('canvas');c.width=200;c.height=300;const x=c.getContext('2d'),r=new MediaRecorder(c.captureStream(25),{mimeType:type}),d=[];r.ondataavailable=e=>d.push(e.data);
 const end=new Promise(k=>r.onstop=k);r.start();for(let i=0;i<25;i++){x.clearRect(0,0,200,300);x.fillStyle='#e0b030';x.fillRect(50+i,40,80,240);await new Promise(k=>setTimeout(k,40))}r.stop();await end;const b=new Uint8Array(await new Blob(d).arrayBuffer());let s='';b.forEach(v=>s+=String.fromCharCode(v));return btoa(s)}"""
JOBS = ['knight', 'black-mage', 'whitemage', 'ranger', 'thief', 'summoner']
JOB = '.chr-card:not(.chr-default):not(.chr-add)'; NOVICE = ['/assets/jobs/novice.webp', '/assets/jobs/novice2.webp']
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
    names = "[...document.querySelectorAll('.chr-name')].map(x=>x.value)"
    check('the six jobs are there from the start, under their file names', st.evaluate(names) == JOBS, st.evaluate(names))
    check('their pictures load', until(st, "[...document.querySelectorAll('.chr-pic img,.chr-pic video')].every(i=>i.naturalWidth>0||i.readyState>1)"))
    if SHOTS: card.screenshot(path=str(SHOTS / 'jobs1.png'))
    pg.bring_to_front(); say('J', '{jobchange:knight}'); check('{jobchange:knight} works at once, nothing set up', shown('J') == '/assets/jobs/knight.webm', shown('J'))
    check('  and it moves on the stream', until(obs, "(()=>{const v=document.getElementById('legacyChat_cc').contentDocument.querySelector('video.char-img');return v&&!v.paused&&v.currentTime>.3})()"))
    say('J', '{jobchange: Black Mage }'); check('the name may be typed loosely', shown('J') == '/assets/jobs/black-mage.webm', shown('J')); say('J', '{jobchange:reset}'); own = shown('J'); check('{jobchange:reset}: back to a default picture', own in NOVICE, own); say('J', '{jobchange:thief}'); say('J', '{jobchange:reset}'); check('and it is the same one again', shown('J') == own)
    if SHOTS:
        for k in JOBS: say('v_' + k, '{jobchange:%s}' % k)
        obs.wait_for_timeout(900); obs.screenshot(path=str(SHOTS / 'jobs_obs.png'))
    for n in range(6): card.locator(JOB).first.locator('.chr-x').click(); (st.get_by_role('button', name='ตกลง').last.click() if SHOTS or n < 0 else None); st.wait_for_timeout(120)
    check('all jobs can be deleted, and brought back', card.locator(JOB).count() == 0 and card.locator('.chr-restore').is_visible())
    card.locator('.chr-restore').click(); check('jobs are back', until(st, "document.querySelectorAll('.chr-name').length===6") and card.locator('.chr-restore').count() == 0)
    for n in range(6): card.locator(JOB).first.locator('.chr-x').click(); st.wait_for_timeout(120)
    say('Early', 'hello'); early = shown('Early'); check('no job: one of the two novices', early in NOVICE, early)
    for n in range(30): say(f'N{n}', 'hi')
    got = pg.evaluate("[...Array(30).keys()].map(n=>BP3ChatCharacters.defaultOf('N'+n,'twitch').url)"); check('random: both novices are handed out', set(got) == set(NOVICE), got)
    for n in range(30): say(f'N{n}', 'hi again')
    check('everybody keeps the same one', got == pg.evaluate("[...Array(30).keys()].map(n=>BP3ChatCharacters.defaultOf('N'+n,'twitch').url)"))
    pg.wait_for_timeout(1300); check('and it is saved for next time', len(pg.evaluate("JSON.parse(localStorage.getItem('bp3_chat_character_given_v1'))")) >= 31)
    if SHOTS: st.wait_for_timeout(300); card.screenshot(path=str(SHOTS / 'chr0.png'))
    with st.expect_file_chooser() as fc: card.locator('.chr-add:not(.chr-add-default)').click()
    check('several pictures at once', fc.value.is_multiple()); fc.value.set_files([figure('knight.png', '#5865f2'), figure('cute_mage.png', '#c03fa0'), figure('แมวส้ม.png', '#e08a1e')])
    check('names come from the files', until(st, "document.querySelectorAll('.chr-name').length===3") and st.evaluate(names) == ['knight', 'cute-mage', 'แมวส้ม'], st.evaluate(names))
    url = {e['name']: e['url'] for e in st.evaluate('BP3ChatCharacters.entries()')}
    box = card.locator('.chr-name').nth(1); box.fill('mage'); card.locator('.chr-code').nth(0).click()
    check('new name saved although a button was pressed right after, and the button works', until(st, "document.querySelector('.chr-note')?.textContent==='คัดลอกแล้ว'") and st.evaluate(names)[1] == 'mage', st.evaluate(names)); url['mage'] = url.pop('cute-mage')
    for bad, word in (('KNIGHT', 'มีชื่อนี้แล้ว'), ('Reset', 'reset ไม่ได้'), ('  ', 'ต้องมีชื่อ')):
        box = card.locator('.chr-name').nth(1); box.fill(bad); box.press('Enter'); check(f'name "{bad}" is refused and says why', until(st, "w=>document.querySelector('.chr-note.bad')?.textContent.includes(w)", word) and st.evaluate(names)[1] == 'mage')
    check('the text for viewers lists the commands', all(x in card.locator('.chr-tell p').inner_text() for x in ('{jobchange:knight}', 'mage', 'แมวส้ม', '{jobchange:reset}')))
    until(pg, 'BP3ChatCharacters.entries()[1]?.name==="mage"')
    pg.evaluate('window.__said=[];window.playChatMessageSpeech=(n,t)=>window.__said.push(t);_masterTtsEnabled=true;0')
    say('Ann', '!char Knight'); check('!char name: the picture is there on the same message, any letter case', shown('Ann') == url['knight'], shown('Ann'))
    say('Ann', 'hi all'); check('it stays for the next messages', shown('Ann') == url['knight'])
    say('Ann', '!char แมวส้ม'); check('picked again while on screen: the picture changes, still one figure', shown('Ann') == url['แมวส้ม'] and frame.locator('.char-slot').filter(has_text='Ann').count() == 1)
    say('Bob', '{jobchange:mage}', 'YouTube'); check('the old command works too', shown('Bob') == url['mage'])
    say('Ann', '!char dragon'); check('an unknown name changes nothing', shown('Ann') == url['แมวส้ม'])
    check('same name on another platform is another viewer', pg.evaluate("[BP3ChatCharacters.pickOf('ann','twitch')?.name,BP3ChatCharacters.pickOf('ann','kick')]") == ['แมวส้ม', None])
    check('commands are not read aloud, normal messages are', pg.evaluate('__said') == ['hi all'], pg.evaluate('__said'))
    say('Cat', '!character'); say('Old', '!char knight', _bp3Backlog=True); say('Demo', '!char knight', demo=True)
    check('look-alikes, old messages after a restart and test messages save nothing', pg.evaluate("['Cat','Old','Demo'].map(u=>BP3ChatCharacters.pickOf(u,'twitch'))") == [None] * 3)
    check('test messages show the added characters', shown('Demo') in url.values())
    check('the settings count follows', until(st, "document.querySelector('.chr-count b')?.textContent==='2'"))
    with st.expect_file_chooser() as fc: card.locator('.chr-add-default').click()
    fc.value.set_files(figure('d.png', '#23a55a')); until(pg, "BP3ChatCharacters.defaults().length===3"); check('three default pictures at most', until(st, "document.querySelectorAll('.chr-default').length===3") and card.locator('.chr-add-default').count() == 0)
    for n in range(2): card.locator('.chr-default .chr-x').first.click(); st.wait_for_timeout(250)
    check('the last default picture cannot be deleted', card.locator('.chr-default').count() == 1 and card.locator('.chr-default .chr-x').count() == 0)
    until(pg, "BP3ChatCharacters.defaults().length===1"); say('New', 'hey'); base = pg.evaluate('BP3ChatCharacters.defaults()[0].url')
    check('own default picture for viewers without a pick', base and shown('New') == base)
    say('Ann', '!char reset'); check('!char reset: back to the default picture', shown('Ann') == base); say('Ann', '!char knight')
    if SHOTS:
        st.evaluate("document.activeElement.blur()"); st.wait_for_timeout(400); card.screenshot(path=str(SHOTS / 'chr1.png')); card.locator('.chr-tell').scroll_into_view_if_needed(); st.screenshot(path=str(SHOTS / 'chr_tell.png')); st.screenshot(path=str(SHOTS / 'chr_studio.png')); obs.bring_to_front(); obs.wait_for_timeout(500); obs.screenshot(path=str(SHOTS / 'chr_obs.png'))
    with pg.expect_popup() as pop: pg.evaluate("openAuthorModal('New','Twitch','','',false)")
    who = pop.value; who.wait_for_load_state(); who.wait_for_timeout(700)
    check('viewer window: the character can be chosen there', who.locator('#profCharacterRow').is_visible() and who.locator('#profCharacter option').count() == 4)
    if SHOTS: who.screenshot(path=str(SHOTS / 'chr_user.png'))
    who.select_option('#profCharacter', label='mage'); until(pg, "BP3ChatCharacters.pickOf('New','twitch')?.name==='mage'"); say('New', 'yo'); check('chosen by the streamer: shown in chat', shown('New') == url['mage']); who.close()
    pg.reload(); pg.wait_for_timeout(1000); say('Bob', 'back', 'YouTube'); check('remembered after a restart', shown('Bob') == url['mage'])
    st, card = studio()   # reloading the main window closes its tool windows
    card.locator(JOB).nth(1).locator('.chr-x').click(); st.get_by_role('button', name='ตกลง').last.click()
    check('delete a character that is in use: asks first, viewers go back to the default', until(pg, 'BP3ChatCharacters.entries().length===2') and pg.evaluate("BP3ChatCharacters.pickOf('Bob','youtube')") is None)
    clips = [('dance.webm', 'video/webm;codecs=vp9'), ('walk.mp4', 'video/mp4')]
    for name, kind in clips:
        data = base64.b64decode(pg.evaluate(RECORD, kind))
        if not data: print('SKIP', name, 'this browser cannot record it'); continue
        with st.expect_file_chooser() as fc: card.locator('.chr-add:not(.chr-add-default)').click()
        fc.value.set_files({'name': name, 'mimeType': kind.split(';')[0], 'buffer': data}); stem = name.split('.')[0]
        until(pg, 'n=>BP3ChatCharacters.entries().some(e=>e.name===n)', stem); say('V' + stem, '{jobchange:%s}' % stem); shown('V' + stem); obs.wait_for_timeout(900)
        got = frame.locator('#chat').evaluate("(c,u)=>{const v=[...c.querySelectorAll('.char-slot')].filter(x=>x._message?.username===u).pop()?.querySelector('.char-img');return [v?.tagName,v?.muted,v?.loop,!v?.paused&&v?.currentTime>0,Math.round(v?.getBoundingClientRect().height||0)]}", 'V' + stem)
        check(f'{name[-4:]} clip as a character: plays, silent, over and over', got[:4] == ['VIDEO', True, True, True], got)
        if stem == 'dance':
            say('Vdance', '{jobchange:knight}'); check('from a clip to a picture while on screen', shown('Vdance') == url['knight'] and frame.locator('.char-slot video').count() == 0)
    st.evaluate("(()=>{const r=document.getElementById('chrSize');r.value=200;r.dispatchEvent(new Event('input'));r.dispatchEvent(new Event('change'))})()"); obs.wait_for_timeout(2500); say('Tall', 'hi'); shown('Tall'); obs.wait_for_timeout(500)
    tall = frame.locator('#chat').evaluate("c=>Math.round([...c.querySelectorAll('.char-slot')].filter(x=>x._message?.username==='Tall').pop().querySelector('.char-img').offsetHeight)"); check('height slider: 200 px on the OBS page', tall == 200, tall)
    made = st.evaluate("(()=>{document.querySelector('[data-chat-mode=character]').click();return 1})()"); st.wait_for_timeout(900)
    new = [w for w in L.get_layout()['pages'][0]['widgets'] if w.get('chatMode') == 'character' and w['id'] != 'cc']; check('a new Character Chat widget starts at 200 px (or the menu points to the one that is there)', not new or new[0].get('character_size') == 200, new and new[0].get('character_size'))
    # desktop game overlay page: the same pick
    game = ctx.new_page(); game.goto(B + '/legacy_game_chat.html'); game.wait_for_timeout(700)
    got = game.evaluate("""u=>{config.character_mode=true;BP3LegacyChatReceive({event:'CHAT_MESSAGE',payload:{id:1,username:'G',text:'hi',character_image:u}});const a=new URL(charSlots.at(-1).el.querySelector('.char-img').src).pathname;
      BP3LegacyChatReceive({event:'CHAT_MESSAGE',payload:{id:2,username:'H',text:'hi',character_image:'https://x.test/a.png'}});const b=new URL(charSlots.at(-1).el.querySelector('.char-img').src).pathname;const N={character_default_image:'/assets/jobs/novice2.webp',character_default_head:.63};BP3LegacyChatReceive({event:'CHAT_MESSAGE',payload:{id:3,username:'I',text:'hi',...N}});const c=new URL(charSlots.at(-1).el.querySelector('.char-img').src).pathname;config.game_character_image_url='/playroom-media/'+'a'.repeat(64)+'.png';BP3LegacyChatReceive({event:'CHAT_MESSAGE',payload:{id:4,username:'K',text:'hi',...N}});return [a,b,c,charPicture(N,'')]}""", url['knight'])
    check('game overlay uses the pick; addresses from elsewhere are refused', got[0] == url['knight'] and got[1] == '/character/default', got); check('game overlay: default picture, but its own picture comes first', got[2] == NOVICE[1] and got[3].startswith('/playroom-media/aaa'), got); game.close()
    st.evaluate("localStorage.setItem('bp3_lang','en')"); st.reload(); st.wait_for_load_state(); st.wait_for_timeout(800); st.locator('.composer-layer-item[data-id="cc"] .btn-layer-setting').click(); card.wait_for(); st.wait_for_timeout(400)
    text = card.inner_text().replace('แมวส้ม', ''); check('English: no Thai left', not any('\u0e00' <= c <= '\u0e7f' for c in text), [x for x in text.splitlines() if any('\u0e00' <= c <= '\u0e7f' for c in x)])
    if SHOTS: card.screenshot(path=str(SHOTS / 'chr_en.png'))
    check('no page errors', not errs, errs[:3]); b.close()
srv.shutdown(); print('ALL PASS' if all(res) else 'SOME FAILED', len(res)); os._exit(0 if all(res) else 1)
