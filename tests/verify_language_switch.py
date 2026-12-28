"""Thai / English switch: first launch asks (new users only), ไทย / English in Settings (theme page) switches at once
and back to the exact Thai, tool windows follow, viewers' chat text is never translated, Thai mode loads nothing."""
import os, sys, tempfile, threading, time
from pathlib import Path
sys.dont_write_bytecode = True; sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT)); os.chdir(ROOT)
import launch_dev   # started from tests/: viewer list and settings go to a temp folder
from chat_twitch import ChatMessage
from http.server import ThreadingHTTPServer
from playwright.sync_api import sync_playwright
tmp = Path(tempfile.mkdtemp(prefix='bp3-lang-'))
launch_dev.LAYOUT_FILE = str(tmp / 'layout.json'); launch_dev._LAYOUT_CACHE = None
launch_dev.save_layout({'activePageId': 'p', 'pages': [{'id': 'p', 'widgets': []}]})
cb = launch_dev.chat_bridge
try: cb.set_translate_mode('off')
except Exception: pass
srv = ThreadingHTTPServer(('127.0.0.1', 0), launch_dev.QuietHandler); threading.Thread(target=srv.serve_forever, daemon=True).start()
B = f'http://127.0.0.1:{srv.server_port}'
res, errors = [], []
def check(name, ok, detail=''):
    res.append(bool(ok)); print(('PASS ' if ok else 'FAIL ') + name + (f'  [{detail}]' if detail else ''), flush=True)
READY = "typeof injectIncomingChat==='function' && document.querySelector('#appLang button[aria-pressed=true]')"
PRESSED = "document.querySelector('#appLang [aria-pressed=true]').dataset.lang"
def press(page, lang): page.evaluate("l=>document.querySelector(`#appLang [data-lang=${l}]`).click()", lang)   # the button itself is tried by hand in the Settings window below
def flip(page): press(page, 'th' if page.evaluate('BP3I18N.lang') == 'en' else 'en')
def fresh(br, seed=None):
    ctx = br.new_context(viewport={'width': 1280, 'height': 850}); ctx.route('https://**/*', lambda r: r.abort())
    if seed:
        ctx.add_init_script("try{if(!sessionStorage.getItem('s')){sessionStorage.setItem('s','1');%s}}catch(e){}" % ''.join(f"localStorage.setItem('{k}','{v}');" for k, v in seed.items()))
    ctx.on('page', lambda pg: pg.on('pageerror', lambda e: errors.append(str(e)[:200])))
    page = ctx.new_page(); page.goto(B + '/index.html?_v=test'); page.wait_for_function(READY); page.wait_for_timeout(1500)   # the app opens its window with a _v tag
    return ctx, page
with sync_playwright() as p:
    br = p.chromium.launch()
    # 1) brand-new user: asked once, Thai is the default choice
    ctx, page = fresh(br)
    check('new user: language question shown', page.locator('#bp3LangAsk').is_visible())
    check('  Thai button has focus (default)', page.evaluate("document.activeElement?.dataset?.lang") == 'th')
    page.locator('#bp3LangAsk button[data-lang="en"]').click(); page.wait_for_timeout(1500)
    check('choosing English switches the app', page.evaluate("BP3I18N.lang") == 'en' and page.evaluate(PRESSED) == 'en')
    check('  Settings gear tooltip is English', page.get_attribute('#btnRailSettings', 'title') == 'Main settings', page.get_attribute('#btnRailSettings', 'title'))
    page.reload(); page.wait_for_function(READY); page.wait_for_timeout(1500)
    check('not asked again after reopening; stays English', page.locator('#bp3LangAsk').count() == 0 and page.evaluate("BP3I18N.lang") == 'en')
    ctx.close()
    # a page opened without the app's _v tag (other tools, tests) is never covered by the question
    ctx2 = br.new_context(); pg2 = ctx2.new_page(); pg2.goto(B + '/index.html'); pg2.wait_for_function(READY); pg2.wait_for_timeout(1200)
    check('page not opened by the app: no question', pg2.locator('#bp3LangAsk').count() == 0); ctx2.close()
    # closing the app before choosing: asked again next time
    ctx, page = fresh(br)
    page.reload(); page.wait_for_function(READY); page.wait_for_timeout(1200)
    check('new user who did not choose yet is asked again', page.locator('#bp3LangAsk').is_visible())
    ctx.close()
    # 2) existing user: never asked, Thai
    ctx, page = fresh(br, {'bp3_custom_nicknames': '{}'})
    check('existing user: not asked, Thai', page.locator('#bp3LangAsk').count() == 0 and page.evaluate("BP3I18N.lang") == 'th' and page.evaluate(PRESSED) == 'th')
    check('no language button in the left bar any more', page.locator('#btnRailLang').count() == 0 and [page.evaluate("e=>document.getElementById(e).getBoundingClientRect().top", x) for x in ('btnRailTutorial', 'btnRailSettings')] == sorted(page.evaluate("e=>document.getElementById(e).getBoundingClientRect().top", x) for x in ('btnRailTutorial', 'btnRailSettings')))
    check('Thai mode loads no dictionary', page.evaluate("typeof window.BP3_I18N_EN") == 'undefined')
    page.wait_for_function("!document.body.innerText.includes('โหลด...')", timeout=60000)   # the voice model may still be loading; its status text would change in between
    try: page.wait_for_selector(".plat-section-actions .tu-hint", timeout=15000)   # the ? button comes with the Tutorial, about 6 s after the start
    except Exception: pass   # no internet: it never comes, before or after
    before = page.evaluate("document.body.innerText")
    t0 = time.time(); press(page, 'en'); page.wait_for_function("BP3I18N.lang==='en'"); page.wait_for_timeout(300)
    check('toggle to English', page.get_attribute('#btnRailSettings', 'title') == 'Main settings', f'{time.time() - t0:.2f}s')
    took = page.evaluate("()=>{const t=performance.now();BP3I18N.setLang('th');BP3I18N.setLang('en');return 0}")
    page.wait_for_timeout(300)
    t1 = page.evaluate("()=>{const t=performance.now();BP3I18N.apply();return performance.now()-t}")
    check('re-applying English on the whole app is quick', t1 < 400, f'{t1:.0f} ms')
    flip(page); page.wait_for_function("BP3I18N.lang==='th'"); page.wait_for_timeout(300)
    after = page.evaluate("document.body.innerText")
    check('back to Thai restores the exact Thai text', before == after, '' if before == after else f'{len(before)} vs {len(after)} chars')
    # 3) chat in English mode: viewers' words untouched, app labels translated
    flip(page); page.wait_for_function("BP3I18N.lang==='en'")
    page.evaluate("window._masterTtsEnabled=true")
    cb._on_message('twitch', ChatMessage(platform='twitch', author='ผู้ชมไทย', text='บล็อก', extra={'source_id': 'lang-1'}))
    page.wait_for_function("[...document.querySelectorAll('#chatList .chat-row')].some(r=>r.dataset.username==='ผู้ชมไทย')", timeout=6000); page.wait_for_timeout(400)
    row = page.evaluate("(()=>{const r=[...document.querySelectorAll('#chatList .chat-row')].find(r=>r.dataset.username==='ผู้ชมไทย');return {name:r.querySelector('.chat-username').textContent,body:r.querySelector('.chat-body-msg').textContent,btn:r.querySelector('.btn-block').textContent.trim()}})()")
    check("viewer's name and message stay as typed", row['name'] == 'ผู้ชมไทย' and row['body'].strip() == 'บล็อก', str(row))
    check('  the row buttons are English', row['btn'] == '🚫 Block', row['btn'])
    want = {'➕ สุ่ม 1 ข้อความ': '➕ 1 random message', '⚡ ปล่อย 1 ข้อความ': '⚡ Fire 1 message', '💬 ส่งบอลลูน 1 ข้อความ': '💬 Send 1 bubble', '📈 เพิ่ม +50 คน': '📈 +50 viewers',
            '📉 ลด -30 คน': '📉 -30 viewers', '⏱️ สลับแสดงวินาที': '⏱️ Show/hide seconds', 'Genshin • เสียงใส • ประมาณ 425 MB': 'Genshin • Clear voice • About 425 MB', '⭐ Twitch ซับ / ต่ออายุ': '⭐ Twitch sub / resub', '12 ข้อความ': '12 messages'}
    got = page.evaluate("k=>k.map(x=>BP3I18N.t(x))", list(want)); off = [g for g, w in zip(got, want.values()) if g != w]
    check('labels with an emoji and a number are fully English', not off, str(off))
    # 4) tool windows follow the switch
    with page.expect_popup() as info: page.evaluate("openToolWindow('settings')")
    st = info.value; st.wait_for_load_state('domcontentloaded'); st.wait_for_timeout(2000)
    check('tool window opens in English', 'Stream channels' in st.evaluate("document.body.innerText"))
    check('  and has no language question or button', st.locator('#bp3LangAsk').count() == 0)
    flip(page); st.wait_for_timeout(1200)
    check('switching in the main window switches the open tool window', st.evaluate("BP3I18N.lang") == 'th' and 'ช่องทางสตรีม' in st.evaluate("document.body.innerText"))
    # typed text in a field is never translated
    # the owner's place for it: Settings, theme page, pressed with a real mouse
    st.evaluate("switchSettingsSection('themes')"); st.click('#appLang [data-lang="en"]'); page.wait_for_function("BP3I18N.lang==='en'", timeout=6000)
    check('English pressed in the Settings window switches the main window too', st.evaluate("BP3I18N.lang") == 'en' and st.evaluate(PRESSED) == 'en' and page.evaluate(PRESSED) == 'en')
    check('  its two names stay ไทย and English', st.locator('#appLang button').all_inner_texts() == ['ไทย', 'English'])
    st.wait_for_timeout(1200)
    st.evaluate("()=>{const i=document.querySelector('input[type=text]');if(i){i.value='เชื่อมต่อ';i.dispatchEvent(new Event('input'))}}")
    st.wait_for_timeout(500)
    check('text typed in a field stays as typed', st.evaluate("document.querySelector('input[type=text]')?.value") in ('เชื่อมต่อ', None))
    # 5) the OBS page (its own browser storage) follows the app's language, viewers' chat stays as typed
    flip(page) if page.evaluate("BP3I18N.lang") != 'en' else None
    page.wait_for_timeout(800)
    obs_ctx = br.new_context(); obs_ctx.route('https://**/*', lambda r: r.abort()); obs = obs_ctx.new_page(); obs.on('pageerror', lambda e: errors.append('obs ' + str(e)[:200]))
    obs.goto(B + '/composer.html?p=1'); obs.wait_for_timeout(2500)
    check('OBS page opens in the app language (English)', obs.evaluate("BP3I18N.lang") == 'en')
    flip(page); obs.wait_for_function("BP3I18N.lang==='th'", timeout=6000)
    check('OBS page switches when the app switches', obs.evaluate("BP3I18N.lang") == 'th')
    flip(page); obs.wait_for_function("BP3I18N.lang==='en'", timeout=6000)
    obs.evaluate("()=>{const d=document.createElement('div');d.className='widget-type-chat';d.innerHTML='<span>เห็นด้วย</span>';document.body.append(d);const e=document.createElement('div');e.id='uiLabel';e.innerHTML='<span>เห็นด้วย</span>';document.body.append(e);}")
    obs.wait_for_timeout(400)
    check('OBS chat text stays as typed; app labels switch', obs.evaluate("document.querySelector('.widget-type-chat span').textContent") == 'เห็นด้วย' and obs.evaluate("document.querySelector('#uiLabel span').textContent") == 'Agree')
    check('default alert text in English', obs.evaluate("BP3EventAlert.L('{name} สมัครสมาชิก')") == '{name} subscribed')
    obs_ctx.close()
    ctx.close()
    check('no page errors', not errors, '; '.join(errors[:3]))
    br.close()
srv.shutdown()
print('ALL PASS' if all(res) else 'SOME FAILED'); os._exit(0 if all(res) else 1)
