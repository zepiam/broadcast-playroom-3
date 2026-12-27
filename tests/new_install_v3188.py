"""Install zip as a brand new user gets it: extract to a new folder, start the real exe with its own empty data and its own
port (never 8801), pick the language, use the first-time setup. No window opens and the owner's running app is not touched.
usage: python new_install_v3188.py lite|full <new folder outside the project> <port> <zip> <public Twitch channel>"""
import json, os, subprocess, sys, time, urllib.request
from pathlib import Path
sys.stdout.reconfigure(encoding='utf-8')
from playwright.sync_api import sync_playwright
ed, T, port, zp, chan = sys.argv[1], Path(sys.argv[2]), int(sys.argv[3]), sys.argv[4], sys.argv[5]
V = '3.188'; assert port != 8801; assert not T.exists(), f'{T} already exists'
B = f'http://127.0.0.1:{port}'; APP = T / ed; res = []
def rec(n, ok, d=''): res.append(bool(ok)); print(('PASS ' if ok else 'FAIL ') + n + (f'  [{d}]' if d else ''), flush=True)
def get(p):
    with urllib.request.urlopen(B + p, timeout=20) as r: return r.read()
try: get('/api/version'); raise SystemExit(f'ABORT: port {port} is in use')
except OSError: pass
APP.mkdir(parents=True); (T / 'data').mkdir()
subprocess.run([r'C:\Program Files\7-Zip\7z.exe', 'x', zp, f'-o{APP}', '-y'], check=True, stdout=subprocess.DEVNULL)
bad = [str(p.relative_to(APP)) for p in APP.rglob('*') if p.is_file() and p.name != 'icudtl.dat' and (p.suffix in ('.dat', '.bak') or p.name.startswith('user_roster') or p.name in ('composer_layout.json', 'event_alerts.json', 'platform_settings.json', '.env', 'log.txt', 'hiwdo_seen.json'))]
rec('no private files in the zip', not bad, str(bad[:5]))
for d in (APP, APP / '_internal'): (d / 'legacy_compat.json').write_text(json.dumps({'composer': port}))
env = dict(os.environ)
for k in ('LOCALAPPDATA', 'APPDATA'): env[k] = str(T / ('fake_' + k.lower())); Path(env[k]).mkdir()
for k in [k for k in env if k.startswith(('BP3_', 'PYTHON'))]: env.pop(k)
log = open(T / 'app.log', 'wb')
proc = subprocess.Popen([str(APP / f'BroadcastPlayroom3-{ed.capitalize()}.exe'), '--headless'], cwd=str(APP), env=env, stdout=log, stderr=log)
try:
    v = None
    for _ in range(150):
        time.sleep(1)
        try: v = json.loads(get('/api/version')); break
        except Exception: pass
    rec('the installed exe starts as v' + V, bool(v) and v.get('version') == V and v.get('build_type') == ed, str(v))
    d0 = json.loads(get('/api/defender/status')); c0 = json.loads(get('/api/check-update'))
    rec('no exclusion yet: the app does not check for updates', not d0['is_excluded'] and c0.get('status') == 'needs_exclusion', str(d0)[:120])
    au = get('/api/tts?text=%E0%B8%AA%E0%B8%A7%E0%B8%B1%E0%B8%AA%E0%B8%94%E0%B8%B5&gender=female')
    rec('voice reading makes real sound', len(au) > 3000, len(au))
    with sync_playwright() as p:
        br = p.chromium.launch(); pg = br.new_page(viewport={'width': 1280, 'height': 850}); errs = []
        pg.on('pageerror', lambda e: errs.append(str(e)[:200])); pg.set_default_timeout(15000)
        pg.goto(B + f'/index.html?v={V}&_v={V}_1'); pg.wait_for_function("window.BP3FirstSetup && document.getElementById('btnRailLang')"); pg.wait_for_timeout(3000)
        pg.screenshot(path=str(T / '1_first_start.png'))
        rec('language question first, no setup button yet', pg.locator('#firstSetupBox').count() == 0)
        pg.click('#bp3LangAsk button[data-lang="th"]')
        pg.locator('#firstSetupBox .fs-start').wait_for(state='visible'); pg.wait_for_timeout(500)
        rec('the first-time setup button shows', pg.locator('#firstSetupBox .fs-start').inner_text().strip() == 'ตั้งค่าครั้งแรก')
        pg.screenshot(path=str(T / '2_setup_button.png'))
        pg.click('.fs-start'); pg.click('.fs-pick[data-v="1"]'); pg.click('.fs-pick[data-v="female"]')
        pg.click('.fs-plat[data-add="twitch"]'); pg.keyboard.type(chan); pg.click('.fs-next'); pg.click('.fs-pick[data-v="0"]')
        pg.locator('.fs-end').wait_for(state='visible'); pg.screenshot(path=str(T / '3_done.png')); pg.click('.fs-end')
        try: pg.wait_for_function("(window._platformStates||{}).twitch && window._platformStates.twitch.connected", timeout=30000); ok = True
        except Exception: ok = False
        rec('the channel typed in the setup is connected for real', ok)
        cards = pg.evaluate("()=>['twitch','youtube','kick','tiktok','mylive','soop'].filter(k=>document.getElementById('card-'+k).getClientRects().length)")
        rec('only the platform in use is shown', cards == ['twitch'], str(cards))
        pg.screenshot(path=str(T / '4_home.png'))
        pg.reload(); pg.wait_for_function("window.BP3FirstSetup"); pg.wait_for_timeout(2500)
        rec('next start: the button does not come back', pg.locator('#firstSetupBox').count() == 0)
        for w in ('overlay.html', 'dock.html', 'composer.html'):
            q = br.new_page(); q.on('pageerror', lambda e: errs.append(str(e)[:200])); r = q.goto(B + '/' + w); q.wait_for_timeout(1500); rec(w + ' opens', r.ok); q.close()
        rec('no page errors', not errs, str(errs[:3])); br.close()
finally:
    subprocess.run(['taskkill', '/F', '/T', '/PID', str(proc.pid)], capture_output=True); log.close()
print('ALL PASS' if res and all(res) else 'SOME FAILED')
