"""Support page > TrueMoney gift window (v3.134): new look (header with logo and subtitle, 3 numbered steps, link box with
a paste button, big orange send button, hint), the paste button reads only a TrueMoney gift link from the clipboard
through the app (no browser permission bubble), other pages / sites cannot use that endpoint, English.
The send button is never pressed (it would redeem a real gift). The clipboard is put back as it was.
usage: python tests/verify_truemoney_dialog.py [screenshot folder]"""
import json, os, subprocess, sys, tempfile, threading, urllib.request, urllib.error
from pathlib import Path
sys.dont_write_bytecode = True; sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT)); os.chdir(ROOT)
os.environ['BP3_TEST_ISOLATE'] = '1'
import launch_dev
from http.server import ThreadingHTTPServer
from playwright.sync_api import sync_playwright
OUT = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(tempfile.mkdtemp(prefix='bp3-tm-'))
tmp = Path(tempfile.mkdtemp(prefix='bp3-tmd-'))
launch_dev.LAYOUT_FILE = str(tmp / 'layout.json'); launch_dev._LAYOUT_CACHE = None
launch_dev.save_layout({'activePageId': 'p', 'pages': [{'id': 'p', 'name': 'p', 'widgets': []}]})
srv = ThreadingHTTPServer(('127.0.0.1', 0), launch_dev.QuietHandler); threading.Thread(target=srv.serve_forever, daemon=True).start()
B = f'http://127.0.0.1:{srv.server_port}'
res, errors = [], []
def check(name, ok, detail=''):
    res.append(bool(ok)); print(('PASS ' if ok else 'FAIL ') + name + (f'  [{detail}]' if detail else ''), flush=True)
def ps(cmd):
    return subprocess.run(['powershell', '-NoProfile', '-Command', cmd], capture_output=True, text=True, encoding='utf-8').stdout
saved = ps('[Console]::OutputEncoding=[Text.Encoding]::UTF8; $c = Get-Clipboard -Raw; if ($c -ne $null) { $c }')
def set_clip(t):
    subprocess.run(['powershell', '-NoProfile', '-Command', '$input | Set-Clipboard'], input=t, text=True, encoding='utf-8')
try:
    with sync_playwright() as p:
        br = p.chromium.launch(channel='msedge')
        ctx = br.new_context(viewport={'width': 1400, 'height': 950})
        ctx.route('https://**/*', lambda r: r.abort())
        ctx.on('page', lambda pg: pg.on('pageerror', lambda e: errors.append(str(e)[:200])))
        app = ctx.new_page(); app.goto(B + '/index.html'); app.wait_for_function("typeof openToolWindow==='function'"); app.wait_for_timeout(1500)
        n0 = len(ctx.pages)
        app.evaluate("openToolWindow('settings','supporters')"); app.wait_for_timeout(2500)
        main = app
        app = ctx.pages[-1] if len(ctx.pages) > n0 else main  # settings opens in its own window
        app.wait_for_selector('#supportVoucherDialog', state='attached', timeout=10000)
        main.evaluate("SupportersUI.open('voucher')"); app.wait_for_timeout(500)
        d = app.locator('#supportVoucherDialog')
        check('the TrueMoney window opens', app.evaluate("document.getElementById('supportVoucherDialog').open"))
        d.screenshot(path=str(OUT / 'truemoney_th.png'))
        g = app.evaluate("""(()=>{const q=s=>document.querySelector('#supportVoucherDialog '+s),r=e=>e.getBoundingClientRect();
          const i=q('#supportVoucherUrl'),b=q('#supportVoucherPaste'),s=q('.tm-submit'),dl=q('.tm-head'),st=document.querySelectorAll('#supportVoucherDialog .tm-steps li');
          return {steps:st.length,title:q('.tm-title h3').textContent,sub:q('.tm-title p').textContent,logo:!!q('.tm-logo'),
           sameRow:Math.abs(r(i).top-r(b).top)<2&&r(b).left>r(i).right, inputW:r(i).width, btnH:r(s).height, btnW:r(s).width, formW:r(q('#supportVoucherForm')).width,
           bg:getComputedStyle(s).backgroundImage, radius:getComputedStyle(document.getElementById('supportVoucherDialog')).borderTopLeftRadius,
           hint:q('.tm-hint').textContent, status:getComputedStyle(q('#supportVoucherStatus')).display}})()""")
        check('header: logo, title and subtitle', g['logo'] and g['title'] == 'ส่งซองทรูมันนี่' and 'อัตโนมัติ' in g['sub'], str(g)[:160])
        check('three numbered steps', g['steps'] == 3)
        check('link box with the paste button on the same row', g['sameRow'] and g['inputW'] > 250, str(g['inputW']))
        check('big orange send button across the window', 'linear-gradient' in g['bg'] and g['btnH'] >= 46 and g['btnW'] > g['formW'] - 45, str((g['btnH'], g['btnW'], g['formW'])))
        check('rounded window, hint under the button, empty status line hidden', g['radius'] != '0px' and 'ตรวจสอบลิงก์' in g['hint'] and g['status'] == 'none')
        # paste: a gift link among other text
        set_clip('จ่ายแล้วนะ https://gift.truemoney.com/campaign/?v=TeSt123abc ขอบคุณ')
        app.click('#supportVoucherPaste'); app.wait_for_timeout(700)
        check('paste puts only the gift link in the box', app.input_value('#supportVoucherUrl') == 'https://gift.truemoney.com/campaign/?v=TeSt123abc', app.input_value('#supportVoucherUrl'))
        app.fill('#supportVoucherUrl', '')
        set_clip('my password 1234')
        app.click('#supportVoucherPaste'); app.wait_for_timeout(700)
        st = app.inner_text('#supportVoucherStatus')
        check('other copied text is never pasted; it says to copy the gift link', app.input_value('#supportVoucherUrl') == '' and 'ไม่พบลิงก์' in st, st)
        d.screenshot(path=str(OUT / 'truemoney_status.png'))
        # endpoint: refused for any other site
        set_clip('https://gift.truemoney.com/campaign/?v=TeSt123abc')
        try:
            req = urllib.request.Request(B + '/api/supporters/paste-voucher', data=b'{}', headers={'Content-Type': 'application/json', 'Origin': 'https://evil.example'})
            code = urllib.request.urlopen(req, timeout=5).status
        except urllib.error.HTTPError as e:
            code = e.code
        check('another website cannot read it (403)', code == 403, str(code))
        try:
            req = urllib.request.Request(B + '/api/supporters/paste-voucher', data=b'{}', headers={'Content-Type': 'application/json'})
            code = urllib.request.urlopen(req, timeout=5).status
        except urllib.error.HTTPError as e:
            code = e.code
        check('a request without the app page origin is refused (403)', code == 403, str(code))
        check('no clipboard permission was asked from the browser', app.evaluate("navigator.permissions.query({name:'clipboard-read'}).then(p=>p.state)") != 'granted')
        # English
        app.evaluate("BP3I18N.setLang('en')"); app.wait_for_timeout(1000)
        txt = app.inner_text('#supportVoucherDialog')
        import re
        thai = re.findall(r'[฀-๿]+', txt)
        d.screenshot(path=str(OUT / 'truemoney_en.png'))
        check('English: no Thai left in the window', not thai and 'Send a TrueMoney gift' in txt and 'Paste' in txt, str(thai[:5]))
        app.evaluate("BP3I18N.setLang('th')"); app.wait_for_timeout(400)
        main.evaluate("SupportersUI.close('voucher')")
        check('no page errors', not errors, '; '.join(errors[:3]))
        br.close()
finally:
    set_clip(saved.rstrip('\r\n') if saved else '')
    srv.shutdown()
print('screenshots:', OUT)
print('ALL PASS' if all(res) else 'SOME FAILED'); os._exit(0 if all(res) else 1)
