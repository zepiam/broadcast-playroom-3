"""Updates only while the program folder is excluded in Windows Defender: no check, no download, no install without it,
also after the folder was moved with a downloaded update waiting. The rail shows a warning button instead."""
import json, os, shutil, subprocess, sys, tempfile, threading, zipfile
from pathlib import Path
sys.dont_write_bytecode = True; sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = Path(__file__).resolve().parents[1]; T = Path(tempfile.mkdtemp(prefix='bp3-updex-'))
os.environ.update(BP3_TEST_ISOLATE='1', BP3_DATA_DIR=str(T / 'appdata'), LOCALAPPDATA=str(T / 'lad')); (T / 'appdata').mkdir(); (T / 'lad').mkdir()
sys.path.insert(0, str(ROOT)); os.chdir(ROOT)
res = []
def check(n, ok, d=''): res.append(bool(ok)); print(('PASS ' if ok else 'FAIL ') + n + (f'  [{d}]' if d else ''), flush=True)

# --- a copy of the real updater in its own folder, a real downloaded update waiting, and a real folder move
A, B = T / 'A' / 'lite', T / 'B' / 'lite'; A.mkdir(parents=True)
for f in ('updater.py', 'defender_helper.py'): shutil.copy2(ROOT / f, A / f)
def run(folder, code, defender='True'):
    pre = f"import sys,json; sys.dont_write_bytecode=True; sys.path.insert(0, r'{folder}')\nimport updater as U, defender_helper as D\nM=D.DefenderExclusionManager; M.defender_active=classmethod(lambda c: {defender})\nM.get_app_info=staticmethod(lambda: (__import__('pathlib').Path(r'{folder}'), 'x.exe'))\nU.check_for_update=lambda *a: (_ for _ in ()).throw(SystemExit('ASKED'))\n"
    r = subprocess.run([sys.executable, '-c', pre + code], capture_output=True, text=True, encoding='utf-8', cwd=T)
    return (r.stdout.strip().splitlines() or [''])[-1] if not r.returncode else r.stderr.strip()[-200:]
def pending():
    p = run(A if A.exists() else B, "U.PENDING_UPDATE_DIR.mkdir(parents=True,exist_ok=True); print(json.dumps([str(U.PENDING_UPDATE_ZIP),str(U.PENDING_UPDATE_MANIFEST)]))"); z, m = json.loads(p)
    with zipfile.ZipFile(z, 'w') as f: f.writestr('new_version.txt', 'new')
    Path(m).write_text(json.dumps({'version': '9.999', 'download_completed': True}), encoding='utf-8'); return Path(z)
START = "print(U.apply_pending_update_on_startup())"; SAVE = "M.save_exclusion_state(__import__('pathlib').Path(r'%s').parent); print('saved')"
z = pending()
check('never excluded: waiting update is not installed', run(A, START) == 'False' and not (A / 'new_version.txt').exists() and z.is_file())
check('never excluded: the internet is not asked', 'needs_exclusion' in run(A, "print(U.check_for_update_if_allowed()['status'])"))
check('never excluded: install now and download are refused', run(A, "print(U.restart_and_apply_update()['status'], U.perform_update_and_restart()['status'], U.start_background_download({'latest_version':'9.999','download_url':'http://127.0.0.1:9/x.zip'})['status'])") == 'needs_exclusion needs_exclusion needs_exclusion')
run(A, SAVE % A)
check('excluded: updates are checked again', 'ASKED' in run(A, "U.check_for_update_if_allowed()") and run(A, "print(U.get_update_runtime_status()['status'])") == 'ready_to_install')
shutil.move(str(T / 'A'), str(T / 'B'))
check('folder moved: waiting update is not installed, old version stays', run(B, START) == 'False' and not (B / 'new_version.txt').exists() and z.is_file())
check('folder moved: shown as moved, no check', run(B, "print(M.get_status_info()['status'], U.check_for_update_if_allowed()['status'])") == 'relocated needs_exclusion')
shutil.move(str(T / 'B'), str(T / 'A'))
check('moved back: allowed again without a new exclusion', run(A, "print(U.updates_allowed())") == 'True')
shutil.move(str(T / 'A'), str(T / 'B')); run(B, SAVE % B)
check('excluded in the new place: the waiting update installs', run(B, START) == 'True' and (B / 'new_version.txt').is_file() and not z.exists())
shutil.rmtree(T / 'lad'); (T / 'lad').mkdir()
check('another antivirus, Defender off: updates work', run(B, "print(U.updates_allowed(), M.get_status_info()['status'])", 'False') == 'True defender_off')
check('Windows gives no answer: no update', run(B, "print(U.updates_allowed())", 'None') == 'False')
run(B, "M.save_exclusion_state(__import__('pathlib').Path(r'%s'),'defender_off'); print(1)" % B)
check('Defender was off and is on now: exclusion needed', run(B, "print(U.updates_allowed())") == 'False' and run(B, "print(U.updates_allowed())", 'False') == 'True')
r = subprocess.run([sys.executable, '-c', f"import sys; sys.path.insert(0, r'{ROOT}'); sys.dont_write_bytecode=True; from defender_helper import DefenderExclusionManager as M; print(M.defender_active())"], capture_output=True, text=True)
check('this PC answers whether Defender is on', r.stdout.strip() in ('True', 'False'), r.stdout.strip())
shutil.rmtree(T / 'lad'); (T / 'lad').mkdir()

# --- the page
import launch_dev as L
from http.server import ThreadingHTTPServer
from playwright.sync_api import sync_playwright
import updater
M = L.DefenderExclusionManager; M.defender_active = classmethod(lambda c: True); asked = []
updater.check_for_update = lambda *a: (asked.append(1), {'has_update': True, 'latest_version': '9.999', 'current_version': '1', 'status': 'update_available', 'changelog': 'x', 'download_url': ''})[1]
M.apply_one_click_exclusion = classmethod(lambda c: (M.save_exclusion_state(), True)[1])
L.LAYOUT_FILE = str(T / 'l.json'); L._LAYOUT_CACHE = None; L.save_layout({'activePageId': 'p', 'pages': [{'id': 'p', 'name': 'p', 'widgets': []}]})
s = ThreadingHTTPServer(('127.0.0.1', 0), L.QuietHandler); threading.Thread(target=s.serve_forever, daemon=True).start(); U = f'http://127.0.0.1:{s.server_port}/index.html'
shot = os.environ.get('BP3_SHOT')
with sync_playwright() as p:
    b = p.chromium.launch(channel='msedge'); c = b.new_context(viewport={'width': 1280, 'height': 850}); g = c.new_page(); errs = []; g.on('pageerror', lambda e: errs.append(str(e)))
    g.goto(U); g.locator('#btnRailExclusion').wait_for(state='visible', timeout=15000)
    check('warning button instead of the update button', not g.locator('#btnRailUpdate').is_visible() and not asked)
    check('its tooltip says why', 'Windows Defender' in g.locator('#btnRailExclusion').get_attribute('title'))
    if shot: g.screenshot(path=shot + '_rail.png')
    with c.expect_page() as pop: g.locator('#btnRailExclusion').click()
    w = pop.value; w.wait_for_load_state(); w.locator('#sec-defender').wait_for(state='visible', timeout=10000)
    w.wait_for_function("document.getElementById('lblDefenderStatus').textContent.includes('ยังไม่ได้ยกเว้น')")
    check('click opens Settings > Windows Defender', w.locator('#btnSettingsApplyDefender').is_visible())
    if shot: w.screenshot(path=shot + '_settings.png')
    w.locator('#btnSettingsApplyDefender').click(); w.wait_for_function("document.getElementById('lblDefenderStatus').textContent.includes('ยกเว้นเรียบร้อย')", timeout=8000)
    g.locator('#btnRailExclusion').wait_for(state='hidden', timeout=10000); g.locator('#btnRailUpdate').wait_for(state='visible', timeout=10000)
    check('fixed: the warning goes away and the update check runs by itself', len(asked) >= 1)
    # moved while a page is open: the update window stays locked and the warning returns
    for f in M.state_files():
        if f.is_file(): f.write_text(json.dumps({'excluded_path': r'Z:\old\place', 'status': 'active'}), encoding='utf-8')
    g.locator('#btnRailExclusion').wait_for(state='visible', timeout=10000); g.wait_for_function("document.getElementById('btnRailExclusion').title.includes('ถูกย้าย')", timeout=8000)
    check('folder moved: the warning comes back and says so', not g.locator('#btnRailUpdate').is_visible())
    g.evaluate("showFastUpdateModal()"); g.wait_for_timeout(5000)
    check('the update window stays locked after its status poll', g.locator('#btnConfirmFastUpdate').is_disabled()); g.evaluate("closeFastUpdateModal()")
    check('closing it does not bring the update button back', not g.locator('#btnRailUpdate').is_visible())
    r = g.evaluate("async()=>[(await (await fetch('/api/apply-update',{method:'POST'})).json()).status,(await (await fetch('/api/updater/start-download',{method:'POST',body:'{}'})).json()).update_info.status]")
    check('the program itself refuses too', r == ['needs_exclusion', 'needs_exclusion'], str(r)); check('no script errors', not errs, str(errs)[:200])
print('ALL PASS' if all(res) else 'SOME FAILED', len(res)); os._exit(0 if all(res) else 1)
