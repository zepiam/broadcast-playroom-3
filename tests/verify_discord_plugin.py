"""Discord Style Editor as a built-in plugin (v3.133):
- it is listed under Settings > Plugins, OFF by default, and its button is not on the main page's left icon bar
- switching it on in Settings > Plugins shows the button; the button still opens the tool
- right-click on the button > turn off plugin: the plugin is off and the button disappears; Settings > Plugins agrees
- the button stays hidden after a reload until the plugin is switched on again there
- the cursor example plugin still works alongside it
usage: python tests/verify_discord_plugin.py"""
import json, os, sys, tempfile, threading
from pathlib import Path
sys.dont_write_bytecode = True; sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT)); os.chdir(ROOT)
os.environ['BP3_TEST_ISOLATE'] = '1'
import launch_dev
from plugin_manager import plugin_manager
from http.server import ThreadingHTTPServer
from playwright.sync_api import sync_playwright
tmp = Path(tempfile.mkdtemp(prefix='bp3-dplg-'))
launch_dev.LAYOUT_FILE = str(tmp / 'layout.json'); launch_dev._LAYOUT_CACHE = None
launch_dev.save_layout({'activePageId': 'p', 'pages': [{'id': 'p', 'name': 'p', 'widgets': []}]})
plugin_manager.plugins_dir = tmp / 'plugins'; plugin_manager.plugins_dir.mkdir()  # never the owner's own plugin state
srv = ThreadingHTTPServer(('127.0.0.1', 0), launch_dev.QuietHandler); threading.Thread(target=srv.serve_forever, daemon=True).start()
B = f'http://127.0.0.1:{srv.server_port}'
res, errors = [], []
def check(name, ok, detail=''):
    res.append(bool(ok)); print(('PASS ' if ok else 'FAIL ') + name + (f'  [{detail}]' if detail else ''), flush=True)
PID = 'discord-style-editor'
def state():
    try: return json.loads((plugin_manager.plugins_dir / '_state.json').read_text(encoding='utf-8')).get('plugins', {}).get(PID, {})
    except Exception: return {}

with sync_playwright() as p:
    br = p.chromium.launch(channel='msedge')
    ctx = br.new_context(viewport={'width': 1500, 'height': 950})
    ctx.route('https://**/*', lambda r: r.abort())
    ctx.on('page', lambda pg: pg.on('pageerror', lambda e: errors.append(str(e)[:200])))
    app = ctx.new_page(); app.goto(B + '/index.html'); app.wait_for_function("typeof openToolWindow==='function'"); app.wait_for_timeout(1800)
    vis = lambda: app.evaluate("(()=>{const b=document.getElementById('btnRailDiscordStyle');return !!b && getComputedStyle(b).display!=='none' && b.getBoundingClientRect().width>0})()")
    lst = app.evaluate("fetch('/api/plugins').then(r=>r.json())")
    it = next((x for x in lst['plugins'] if x['id'] == PID), None)
    check('listed as a plugin, off by default, asks for no permissions', it and it['status'] == 'disabled' and not it['enabled'] and it['permissions'] == [] and it.get('builtin') and it['name'] == 'Discord Style Editor', str(it)[:200])
    check('the demo cursor plugin is still listed', any(x['id'] == 'demo-cursor' for x in lst['plugins']))
    check('off: no button on the left icon bar', app.evaluate("!!document.getElementById('btnRailDiscordStyle')") and not vis())
    check('off: the main page gets no tools', app.evaluate("fetch('/api/plugins/ui').then(r=>r.json())").get('tools') == [])

    # switch it on from Settings > Plugins, as a user does
    app.evaluate("openToolWindow('settings','plugins')"); app.wait_for_timeout(1200)
    app.wait_for_selector('#plgList [data-plg-toggle]', state='attached', timeout=8000)
    idx = app.evaluate("(()=>{const c=[...document.querySelectorAll('#plgList .section-card')];return c.findIndex(x=>x.textContent.includes('Discord Style Editor'))})()")
    check('Settings > Plugins shows it with its switch off', idx >= 0 and not app.evaluate(f"document.querySelectorAll('#plgList [data-plg-toggle]')[{idx}].checked"))
    app.evaluate(f"(()=>{{const t=document.querySelectorAll('#plgList [data-plg-toggle]')[{idx}];t.checked=true;t.dispatchEvent(new Event('change',{{bubbles:true}}))}})()"); app.wait_for_timeout(300)
    app.evaluate("document.getElementById('plgYes').click()"); app.wait_for_timeout(1200)
    check('on: saved as on', state().get('enabled') is True, str(state()))
    check('on: the button shows on the left icon bar', vis())
    with app.expect_popup() as info: app.evaluate("document.getElementById('btnRailDiscordStyle').click()")
    pop = info.value; pop.wait_for_load_state('domcontentloaded'); pop.wait_for_timeout(600)
    check('on: the button opens the tool', pop.url.endswith('/discord_voice_style.html') and pop.title() == 'Discord Style Editor', pop.url)
    cm = pop.evaluate("(()=>{const r=[];for(const el of [document.body,document.querySelector('input,textarea,select')||document.body]){const e=new MouseEvent('contextmenu',{bubbles:true,cancelable:true});el.dispatchEvent(e);r.push(e.defaultPrevented)}return r})()")
    check('right-click on the tool shows no browser menu', cm == [True, True], str(cm))
    pop.close()
    app.reload(); app.wait_for_function("typeof openToolWindow==='function'"); app.wait_for_timeout(1800)
    check('on: still shown after a reload', vis())

    # right-click the button > turn off plugin
    app.evaluate("(()=>{const b=document.getElementById('btnRailDiscordStyle');const r=b.getBoundingClientRect();b.dispatchEvent(new MouseEvent('contextmenu',{bubbles:true,cancelable:true,clientX:r.left+5,clientY:r.top+5}))})()"); app.wait_for_timeout(300)
    menu = app.evaluate("(()=>{const m=document.getElementById('topbarContextMenu');return {show:m.classList.contains('show'),text:m.innerText}})()")
    check('right-click shows the menu with turn off plugin', menu['show'] and 'discord style editor' in menu['text'].lower() and ('ปิดปลั๊กอิน' in menu['text'] or 'Turn off plugin' in menu['text']), str(menu))
    app.evaluate("document.getElementById('plgRailOff').click()"); app.wait_for_timeout(1200)
    check('turn off plugin: saved as off', state().get('enabled') is False, str(state()))
    check('turn off plugin: the button is gone and the menu closed', not vis() and not app.evaluate("document.getElementById('topbarContextMenu').classList.contains('show')"))
    app.evaluate("openToolWindow('settings','plugins')"); app.wait_for_timeout(1200)
    idx = app.evaluate("(()=>{const c=[...document.querySelectorAll('#plgList .section-card')];return c.findIndex(x=>x.textContent.includes('Discord Style Editor'))})()")
    check('Settings > Plugins now shows it off', idx >= 0 and not app.evaluate(f"document.querySelectorAll('#plgList [data-plg-toggle]')[{idx}].checked"))
    app.reload(); app.wait_for_function("typeof openToolWindow==='function'"); app.wait_for_timeout(1800)
    check('off: stays hidden after a reload', not vis())
    # a second window (another open main page) follows too
    other = ctx.new_page(); other.goto(B + '/index.html'); other.wait_for_function("typeof openToolWindow==='function'"); other.wait_for_timeout(1500)
    app.evaluate("fetch('/api/plugins/enable',{method:'POST',headers:{'Content-Type':'application/json','X-BP3-Plugin':'1'},body:JSON.stringify({id:'discord-style-editor',enabled:true,granted:[]})}).then(r=>r.json())")
    other.evaluate("window.BP3PluginUI.refresh()"); other.wait_for_timeout(600)
    check('switched on through the plugin API: the button comes back', other.evaluate("getComputedStyle(document.getElementById('btnRailDiscordStyle')).display") != 'none')
    other.close()
    # English
    app.evaluate("BP3I18N.setLang('en')"); app.wait_for_timeout(800)
    app.evaluate("window.BP3PluginUI.refresh()"); app.wait_for_timeout(600)
    app.evaluate("(()=>{const b=document.getElementById('btnRailDiscordStyle');const r=b.getBoundingClientRect();b.dispatchEvent(new MouseEvent('contextmenu',{bubbles:true,cancelable:true,clientX:r.left+5,clientY:r.top+5}))})()"); app.wait_for_timeout(500)
    check('English: the menu says Turn off plugin', 'Turn off plugin' in app.evaluate("document.getElementById('topbarContextMenu').innerText"), app.evaluate("document.getElementById('topbarContextMenu').innerText"))
    app.evaluate("hideContextMenu()"); app.evaluate("BP3I18N.setLang('th')"); app.wait_for_timeout(400)
    check('no page errors', not errors, '; '.join(errors[:3]))
    br.close()
srv.shutdown()
print('ALL PASS' if all(res) else 'SOME FAILED'); os._exit(0 if all(res) else 1)
