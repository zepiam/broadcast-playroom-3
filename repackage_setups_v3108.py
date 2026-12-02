"""Rebuild the standalone Lite/Full install zips and the Setup installer at v3.108 in dist_releases/ (overwriting the
old ones; no extra copy folder, the owner's request) and upload them to Hugging Face.

Zips = the base frozen folders (same exe as installed apps) + the published, SHA-256-verified patch-v3.108-<edition>.zip
extracted over the folder and _internal (exactly what updater.apply_update_patch does).
usage: python repackage_setups_v3108.py <folder with GitHub-lite.zip, GitHub-full.zip and version.json from the release>
"""
import hashlib, json, os, shutil, subprocess, sys, time, zipfile
from pathlib import Path
sys.stdout.reconfigure(encoding='utf-8')

ROOT = Path(__file__).resolve().parent
VERSION = '3.108'
PATCHES = Path(sys.argv[1])
SEVEN_ZIP = Path(r'C:\Program Files\7-Zip\7z.exe')
OUT = ROOT / 'dist_releases'
TARGETS = [('lite', ROOT / 'build_trials' / 'lite' / 'BroadcastPlayroom3-Lite'),
           ('full', ROOT / 'build_trials' / 'full' / 'BroadcastPlayroom3-Full')]
CACHE_DIRS = {'__pycache__', 'browser_profile', 'browser_profile_edge', 'webview_data', 'Cache', 'Code Cache', 'GPUCache', 'ShaderCache', 'DawnCache'}
PRIVATE = ('event_alerts.json', 'user_roster.json', 'composer_layout.json', '.dat', 'platform_settings.json', 'log.txt', 'ui_lang.json', 'defender_state.json')


def sha(p):
    h = hashlib.sha256()
    with open(p, 'rb') as f:
        for b in iter(lambda: f.read(1 << 20), b''): h.update(b)
    return h.hexdigest()


vj = json.loads((PATCHES / 'version.json').read_text(encoding='utf-8'))
assert vj['version'] == VERSION, vj['version']
made = []
for edition, folder in TARGETS:
    patch = PATCHES / f'GitHub-{edition}.zip'
    assert sha(patch) == vj['patches'][edition]['sha256'], f'{patch.name}: SHA-256 does not match version.json'
    print(f'\n=== {edition}: patch SHA-256 OK -> {folder}', flush=True)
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
    i18n_ok = all((folder / sub / f).is_file() for sub in ('dist', '_internal/dist') for f in ('i18n.js', 'i18n_en.js', 'ask_live_panel.js', 'ask_history.js'))
    defender_ok = 'run_elevated_exclusion' in (folder / '_internal' / 'defender_helper.py').read_text(encoding='utf-8')         and '_ask_history_save' in (folder / '_internal' / 'launch_dev.py').read_text(encoding='utf-8')
    print(f'  version {v} | package {pv} | titles {title_ok} | English + ASK files {i18n_ok} | Defender helper + ASK history backend {defender_ok}', flush=True)
    assert v == VERSION and pv == VERSION and title_ok and i18n_ok and defender_ok
    priv = [str(p.relative_to(folder)) for p in folder.rglob('*') if p.is_file() and (p.name.endswith(PRIVATE) and p.name != 'icudtl.dat' or 'log' in p.relative_to(folder).parts[:-1] and p.parent.name in ('chat', 'ask'))]
    print('  private-looking files:', priv or 'none', flush=True)
    assert not priv, priv
    dst = OUT / f'BroadcastPlayroom3-{edition.capitalize()}.zip'
    if dst.exists(): dst.unlink()
    t0 = time.time()
    subprocess.run([str(SEVEN_ZIP), 'a', '-tzip', '-mx=5', '-r', str(dst), '*'], cwd=folder, check=True, stdout=subprocess.DEVNULL)
    print(f'  [OK] {dst.name} ({dst.stat().st_size / 1e6:.0f} MB, {time.time() - t0:.0f} s)', flush=True)
    made.append(dst)

print('\n=== Setup installer', flush=True)
subprocess.run([sys.executable, str(ROOT / 'build_setup_installer.py')], cwd=ROOT, check=True)
setup = OUT / 'BroadcastPlayroom3-Setup.exe'
assert setup.is_file() and time.time() - setup.stat().st_mtime < 900, 'Setup.exe was not rebuilt'
made.append(setup)

print('\n=== Hugging Face upload', flush=True)
from huggingface_hub import HfApi
api = HfApi()
for f in made:
    t0 = time.time()
    api.upload_file(path_or_fileobj=str(f), path_in_repo=f.name, repo_id='men9ch/broadcast-playroom-3', repo_type='model',
                    commit_message=f'v{VERSION} install files: {f.name}')
    print(f'  [OK] {f.name} uploaded ({time.time() - t0:.0f} s)', flush=True)

lines = [f'{f.name}  {f.stat().st_size / 1e6:.0f} MB  sha256 {sha(f)}' for f in made]
(OUT / 'SHA256.txt').write_text('\n'.join(lines) + '\n', encoding='utf-8')
print('\n'.join(lines))
print('\nDONE ->', OUT)
