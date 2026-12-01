"""Isolated frozen-backend version smoke test; no update installation/publication."""
import json,os,subprocess,sys,tempfile,time,urllib.request
from pathlib import Path
# usage: verify_release_backend.py [<app exe> [expected version]]
# Without an exe argument (e.g. when a runner passes only an output folder) it checks BP3_PACKAGED_EXE or the extracted Lite test copy.
# The expected version defaults to the release being built (package.json); it used to be hard-coded to the old 3.2 release.
import socket
args=[a for a in sys.argv[1:] if a.lower().endswith('.exe') or a.replace('.','').isdigit()]
exe=Path(next((a for a in args if a.lower().endswith('.exe')),None) or os.environ.get('BP3_PACKAGED_EXE') or r'C:/Users/Meng-PC/AppData/Local/Temp/claude/d6359319445e4d8a/c8794967-2aab-44ad-a2ff-36b57fd54b8d/scratchpad/frozen_test/lite/BroadcastPlayroom3-Lite.exe').resolve()
expected=next((a for a in args if not a.lower().endswith('.exe')),None) or json.loads((Path(__file__).resolve().parents[1]/'package.json').read_text(encoding='utf-8'))['version']
if not exe.is_file():print('SKIP: packaged app not found:',exe);sys.exit(1)
with socket.socket() as probe:
 if probe.connect_ex(('127.0.0.1',8801))==0:print('CANNOT RUN: port 8801 is already in use (another Broadcast Playroom is running); not touching it');sys.exit(1)
with tempfile.TemporaryDirectory(prefix='bp3-release-check-') as tmp:
 env=dict(os.environ,LOCALAPPDATA=tmp,USERPROFILE=tmp,HOME=tmp)
 with (Path(tmp)/'backend.log').open('w',encoding='utf-8') as log:
  process=subprocess.Popen([str(exe),'--headless','--no-splash'],cwd=tmp,env=env,stdout=log,stderr=subprocess.STDOUT,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
  try:
   for attempt in range(90):
    if process.poll() is not None:raise RuntimeError((Path(tmp)/'backend.log').read_text(encoding='utf-8',errors='replace')[-2500:])
    try:
     with urllib.request.urlopen('http://127.0.0.1:8801/api/app-instance',timeout=1) as response:state=json.load(response)
     if state.get('edition')==('full' if 'full' in exe.name.lower() else 'lite'):break
    except OSError:pass
    time.sleep(1)
   else:raise RuntimeError('Backend startup timeout')
   assert json.loads((exe.parent/'version.json').read_text(encoding='utf-8'))['version']==expected,(exe.parent/'version.json')
   with urllib.request.urlopen('http://127.0.0.1:8801/api/version',timeout=3) as response:version=json.load(response)
   assert version['version']==expected,version
   print('PASS frozen backend started; runtime version='+expected+'; instance:',state)
   if os.environ.get('BP3_UI_CHECK')=='1':subprocess.run([sys.executable,str(Path(__file__).with_name('diagnose_installed_ui.py'))],check=True)
  finally:
   process.terminate()
   try:process.wait(timeout=10)
   except subprocess.TimeoutExpired:process.kill();process.wait()
