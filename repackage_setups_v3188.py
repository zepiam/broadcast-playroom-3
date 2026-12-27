"""Rebuild the Lite/Full install zips and the Setup installer at v3.188 in dist_releases/ (overwriting the old ones; no
extra copy folder, the owner's request). Nothing is uploaded.

Zips = the base frozen folders (same exe as installed apps) + the published, SHA-256-verified patches/patch-v3.188-<edition>.zip
extracted over the folder and _internal (exactly what updater.apply_update_patch does).
usage: python repackage_setups_v3188.py lite|full   -> dist_releases/BroadcastPlayroom3-<Edition>.zip.new (test it first)
       python repackage_setups_v3188.py setup       -> Setup.exe
       python repackage_setups_v3188.py finish      -> the .new zips replace the old ones, SHA256.txt is written
"""
import hashlib, json, os, shutil, subprocess, sys, time, zipfile
from pathlib import Path
sys.stdout.reconfigure(encoding='utf-8')

ROOT = Path(__file__).resolve().parent
VERSION = '3.188'
SEVEN_ZIP = r'C:\Program Files\7-Zip\7z.exe'
OUT = ROOT / 'dist_releases'
CACHE_DIRS = {'__pycache__', 'browser_profile', 'browser_profile_edge', 'webview_data', 'Cache', 'Code Cache', 'GPUCache', 'ShaderCache', 'DawnCache'}
PRIVATE = ('event_alerts.json', 'composer_layout.json', '.dat', 'platform_settings.json', 'log.txt', 'ui_lang.json', 'defender_state.json',
           'hiwdo_seen.json', '.env', 'cookies.sqlite', 'men9ch.enable')


def sha(p):
    h = hashlib.sha256()
    with open(p, 'rb') as f:
        for b in iter(lambda: f.read(1 << 20), b''): h.update(b)
    return h.hexdigest()


def is_private(rel):
    n = rel.name.lower(); up = [x.lower() for x in rel.parts[:-1]]
    if n == 'icudtl.dat': return False
    return n.endswith(PRIVATE) or n.startswith('user_roster') or (bool(up) and up[0] in ('data', 'log', 'settings_backup')) or 'playroom_uploads' in up


def pack(edition):
    folder = ROOT / 'build_trials' / edition / f'BroadcastPlayroom3-{edition.capitalize()}'
    vj = json.loads((ROOT / 'version.json').read_text(encoding='utf-8'))
    assert vj['version'] == VERSION, vj['version']
    patch = ROOT / 'patches' / f'patch-v{VERSION}-{edition}.zip'
    assert sha(patch) == vj['patches'][edition]['sha256'], f'{patch.name}: SHA-256 does not match version.json'
    print(f'=== {edition}: patch SHA-256 OK -> {folder}', flush=True)
    with zipfile.ZipFile(patch) as zf:
        for m in zf.namelist():
            n = os.path.normpath(m)
            assert not n.startswith('..') and not os.path.isabs(n), m
        zf.extractall(folder); zf.extractall(folder / '_internal')
    for r, dirs, _ in os.walk(folder, topdown=False):
        for d in dirs:
            if d in CACHE_DIRS: shutil.rmtree(Path(r) / d, ignore_errors=True)
    for f in ('version.json', 'package.json'):
        for sub in ('', '_internal'):
            assert json.loads((folder / sub / f).read_text(encoding='utf-8'))['version'] == VERSION, (sub, f)
    for sub in ('dist', '_internal/dist'):
        assert f'Broadcast Playroom v{VERSION}' in (folder / sub / 'index.html').read_text(encoding='utf-8', errors='replace'), sub
        for f in ('i18n.js', 'i18n_en.js', 'first_setup.js', 'app_dialog.js', 'game_ranks.js', 'popup_commands.js', 'tutorial.js'): assert (folder / sub / f).is_file(), (sub, f)
    priv = [str(p.relative_to(folder)) for p in folder.rglob('*') if p.is_file() and is_private(p.relative_to(folder))]
    print('  private-looking files:', priv or 'none', flush=True)
    assert not priv, priv
    dst = OUT / f'BroadcastPlayroom3-{edition.capitalize()}.zip.new'
    if dst.exists(): dst.unlink()
    t0 = time.time()
    subprocess.run([SEVEN_ZIP, 'a', '-tzip', '-mx=5', '-r', '-xr!*.bak', str(dst), '*'], cwd=folder, check=True, stdout=subprocess.DEVNULL)
    print(f'  [OK] {dst.name} ({dst.stat().st_size / 1e6:.0f} MB, {time.time() - t0:.0f} s)', flush=True)


step = sys.argv[1]
if step in ('lite', 'full'): pack(step)
elif step == 'setup':
    subprocess.run([sys.executable, str(ROOT / 'build_setup_installer.py')], cwd=ROOT, check=True)
    f = OUT / 'BroadcastPlayroom3-Setup.exe'
    assert time.time() - f.stat().st_mtime < 900, 'Setup.exe was not rebuilt'
elif step == 'finish':
    names = ['BroadcastPlayroom3-Lite.zip', 'BroadcastPlayroom3-Full.zip']
    for n in names: assert (OUT / (n + '.new')).is_file(), n
    for n in names: os.replace(OUT / (n + '.new'), OUT / n)
    lines = [f'{n}  {(OUT / n).stat().st_size / 1e6:.0f} MB  sha256 {sha(OUT / n)}' for n in names + ['BroadcastPlayroom3-Setup.exe']]
    (OUT / 'SHA256.txt').write_text('\n'.join(lines) + '\n', encoding='utf-8')
    print('\n'.join(lines))
