"""The app asks with its own boxes (src/app_dialog.js), never the browser's alert / confirm / prompt. Optional argv[1] = screenshot folder."""
import os, re, sys, tempfile, threading
from pathlib import Path
os.environ['BP3_TEST_ISOLATE'] = '1'; os.environ['BP3_EDITION'] = 'lite'; sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT))
from http.server import ThreadingHTTPServer
from playwright.sync_api import sync_playwright
import launch_dev
OUT = Path(sys.argv[1]) if len(sys.argv) > 1 else None
res = []
def check(name, ok, detail=''):
    res.append(bool(ok)); print(('PASS ' if ok else 'FAIL ') + name + (f'  [{detail}]' if detail and not ok else ''), flush=True)
native = re.compile(r"(?<![\w$.])(?:alert|confirm|prompt)\(|(?:window|defaultView|view|win|top|parent|opener)\)?\.(?:alert|confirm|prompt)\(")
left = [f'{f.name}:{i}' for f in sorted((ROOT / 'src').glob('*')) if f.suffix in ('.js', '.html') and f.name not in ('i18n.js', 'app_dialog.js')
        for i, line in enumerate(f.read_text(encoding='utf-8').splitlines(), 1) if native.search(line)]
check('no browser dialog is called anywhere in src', not left, ', '.join(left))
waits = [f'{f.name}:{i}' for f in sorted((ROOT / 'src').glob('*')) if f.suffix in ('.js', '.html') and f.name != 'app_dialog.js'
         for i, line in enumerate(f.read_text(encoding='utf-8').splitlines(), 1) for m in re.finditer(r'BP3Dialog\.confirm\(', line) if not re.search(r'await $', line[:m.start()]) and '.then(' not in line]
check('every yes/no question waits for its answer', not waits, ', '.join(waits))
tmp = tempfile.TemporaryDirectory(prefix='bp3-dialog-')
launch_dev.LAYOUT_FILE = str(Path(tmp.name) / 'layout.json'); launch_dev._LAYOUT_CACHE = None
launch_dev.save_layout({'activePageId': 'one', 'pages': [{'id': 'one', 'name': 'Page A', 'widgets': []}, {'id': 'two', 'name': 'Page B', 'widgets': []}]})
srv = ThreadingHTTPServer(('127.0.0.1', 0), launch_dev.QuietHandler); threading.Thread(target=srv.serve_forever, daemon=True).start()
B = f'http://127.0.0.1:{srv.server_port}'
with sync_playwright() as p:
    br = p.chromium.launch(); ctx = br.new_context(viewport={'width': 1280, 'height': 850}); ctx.route('https://**/*', lambda r: r.abort())
    errors, old = [], []
    ctx.on('page', lambda pg: (pg.on('pageerror', lambda e: errors.append(str(e)[:200])), pg.on('dialog', lambda d: (old.append(d.message), d.dismiss()))))
    page = ctx.new_page(); page.set_default_timeout(8000); page.goto(B + '/index.html'); page.wait_for_function("typeof togglePlatformConnect==='function' && !!window.BP3Dialog"); page.wait_for_timeout(1500)
    def ask(js): page.evaluate("js=>{window.__r='waiting';eval(js).then(v=>window.__r=v===undefined?'undefined':v)}", js); page.wait_for_selector('.bp3dlg')
    def got(): page.wait_for_timeout(80); return page.evaluate('window.__r')
    n = lambda pg=page: pg.locator('.bp3dlg').count()
    ask("BP3Dialog.prompt('Name?','abc')"); check('prompt: value filled in, selected and ready to type', page.evaluate("(()=>{const i=document.activeElement;return i.value==='abc'&&i.selectionEnd-i.selectionStart===3&&i.closest('.bp3dlg')!==null})()"))
    page.keyboard.type('new'); page.keyboard.press('Enter'); check('  typing and Enter returns the text', got() == 'new' and n() == 0, str(got()))
    ask("BP3Dialog.prompt('Name?','abc')"); page.keyboard.press('Escape'); check('  Esc returns null', got() is None and n() == 0, str(got()))
    ask("BP3Dialog.prompt('Name?','')"); page.locator('.bp3dlg .ok').click(); check('  OK on an empty box returns empty text, as before', got() == '')
    ask("BP3Dialog.confirm('Sure?')"); page.keyboard.press('Enter'); check('confirm: Enter is yes', got() is True)
    ask("BP3Dialog.confirm('Sure?')"); page.locator('.bp3dlg .no').click(); check('  Cancel is no', got() is False)
    ask("BP3Dialog.alert('<b>Hi</b>\\nline 2')"); check('alert: one button, text shown as typed, not as HTML', page.locator('.bp3dlg button').count() == 1 and page.locator('.bp3dlg b').count() == 0 and '<b>Hi</b>' in page.locator('.bp3dlg-msg').inner_text()); page.locator('.bp3dlg .ok').click()
    ask("Promise.all([BP3Dialog.confirm('First'),BP3Dialog.prompt('Second','x')]).then(a=>a.join('|'))"); one = n(); page.locator('.bp3dlg .ok').click(); page.wait_for_function("document.querySelector('.bp3dlg-msg')?.textContent==='Second'"); page.locator('.bp3dlg .ok').click()
    check('two at once: shown one after the other', one == 1 and got() == 'true|x')
    page.evaluate("window.__k=0;document.addEventListener('keydown',()=>window.__k++)"); ask("BP3Dialog.confirm('Sure?')"); page.keyboard.press('Delete'); page.keyboard.press('Control+z'); k = page.evaluate('window.__k'); page.keyboard.press('Escape')
    check('page shortcuts do nothing while a box is open', k == 0, str(k)); page.keyboard.press('Shift'); check('  and work again after it', page.evaluate('window.__k') == 1)
    # real places
    page.evaluate("window.__c=[];const f=window.fetch;window.fetch=(u,o)=>String(u).includes('connect')?(window.__c.push(String(u)),Promise.resolve(new Response('{\"success\":true}'))):f(u,o)")
    page.click('#btn-plat-kick'); page.wait_for_selector('.bp3dlg input'); page.wait_for_timeout(150)
    if OUT: page.screenshot(path=str(OUT / 'dlg_connect.png'))
    page.keyboard.press('Escape'); page.wait_for_timeout(300); check('connect without a channel name: own box; cancel does not connect', n() == 0 and not page.evaluate('window.__c.length') and not page.evaluate("getPlatformChannel('kick')"))
    with page.expect_popup() as info: page.evaluate("openToolWindow('composer')")
    cp = info.value; cp.wait_for_load_state(); cp.wait_for_function('!!window.ComposerStudio'); cp.wait_for_timeout(1500)
    names = lambda: cp.evaluate("[...document.querySelectorAll('.comp-page-tab, .composer-page-tab, [data-page-id]')].map(e=>e.textContent.trim()).join('|')")
    cp.evaluate("ComposerStudio.renameCurrentPage()&&0"); cp.wait_for_selector('.bp3dlg input'); cp.keyboard.type('Renamed'); cp.keyboard.press('Enter'); cp.wait_for_timeout(500)
    check('Composer: page renamed in its own window, nothing on the main window', 'Renamed' in names() and n() == 0, names())
    cp.evaluate("document.getElementById('btnPageDel')?.click()"); has = cp.locator('.bp3dlg').count()
    if has:
        if OUT: cp.screenshot(path=str(OUT / 'dlg_delete_page.png'))
        cp.locator('.bp3dlg .no').click(); cp.wait_for_timeout(300); kept = 'Renamed' in names(); cp.evaluate("document.getElementById('btnPageDel').click()"); cp.locator('.bp3dlg .ok').click(); cp.wait_for_timeout(500)
        check('Composer: delete page asks; Cancel keeps it, the red button deletes it', kept and 'Renamed' not in names(), names())
    else: check('Composer: delete page asks', False, 'button not found')
    cp.close()
    page.evaluate("BP3I18N.setLang('en')"); page.wait_for_timeout(1500); page.click('#btn-plat-kick'); page.wait_for_selector('.bp3dlg'); page.wait_for_timeout(200); txt = page.locator('.bp3dlg').inner_text()
    check('English mode: no Thai in the box', not re.search('[ก-๙]', txt), txt); page.keyboard.press('Escape')
    dock = ctx.new_page(); dock.goto(B + '/dock.html'); dock.wait_for_timeout(1200); dock.set_viewport_size({'width': 300, 'height': 420})
    dock.evaluate("onChatToolBlock('someone')&&0"); dock.wait_for_selector('.bp3dlg'); r = dock.evaluate("(()=>{const r=document.querySelector('.bp3dlg').getBoundingClientRect();return [r.left>=0,r.right<=innerWidth,r.bottom<=innerHeight]})()")
    check('OBS dock: the box fits a narrow dock', all(r), str(r)); dock.keyboard.press('Escape')
    check('no browser dialog appeared', not old, str(old)); check('no page errors', not errors, '; '.join(errors[:3])); br.close()
srv.shutdown(); print(f'ALL PASS {len(res)}' if all(res) else 'SOME FAILED'); os._exit(0 if all(res) else 1)
