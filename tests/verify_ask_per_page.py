"""ASK look per Overlay page (owner): with several Overlay pages, the ASK window's "หน้าตา & ตำแหน่ง Overlay" tab gets
"ตั้งค่าสำหรับหน้า" (ทุกหน้า + each page). ทุกหน้า works as before; a chosen page that is changed keeps its own look, the
others keep the all-pages look. Copy from another page, back to the all-pages look, a duplicated page takes its look along,
a deleted page's look is dropped. Each OBS page (its own ?p link, or the one that follows the active page) draws the ASK poll
with its page's look. With one page the row stays hidden.
usage: python tests/verify_ask_per_page.py"""
import os, sys, tempfile, threading, json
from pathlib import Path
sys.dont_write_bytecode = True; sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT)); os.chdir(ROOT)
os.environ['BP3_TEST_ISOLATE'] = '1'
import launch_dev
from http.server import ThreadingHTTPServer
from playwright.sync_api import sync_playwright
tmp = Path(tempfile.mkdtemp(prefix='bp3-askpage-'))
launch_dev.LAYOUT_FILE = str(tmp / 'layout.json'); launch_dev._LAYOUT_CACHE = None
PAGES = [{'id': 'p1', 'name': 'เริ่มสตรีม', 'widgets': []}, {'id': 'p2', 'name': 'เล่นเกม', 'widgets': []}, {'id': 'p3', 'name': 'พัก', 'widgets': []}]
launch_dev.save_layout({'activePageId': 'p1', 'pages': PAGES})
srv = ThreadingHTTPServer(('127.0.0.1', 0), launch_dev.QuietHandler); threading.Thread(target=srv.serve_forever, daemon=True).start()
B = f'http://127.0.0.1:{srv.server_port}'
res, errors = [], []
def check(name, ok, detail=''):
    res.append(bool(ok)); print(('PASS ' if ok else 'FAIL ') + name + (f'  [{detail}]' if detail else ''), flush=True)
SEL = "([id,v])=>{const s=document.getElementById(id);s.value=v;s.dispatchEvent(new Event('change',{bubbles:true}))}"
DES = "()=>{const w=document.querySelector('.widget.type-ask');return w?([...w.classList].find(c=>c.startsWith('ask-design-'))||'')+'|'+([...w.classList].find(c=>c.startsWith('ask-mode-'))||''):null}"
with sync_playwright() as p:
    br = p.chromium.launch(channel='msedge')
    ctx = br.new_context(viewport={'width': 1300, 'height': 900}); ctx.route('https://**/*', lambda r: r.abort())
    ctx.on('page', lambda pg: pg.on('pageerror', lambda e: errors.append(str(e)[:200])))
    page = ctx.new_page(); page.goto(B + '/index.html'); page.wait_for_function("typeof openToolWindow==='function'"); page.wait_for_timeout(1200)
    with page.expect_popup() as info: page.evaluate("openToolWindow('ask')")
    ask = info.value; ask.wait_for_load_state('domcontentloaded'); ask.wait_for_timeout(1800)
    ask.evaluate("switchAskTab(2)"); ask.wait_for_timeout(400)
    st = ask.evaluate("({hid:document.getElementById('akPageRow').hidden,opts:[...document.querySelectorAll('#askPageSelect option')].map(o=>o.value+':'+o.textContent),v:document.getElementById('askPageSelect').value,note:document.getElementById('akPageNote').textContent,acts:document.getElementById('akPageActs').offsetParent===null})")
    check('three pages: the page row shows ทุกหน้า and each page by name, ทุกหน้า chosen', not st['hid'] and st['opts'] == [':ทุกหน้า', 'p1:เริ่มสตรีม', 'p2:เล่นเกม', 'p3:พัก'] and st['v'] == '' and st['acts'], str(st))
    check('the row sits at the top of the tab, before step 1', ask.evaluate("!!(document.getElementById('akPageRow').compareDocumentPosition(document.querySelector('#paneAskTab2 .ak-steps'))&Node.DOCUMENT_POSITION_FOLLOWING)"))
    # all pages: rings in the right column
    ask.evaluate(SEL, ['askLayoutSelect', 'vright']); ask.evaluate(SEL, ['askDesignSelect', 'rings']); ask.wait_for_timeout(300)
    # page 2: board in a thin strip, Sriracha
    ask.select_option('#askPageSelect', 'p2'); ask.wait_for_timeout(300)
    n2 = ask.evaluate("({d:document.getElementById('askDesignSelect').value,note:document.getElementById('akPageNote').textContent,acts:document.getElementById('akPageActs').offsetParent===null,reset:document.getElementById('btnAskPageReset').disabled})")
    check('picking a page that has no look of its own shows the all-pages look and says so', n2['d'] == 'rings' and 'ยังใช้ค่าทุกหน้า' in n2['note'] and 'เล่นเกม' in n2['note'] and not n2['acts'] and n2['reset'], str(n2))
    ask.evaluate(SEL, ['askLayoutSelect', 'strip']); ask.evaluate(SEL, ['askDesignSelect', 'board']); ask.evaluate(SEL, ['askFontSelect', 'Sriracha']); ask.wait_for_timeout(300)
    ls = ask.evaluate("({g:JSON.parse(localStorage.getItem('bp3_ask_tab2_cfg')),m:JSON.parse(localStorage.getItem('bp3_ask_page_cfgs')||'{}'),note:document.getElementById('akPageNote').textContent})")
    check('a change on page 2 is page 2\'s own; the all-pages look is untouched',
          ls['m'].get('p2', {}).get('ask_design') == 'board' and ls['m']['p2'].get('ask_layout') == 'strip' and ls['m']['p2'].get('ask_font') == 'Sriracha'
          and ls['g']['ask_design'] == 'rings' and ls['g']['ask_layout'] == 'vright' and list(ls['m']) == ['p2'] and 'ใช้ค่าของตัวเอง' in ls['note'], json.dumps({'g': ls['g']['ask_design'], 'm': list(ls['m'])}))
    ask.select_option('#askPageSelect', ''); ask.wait_for_timeout(300)
    g = ask.evaluate("({d:document.getElementById('askDesignSelect').value,l:document.getElementById('askLayoutSelect').value,f:document.getElementById('askFontSelect').value,note:document.getElementById('akPageNote').textContent})")
    check('back to ทุกหน้า shows the all-pages look and names the page set apart', g['d'] == 'rings' and g['l'] == 'vright' and g['f'] == '' and 'เล่นเกม' in g['note'], str(g))
    ask.select_option('#askPageSelect', 'p2'); ask.wait_for_timeout(300)
    check('page 2 again shows its own look', ask.evaluate("document.getElementById('askDesignSelect').value==='board'&&document.getElementById('askLayoutSelect').value==='strip'"))
    # copy page 2 to page 3, then put page 3 back on the all-pages look
    ask.select_option('#askPageSelect', 'p3'); ask.wait_for_timeout(300)
    copts = ask.evaluate("[...document.querySelectorAll('#askPageCopySelect option')].map(o=>o.value)")
    ask.select_option('#askPageCopySelect', 'p2'); ask.evaluate("askT2CopyFrom()"); ask.wait_for_timeout(300)
    m = ask.evaluate("JSON.parse(localStorage.getItem('bp3_ask_page_cfgs'))")
    check('copy from page 2 gives page 3 the same look', copts == ['', 'p2'] and m.get('p3', {}).get('ask_design') == 'board' and ask.evaluate("document.getElementById('askDesignSelect').value") == 'board', str(copts))
    ask.evaluate("askT2PageReset()"); ask.wait_for_timeout(300)
    m = ask.evaluate("JSON.parse(localStorage.getItem('bp3_ask_page_cfgs'))")
    check('"กลับไปใช้ค่าทุกหน้า" drops page 3\'s own look and shows the all-pages one', 'p3' not in m and 'p2' in m and ask.evaluate("document.getElementById('askDesignSelect').value") == 'rings')
    # OBS pages, the demo poll from the ASK window
    ov = {}
    for k in ['1', '2', '3']:
        o = ctx.new_page(); o.set_viewport_size({'width': 1280, 'height': 720}); o.goto(B + f'/overlay.html?p={k}'); o.wait_for_function("!!window.BP3LegacyAsk", timeout=10000); ov[k] = o
    fol = ctx.new_page(); fol.set_viewport_size({'width': 1280, 'height': 720}); fol.goto(B + '/overlay.html'); fol.wait_for_function("!!window.BP3LegacyAsk", timeout=10000)
    fol.wait_for_timeout(1500)
    ask.evaluate("askT2SetDemo(true)"); ask.wait_for_timeout(2500)
    d = {k: o.evaluate(DES) for k, o in ov.items()}; d['follow'] = fol.evaluate(DES)
    check('demo poll: each OBS page draws its own page\'s look (page 2 board strip, pages 1 and 3 rings)',
          d['1'] == 'ask-design-rings|ask-mode-vertical' or (d['1'] or '').startswith('ask-design-rings'), str(d))
    check('page 2 OBS link: board in a thin strip, in Sriracha', (d['2'] or '').startswith('ask-design-board') and 'strip' in d['2']
          and ov['2'].evaluate("getComputedStyle(document.querySelector('.ask-question-text')).fontFamily").startswith('Sriracha'), str(d['2']))
    check('page 3 (no own look) and the link that follows the active page 1: all-pages look', (d['3'] or '').startswith('ask-design-rings') and (d['follow'] or '').startswith('ask-design-rings'), str(d))
    # change page 2 while the demo runs: only page 2's screen changes
    ask.select_option('#askPageSelect', 'p2'); ask.wait_for_timeout(200); ask.evaluate(SEL, ['askDesignSelect', 'notes']); ask.wait_for_timeout(1500)
    d2 = {k: o.evaluate(DES) for k, o in ov.items()}
    check('a change to page 2 during the demo reaches only page 2', (d2['2'] or '').startswith('ask-design-notes') and (d2['1'] or '').startswith('ask-design-rings') and (d2['3'] or '').startswith('ask-design-rings'), str(d2))
    ask.select_option('#askPageSelect', ''); ask.wait_for_timeout(200); ask.evaluate(SEL, ['askDesignSelect', 'cols']); ask.wait_for_timeout(1500)
    d3 = {k: o.evaluate(DES) for k, o in ov.items()}
    check('a change to ทุกหน้า reaches pages 1 and 3, page 2 keeps its own', (d3['1'] or '').startswith('ask-design-cols') and (d3['3'] or '').startswith('ask-design-cols') and (d3['2'] or '').startswith('ask-design-notes'), str(d3))
    ask.evaluate("askT2SetDemo(false)"); ask.wait_for_timeout(300)
    for o in list(ov.values()) + [fol]: o.close()
    # duplicate page 2 in the Composer: the copy takes page 2's look; delete a page: its look is dropped
    with page.expect_popup() as info: page.evaluate("openToolWindow('composer')")
    cp = info.value; cp.wait_for_load_state('domcontentloaded'); cp.wait_for_function("window.ComposerStudio && ComposerStudio.getState().pages.length===3", timeout=20000); cp.wait_for_timeout(1000)
    cp.evaluate("ComposerStudio.switchPage('p2')"); cp.wait_for_timeout(300); cp.evaluate("ComposerStudio.duplicateCurrentPage()"); cp.wait_for_timeout(1500)
    nid = cp.evaluate("ComposerStudio.getActivePage().id")
    m = ask.evaluate("JSON.parse(localStorage.getItem('bp3_ask_page_cfgs'))")
    check('a duplicated page takes its ASK look along', nid and nid != 'p2' and m.get(nid, {}).get('ask_design') == 'notes', f'{nid} {list(m)}')
    ask.evaluate("askT2LoadPages()"); ask.wait_for_timeout(800)
    check('the ASK window lists the new page', ask.evaluate(f"[...document.querySelectorAll('#askPageSelect option')].some(o=>o.value==={json.dumps(nid)})"))
    cp.close()
    lay = json.loads(Path(launch_dev.LAYOUT_FILE).read_text(encoding='utf-8'))
    lay['pages'] = [pg for pg in lay['pages'] if pg['id'] != 'p2']; launch_dev._LAYOUT_CACHE = None; launch_dev.save_layout(lay)
    ask.evaluate("askT2LoadPages()"); ask.wait_for_timeout(800)
    m = ask.evaluate("JSON.parse(localStorage.getItem('bp3_ask_page_cfgs'))")
    check('a deleted page\'s look is dropped, others kept', 'p2' not in m and nid in m, str(list(m)))
    # one page only: no row, ทุกหน้า in use
    ask.select_option('#askPageSelect', nid); ask.wait_for_timeout(200)
    launch_dev._LAYOUT_CACHE = None; launch_dev.save_layout({'activePageId': 'p1', 'pages': [PAGES[0]]})
    ask.evaluate("askT2LoadPages()"); ask.wait_for_timeout(800)
    one = ask.evaluate("({hid:document.getElementById('akPageRow').offsetParent===null,v:document.getElementById('askPageSelect').value,d:document.getElementById('askDesignSelect').value})")
    check('one Overlay page: the row is hidden and the controls show the all-pages look', one == {'hid': True, 'v': '', 'd': 'cols'}, str(one))
    check('no page errors', not errors, '; '.join(errors[:3]))
    br.close()
print('ALL PASS' if all(res) else 'SOME FAILED')
srv.shutdown(); os._exit(0 if all(res) else 1)
