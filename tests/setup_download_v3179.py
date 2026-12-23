"""The installer's own install steps, with a real download: Lite from Hugging Face first, Full from Google Drive first; a dropped download is
never unpacked. Everything goes to a new folder (Windows' user folders are faked, no shortcuts, no Defender change, app not started).
usage: python setup_download_v3179.py <new folder outside the project>"""
import hashlib, os, re, sys, zipfile
from pathlib import Path
sys.stdout.reconfigure(encoding='utf-8'); sys.dont_write_bytecode = True
T = Path(sys.argv[1]); assert not T.exists(); T.mkdir()
for k in ('LOCALAPPDATA', 'APPDATA', 'TEMP', 'TMP', 'USERPROFILE'): (T / ('fake_' + k)).mkdir(); os.environ[k] = str(T / ('fake_' + k))
os.environ['QT_QPA_PLATFORM'] = 'offscreen'
ROOT = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT))
import installer_gui as g
isfile = os.path.isfile; g.os.path.isfile = lambda p: False if str(p).endswith(('BroadcastPlayroom3-Lite.zip', 'BroadcastPlayroom3-Full.zip')) else isfile(p)   # like a user's PC: no zip beside Setup
g.time.sleep = lambda s: None
res = []
def rec(n, ok, d=''): res.append(bool(ok)); print(('PASS ' if ok else 'FAIL ') + n + (f'  [{d}]' if d else ''), flush=True)
HF, GD = 'huggingface.co', 'drive.google.com'
real = g.InstallWorker._download_file; tiny = T / 'tiny.zip'
with zipfile.ZipFile(tiny, 'w') as z: z.writestr('x.txt', 'x')
def run(ed, sub, fake=None):
    calls, said, done = [], [], []
    def dl(self, url, dest):
        calls.append(url.split('/')[2])
        if fake: return fake(len(calls), url, dest)
        real(self, url, dest); calls.append(hashlib.sha256(open(dest, 'rb').read()).hexdigest())
    g.InstallWorker._download_file = dl
    w = g.InstallWorker(ed, str(T / sub), False, False, False, False)
    w.progress_changed.connect(lambda p, a, b: said.append(a)); w.install_finished.connect(lambda ok, m: done.append((ok, m))); w.run()
    return calls, said, done
def ok(dest): g.shutil.copy2(tiny, dest)
def fail_n(n):
    def f(i, url, dest):
        if i <= n: raise RuntimeError('test: no answer')
        ok(dest)
    return f
L_ORDER, F_ORDER = [HF] * 3 + [GD], [GD] + [HF] * 3
for ed, order in (('lite', L_ORDER), ('full', F_ORDER)):
    for n in range(4):
        c, s, d = run(ed, f'{ed}{n}', fail_n(n)); rec(f'{ed}: {n} sources fail -> {order[n]}', c == order[:n + 1] and d[0][0], str(c))
c, s, d = run('lite', 'none', fail_n(9)); rec('no source answers: a clear message, nothing installed', d and not d[0][0] and not (T / 'none/lite/x.txt').exists(), d[0][1][:80])
class Short:
    headers = {'Content-Length': '1000'}; n = 0
    def read(self, k): self.n += 1; return b'a' * 100 if self.n == 1 else b''
    def __enter__(self): return self
    def __exit__(self, *a): pass
uo = g.urllib.request.urlopen; g.urllib.request.urlopen = lambda *a, **k: Short()
try: real(g.InstallWorker('lite', str(T / 's'), False, False, False, False), 'https://huggingface.co/x', str(T / 'short.zip')); rec('a dropped download is refused', False)
except RuntimeError as e: rec('a dropped download is refused', True, str(e))
g.urllib.request.urlopen = uo
class Stop(Exception): pass
class Part:   # the real Google Drive download of Full, stopped after 20 MB
    got = b''
    def __enter__(self): return self
    def __exit__(self, *a): pass
    def write(self, b):
        Part.got += b
        if len(Part.got) > 20_000_000: raise Stop
g.open = lambda *a, **k: Part()
try: real(g.InstallWorker('full', str(T / 'f'), False, False, False, False), g.DOWNLOAD_MIRRORS['full'][0], 'x')
except Stop: pass
del g.open
with open(ROOT / 'dist_releases/BroadcastPlayroom3-Full.zip', 'rb') as f: rec('real download: Full comes from Google Drive and is the v3.179 file (first 20 MB)', len(Part.got) > 20_000_000 and f.read(len(Part.got)) == Part.got, len(Part.got))
c, s, d = run('lite', 'real')
want = re.search(r'Lite\.zip.*sha256 (\w+)', (ROOT / 'dist_releases/SHA256.txt').read_text(encoding='utf-8')).group(1)
rec('real download: from Hugging Face, the v3.179 file', c == [HF, want], str(c)); rec('the screen says where it comes from', any('Hugging Face' in x and 'LITE' in x for x in s))
rec('installed to the end', d and d[0][0] and (T / 'real/lite/BroadcastPlayroom3-Lite.exe').is_file() and '3.179' in (T / 'real/lite/version.json').read_text(encoding='utf-8'), str(d)[:120])
print('ALL PASS' if all(res) else 'SOME FAILED')
