"""defender_helper.py — Windows Defender exclusion for the app folder (one click, shared by the installer and the app).
The exclusion is recorded only when it really took effect: the elevated step adds the folder, then reads Defender's own
list back. Declining the Windows (UAC) prompt or an error records nothing, so the app keeps offering the button.
When Defender is not the active antivirus, there is nothing to exclude and that is recorded as done.
"""
import json
import os
import subprocess
import sys
import tempfile
import threading
import time
from datetime import datetime
from pathlib import Path
from typing import Iterable, Optional, Tuple

EXES = ('BroadcastPlayroom3-Lite.exe', 'BroadcastPlayroom3-Full.exe', 'Broadcast Playroom Lite.exe', 'Broadcast Playroom Full.exe')

# exit codes of the elevated step
OK, DECLINED, FAILED, NOT_LISTED, DEFENDER_OFF = 0, 1, 2, 3, 4

_PS1 = r"""
param([string]$Root, [string]$Exes)
$ErrorActionPreference = 'Stop'
try {
  $st = Get-MpComputerStatus -ErrorAction Stop
  if (-not $st.AntivirusEnabled) { exit 4 }
} catch { exit 4 }
try {
  Add-MpPreference -ExclusionPath $Root
  foreach ($e in ($Exes -split '\|')) { if ($e) { Add-MpPreference -ExclusionProcess $e } }
  $list = @((Get-MpPreference).ExclusionPath)
  foreach ($p in $list) { if ($p -and ($p.TrimEnd('\') -ieq $Root.TrimEnd('\'))) { exit 0 } }
  exit 3
} catch { exit 2 }
"""


# read-only, needs no admin rights: is Defender the working antivirus on this PC right now?
_PS_ACTIVE = "try { $s = Get-MpComputerStatus -ErrorAction Stop; if ($s.AntivirusEnabled) { exit 10 } else { exit 4 } } catch { exit 4 }"


class DefenderExclusionManager:
    """Exclusion state and the one-click elevated step."""

    _active_lock = threading.Lock()
    _active = (0.0, None)   # (valid until, answer)

    @classmethod
    def defender_active(cls) -> Optional[bool]:
        """True / False, or None when Windows did not answer. Remembered for 10 minutes (1 minute for no answer)."""
        with cls._active_lock:
            until, answer = cls._active
            if time.monotonic() < until:
                return answer
            try:
                code = subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-Command", _PS_ACTIVE], capture_output=True,
                                      timeout=15, creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0)).returncode
                answer = {10: True, DEFENDER_OFF: False}.get(code)
            except Exception:
                answer = None
            cls._active = (time.monotonic() + (60 if answer is None else 600), answer)
            return answer

    @classmethod
    def updates_allowed(cls) -> bool:
        """The app looks for, downloads and installs updates only while this folder is safe from Defender."""
        return bool(cls.get_status_info()['is_excluded'])

    @staticmethod
    def get_app_info() -> Tuple[Path, str]:
        """The running app's folder and exe name."""
        if getattr(sys, 'frozen', False):
            exe_path = Path(sys.executable).resolve()
            return exe_path.parent, exe_path.name
        app_dir = Path(__file__).resolve().parent
        exe_name = Path(sys.argv[0]).name
        if not exe_name.lower().endswith(".exe"):
            exe_name = f"{app_dir.name}.exe"
        return app_dir, exe_name

    @staticmethod
    def get_state_file() -> Path:
        """The main record, in LocalAppData."""
        base = Path(os.environ.get('LOCALAPPDATA') or Path.home() / 'AppData' / 'Local') / 'BroadcastPlayroom3'
        base.mkdir(parents=True, exist_ok=True)
        return base / 'defender_state.json'

    @classmethod
    def state_files(cls, root: Optional[Path] = None) -> list:
        """Where the record may be: LocalAppData, and the install's shared data folder (the installer writes both,
        so an install run under another Windows account is still found)."""
        files = [cls.get_state_file()]
        app_dir, _ = cls.get_app_info()
        for base in ([Path(root)] if root else []) + [app_dir.parent, app_dir]:
            files.append(Path(base) / 'data' / 'defender_state.json')
        out, seen = [], set()
        for f in files:
            k = os.path.normcase(str(f))
            if k not in seen:
                seen.add(k); out.append(f)
        return out

    @classmethod
    def get_status_info(cls) -> dict:
        """Current exclusion status for the running folder."""
        app_dir, exe_name = cls.get_app_info()
        saved_path = applied_at = None
        best, was_off = 'not_configured', False
        for f in cls.state_files():
            try:
                if not f.is_file():
                    continue
                data = json.loads(f.read_text(encoding='utf-8'))
                if data.get('status') not in (None, 'active', 'defender_off'):
                    continue
                st = cls.check_relocation_status(data.get('excluded_path'))
                if st == 'active' or (best == 'not_configured' and st == 'relocated'):
                    best, saved_path, applied_at = st, data.get('excluded_path'), data.get('applied_at')
                if st == 'active':
                    was_off = data.get('status') == 'defender_off'
                    if not was_off:
                        break
            except Exception:
                continue
        if best != 'active' or was_off:
            # no exclusion here: fine only while Defender is not the antivirus on this PC
            running = cls.defender_active()
            if running is False or (running is None and was_off):
                best = 'defender_off'
            elif was_off:
                best, saved_path, applied_at = 'not_configured', None, None
        return {
            'is_excluded': best in ('active', 'defender_off'),
            'status': best,
            'current_dir': str(app_dir),
            'saved_path': str(saved_path) if saved_path else None,
            'applied_at': applied_at,
            'exe_name': exe_name,
        }

    @classmethod
    def save_exclusion_state(cls, path: Optional[Path] = None, status: str = 'active', extra_files: Iterable[Path] = ()):
        """Record that this folder is excluded (or that Defender is off)."""
        if path is None:
            path, _ = cls.get_app_info()
        data = {'excluded_path': str(path), 'applied_at': datetime.now().isoformat(timespec='seconds'), 'status': status}
        for f in [cls.get_state_file()] + list(extra_files):
            try:
                Path(f).parent.mkdir(parents=True, exist_ok=True)
                Path(f).write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding='utf-8')
            except Exception as e:
                print(f"Error saving exclusion state: {e}")

    @staticmethod
    def check_relocation_status(saved_path: Optional[str]) -> str:
        """'not_configured' / 'relocated' (folder moved) / 'active' (covers the running folder)."""
        if not saved_path:
            return "not_configured"
        current_dir, _ = DefenderExclusionManager.get_app_info()
        norm_current = os.path.normpath(str(current_dir)).lower()
        norm_saved = os.path.normpath(str(saved_path)).lower()
        if norm_current == norm_saved or norm_current.startswith(norm_saved + os.sep):
            return "active"
        return "relocated"

    @staticmethod
    def run_elevated_exclusion(root: Path, timeout: float = 300, runner=None) -> int:
        """Show the Windows permission prompt and add the exclusion; waits for the answer.
        Returns OK / DECLINED / FAILED / NOT_LISTED / DEFENDER_OFF."""
        root = str(Path(root))
        ps1 = Path(tempfile.gettempdir()) / f"bp3_defender_{os.getpid()}.ps1"
        try:
            ps1.write_text(_PS1, encoding='utf-8-sig')
            q = lambda s: s.replace("'", "''")
            outer = (
                "try { $p = Start-Process powershell -Verb RunAs -Wait -PassThru -WindowStyle Hidden "
                f"-ArgumentList @('-NoProfile','-ExecutionPolicy','Bypass','-File','\"{q(str(ps1))}\"','-Root','\"{q(root)}\"','-Exes','\"{q('|'.join(EXES))}\"'); "
                "exit $p.ExitCode } catch { exit 1 }"
            )
            run = runner or (lambda cmd: subprocess.run(cmd, capture_output=True, timeout=timeout,
                                                        creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0)).returncode)
            return int(run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", outer]))
        except subprocess.TimeoutExpired:
            return DECLINED
        except Exception as e:
            print(f"Error launching elevation: {e}")
            return FAILED
        finally:
            try:
                ps1.unlink()
            except Exception:
                pass

    @classmethod
    def apply_for(cls, root: Path, extra_files: Iterable[Path] = (), runner=None) -> int:
        """Run the elevated step for `root` and record it only when it worked."""
        code = cls.run_elevated_exclusion(root, runner=runner)
        if code == OK:
            cls.save_exclusion_state(root, 'active', extra_files)
        elif code == DEFENDER_OFF:
            cls.save_exclusion_state(root, 'defender_off', extra_files)
        return code

    @classmethod
    def apply_one_click_exclusion(cls) -> bool:
        """The in-app button: excludes the install folder (the parent holding lite/full/data when installed)."""
        app_dir, _ = cls.get_app_info()
        root = app_dir.parent if (app_dir.parent / 'data').is_dir() and app_dir.name.lower() in ('lite', 'full') else app_dir
        code = cls.apply_for(root, [Path(root) / 'data' / 'defender_state.json'])
        return code in (OK, DEFENDER_OFF)

    @staticmethod
    def open_windows_security():
        """Open Windows Security (manual fallback)."""
        try:
            os.system("start windowsdefender:")
        except Exception:
            pass
