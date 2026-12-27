"""Windows Defender exclusion (installer and in-app button): recorded only when it really worked.
No real permission prompt is shown: the elevated step is faked, and the PowerShell parts are syntax-checked and run
without elevation (where Defender refuses, which must count as not done)."""
import json, os, subprocess, sys, tempfile
from pathlib import Path
sys.dont_write_bytecode = True; sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT)); os.chdir(ROOT)
fake_lad = Path(tempfile.mkdtemp(prefix='bp3-def-lad-')); os.environ['LOCALAPPDATA'] = str(fake_lad)
import defender_helper as dh
M = dh.DefenderExclusionManager
res = []
def check(name, ok, detail=''):
    res.append(bool(ok)); print(('PASS ' if ok else 'FAIL ') + name + (f'  [{detail}]' if detail else ''), flush=True)
inst = Path(tempfile.mkdtemp(prefix='bp3-def-root-')); (inst / 'lite').mkdir(); (inst / 'data').mkdir()
M.get_app_info = staticmethod(lambda: (inst / 'lite', 'BroadcastPlayroom3-Lite.exe'))   # as if the installed Lite app runs
lad_state = fake_lad / 'BroadcastPlayroom3' / 'defender_state.json'; data_state = inst / 'data' / 'defender_state.json'
def clear():
    for f in (lad_state, data_state):
        try: f.unlink()
        except FileNotFoundError: pass
M.defender_active = classmethod(lambda cls: True)
check('fresh install without the exclusion: app asks', M.get_status_info()['is_excluded'] is False)
seen = []
for code, want, label in [(dh.DECLINED, False, 'permission prompt declined'), (dh.FAILED, False, 'Defender refused'),
                          (dh.NOT_LISTED, False, 'added but not in Defender list'), (dh.OK, True, 'added and confirmed'),
                          (dh.DEFENDER_OFF, True, 'Defender is not the active antivirus')]:
    clear()
    got = M.apply_for(inst, [data_state], runner=lambda cmd, c=code: (seen.append(cmd), c)[1])
    M.defender_active = classmethod(lambda cls, c=code: c != dh.DEFENDER_OFF)   # the app asks Windows live whether Defender runs
    info = M.get_status_info()
    check(f'{label}: recorded as excluded = {want}', got == code and info['is_excluded'] is want and (lad_state.is_file() is want) and (data_state.is_file() is want), str(info['status']))
M.defender_active = classmethod(lambda cls: True)
cmd = seen[-1]
check('the elevated step asks Windows for permission and waits for it', '-Verb RunAs' in cmd[-1] and '-Wait' in cmd[-1] and '-PassThru' in cmd[-1])
# record only in the install's data folder (e.g. installer ran under another Windows account): still found
clear(); M.save_exclusion_state(inst, 'active', []); lad_state.unlink(); data_state.write_text(json.dumps({'excluded_path': str(inst), 'status': 'active'}), encoding='utf-8')
check("record in the install's data folder is enough", M.get_status_info()['is_excluded'] is True)
clear(); data_state.write_text(json.dumps({'excluded_path': r'Z:\somewhere\else', 'status': 'active'}), encoding='utf-8')
check('record for another folder: shown as moved, app asks', M.get_status_info()['status'] == 'relocated' and not M.get_status_info()['is_excluded'])
# the in-app button covers the whole install folder (lite, full and data), not just the exe folder
clear(); roots = []
orig = M.apply_for
M.apply_for = classmethod(lambda cls, root, extra=(), runner=None: (roots.append(Path(root)), dh.OK)[1])
ok = M.apply_one_click_exclusion(); M.apply_for = orig
check('in-app button excludes the install folder (parent of lite/full)', ok and roots and roots[0] == inst, str(roots))
# PowerShell: both scripts parse; the elevated script run WITHOUT elevation must not report success
ps1 = Path(tempfile.gettempdir()) / 'bp3_def_check.ps1'; ps1.write_text(dh._PS1, encoding='utf-8-sig')
parse = "$e=$null;[void][System.Management.Automation.Language.Parser]::ParseFile('%s',[ref]$null,[ref]$e);if($e.Count){$e|%%{$_.Message};exit 1}" % str(ps1)
r = subprocess.run(['powershell', '-NoProfile', '-Command', parse], capture_output=True, text=True, timeout=60)
check('elevated script has no syntax errors', r.returncode == 0, (r.stdout or r.stderr).strip()[:200])
captured = []
dh.DefenderExclusionManager.run_elevated_exclusion(inst, runner=lambda c: (captured.append(c), 0)[1])
outer = captured[0][-1].replace("'", "''")
r = subprocess.run(['powershell', '-NoProfile', '-Command', "$e=$null;[void][System.Management.Automation.Language.Parser]::ParseInput('%s',[ref]$null,[ref]$e);exit $e.Count" % outer], capture_output=True, text=True, timeout=60)
check('outer command has no syntax errors', r.returncode == 0, (r.stdout or r.stderr).strip()[:200])
r = subprocess.run(['powershell', '-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', str(ps1), '-Root', str(inst), '-Exes', 'x.exe'], capture_output=True, text=True, timeout=90)
check('run without admin rights: not reported as done', r.returncode in (dh.FAILED, dh.DEFENDER_OFF, dh.NOT_LISTED), f'exit {r.returncode}')
ps1.unlink()
print('ALL PASS' if all(res) else 'SOME FAILED'); os._exit(0 if all(res) else 1)
