"""The Dock (dock.html) with the app in English: every section filled, no Thai left, the right words for the page picker and the
poll result time. In Thai the same labels stay as they were.   usage: python tests/verify_dock_english.py (after npm run build)"""
import json, os, re, sys, tempfile, threading
from pathlib import Path
sys.dont_write_bytecode = True; sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT)); os.chdir(ROOT)
tmp = Path(tempfile.mkdtemp(prefix='bp3-dock-en-')); os.environ.update(BP3_TEST_ISOLATE='1', BP3_DATA_DIR=str(tmp))
import launch_dev as L
from http.server import ThreadingHTTPServer
from playwright.sync_api import sync_playwright
L.LAYOUT_FILE = str(tmp / 'l.json'); L._LAYOUT_CACHE = None; res = []
def check(n, ok, d=''): res.append(bool(ok)); print(('PASS ' if ok else 'FAIL ') + n + (f'  [{d}]' if d and not ok else ''), flush=True)
types = 'mask chat goal_bar ask replie game_result speedrun input_display'.split()
L.save_layout({'activePageId': 'p', 'pages': [{'id': 'p', 'name': 'Main', 'widgets': [{'id': t, 'type': t, 'name': t, 'x': 0, 'y': 0, 'width': 400, 'height': 300} for t in types]}, {'id': 'q', 'name': 'Chatting', 'widgets': []}]})
srv = ThreadingHTTPServer(('127.0.0.1', 0), L.QuietHandler); threading.Thread(target=srv.serve_forever, daemon=True).start(); B = f'http://127.0.0.1:{srv.server_port}'
ch = [{'key': k, 'text': k} for k in 'AB']
pre = {n: {'name': n, 'question': n, 'choices': ch, 'answer_mode': 'letter', 'duration_sec': 60, **x} for n, x in (('p20', {}), ('p45', {'results_duration_sec': 45}), ('p120', {'results_duration_sec': 120}), ('pfor', {'forever': True}))}
def run(br, lang):
    c = br.new_context(viewport={'width': 400, 'height': 1000}); c.add_init_script("try{localStorage.setItem('bp3_master_tts','false');localStorage.setItem('bp3_lang','%s');localStorage.setItem('bp3_ask_presets',%s)}catch(e){}" % (lang, json.dumps(json.dumps(pre))))
    app = c.new_page(); app.goto(B + '/index.html'); app.wait_for_timeout(3000); d = c.new_page(); d.goto(B + '/dock.html')
    try: d.wait_for_function("()=>document.querySelectorAll('.ask-preset-launch-btn').length===4", timeout=12000)
    except Exception: pass
    d.wait_for_timeout(1000); return c, app, d
with sync_playwright() as p:
    br = p.chromium.launch(channel='msedge'); c, app, d = run(br, 'en')
    lab = "()=>[...document.querySelectorAll('.overlay-page-label')].concat([...document.querySelectorAll('#mod_overlay_widgets span')].filter(e=>!e.children.length&&/📄/.test(e.textContent))).map(e=>e.textContent.trim())"
    t = d.evaluate(lab); check('page picker says Page', t and all(x.endswith('Page:') for x in t), t)
    tags = d.evaluate("()=>[...document.querySelectorAll('.ask-preset-tags')].map(e=>e.lastElementChild.textContent.trim())")
    check('poll result time in English', [x.replace('👁️', '').strip() for x in tags] == ['Result 20s', 'Result 45s', 'Result 2 min', 'Keep showing'], tags)
    def left(): return d.evaluate("()=>{const o=new Set(),w=document.createTreeWalker(document.body,4);while(w.nextNode()){const n=w.currentNode,e=n.parentElement;if(/[฀-๿]/.test(n.data)&&!e.closest('script,style')&&e.getClientRects().length)o.add(n.data.trim().slice(0,80))}document.querySelectorAll('[title],[placeholder]').forEach(e=>{for(const a of ['title','placeholder']){const v=e.getAttribute(a);if(v&&/[฀-๿]/.test(v)&&e.getClientRects().length)o.add(a+': '+v.slice(0,80))}});return [...o]}")
    check('no Thai in the sections', not left(), left())
    d.evaluate("document.getElementById('settingsDrawer').classList.add('open')"); d.wait_for_timeout(500); check('no Thai in the Dock settings', not left(), left()); d.evaluate("document.getElementById('settingsDrawer').classList.remove('open')")
    d.locator('.ask-preset-launch-btn').nth(1).click(); d.wait_for_timeout(700); check('no Thai when confirming a poll', not left(), left())
    c.close(); c, app, d = run(br, 'th'); t = d.evaluate(lab); check('Thai stays Thai', t and all(x.endswith('หน้า:') for x in t), t)
    g = d.evaluate("()=>[...document.querySelectorAll('.ask-preset-tags')].map(e=>e.lastElementChild.textContent.trim())"); check('Thai poll time', any('ผล 20วิ' in x for x in g), g); br.close()
print('ALL PASS' if all(res) else 'SOME FAILED'); sys.stdout.flush(); os._exit(0 if all(res) else 1)
