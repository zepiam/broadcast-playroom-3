"""Blind test on real busy live chats: 'read only subs/members' on, then compare every real message:
what should be read (from the badge the platform sent) vs what the main window actually read. Speech captured, not played.
usage: python tests/blind_tts_standing_live.py <out_dir> <seconds> twitch=<ch> kick=<slug> youtube=<url> [mod=0|1] [vip=0|1]"""
import json, os, sys, tempfile, threading, time, collections
from pathlib import Path
sys.dont_write_bytecode = True; sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT)); os.chdir(ROOT)
import launch_dev
from http.server import ThreadingHTTPServer
from playwright.sync_api import sync_playwright
OUT = Path(sys.argv[1]); OUT.mkdir(parents=True, exist_ok=True); SECS = float(sys.argv[2])
TARGETS = dict(a.split('=', 1) for a in sys.argv[3:])
MOD, VIP = TARGETS.pop('mod', '1') == '1', TARGETS.pop('vip', '1') == '1'
tmp = Path(tempfile.mkdtemp(prefix='bp3-blind-'))
launch_dev.LAYOUT_FILE = str(tmp / 'layout.json'); launch_dev._LAYOUT_CACHE = None; launch_dev.save_layout({'activePageId': 'p', 'pages': [{'id': 'p', 'widgets': []}]})
launch_dev._get_user_roster_paths = lambda _p=tmp / 'r.json': [_p]; launch_dev._save_user_roster = lambda d: None
launch_dev._get_platform_settings_paths = lambda _p=tmp / 'ps.json': [_p]
cb = launch_dev.chat_bridge
try: cb.set_translate_mode('off')
except Exception: pass
srv = ThreadingHTTPServer(('127.0.0.1', 0), launch_dev.QuietHandler); threading.Thread(target=srv.serve_forever, daemon=True).start()
B = f'http://127.0.0.1:{srv.server_port}'
RULES = {'twitch': {'mode': 'subs', 'minTier': 1, 'minMonths': 0}, 'kick': {'mode': 'subs', 'minTier': 1, 'minMonths': 0},
         'youtube': {'mode': 'subs', 'minTier': 1, 'minMonths': 0}, 'alwaysMod': MOD, 'alwaysVip': VIP}
def expect_read(m):   # the rule, written independently of the page code
    s = m.get('standing') or {}
    if s.get('owner') or s.get('sub'): return True
    return bool((MOD and s.get('mod')) or (VIP and s.get('vip')))
with sync_playwright() as p:
    b = p.chromium.launch(); ctx = b.new_context(); ctx.route('https://**/*', lambda r: r.abort())
    ctx.add_init_script("localStorage.setItem('bp3_tts_standing', %s)" % json.dumps(json.dumps(RULES)))
    page = ctx.new_page(); errors = []; page.on('pageerror', lambda e: errors.append(str(e)[:200]))
    page.goto(B + '/index.html'); page.wait_for_function("typeof injectIncomingChat==='function'"); page.wait_for_timeout(1500)
    page.evaluate("()=>{window.__spokenIds=new Set();window.playChatMessageSpeech=(n,t,pl,id)=>window.__spokenIds.add(String(id));window._masterTtsEnabled=true;"
                  "window.__labels={};new MutationObserver(ms=>{for(const m of ms)for(const n of m.addedNodes){if(n.nodeType===1&&n.dataset&&n.dataset.messageId){window.__labels[n.dataset.messageId]=(n.querySelector('.chat-tts-time')?.textContent||'').trim();}}}).observe(document.getElementById('chatList'),{childList:true});}")   # label at the moment each row appears (the list drops old rows)
    for plat, target in TARGETS.items():
        print('connect', plat, target, cb.connect(plat, target).get('success'), flush=True)
    page.wait_for_timeout(SECS * 1000)   # keep Playwright's event loop running: time.sleep here stalls every request behind ctx.route
    for plat in TARGETS: cb.disconnect(plat)
    time.sleep(3)
    msgs = [m for m in cb.get_messages(0) if m.get('event') == 'message'] if False else None
    msgs = [m for m in cb._messages if m.get('event') == 'message' and (m.get('platform_key') or '') in TARGETS]
    spoken = set(page.evaluate("[...window.__spokenIds]"))
    labels = page.evaluate("window.__labels")
    shown = set(labels)
    b.close()
srv.shutdown()
stats = collections.defaultdict(collections.Counter); wrong = []; reasons = collections.Counter()
for m in msgs:
    plat = m['platform_key']; mid = str(m['id'])
    if mid not in shown: stats[plat]['not shown (list keeps last 200)'] += 1; continue
    stats[plat]['with sub data' if m.get('standing') is not None else 'NO sub data'] += 1
    want = expect_read(m); got = mid in spoken; lab = labels.get(mid, ''); sub_only = 'เฉพาะซับ' in lab or 'เฉพาะเมมเบอร์' in lab
    stats[plat][('sub/mod/vip' if want else 'non-sub') + (' read' if got else (' skipped: sub-only' if sub_only else ' not read: other reason'))] += 1
    st = m.get('standing') or {}
    for role in ('mod', 'vip'):
        if st.get(role) and not st.get('sub') and not st.get('owner'): stats[plat][f'{role} (not sub) ' + ('read' if got else 'not read')] += 1
    if not want and got: wrong.append({'why': 'non-sub was read', 'platform': plat, 'user': m.get('username'), 'standing': m.get('standing'), 'text': (m.get('text') or '')[:60]})
    if want and sub_only: wrong.append({'why': 'sub got the sub-only label', 'platform': plat, 'user': m.get('username'), 'standing': m.get('standing'), 'text': (m.get('text') or '')[:60]})
    if want and not got and not sub_only: reasons[lab or '(no label: emote only)'] += 1
report = {'stats': {k: dict(v) for k, v in stats.items()}, 'subs_not_read_reasons': dict(reasons), 'mismatches': wrong[:40], 'mismatch_count': len(wrong), 'page_errors': errors}
(OUT / 'blind_standing.json').write_text(json.dumps(report, ensure_ascii=False, indent=1), encoding='utf-8')
print('rules: mod', MOD, 'vip', VIP); print(json.dumps(report['stats'], ensure_ascii=False, indent=1)); print('subs not read, why:', dict(reasons)); print('mismatches', len(wrong)); [print('  ', w) for w in wrong[:8]]
print('ALL MATCH' if not wrong and not errors else 'CHECK MISMATCHES'); os._exit(0)
