"""A test script that forgets to patch the data paths must still never write the owner's real viewer list or
platform settings. Run directly (python tests/verify_test_data_isolation.py): every write must land in a temp folder."""
import os, sys, subprocess, tempfile
from pathlib import Path
sys.dont_write_bytecode = True; sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT)); os.chdir(ROOT)
res = []
def check(name, ok, detail=''):
    res.append(bool(ok)); print(('PASS ' if ok else 'FAIL ') + name + (f'  [{detail}]' if detail else ''), flush=True)
fake_lad = Path(tempfile.mkdtemp(prefix='bp3-fake-localappdata-'))   # stands in for the real %LOCALAPPDATA%
os.environ['LOCALAPPDATA'] = str(fake_lad)
import launch_dev
tmp = str(Path(tempfile.gettempdir()).resolve()).lower()
paths = launch_dev._get_user_roster_paths() + launch_dev._get_platform_settings_paths()
check('started from tests/: data goes to a temp folder', launch_dev._BP3_TEST_DATA is not None and all(str(p.resolve()).lower().startswith(tmp) and 'bp3-test-data-' in str(p) for p in paths), [str(p) for p in paths])
launch_dev._save_user_roster([{'username': 'isolation_probe', 'platform': 'Twitch', 'count': 1, 'lastSeen': 1}])
launch_dev._save_platform_settings({'auto_connect': False}) if hasattr(launch_dev, '_save_platform_settings') else None
written = [str(p) for p in fake_lad.rglob('*') if p.is_file()]
check('nothing written to LOCALAPPDATA (no backup copy either)', not written, written)
check('viewer saved in the temp list', any(u.get('username') == 'isolation_probe' for u in launch_dev._load_user_roster()))
real_data = [str(p) for p in (Path(launch_dev.DATA_ROOT) / 'user_roster.json',) if 'isolation_probe' in (p.read_text(encoding='utf-8', errors='ignore') if p.is_file() else '')]
check('real data folder untouched', not real_data, real_data)
# the app started normally is NOT redirected
code = "import sys;sys.argv=['launch_dev.py'];sys.path.insert(0,r'%s');import launch_dev;print(launch_dev._BP3_TEST_DATA)" % ROOT
out = subprocess.run([sys.executable, '-c', code], capture_output=True, text=True, cwd=str(ROOT), env={**{k: v for k, v in os.environ.items() if k != 'BP3_TEST_ISOLATE'}, 'LOCALAPPDATA': str(fake_lad)}, timeout=120).stdout.strip().splitlines()
check('normal app start keeps the real data folder', out and out[-1] == 'None', out[-1:] if out else out)
print('ALL PASS' if all(res) else 'SOME FAILED'); os._exit(0 if all(res) else 1)
