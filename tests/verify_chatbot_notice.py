"""The home page hint "เชื่อมต่อ Twitch Chatbot ในตั้งค่า > ช่องทางสตรีม เพื่อส่งข้อความ" shows while Twitch chat is connected
without a Chatbot, and goes away as soon as a live chat message arrives. A system line alone does not hide it.
usage: python tests/verify_chatbot_notice.py"""
import os, sys, tempfile, threading
from pathlib import Path
sys.dont_write_bytecode = True; sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT)); os.chdir(ROOT)
os.environ['BP3_TEST_ISOLATE'] = '1'
import launch_dev
from chat_twitch import ChatMessage
from http.server import ThreadingHTTPServer
from playwright.sync_api import sync_playwright
tmp = Path(tempfile.mkdtemp(prefix='bp3-botnotice-'))
launch_dev.LAYOUT_FILE = str(tmp / 'layout.json'); launch_dev._LAYOUT_CACHE = None
launch_dev.save_layout({'activePageId': 'p', 'pages': [{'id': 'p', 'name': 'p', 'widgets': []}]})
srv = launch_dev.ThreadingHTTPServer(('127.0.0.1', 0), launch_dev.QuietHandler) if hasattr(launch_dev, 'ThreadingHTTPServer') else ThreadingHTTPServer(('127.0.0.1', 0), launch_dev.QuietHandler)
threading.Thread(target=srv.serve_forever, daemon=True).start()
B = f'http://127.0.0.1:{srv.server_port}'
res, errors = [], []
def check(name, ok, detail=''):
    res.append(bool(ok)); print(('PASS ' if ok else 'FAIL ') + name + (f'  [{detail}]' if detail else ''), flush=True)
SHOWN = "(()=>{const n=document.getElementById('chatInputUnavailable');return !!n && getComputedStyle(n).display!=='none' && n.getBoundingClientRect().height>0})()"
with sync_playwright() as p:
    br = p.chromium.launch(channel='msedge'); ctx = br.new_context(viewport={'width': 1400, 'height': 900})
    ctx.route('https://**/*', lambda r: r.abort())
    ctx.add_init_script("try{localStorage.setItem('bp3_master_tts','false')}catch(e){}")
    pg = ctx.new_page(); pg.on('pageerror', lambda e: errors.append(str(e)[:200]))
    pg.goto(B + '/index.html'); pg.wait_for_function("typeof window.refreshChatbotNotice==='function'", timeout=20000); pg.wait_for_timeout(2500)
    # Twitch chat connected, no Chatbot ready, no messages yet: the hint shows
    # pretend Twitch chat is connected (the app's own status refresh then wants the hint), keep it so while testing
    FORCE = "(()=>{const s=window._platformStates; if(s){s.twitch=Object.assign(s.twitch||{}, {connected:true});} window._chatbotNoticeWanted=true; window.refreshChatbotNotice();})()"
    pg.evaluate("document.querySelectorAll('#chatList > .chat-row').forEach(r=>r.remove())"); pg.evaluate(FORCE)
    check('hint shows while Twitch is connected with no Chatbot and no chat yet', pg.evaluate(SHOWN))
    check('hint text unchanged', pg.text_content('#chatInputUnavailable') == 'เชื่อมต่อ Twitch Chatbot ในตั้งค่า > ช่องทางสตรีม เพื่อส่งข้อความ', pg.text_content('#chatInputUnavailable'))
    pg.evaluate("(()=>{const r=document.createElement('div');r.className='chat-row system-msg';r.textContent='system';document.getElementById('chatList').append(r)})()"); pg.wait_for_timeout(300)
    pg.evaluate(FORCE)
    dbg = pg.evaluate("(()=>{const n=document.getElementById('chatInputUnavailable');return {disp:getComputedStyle(n).display,inline:n.style.display,h:n.getBoundingClientRect().height,wanted:window._chatbotNoticeWanted,rows:[...document.querySelectorAll('#chatList > *')].map(e=>e.className).slice(-4)}})()")
    check('a system line alone does not hide it', pg.evaluate(SHOWN), str(dbg))
    launch_dev.chat_bridge._on_message('Twitch', ChatMessage(platform='twitch', author='Viewer one', text='สวัสดีครับ ทดสอบแชท'))
    pg.wait_for_function("[...document.querySelectorAll('#chatList .chat-row')].some(r=>r.textContent.includes('สวัสดีครับ ทดสอบแชท'))", timeout=15000); pg.wait_for_timeout(300)
    check('a live chat message arrives: the hint is gone', not pg.evaluate(SHOWN))
    pg.evaluate(FORCE)
    check('a later status refresh keeps it hidden while chat is there', not pg.evaluate(SHOWN))
    check('the hint element is still in the page (nothing else removed)', pg.evaluate("!!document.getElementById('chatInputUnavailable')"))
    pg.evaluate("window._chatbotNoticeWanted=false; window.refreshChatbotNotice()")
    check('Chatbot ready: hint hidden as before', not pg.evaluate(SHOWN))
    check('no page errors', not errors, '; '.join(errors[:3]))
    br.close()
srv.shutdown()
print('ALL PASS' if all(res) else 'SOME FAILED'); os._exit(0 if all(res) else 1)
