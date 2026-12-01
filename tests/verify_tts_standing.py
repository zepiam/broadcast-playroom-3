"""Read-aloud only for subs / members, per platform (Voice Settings card). Chat goes the real way:
chat_bridge._on_message -> /api/messages -> main window -> read-aloud decision. Speech is captured, not played."""
import os, sys, tempfile, threading, time
from pathlib import Path
sys.dont_write_bytecode = True; sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT)); os.chdir(ROOT)
import launch_dev
from chat_twitch import ChatMessage
from http.server import ThreadingHTTPServer
from playwright.sync_api import sync_playwright
tmp = Path(tempfile.mkdtemp(prefix='bp3-standing-'))
launch_dev.LAYOUT_FILE = str(tmp / 'layout.json'); launch_dev._LAYOUT_CACHE = None; launch_dev.save_layout({'activePageId': 'p', 'pages': [{'id': 'p', 'widgets': []}]})
launch_dev._get_user_roster_paths = lambda _p=tmp / 'r.json': [_p]; launch_dev._save_user_roster = lambda d: None
launch_dev._get_platform_settings_paths = lambda _p=tmp / 'ps.json': [_p]
cb = launch_dev.chat_bridge
try: cb.set_translate_mode('off')
except Exception: pass
srv = ThreadingHTTPServer(('127.0.0.1', 0), launch_dev.QuietHandler); threading.Thread(target=srv.serve_forever, daemon=True).start()
B = f'http://127.0.0.1:{srv.server_port}'
res, errors = [], []
def check(name, ok, detail=''):
    res.append(bool(ok)); print(('PASS ' if ok else 'FAIL ') + name + (f'  [{detail}]' if detail else ''), flush=True)
n = [0]
def say(plat, user, standing):
    n[0] += 1; text = f'standing test {n[0]} hello'
    cb._on_message(plat, ChatMessage(platform=plat, author=user, text=text, extra={'standing': standing, 'source_id': f'st-{n[0]}'}))
    return text
def S(sub=False, tier=0, months=0, mod=False, vip=False, owner=False): return {'sub': sub, 'tier': tier, 'months': months, 'mod': mod, 'vip': vip, 'owner': owner}
with sync_playwright() as p:
    b = p.chromium.launch(); ctx = b.new_context(viewport={'width': 1280, 'height': 850}); ctx.route('https://**/*', lambda r: r.abort())
    page = ctx.new_page(); page.on('pageerror', lambda e: errors.append(str(e)[:200])); page.goto(B + '/index.html')
    page.wait_for_function("typeof injectIncomingChat==='function'"); page.wait_for_timeout(1500)
    page.evaluate("window.__spoken=[];window.playChatMessageSpeech=(n,t)=>window.__spoken.push(t);window._masterTtsEnabled=true")
    def spoken(t, wait=2500):
        try: page.wait_for_function("t=>[...document.querySelectorAll('#chatList .chat-row')].some(r=>r.innerText.includes(t))", arg=t, timeout=wait)
        except Exception: return None
        page.wait_for_timeout(150); return page.evaluate("t=>window.__spoken.some(x=>x.includes(t))", t)
    def label(t): return page.evaluate("t=>{const r=[...document.querySelectorAll('#chatList .chat-row')].find(r=>r.innerText.includes(t));return r?.querySelector('.chat-tts-time')?.textContent||''}", t)
    # 1) default: everyone is read
    t = say('twitch', 'plain1', S()); check('default: non-sub on Twitch is read', spoken(t) is True)
    # 2) settings through the real Voice Settings window
    with page.expect_popup() as vi: page.locator('#btnRailVoiceSettings').click()
    vs = vi.value; vs.wait_for_load_state(); vs.locator('#winTtsStandingCard').wait_for(state='attached')
    vs.locator('#winTtsStandingCard').scroll_into_view_if_needed()
    vs.locator('#winStand_twitch').select_option('t2'); vs.locator('#winStandMonths_twitch').select_option('6')
    vs.locator('#winStand_youtube').select_option('subs'); vs.locator('#winStand_kick').select_option('subs')
    page.wait_for_timeout(300)
    cfg = page.evaluate("JSON.parse(localStorage.getItem('bp3_tts_standing')||'{}')")
    check('Voice Settings saves the rules', cfg.get('twitch', {}).get('minTier') == 2 and cfg['twitch'].get('minMonths') == 6 and cfg.get('youtube', {}).get('mode') == 'subs' and cfg.get('kick', {}).get('mode') == 'subs' and cfg.get('alwaysMod') is True and cfg.get('alwaysVip') is True, str(cfg))
    # 3) Twitch: Tier 2+ and 6+ months
    cases = [('non-sub not read', S(), False), ('Tier 1 sub not read', S(True, 1, 30), False), ('Tier 2, 5 months not read', S(True, 2, 5), False),
             ('Tier 2, 12 months read', S(True, 2, 12), True), ('Tier 3, 6 months read', S(True, 3, 6), True),
             ('non-sub moderator read', S(mod=True), True), ('non-sub VIP read', S(vip=True), True), ('channel owner read', S(owner=True), True)]
    for name, st, want in cases:
        t = say('twitch', 'tw_' + name.split()[0], st); got = spoken(t)
        check('Twitch: ' + name, got is want, f'spoken={got}')
        if want is False: check('  shown in chat with the sub-only label', 'เฉพาะซับ' in label(t), label(t))
    # 4) YouTube members, KICK subs, other platforms untouched
    for plat, st, want, name in [('youtube', S(True, 1, 0), True, 'YouTube member read'), ('youtube', S(), False, 'YouTube non-member not read'),
                                 ('kick', S(True, 1, 2), True, 'KICK sub read'), ('kick', S(), False, 'KICK non-sub not read'),
                                 ('soop', S(), True, 'SOOP everyone read')]:
        t = say(plat, plat + str(want), st); got = spoken(t); check(name, got is want, f'spoken={got}')
        if plat == 'youtube' and want is False: check('  YouTube label says member-only', 'เฉพาะเมมเบอร์' in label(t), label(t))
    check('YouTube has no months box (members of any length)', vs.locator('#winStandMonths_youtube').count() == 0)
    vs.evaluate("()=>{const c=JSON.parse(localStorage.getItem('bp3_tts_standing'));c.youtube.minMonths=12;localStorage.setItem('bp3_tts_standing',JSON.stringify(c))}")   # even an old saved months value is ignored on YouTube
    t = say('youtube', 'ytnew', S(True, 1, 0)); check('YouTube new member still read (months not checked)', spoken(t) is True)
    # 5) "always read mods and VIP" off, changed in the window, applies at once
    vs.locator('#winStandMod').uncheck(); page.wait_for_timeout(300)
    t = say('twitch', 'modoff', S(mod=True)); check('mods not read when the mod box is off', spoken(t) is False)
    t = say('twitch', 'vipstill', S(vip=True)); check('  VIP still read (own box still on)', spoken(t) is True)
    vs.locator('#winStandMod').check(); vs.locator('#winStandVip').uncheck(); page.wait_for_timeout(300)
    t = say('twitch', 'vipoff', S(vip=True)); check('VIP not read when the VIP box is off', spoken(t) is False)
    t = say('twitch', 'modstill', S(mod=True)); check('  mods still read (own box still on)', spoken(t) is True)
    t = say('twitch', 'vipsub', S(True, 3, 24, vip=True)); check('  VIP who is a Tier 3 sub still read as a sub', spoken(t) is True)
    vs.locator('#winStandMod').uncheck(); page.wait_for_timeout(300)
    # settings saved before the split (one shared box, off) still mean "neither"
    vs.evaluate("()=>{const c=JSON.parse(localStorage.getItem('bp3_tts_standing'));delete c.alwaysMod;delete c.alwaysVip;c.alwaysModVip=false;localStorage.setItem('bp3_tts_standing',JSON.stringify(c))}")
    t = say('twitch', 'oldmod', S(mod=True)); check('old saved setting (shared box off): mod not read', spoken(t) is False)
    t = say('twitch', 'oldvip', S(vip=True)); check('old saved setting (shared box off): VIP not read', spoken(t) is False)
    # 6) back to everyone
    vs.locator('#winStand_twitch').select_option('all'); page.wait_for_timeout(300)
    t = say('twitch', 'plain2', S()); check('back to "everyone": non-sub read again', spoken(t) is True)
    check('months box disabled for "everyone"', vs.locator('#winStandMonths_twitch').is_disabled())
    vs.reload(); vs.wait_for_load_state(); vs.locator('#winTtsStandingCard').wait_for(state='attached')
    check('settings shown again after reopening', vs.locator('#winStand_youtube').input_value() == 'subs' and vs.locator('#winStand_twitch').input_value() == 'all' and not vs.locator('#winStandMod').is_checked() and not vs.locator('#winStandVip').is_checked())
    # 7) switching sub-only on drops waiting non-sub lines from the queue (subs keep their place)
    vs.locator('#winStand_twitch').select_option('all'); page.wait_for_timeout(300)
    m2 = ctx.new_page(); m2.on('pageerror', lambda e: errors.append(str(e)[:200])); m2.goto(B + '/index.html')   # newest main window reads chat now
    m2.wait_for_function("typeof injectIncomingChat==='function'"); m2.wait_for_timeout(1500)
    m2.evaluate("()=>{window._masterTtsEnabled=true;window.bindTtsAvatarAudio=()=>{};window.Audio=class extends EventTarget{constructor(u){super();this.src=u;this.paused=false}play(){return Promise.resolve()}pause(){this.paused=true}}}")   # audio never ends: the queue stays
    order = [('qa', S(True, 1, 4)), ('qb', S()), ('qc', S(True, 2, 9)), ('qd', S())]
    texts = []
    for user, st in order:
        t = say('twitch', user, st); texts.append(t)
        m2.wait_for_function("t=>[...document.querySelectorAll('#chatList .chat-row')].some(r=>r.innerText.includes(t))", arg=t, timeout=4000)
    queued = m2.evaluate("_audioTtsQueue.map(i=>i.sentence)")
    check('before: 3 lines waiting behind the one being read', len(queued) == 3, str(queued))
    vs.locator('#winStand_twitch').select_option('t1'); m2.wait_for_timeout(500)
    queued = m2.evaluate("_audioTtsQueue.map(i=>i.sentence)")
    check('switching sub-only on drops the waiting non-sub lines', len(queued) == 1 and texts[2] in queued[0], str(queued))
    lab = m2.evaluate("t=>[...document.querySelectorAll('#chatList .chat-row')].filter(r=>t.some(x=>r.innerText.includes(x))).map(r=>r.querySelector('.chat-tts-time')?.textContent)", [texts[1], texts[3]])
    check('dropped lines show the sub-only label', all('เฉพาะซับ' in (x or '') for x in lab) and len(lab) == 2, str(lab))
    check('no page errors', not errors, '; '.join(errors[:2]))
    b.close()
srv.shutdown()
print('ALL PASS' if all(res) else 'SOME FAILED'); os._exit(0 if all(res) else 1)
