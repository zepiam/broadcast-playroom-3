"""VIP and nicknames belong to one viewer on one platform. The same name on another platform can be someone else
(or someone copying the name), so setting VIP or a nickname on Twitch must not change Kick / MyLive.
Older nicknames saved by name only keep working on every platform until edited."""
import json, os, sys, tempfile, threading, time
from pathlib import Path
sys.dont_write_bytecode = True; sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT)); os.chdir(ROOT)
import launch_dev   # started from tests/: viewer list and settings go to a temp folder
from chat_twitch import ChatMessage
from http.server import ThreadingHTTPServer
from playwright.sync_api import sync_playwright
from dialog_helper import auto_answer
tmp = Path(tempfile.mkdtemp(prefix='bp3-perplat-'))
launch_dev.LAYOUT_FILE = str(tmp / 'layout.json'); launch_dev._LAYOUT_CACHE = None; launch_dev.save_layout({'activePageId': 'p', 'pages': [{'id': 'p', 'widgets': []}]})
cb = launch_dev.chat_bridge
try: cb.set_translate_mode('off')
except Exception: pass
now = int(time.time() * 1000)
launch_dev._save_user_roster([{'username': 'SameName', 'platform': p, 'count': 3, 'lastSeen': now - i * 1000, 'history': []} for i, p in enumerate(['Twitch', 'Kick', 'Mylive'])])
srv = ThreadingHTTPServer(('127.0.0.1', 0), launch_dev.QuietHandler); threading.Thread(target=srv.serve_forever, daemon=True).start()
B = f'http://127.0.0.1:{srv.server_port}'
res, errors = [], []
def check(name, ok, detail=''):
    res.append(bool(ok)); print(('PASS ' if ok else 'FAIL ') + name + (f'  [{detail}]' if detail else ''), flush=True)
with sync_playwright() as p:
    br = p.chromium.launch(); ctx = br.new_context(viewport={'width': 1280, 'height': 850}); ctx.route('https://**/*', lambda r: r.abort())
    ctx.add_init_script("try{if(!localStorage.getItem('__seeded')){localStorage.setItem('__seeded','1');localStorage.setItem('bp3_custom_nicknames', JSON.stringify({SameName:'OldNick'}));localStorage.setItem('bp3_tts_read_author','true');localStorage.removeItem('bp3_user_roster')}}catch(_){}")   # try: popups start as about:blank, which has no localStorage
    ctx.on('page', lambda pg: (pg.on('pageerror', lambda e: errors.append(str(e)[:200]))))
    auto_answer(ctx, lambda m, k: 'TwitchNick' if k == 'prompt' else True)
    page = ctx.new_page(); page.goto(B + '/index.html'); page.wait_for_function("typeof injectIncomingChat==='function'"); page.wait_for_timeout(2000)
    check('old name-only nickname applies on every platform', page.evaluate("['twitch','kick','mylive'].map(p=>getEffectiveAuthorName('SameName',p))") == ['OldNick'] * 3)
    with page.expect_popup() as vi: page.locator('#btnRailUserManager').click()
    um = vi.value; um.wait_for_load_state("domcontentloaded"); um.wait_for_timeout(2000)
    row = um.locator('tbody tr', has_text='Twitch').filter(has_text='SameName').first
    with um.expect_popup(timeout=6000) as pv: row.locator('button', has_text='โปรไฟล์').click()
    prof = pv.value; prof.wait_for_load_state("domcontentloaded"); prof.wait_for_timeout(2000)
    check('profile opened for the Twitch viewer', prof.evaluate("_activeUserRecord.platform").lower() == 'twitch', prof.evaluate("_activeUserRecord.platform"))
    prof.locator('#btnToggleVip').click(); prof.wait_for_timeout(1500)
    vip = {u['platform']: bool(u.get('isVip')) for u in launch_dev._load_user_roster()}
    check('VIP set on Twitch only', vip == {'Twitch': True, 'Kick': False, 'Mylive': False}, vip)
    prof.evaluate("editUserNickname()"); prof.wait_for_timeout(800)
    nick = page.evaluate("JSON.parse(localStorage.getItem('bp3_custom_nicknames'))")
    check('nickname saved for Twitch only; old one kept for the others', nick.get('twitch:SameName') == 'TwitchNick' and nick.get('kick:SameName') == 'OldNick' and nick.get('mylive:SameName') == 'OldNick' and 'SameName' not in nick, nick)
    page.wait_for_timeout(500)
    shown = page.evaluate("['twitch','kick','mylive'].map(p=>getEffectiveAuthorName('SameName',p))")
    check('main window shows the right name per platform', shown == ['TwitchNick', 'OldNick', 'OldNick'], shown)
    um.reload(wait_until="domcontentloaded"); um.wait_for_timeout(2000)
    rows = um.evaluate("[...document.querySelectorAll('tbody tr')].filter(r=>r.innerText.includes('SameName')).map(r=>[...r.cells].slice(1,5).map(c=>c.innerText.trim()).join('|'))")
    check('viewer list: nickname and VIP per platform', sorted(rows) == sorted(['TwitchNick|Twitch|3|VIP', 'OldNick|Kick|3|คนดูทั่วไป', 'OldNick|Mylive|3|คนดูทั่วไป']), rows)
    # live chat and read-aloud use the per-platform name
    for plat in ('twitch', 'kick'):
        cb._on_message(plat, ChatMessage(platform=plat, author='SameName', text=f'hello from {plat}', extra={'source_id': 'pp-' + plat}))
    page.wait_for_function("[...document.querySelectorAll('#chatList .chat-row')].filter(r=>r.innerText.includes('hello from')).length>=2", timeout=6000)
    names = page.evaluate("Object.fromEntries([...document.querySelectorAll('#chatList .chat-row')].filter(r=>r.innerText.includes('hello from')).map(r=>[r.dataset.platform.toLowerCase(), r.querySelector('.chat-username')?.textContent.trim()]))")
    check('chat shows the per-platform name', names.get('twitch') == 'TwitchNick' and names.get('kick') == 'OldNick', names)
    # someone copying the name on Kick does not get the Twitch VIP badge
    badge = page.evaluate("[...document.querySelectorAll('#chatList .chat-row')].filter(r=>r.innerText.includes('hello from kick')).some(r=>r.querySelector('.chat-badge-tag.vip'))")
    check('Kick message with the same name has no VIP badge', not badge)
    check('no page errors', not errors, '; '.join(errors[:3]))
    br.close()
srv.shutdown()
print('ALL PASS' if all(res) else 'SOME FAILED'); os._exit(0 if all(res) else 1)
