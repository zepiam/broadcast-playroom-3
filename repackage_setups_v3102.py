"""Rebuild the standalone Lite/Full setup zips at v3.102.

Same result as a user's app after updating: the v3.54 base folders (same frozen exe as installed apps)
+ the published, SHA-256-verified patch-v3.102-<edition>.zip extracted over the folder and _internal
(exactly what updater.apply_update_patch does). Old zips are kept as *.v3.54.zip. No upload here.
"""
import hashlib, json, os, shutil, subprocess, sys, time, zipfile
from pathlib import Path
sys.stdout.reconfigure(encoding='utf-8')

ROOT = Path(__file__).resolve().parent
VERSION = '3.102'
PATCHES = Path(sys.argv[1])                 # folder with GitHub-lite.zip / GitHub-full.zip downloaded + checked against version.json
SEVEN_ZIP = Path(r'C:\Program Files\7-Zip\7z.exe')
OUT = ROOT / 'dist_releases'
TARGETS = [('lite', ROOT / 'build_trials' / 'lite' / 'BroadcastPlayroom3-Lite'),
           ('full', ROOT / 'build_trials' / 'full' / 'BroadcastPlayroom3-Full')]
CACHE_DIRS = {'__pycache__', 'browser_profile', 'browser_profile_edge', 'webview_data', 'Cache', 'Code Cache', 'GPUCache', 'ShaderCache', 'DawnCache'}
PRIVATE = ('event_alerts.json', 'user_roster.json', 'composer_layout.json', '.dat', 'platform_settings.json', 'log.txt')

def sha(p):
    h = hashlib.sha256()
    with open(p, 'rb') as f:
        for b in iter(lambda: f.read(1 << 20), b''): h.update(b)
    return h.hexdigest()

vj = json.loads((PATCHES / 'version.json').read_text(encoding='utf-8'))
assert vj['version'] == VERSION, vj['version']
for edition, folder in TARGETS:
    patch = PATCHES / f'GitHub-{edition}.zip'
    assert sha(patch) == vj['patches'][edition]['sha256'], f'{patch.name}: SHA-256 does not match version.json'
    print(f'\n=== {edition}: patch SHA-256 OK -> {folder}')
    with zipfile.ZipFile(patch) as zf:
        for m in zf.namelist():
            n = os.path.normpath(m)
            assert not n.startswith('..') and not os.path.isabs(n), m
        zf.extractall(folder); zf.extractall(folder / '_internal')
    for r, dirs, _ in os.walk(folder, topdown=False):
        for d in dirs:
            if d in CACHE_DIRS: shutil.rmtree(Path(r) / d, ignore_errors=True)
    v = json.loads((folder / 'version.json').read_text(encoding='utf-8'))['version']
    pv = json.loads((folder / 'package.json').read_text(encoding='utf-8'))['version']
    title_ok = all(f'Broadcast Playroom v{VERSION}' in (folder / sub / 'index.html').read_text(encoding='utf-8', errors='replace') for sub in ('dist', '_internal/dist'))
    cur = next((l for l in (folder / 'updater.py').read_text(encoding='utf-8').splitlines() if l.startswith('CURRENT_VERSION')), '')
    print(f'  version.json {v} | package.json {pv} | {cur} | dist titles v{VERSION}: {title_ok}')
    assert v == VERSION and pv == VERSION and f'"{VERSION}"' in cur and title_ok
    priv = [str(p.relative_to(folder)) for p in folder.rglob('*') if p.is_file() and p.name.endswith(PRIVATE) and p.name != 'icudtl.dat']
    print('  private-looking files:', priv or 'none')
    assert not priv, priv
    dst = OUT / f'BroadcastPlayroom3-{edition.capitalize()}.zip'
    bak = OUT / f'BroadcastPlayroom3-{edition.capitalize()}.v3.54.zip'
    if dst.exists() and not bak.exists(): dst.rename(bak)
    elif dst.exists(): dst.unlink()
    t0 = time.time()
    subprocess.run([str(SEVEN_ZIP), 'a', '-tzip', '-mx=5', '-r', str(dst), '*'], cwd=folder, check=True, stdout=subprocess.DEVNULL)
    print(f'  [OK] {dst} ({dst.stat().st_size / 1e6:.0f} MB, {time.time() - t0:.0f} s) sha256 {sha(dst)}')
print('\nDONE')
