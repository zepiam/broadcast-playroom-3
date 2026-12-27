"""Setup's window can install an edition again over itself (repair). Fake folders, no download, no shortcuts, no Defender change.
usage: python verify_setup_repair.py [folder for screenshots]"""
import os, subprocess, sys, tempfile, zipfile
from pathlib import Path
sys.stdout.reconfigure(encoding='utf-8'); sys.dont_write_bytecode = True
T = Path(tempfile.mkdtemp(prefix='bp3-setup-')); os.environ['QT_QPA_PLATFORM'] = 'offscreen'
for k in ('LOCALAPPDATA', 'APPDATA', 'TEMP', 'TMP', 'USERPROFILE'): (T / k).mkdir(); os.environ[k] = str(T / k)
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import installer_gui as g
from PySide6.QtCore import QEvent, QPointF, Qt
from PySide6.QtGui import QFontDatabase, QMouseEvent
res = []; shots = Path(sys.argv[1]) if len(sys.argv) > 1 else None
def check(n, ok, d=''): res.append(bool(ok)); print(('PASS ' if ok else 'FAIL ') + n + (f'  [{d}]' if d else ''), flush=True)
app = g.QApplication([])
for f in ('segoeui.ttf', 'segoeuib.ttf', 'LeelawUI.ttf', 'LeelaUIb.ttf', 'tahoma.ttf', 'seguiemj.ttf'): QFontDatabase.addApplicationFont('C:/Windows/Fonts/' + f)
g.UI_LANG = 'th'; w = g.SetupWindow(); w.show()
def click(card): card.mousePressEvent(QMouseEvent(QEvent.MouseButtonPress, QPointF(5, 5), QPointF(5, 5), Qt.LeftButton, Qt.LeftButton, Qt.NoModifier)); app.processEvents()
def shot(n):
    app.processEvents()
    if shots: w.grab().save(str(shots / (n + '.png')))
root = T / 'BroadcastPlayroom3'; lite, full = root / 'lite/BroadcastPlayroom3-Lite.exe', root / 'full/BroadcastPlayroom3-Full.exe'
w.txt_dir.setText(str(root)); app.processEvents()
check('new folder: a normal install', 'เริ่มการติดตั้ง' in w.btn_install.text() and w.btn_install.isEnabled())
lite.parent.mkdir(parents=True); lite.write_bytes(b'x'); w._update_paths_preview()
check('Lite is there: Full is offered as before', w.selected_edition == 'full' and 'เพิ่มเติม' in w.btn_install.text())
click(w.card_lite); shot('repair_lite')
check('click on Lite: repair is offered', w.selected_edition == 'lite' and 'ซ่อม Lite' in w.btn_install.text() and w.btn_install.isEnabled() and w.card_lite.is_selected and not w.card_full.is_selected)
check('it says the data stays', 'ข้อมูลเดิมยังอยู่ครบ' in w.lbl_path_tree.text())
click(w.card_full); check('click on Full again: add it', w.selected_edition == 'full' and 'เพิ่มเติม' in w.btn_install.text())
full.parent.mkdir(); full.write_bytes(b'x'); w._picked = None; w._update_paths_preview(); shot('both')
check('both are there: choose one first', not w.btn_install.isEnabled() and not w.card_full.is_selected and not w.card_lite.is_selected)
click(w.card_full); check('both are there: Full can be repaired', w.btn_install.isEnabled() and 'ซ่อม Full' in w.btn_install.text())
w.txt_dir.setText(str(T / 'other' / 'BroadcastPlayroom3')); app.processEvents()
check('another folder: back to a normal install', 'เริ่มการติดตั้ง' in w.btn_install.text() and w.btn_install.isEnabled())
g.UI_LANG = 'en'; w.txt_dir.setText(str(root)); app.processEvents(); click(w.card_lite); shot('repair_en')
check('English', w.btn_install.text().endswith('Repair Lite'), w.btn_install.text()); g.UI_LANG = 'th'
# the repair itself
(root / 'data').mkdir(exist_ok=True); (root / 'data/user_roster.json').write_text('mine'); z = T / 'z.zip'
with zipfile.ZipFile(z, 'w') as f: f.writestr('BroadcastPlayroom3-Lite.exe', 'new' * 200); f.writestr('_internal/a.dll', 'dll')
g.time.sleep = lambda s: None; isfile = os.path.isfile; g.os.path.isfile = lambda p: False if str(p).endswith(('BroadcastPlayroom3-Lite.zip', 'BroadcastPlayroom3-Full.zip')) else isfile(p)
got = []
def run():
    done = []; got.clear(); g.InstallWorker._download_file = lambda s, u, d: (got.append(u), g.shutil.copy2(z, d))
    k = g.InstallWorker('lite', str(root), False, False, False, False); k.install_finished.connect(lambda ok, m: done.append((ok, m))); k.run(); return done[0]
ok, m = run(); check('repair puts the files back and keeps the data', ok and (root / 'lite/_internal/a.dll').is_file() and lite.stat().st_size == 600 and (root / 'data/user_roster.json').read_text() == 'mine', m[:60])
g.shutil.copy2(r'C:\Windows\System32\PING.EXE', lite); p = subprocess.Popen([str(lite), '-n', '30', '127.0.0.1'], stdout=subprocess.DEVNULL)
ok, m = run(); check('the app is still open: asks to close it, downloads nothing', not ok and 'ปิดโปรแกรมก่อน' in m and not got, m[:60]); p.kill(); p.wait()
ok, m = run(); check('closed: the repair works', ok, m[:60])
print('ALL PASS' if all(res) else 'SOME FAILED', len(res)); os._exit(0 if all(res) else 1)
