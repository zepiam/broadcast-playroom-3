"""First-time setup (v3.178): after a new user picks the language, a dark green button sits in the middle of the live chat.
It opens four questions (read aloud, voice, platforms, translation) and applies the answers at the end. "ไม่ต้องการ" removes it
for good, existing users never see it. Platform connects are faked: no real channel is contacted.
Screenshots of every page go to the folder in argv[1] when given."""
import io, json, os, sys, tempfile, threading, wave, urllib.parse
from pathlib import Path
sys.dont_write_bytecode = True; sys.stdout.reconfigure(encoding='utf-8', errors='replace')
os.environ['BP3_TEST_ISOLATE'] = '1'
ROOT = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT)); os.chdir(ROOT)
import launch_dev
from http.server import ThreadingHTTPServer
from playwright.sync_api import sync_playwright
from dialog_helper import auto_answer
SHOT = Path(sys.argv[1]) if len(sys.argv) > 1 else None
if SHOT: SHOT.mkdir(parents=True, exist_ok=True)
tmp = Path(tempfile.mkdtemp(prefix='bp3-first-'))
launch_dev.LAYOUT_FILE = str(tmp / 'layout.json'); launch_dev._LAYOUT_CACHE = None
launch_dev.save_layout({'activePageId': 'p', 'pages': [{'id': 'p', 'widgets': []}]})
srv = ThreadingHTTPServer(('127.0.0.1', 0), launch_dev.QuietHandler); threading.Thread(target=srv.serve_forever, daemon=True).start()
B = f'http://127.0.0.1:{srv.server_port}'
res, errors = [], []
def check(name, ok, detail=''):
    res.append(bool(ok)); print(('PASS ' if ok else 'FAIL ') + name + (f'  [{detail}]' if detail else ''), flush=True)
buf = io.BytesIO(); w = wave.open(buf, 'wb'); w.setnchannels(1); w.setsampwidth(2); w.setframerate(8000); w.writeframes(b'\0\0' * 8000 * 2); w.close()
READY = "typeof injectIncomingChat==='function' && document.getElementById('btnRailTutorial') && window.BP3I18N && window.BP3FirstSetup"
def fresh(br, seed=None, size=(1280, 850)):
    ctx = br.new_context(viewport={'width': size[0], 'height': size[1]})
    ctx.set_default_timeout(8000)
    saved = {}; calls = {'saved': saved, 'connect': [], 'tts': [], 'open': [], 'mode': []}
    ctx.route('https://**/*', lambda r: r.abort())
    def connect(r):
        q = urllib.parse.parse_qs(urllib.parse.urlparse(r.request.url).query); calls['connect'].append((q['platform'][0], q['target'][0]))
        r.fulfill(json={'success': True, 'connected': True, 'target': q['target'][0], 'channel_verified': True})
    def tts(r):
        calls['tts'].append(r.request.url.split('/')[-1].split('.')[0])
        r.fulfill(status=200, content_type='audio/wav', body=buf.getvalue()) if not calls.get('broken') else r.fulfill(status=500, body='')
    ctx.route('**/api/*title*', lambda r: r.fulfill(json={'ok': True, 'title': ''})); ctx.route('**/api/*/*title*', lambda r: r.fulfill(json={'ok': True, 'title': ''}))
    # each new user has their own saved settings (the server's file would carry the last user's channels over)
    def settings(r):
        if r.request.method == 'POST': saved.update(r.request.post_data_json)
        r.fulfill(json=saved)
    ctx.route('**/api/platform/settings', settings)
    ctx.route('**/api/connect?**', connect); ctx.route('**/assets/voices/*.mp3', tts)
    ctx.route('**/api/open-external**', lambda r: (calls['open'].append(r.request.post_data_json['url']), r.fulfill(json={'ok': True})))
    ctx.route('**/api/translate/mode', lambda r: (calls['mode'].append(r.request.post_data_json['mode']), r.fulfill(json={'ok': True})))
    if seed: ctx.add_init_script("try{if(!sessionStorage.getItem('s')){sessionStorage.setItem('s','1');%s}}catch(e){}" % ''.join(f"localStorage.setItem('{k}','{v}');" for k, v in seed.items()))
    ctx.on('page', lambda pg: pg.on('pageerror', lambda e: errors.append(str(e)[:200])))
    page = ctx.new_page(); page.goto(B + '/index.html?_v=test'); page.wait_for_function(READY); page.wait_for_timeout(1200)
    return ctx, page, calls
def shot(page, name):
    if SHOT: page.wait_for_timeout(450); page.screenshot(path=str(SHOT / (name + '.png')))
ls = lambda page, k: page.evaluate("k=>localStorage.getItem(k)", k)
q = lambda page: page.locator('#firstSetup .fs-q').inner_text()
bar = lambda page: int(page.locator('.fs-bar').get_attribute('aria-valuenow'))
fits = lambda page: page.evaluate("()=>{const w=document.querySelector('.fs-win').getBoundingClientRect(),b=document.querySelector('.fs-body');return w.top>=0&&w.bottom<=innerHeight&&w.left>=0&&w.right<=innerWidth&&b.scrollWidth<=b.clientWidth+1}")
with sync_playwright() as p:
    br = p.chromium.launch(args=['--autoplay-policy=no-user-gesture-required'])
    ctx, page, calls = fresh(br)
    check('before the language is chosen: no setup button', page.locator('#firstSetupBox').count() == 0)
    shot(page, '1_language')
    page.locator('#bp3LangAsk button[data-lang="th"]').click(); page.wait_for_selector('#firstSetupBox')
    box = page.locator('#firstSetupBox')
    check('after the language: button, note and "ไม่ต้องการ"', [x.strip() for x in box.inner_text().split('\n') if x.strip()] == ['ตั้งค่าครั้งแรก', 'สำหรับผู้ใช้งานใหม่ ที่ยังไม่รู้ว่าจะเริ่มยังไงดี', 'ไม่ต้องการ'], box.inner_text())
    off = page.evaluate("()=>{const a=document.getElementById('chatList').getBoundingClientRect(),b=document.getElementById('firstSetupBox').getBoundingClientRect();return [Math.abs((a.left+a.right-b.left-b.right)/2),Math.abs((a.top+a.bottom-b.top-b.bottom)/2)]}")
    check('it sits in the middle of the live chat, the usual text is hidden', off[0] < 12 and off[1] < 40 and not page.get_by_text('พร้อมรับข้อความแชทสด', exact=True).is_visible(), str(off))
    check('light sweep runs on the button', page.evaluate("getComputedStyle(document.querySelector('.fs-start'),'::after').animationName") == 'fsShine')
    shot(page, '2_start_button')
    page.reload(); page.wait_for_function(READY); page.wait_for_timeout(1000)
    check('still there when the app opens again', page.locator('#firstSetupBox').is_visible())

    page.click('.fs-start'); check('question 1: read aloud', q(page) == 'ต้องการใช้ระบบอ่านออกเสียงข้อความหรือไม่?' and bar(page) == 0 and fits(page)); shot(page, '3_q1_read_aloud')
    page.click('.fs-pick[data-v="1"]'); check('question 2: voice', q(page) == 'อยากให้เสียงไหนอ่านแชท?' and page.locator('.fs-voices .fs-pick').all_inner_texts() == ['ชาย v1', 'ชาย v2', 'ชาย v3', 'ชาย v4', 'หญิง v1', 'หญิง v2', 'หญิง v3'] and bar(page) == 25 and fits(page)); shot(page, '4_q2_voice')
    page.click('.fs-say[data-g="male2"]'); page.wait_for_timeout(500)
    st = page.evaluate("()=>[...document.querySelectorAll('.fs-say')].map(b=>[b.disabled,b.classList.contains('play')])")
    check('sample playing: moving bars on that button, both locked', st == [[True, i == 1] for i in range(7)] and page.evaluate("getComputedStyle(document.querySelector('.fs-say.play .fs-eq b')).animationName") == 'fsEq', str(st))
    page.evaluate("document.querySelectorAll('.fs-say').forEach(b=>b.click())")
    check('  pressing again does not start a second one', calls['tts'] == ['male2'], str(calls['tts'])); shot(page, '5_q2_voice_playing')
    page.wait_for_function("[...document.querySelectorAll('.fs-say')].every(b=>!b.disabled&&!b.classList.contains('play'))", timeout=8000); check('  buttons come back when the sample ends', True)
    calls['broken'] = True; page.click('.fs-say[data-g="female"]'); page.wait_for_function("document.querySelector('.fs-err').textContent.includes('เล่นเสียงตัวอย่างไม่ได้')")
    check('no internet: a message, buttons usable again', page.locator('.fs-say:disabled').count() == 0); calls['broken'] = False
    page.click('.fs-pick[data-v="male4"]'); check('question 3: platforms, 6 icons', q(page) == 'ต้องการถ่ายทอดสดที่แพลตฟอร์มใด' and bar(page) == 50 and page.locator('.fs-plat').count() == 6 and page.locator('.fs-next').is_disabled())
    check('  every platform picture loads', page.evaluate("[...document.querySelectorAll('.fs-plat img')].every(i=>i.complete&&i.naturalWidth>0)")); shot(page, '6_q3_platforms')
    page.click('.fs-plat[data-add="twitch"]')
    check('  icon opens a box with help, focus inside, + for the other 5', page.evaluate("document.activeElement.name") == 'bp3-fs-twitch' and 'twitch.tv/' in page.locator('.fs-row-d').inner_text() and page.locator('.fs-add').count() == 5 and page.locator('.fs-next').is_disabled())
    page.keyboard.type('demo_channel'); check('  a name turns Next on', page.locator('.fs-next').is_enabled()); shot(page, '7_q3_one_platform')
    page.click('.fs-add[data-add="kick"]'); check('  + adds a second box, first name kept, Next waits for the new one', page.input_value('.fs-row[data-k="twitch"] input') == 'demo_channel' and page.locator('.fs-next').is_disabled())
    page.keyboard.type('https://kick.com/demo_channel?x=1'); page.click('.fs-add[data-add="youtube"]'); page.keyboard.type('@demo_channel'); shot(page, '8_q3_many_platforms')
    page.click('.fs-add[data-add="soop"]'); page.click('[data-del="soop"]'); check('  ✕ takes one out', page.locator('.fs-row').count() == 3 and page.locator('.fs-next').is_enabled())
    check('  no browser suggestions on the boxes', page.evaluate("[...document.querySelectorAll('.fs-row input')].every(i=>i.autocomplete==='off'&&!i.spellcheck&&i.type==='text')"))
    check('nothing applied before the end', calls['connect'] == [] and ls(page, 'bp3_voice_gender') != 'male4' and ls(page, 'bp3_first_setup') == 'ask')
    page.click('.fs-next'); check('question 4: translation', q(page) == 'อยากให้ระบบแชทแปลภาษาแชทต่างชาติไหม?' and bar(page) == 75 and fits(page)); shot(page, '9_q4_translate')
    page.click('.fs-back'); check('  back keeps the names', page.locator('.fs-row').count() == 3 and page.input_value('.fs-row[data-k="youtube"] input') == '@demo_channel'); page.click('.fs-next')
    calls['mode'].clear(); page.click('.fs-pick[data-v="1"]'); page.wait_for_timeout(1500)
    check('done page: full bar', q(page) == 'ยินดีด้วย!' and bar(page) == 100 and 'คุณตั้งค่าเบื้องต้นสำเร็จแล้ว' in page.locator('.fs-done').inner_text() and fits(page)); shot(page, '10_done')
    check('applied: reading on, the picked male voice, translation on', page.evaluate("window._masterTtsEnabled") is True and ls(page, 'bp3_voice_gender') == 'male4' and calls['mode'][-1:] == ['translate'], str(calls['mode']))
    check('applied: the 3 channels are connected, KICK name taken from the link', calls['connect'] == [('twitch', 'demo_channel'), ('kick', 'demo_channel'), ('youtube', '@demo_channel')], str(calls['connect']))
    cards = lambda: page.evaluate("()=>['twitch','youtube','kick','tiktok','mylive','soop'].filter(k=>document.getElementById('card-'+k).getClientRects().length)")
    check('home page: only the 3 filled-in platforms are left', cards() == ['twitch', 'youtube', 'kick'] and page.locator('#platCounter').inner_text().endswith('/3'), str(cards()))
    check('saved: the other 3 hidden, auto-connect on for the filled-in ones only', sorted(calls['saved'].get('hidden_platforms', [])) == ['mylive', 'soop', 'tiktok'] and [k for k in ('twitch', 'youtube', 'kick', 'tiktok', 'mylive', 'soop') if calls['saved'].get('auto_connect_' + k)] == ['twitch', 'youtube', 'kick'], str(calls['saved']))
    col = page.evaluate("getComputedStyle(document.querySelector('.fs-dc')).color"); page.click('.fs-dc'); page.wait_for_timeout(300)
    check('the Discord link says only Discord, is green and opens the invite', page.locator('.fs-dc').inner_text() == 'Discord' and calls['open'] == ['https://discord.com/invite/nj4KNs6b92'] and col == 'rgb(74, 222, 128)', f"{calls['open']} {col}")
    page.click('.fs-end'); check('closing: the normal live chat is back', page.locator('#firstSetup').count() == 0 and page.locator('#firstSetupBox').count() == 0 and page.get_by_text('พร้อมรับข้อความแชทสด', exact=True).is_visible()); shot(page, '11_after')
    check('top bar: TTS Status and the new voice name', page.locator('.server-status-label').inner_text().strip() == 'TTS Status :' and page.locator('#tbGenderLabel').inner_text().strip() == 'เสียงผู้ชาย')
    page.set_viewport_size({'width': 1920, 'height': 1000}); page.wait_for_timeout(400)
    check('wide window: TTS Status OK and the voice name are on the bar', page.locator('#topbarServerStatus').inner_text().split() == ['TTS', 'Status', ':', 'OK'] and page.locator('#tbGenderLabel').is_visible(), page.locator('#topbarServerStatus').inner_text())
    if SHOT: page.screenshot(path=str(SHOT / '12_topbar.png'), clip={'x': 0, 'y': 0, 'width': 1200, 'height': 80})
    calls['connect'].clear(); page.reload(); page.wait_for_function(READY); page.wait_for_timeout(2500); check('finished: never shown again', page.locator('#firstSetupBox').count() == 0)
    check('next start: the 3 platforms connect by themselves, the others stay hidden', sorted(calls['connect']) == [('kick', 'demo_channel'), ('twitch', 'demo_channel'), ('youtube', '@demo_channel')] and cards() == ['twitch', 'youtube', 'kick'], f"{calls['connect']} {cards()}")
    with page.expect_popup() as pop: page.locator('#btnRailSettings').click()
    st = pop.value; st.wait_for_load_state(); st.evaluate("switchSettingsSection('platforms')"); st.wait_for_timeout(800)
    check('  Settings: auto-connect ticked for those 3; a hidden one can be brought back', st.evaluate("['cfgTwitchAuto','cfgYtAuto','cfgKickAuto','cfgTtAuto','cfgMlAuto','cfgSpAuto'].map(i=>document.getElementById(i).checked)") == [True, True, True, False, False, False])
    st.click('#pill-plat-tiktok'); page.wait_for_timeout(900); check('  TikTok is back on the home page', cards() == ['twitch', 'youtube', 'kick', 'tiktok'], str(cards())); ctx.close()

    ctx, page, calls = fresh(br); page.locator('#bp3LangAsk button[data-lang="th"]').click(); page.click('.fs-start')
    page.click('.fs-pick[data-v="0"]'); check('no reading: the voice question is skipped, platforms are asked', q(page) == 'ต้องการถ่ายทอดสดที่แพลตฟอร์มใด' and bar(page) == 50)
    page.click('.fs-back'); check('  back goes to question 1', bar(page) == 0); page.keyboard.press('Escape'); page.wait_for_timeout(300)
    check('Esc closes only the setup, the button stays', page.locator('#firstSetup').count() == 0 and page.locator('#firstSetupBox').is_visible() and not page.locator('#modal-confirm-exit').is_visible())
    page.click('.fs-start'); page.click('.fs-pick[data-v="0"]'); page.click('.fs-plat[data-add="twitch"]'); page.keyboard.type('demo_channel'); page.click('.fs-next'); calls['mode'].clear(); page.click('.fs-pick[data-v="0"]'); page.wait_for_timeout(800)
    check('applied: reading off, no translation, the channel is connected', page.evaluate("window._masterTtsEnabled") is False and calls['mode'][-1:] == ['multilang'] and calls['connect'] == [('twitch', 'demo_channel')], str(calls['connect'])); ctx.close()

    ctx, page, calls = fresh(br); page.locator('#bp3LangAsk button[data-lang="th"]').click(); page.click('.fs-no')
    gone = page.locator('#firstSetupBox').count() == 0 and page.get_by_text('พร้อมรับข้อความแชทสด', exact=True).is_visible()
    page.reload(); page.wait_for_function(READY); page.wait_for_timeout(1000); check('"ไม่ต้องการ": gone at once and for good', gone and page.locator('#firstSetupBox').count() == 0); ctx.close()

    # the user ignores the button and fills in a platform alone: the button goes away by itself, for good
    ctx, page, calls = fresh(br); page.locator('#bp3LangAsk button[data-lang="th"]').click(); page.wait_for_timeout(2500)
    check('square corners on the button; it stays while nothing is filled in', page.evaluate("getComputedStyle(document.querySelector('.fs-start')).borderRadius") == '0px'); shot(page, '2_start_button')
    with page.expect_popup() as pop: page.locator('#btnRailSettings').click()
    st = pop.value; st.wait_for_load_state(); st.evaluate("switchSettingsSection('platforms')"); page.wait_for_timeout(1500)
    check('  opening Settings alone does not hide it', page.locator('#firstSetupBox').is_visible())
    st.locator('#cfgKickChannel').fill('demo_channel'); page.wait_for_timeout(1500)
    check('a channel typed in Settings hides it', page.locator('#firstSetupBox').count() == 0 and ls(page, 'bp3_first_setup') is None and page.get_by_text('พร้อมรับข้อความแชทสด', exact=True).is_visible())
    st.locator('#cfgKickChannel').fill(''); page.wait_for_timeout(1300); page.reload(); page.wait_for_function(READY); page.wait_for_timeout(1300)
    check('  it does not come back, even when the name is cleared', page.locator('#firstSetupBox').count() == 0); ctx.close()
    ctx, page, calls = fresh(br); page.locator('#bp3LangAsk button[data-lang="th"]').click(); page.wait_for_selector('#firstSetupBox')
    auto_answer(page, lambda m, k: 'demo_channel'); page.click('#btn-plat-twitch'); page.wait_for_timeout(1500)
    check('connecting from a platform card hides it too', calls['connect'] == [('twitch', 'demo_channel')] and page.locator('#firstSetupBox').count() == 0, str(calls['connect'])); ctx.close()

    ctx, page, calls = fresh(br, {'bp3_custom_nicknames': '{}'}); check('existing user: no button', page.locator('#firstSetupBox').count() == 0); ctx.close()

    ctx, page, calls = fresh(br, size=(900, 600)); page.locator('#bp3LangAsk button[data-lang="en"]').click(); page.wait_for_timeout(1500); th = []
    def look(): page.wait_for_timeout(250); th.append(page.evaluate("()=>{const e=document.getElementById('firstSetup')||document.getElementById('firstSetupBox');return e.innerText+[...e.querySelectorAll('[title],[placeholder]')].map(x=>(x.title||'')+(x.placeholder||'')).join(' ')}"))
    look(); shot(page, 'en_1_start'); page.click('.fs-start'); look(); page.click('.fs-pick[data-v="1"]'); look(); page.click('.fs-pick[data-v="female"]'); look()
    for k in ('twitch', 'youtube', 'kick', 'tiktok', 'mylive', 'soop'): page.click(f'[data-add="{k}"]'); page.keyboard.type('x')
    look(); check('small window, 6 platforms: scrolls inside, Next stays visible', fits(page) and page.evaluate("document.querySelector('.fs-next').getBoundingClientRect().bottom<=innerHeight")); shot(page, 'en_2_platforms')
    page.click('.fs-next'); look(); page.click('.fs-pick[data-v="1"]'); look(); shot(page, 'en_3_done')
    import re; bad = [re.findall(r'[ก-๙]+', t) for t in th]; check('English: no Thai left on any page', not any(bad), str(bad)); ctx.close()
    check('no page errors', not errors, str(errors[:3])); br.close()
srv.shutdown()
print('ALL PASS' if all(res) else 'SOME FAILED', len(res)); sys.exit(0 if all(res) else 1)
