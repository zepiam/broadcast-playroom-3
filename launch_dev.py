# --- v3.73: packaged builds must prefer app-folder files over stale copies in _internal ---
# package_entry.py puts <exe>/_internal at sys.path[0], so an old _internal/<module>.py
# (left by earlier patches) would shadow the freshly patched <exe>/<module>.py.
import os
import sys as _bp3_sys
try:
    from pathlib import Path as _bp3_Path
    if getattr(_bp3_sys, 'frozen', False):
        _bp3_exe_dir = str(_bp3_Path(_bp3_sys.executable).parent)
        if _bp3_exe_dir in _bp3_sys.path:
            _bp3_sys.path.remove(_bp3_exe_dir)
        _bp3_sys.path.insert(0, _bp3_exe_dir)
except Exception:
    pass
# v3.75: numba is told (by the packaged entry point) to use package_numba_cache.FrozenDataCacheLocator.
# If that module cannot be imported, librosa/numba (needed by RVC pitch extraction) fails to import.
# Fall back to numba's default cache locators in that case.
try:
    import importlib.util as _bp3_iu
    if 'package_numba_cache' in os.environ.get('NUMBA_CACHE_LOCATOR_CLASSES', '') and _bp3_iu.find_spec('package_numba_cache') is None:
        os.environ.pop('NUMBA_CACHE_LOCATOR_CLASSES', None)
except Exception:
    pass
# --- end v3.73 ---
# v3.144: the Input Display key reader that runs as administrator starts this same program with this flag.
# It needs nothing else from the app, so it starts here, before anything heavy loads.
if '--bp3-input-helper' in _bp3_sys.argv:
    import input_monitor as _bp3_im
    _bp3_i = _bp3_sys.argv.index('--bp3-input-helper')
    raise SystemExit(_bp3_im.run_helper(_bp3_sys.argv[_bp3_i + 1:_bp3_i + 3]))

import webbrowser
_orig_webbrowser_open = webbrowser.open

def _safe_webbrowser_open(url, *args, **kwargs):
    if not url or str(url).startswith('about:'):
        return False
    return _orig_webbrowser_open(url, *args, **kwargs)

webbrowser.open = _safe_webbrowser_open
import os

# Prevent background throttling in WebView2 / Chromium when gaming or minimized
_BG_THROTTLE_FLAGS = (
    "--disable-background-timer-throttling "
    "--disable-backgrounding-occluded-windows "
    "--disable-renderer-backgrounding "
    "--disable-features=CalculateNativeWinOcclusion,IntensiveWakeUpThrottling,QuickIntensiveWakeUpThrottlingAfterLoading "
    "--disable-http-cache "
    "--disable-application-cache"
)
_wv_existing = os.environ.get("WEBVIEW2_ADDITIONAL_BROWSER_ARGUMENTS", "")
if "--disable-background-timer-throttling" not in _wv_existing:
    os.environ["WEBVIEW2_ADDITIONAL_BROWSER_ARGUMENTS"] = (_wv_existing + " " + _BG_THROTTLE_FLAGS).strip()


import sys
# DISK-FIRST IMPORT LOADER: Ensure disk PathFinder runs before PyInstaller FrozenImporter
try:
    _pfs = [imp for imp in sys.meta_path if getattr(imp, '__name__', '') == 'PathFinder' or imp.__class__.__name__ == 'PathFinder']
    if _pfs:
        sys.meta_path = _pfs + [i for i in sys.meta_path if i not in _pfs]
except Exception:
    pass


if any(flag in sys.argv for flag in ("--repair", "--update", "--findupdate")):
    from findupdate import run_findupdate_cli
    sys.exit(run_findupdate_cli(force_repair="--repair" in sys.argv))


# Ensure UTF-8 output on Windows consoles


if hasattr(sys.stdout, 'reconfigure'):

    sys.stdout.reconfigure(encoding='utf-8', errors='replace')


if hasattr(sys.stderr, 'reconfigure'):

    sys.stderr.reconfigure(encoding='utf-8', errors='replace')


import subprocess
import logging
# obsws_python logs "Connecting with parameters ... password=..." at INFO on every connect, and the app opens one
# every 1.5 s. Once any library turns logging on (fairseq for RVC does), the OBS password fills the console. Warnings only.
logging.getLogger("obsws_python").setLevel(logging.WARNING)
import collections
import threading
import copy
import time


class _LogCapture:
    def __init__(self, max_entries=2000):
        self.buffer = collections.deque(maxlen=max_entries)
        self.lock = threading.Lock()
        self.stdout_orig = sys.stdout
        self.stderr_orig = sys.stderr

    def write(self, s):
        if s:
            with self.lock:
                self.buffer.append((time.time(), s))
        if self.stdout_orig:
            try:
                self.stdout_orig.write(s)
                self.stdout_orig.flush()
            except Exception:
                pass

    def flush(self):
        if self.stdout_orig:
            try:
                self.stdout_orig.flush()
            except Exception:
                pass

    def get_logs(self, since=0.0):
        with self.lock:
            return [{'time': t, 'text': msg} for t, msg in self.buffer if t > since]

    def clear(self):
        with self.lock:
            self.buffer.clear()


log_capture = _LogCapture()
sys.stdout = log_capture
sys.stderr = log_capture
import tempfile
from pathlib import Path
from http.server import SimpleHTTPRequestHandler, HTTPServer, ThreadingHTTPServer
import socket
import webbrowser
import json
import urllib.parse
import urllib.request
import hashlib
from overlay_events import overlay_events
import game_result_store
import speedrun_store
import gacha_widget
from app_presence import app_presence
from layout_migration import normalize_layout
try:
    import event_alert_store
except Exception:  # missing module must never stop the app
    event_alert_store = None
from legacy_media import find_media, serve_media
from rvc_service import rvc_service
from now_playing_service import now_playing_service
from donation_goal_service import donation_goal_service
from avatar_mic_service import avatar_mic_service
from playroom_media import playroom_media
from emote_service import EmoteService
emote_service=EmoteService()
from legacy_chat_config import build_chat_config, build_global_chat_config, build_game_chat_config
from legacy_compat import start_servers as start_legacy_servers
from chat_bridge import chat_bridge
from dictionary_manager import dict_manager
def _force_disk_module(mod_name):
    # Ensure updated .py files on disk take precedence over PyInstaller frozen bytecode
    bases = []
    if getattr(sys, 'frozen', False):
        exe_dir = os.path.dirname(sys.executable)
        bases.extend([exe_dir, os.path.join(exe_dir, '_internal')])
    file_dir = os.path.dirname(os.path.abspath(__file__))
    bases.extend([file_dir, os.path.join(file_dir, '_internal')])
    for base in bases:
        fpath = os.path.join(base, f"{mod_name}.py")
        if os.path.isfile(fpath):
            try:
                import importlib.util
                spec = importlib.util.spec_from_file_location(mod_name, fpath)
                if spec and spec.loader:
                    mod = importlib.util.module_from_spec(spec)
                    sys.modules[mod_name] = mod
                    spec.loader.exec_module(mod)
                    return mod
            except Exception:
                pass
            break
    return None

_force_disk_module('tts_service')
_force_disk_module('updater')

from tts_service import tts_service


from updater import check_for_update, check_for_update_if_allowed, get_current_version, get_build_type, perform_update_and_restart, get_update_runtime_status, start_background_download, apply_pending_update_on_startup, restart_and_apply_update


from defender_helper import DefenderExclusionManager


PORT = 8801


LEGACY_STATUS = []


LEGACY_FILTER_IMPORT_ENABLED = False


GAME_CHAT_LOCK = threading.RLock()


def _resolve_dist_dir():
    candidates = []
    if getattr(sys, 'frozen', False):
        exe_dir = os.path.dirname(sys.executable)
        candidates.append(os.path.join(exe_dir, 'dist'))
        candidates.append(os.path.join(exe_dir, '_internal', 'dist'))
    file_dir = os.path.dirname(os.path.abspath(__file__))
    candidates.append(os.path.join(file_dir, 'dist'))
    candidates.append(os.path.join(os.path.dirname(file_dir), 'dist'))
    for c in candidates:
        if os.path.isfile(os.path.join(c, 'index.html')):
            return os.path.abspath(c)
    return os.path.abspath(os.path.join(file_dir, 'dist'))

DIST_DIR = _resolve_dist_dir()

# Dev-only convenience: run.bat sets BP3_DEV_SERVE_SRC=1 so edits made in src/ show up without running a build.
# Never set in releases (and ignored by the packaged exe), so production keeps serving the compiled dist/ exactly as before.
_DEV_SERVE_SRC = False
if os.environ.get('BP3_DEV_SERVE_SRC') == '1' and not getattr(sys, 'frozen', False):
    _dev_src = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'src')
    if os.path.isfile(os.path.join(_dev_src, 'index.html')):
        DIST_DIR = os.path.abspath(_dev_src)
        _DEV_SERVE_SRC = True

def ensure_frontend_integrity():
    """Runtime Self-Healing: If dist/index.html ever loses critical stylesheets or constraints,
    automatically patch it before pywebview loads it. This guarantees zero white-screen or giant-icon bugs."""
    try:
        idx_path = os.path.join(DIST_DIR, 'index.html')
        if not os.path.exists(idx_path):
            return
        with open(idx_path, 'r', encoding='utf-8') as f:
            content = f.read()

        repaired = False
        # 1. Guarantee inline styling for titlebar icon
        if '.desktop-titlebar-icon' in content and 'width:16px!important' not in content:
            content = content.replace(
                '<img src="./assets/bp-full-icon.png" class="desktop-titlebar-icon"',
                '<img src="./assets/bp-full-icon.png" class="desktop-titlebar-icon" style="width:16px!important;height:16px!important;max-width:16px!important;max-height:16px!important;object-fit:contain;flex-shrink:0;display:inline-block;"'
            )
            repaired = True

        # 2. Guarantee styles.css is loaded
        if 'styles.css' not in content and '</head>' in content:
            cur_ver = get_current_version()
            content = content.replace('</head>', f'  <link rel="stylesheet" href="./styles.css?v={cur_ver}">\n  <link rel="stylesheet" href="./modal.css?v={cur_ver}">\n  <link rel="stylesheet" href="./ui_readability.css?v={cur_ver}">\n</head>')
            repaired = True

        # 3. Guarantee dark background on html tag
        if '<html lang="th" class="notranslate" translate="no">' in content:
            content = content.replace('<html lang="th" class="notranslate" translate="no">', '<html lang="th" class="notranslate" translate="no" style="background:#1e1f22!important;color:#f2f3f5!important;">')
            repaired = True

        if repaired:
            with open(idx_path, 'w', encoding='utf-8') as f:
                f.write(content)
            logger.info("[INTEGRITY] Successfully self-healed frontend dist/index.html")
    except Exception as e:
        logger.warning(f"[INTEGRITY] Frontend check warning: {e}")

if not _DEV_SERVE_SRC:  # never let the self-heal rewrite files inside src/
    ensure_frontend_integrity()


SRC_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), 'src'))
_APP_ROOT = os.path.abspath(os.path.dirname(__file__))
ROOT_DIR = _APP_ROOT
_PARENT_DIR = os.path.dirname(_APP_ROOT)
_SHARED_DATA = os.path.join(_PARENT_DIR, 'data')
_LOCAL_DATA = os.path.join(_APP_ROOT, 'data')
_LOCAL_USERDATA = os.path.join(_APP_ROOT, 'userdata')
_PORTABLE_MARKER = os.path.join(_APP_ROOT, '.portable')
_PARENT_PORTABLE = os.path.join(_PARENT_DIR, '.portable')


# Resolution priority:
# 1. ../data/ (Shared data directory in root folder for full/ and lite/)
# 2. ./.portable or ./data/ or ./userdata/ (Direct portable mode)
# 3. %LOCALAPPDATA%\BroadcastPlayroom3 (Standard system user profile fallback)
if os.path.exists(_SHARED_DATA) or os.path.exists(_PARENT_PORTABLE):
    DATA_ROOT = Path(_SHARED_DATA)
    DATA_ROOT.mkdir(parents=True, exist_ok=True)
elif os.path.exists(_LOCAL_DATA):
    DATA_ROOT = Path(_LOCAL_DATA)
    DATA_ROOT.mkdir(parents=True, exist_ok=True)
elif os.path.exists(_LOCAL_USERDATA) or os.path.exists(_PORTABLE_MARKER) or os.environ.get('BP3_PORTABLE') == '1':
    DATA_ROOT = Path(_LOCAL_USERDATA)
    DATA_ROOT.mkdir(parents=True, exist_ok=True)
else:
    DATA_ROOT = Path(os.environ.get('LOCALAPPDATA') or Path.home() / 'AppData' / 'Local') / 'BroadcastPlayroom3'


def _get_platform_settings_paths():
    paths = []
    try:
        paths.append(Path(DATA_ROOT) / 'platform_settings.json')
    except Exception:
        pass
    try:
        lad = os.environ.get('LOCALAPPDATA', '') or str(Path.home() / 'AppData' / 'Local')
        paths.append(Path(lad) / 'BroadcastPlayroom3' / 'platform_settings.json')
        paths.append(Path(lad) / 'BroadcastPlayroom3' / 'settings_backup' / 'platform_settings.json')
    except Exception:
        pass
    try:
        if '_SHARED_DATA' in globals() and _SHARED_DATA:
            paths.append(Path(_SHARED_DATA) / 'platform_settings.json')
    except Exception:
        pass
    try:
        if '_APP_ROOT' in globals() and _APP_ROOT:
            paths.append(Path(_APP_ROOT) / 'data' / 'platform_settings.json')
    except Exception:
        pass
    seen = set()
    res = []
    for pt in paths:
        s = str(pt.resolve()) if pt.exists() else str(pt)
        if s not in seen:
            seen.add(s)
            res.append(pt)
    return res

def _load_platform_settings():
    merged = {}
    candidates = []
    for pt in _get_platform_settings_paths():
        if pt.is_file() and pt.stat().st_size > 0:
            candidates.append(pt)
    try:
        candidates.sort(key=lambda p: p.stat().st_mtime, reverse=True)
    except Exception:
        pass
    for pt in candidates:
        try:
            with open(pt, 'r', encoding='utf-8') as f:
                data = json.load(f)
            if isinstance(data, dict):
                for k, v in data.items():
                    if k.startswith('channel_'):
                        if v and str(v).strip():
                            if k not in merged or not merged[k]:
                                merged[k] = str(v).strip()
                    elif k.startswith('auto_connect_'):
                        if k not in merged:
                            merged[k] = bool(v)
                    elif k == 'hidden_platforms':
                        if isinstance(v, list) and v:
                            if 'hidden_platforms' not in merged or not merged['hidden_platforms']:
                                merged['hidden_platforms'] = v
                        elif 'hidden_platforms' not in merged:
                            merged['hidden_platforms'] = v
                    elif k not in merged:
                        merged[k] = v
        except Exception:
            pass
    if merged:
        for pt in _get_platform_settings_paths():
            try:
                pt.parent.mkdir(parents=True, exist_ok=True)
                with open(pt, 'w', encoding='utf-8') as f:
                    json.dump(merged, f, ensure_ascii=False, indent=2)
            except Exception:
                pass
    return merged

_PLATFORM_SETTINGS_LOCK = threading.Lock()

def _save_platform_settings(new_data):
    # one at a time: two saves at once each read the old file and the later one dropped the other's change
    with _PLATFORM_SETTINGS_LOCK:
        _write_platform_settings(new_data)

def _write_platform_settings(new_data):
    if not isinstance(new_data, dict):
        return
    current = _load_platform_settings()
    for k, v in new_data.items():
        if k.startswith('channel_'):
            if v and str(v).strip():
                current[k] = str(v).strip()
            elif new_data.get('explicit_clear') or new_data.get('allow_empty'):
                current[k] = ''
        elif k.startswith('auto_connect_'):
            if isinstance(v, bool):
                current[k] = v
            elif str(v).lower() in ('true', 'false'):
                current[k] = str(v).lower() == 'true'
        elif k == 'hidden_platforms':
            if isinstance(v, list):
                current['hidden_platforms'] = v
        else:
            current[k] = v
    for pt in _get_platform_settings_paths():
        try:
            pt.parent.mkdir(parents=True, exist_ok=True)
            with open(pt, 'w', encoding='utf-8') as f:
                json.dump(current, f, ensure_ascii=False, indent=2)
        except Exception:
            pass
    try:
        if _BP3_TEST_DATA is not None:
            raise RuntimeError('test run: no backup copy in the real data folder')
        lad = os.environ.get('LOCALAPPDATA', '') or str(Path.home() / 'AppData' / 'Local')
        bak = Path(lad) / 'BroadcastPlayroom3' / 'settings_backup' / 'platform_settings.json'
        bak.parent.mkdir(parents=True, exist_ok=True)
        with open(bak, 'w', encoding='utf-8') as f:
            json.dump(current, f, ensure_ascii=False, indent=2)
    except Exception:
        pass

def _get_user_roster_paths():
    paths = []
    try:
        paths.append(Path(DATA_ROOT) / 'user_roster.json')
    except Exception:
        pass
    try:
        lad = os.environ.get('LOCALAPPDATA', '') or str(Path.home() / 'AppData' / 'Local')
        paths.append(Path(lad) / 'BroadcastPlayroom3' / 'user_roster.json')
        paths.append(Path(lad) / 'BroadcastPlayroom3' / 'settings_backup' / 'user_roster.json')
    except Exception:
        pass
    try:
        if '_SHARED_DATA' in globals() and _SHARED_DATA:
            paths.append(Path(_SHARED_DATA) / 'user_roster.json')
    except Exception:
        pass
    try:
        if '_APP_ROOT' in globals() and _APP_ROOT:
            paths.append(Path(_APP_ROOT) / 'data' / 'user_roster.json')
    except Exception:
        pass
    seen = set()
    res = []
    for pt in paths:
        s = str(pt.resolve()) if pt.exists() else str(pt)
        if s not in seen:
            seen.add(s)
            res.append(pt)
    return res

# Sample/test viewers from the old 'simulate activity' button. They are never real viewers,
# so they are removed from the roster wherever they were saved (any version, any data folder).
_MOCK_ROSTER_KEYS = frozenset([
    ('twitch', 'testviewer'), ('twitch', 'alexgamer'), ('twitch', 'kittenlover'), ('twitch', 'prostreamer99'),
    ('twitch', 'richwhale'), ('twitch', 'speedrunnerth'), ('twitch', 'newwatcher'),
    ('youtube', 'somsak studio'), ('youtube', 'animefanatic'), ('youtube', 'gamingchannel'),
    ('tiktok', 'ploy_charming'), ('tiktok', 'megasupporter'), ('tiktok', 'user123456'), ('tiktok', 'tiktoklover'),
    ('kick', 'kickchampion'),
    # demo / test viewers seen in owners' lists (from test runs and the old demo data)
    ('twitch', 'loyalsub'), ('tiktok', 'somchaichatter'), ('tiktok', 'tiktokliker'), ('youtube', 'ytfan'), ('tiktok', 'newfollower'), ('youtube', 'superdonor'), ('tiktok', 'giftsender'), ('youtube', 'nutthapon'), ('tiktok', 'nongbaitoei_tt'), ('youtube', 'somchai gamer'), ('tiktok', 'aomam_channel'), ('youtube', 'bigfan_th'), ('tiktok', 'korn_ch'), ('twitch', 'viewervip'), ('youtube', 'meng_host'), ('twitch', 'nightbot'), ('twitch', 'viewersecond'),
    ('promptpay', 'นายกิตติคุณ (ไม่ประสงค์ออกนาม)'), ('truemoney', 'น้องมิว สายเปย์'),
])


def _is_mock_roster_entry(item):
    try:
        if not isinstance(item, dict):
            return False
        key = (str(item.get('platform') or 'Twitch').strip().lower(), str(item.get('username') or item.get('name') or '').strip().lower())
        if key not in _MOCK_ROSTER_KEYS:
            return False
        # a real, active viewer who happens to share a name keeps their record
        return int(item.get('count') or 0) <= 3
    except Exception:
        return False


def _merge_user_rosters(base_list, incoming_list):
    """ผสานรายชื่อผู้ชม รายละเอียดประวัติ และกิจกรรมเข้าด้วยกัน ป้องกันการสูญหายข้ามโฟลเดอร์/อัปเดต"""
    merged = {}
    for item in (base_list or []) + (incoming_list or []):
        if not isinstance(item, dict):
            continue
        u = str(item.get('username') or item.get('name') or '').strip()
        if not u:
            continue
        plat = str(item.get('platform') or 'Twitch').strip()
        k = f"{plat}:{u}".lower()
        if k not in merged:
            merged[k] = dict(item)
            merged[k]['username'] = u
            merged[k]['platform'] = plat
        else:
            cur = merged[k]
            cur['count'] = max(int(cur.get('count') or 0), int(item.get('count') or 0))
            cur['joinCount'] = max(int(cur.get('joinCount') or 0), int(item.get('joinCount') or 0))
            cur['lastSeen'] = max(int(cur.get('lastSeen') or 0), int(item.get('lastSeen') or 0))
            cur['isVip'] = bool(cur.get('isVip') or item.get('isVip'))
            if not cur.get('avatar') and item.get('avatar'):
                cur['avatar'] = item['avatar']
            if not cur.get('nickname') and item.get('nickname'):
                cur['nickname'] = item['nickname']
            # merge history
            h_combined = (cur.get('history') or []) + (item.get('history') or [])
            h_seen = set()
            h_unique = []
            for h in h_combined:
                if isinstance(h, dict):
                    hk = (h.get('time'), str(h.get('text') or '').strip())
                    if hk not in h_seen:
                        h_seen.add(hk)
                        h_unique.append(h)
            h_unique.sort(key=lambda x: x.get('time') or 0)
            cur['history'] = h_unique[-250:]
            # merge events
            ev_combined = (cur.get('events') or []) + (item.get('events') or [])
            ev_seen = set()
            ev_unique = []
            for ev in ev_combined:
                if isinstance(ev, dict):
                    evk = (ev.get('time'), ev.get('event'), str(ev.get('text') or '').strip())
                    if evk not in ev_seen:
                        ev_seen.add(evk)
                        ev_unique.append(ev)
            ev_unique.sort(key=lambda x: x.get('time') or 0)
            cur['events'] = ev_unique[-250:]
    return [_p for _p in merged.values() if not _is_mock_roster_entry(_p)]

def _load_user_roster():
    merged_roster = []
    found_any = False
    for pt in _get_user_roster_paths():
        if pt.is_file() and pt.stat().st_size > 0:
            try:
                with open(pt, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                items = data.get('roster') if isinstance(data, dict) and isinstance(data.get('roster'), list) else data
                if isinstance(items, list) and len(items) > 0:
                    merged_roster = _merge_user_rosters(merged_roster, items)
                    found_any = True
            except Exception:
                pass
    # If merged roster has records, ensure all candidate paths are synced with the full merged roster
    if found_any and len(merged_roster) > 0:
        for pt in _get_user_roster_paths():
            try:
                if not pt.exists() or pt.stat().st_size <= 10:
                    pt.parent.mkdir(parents=True, exist_ok=True)
                    with open(pt, 'w', encoding='utf-8') as f:
                        json.dump(merged_roster, f, ensure_ascii=False, indent=2)
            except Exception:
                pass
    global _roster_mock_purged
    if found_any and not globals().get('_roster_mock_purged'):
        _roster_mock_purged = True
        for pt in _get_user_roster_paths():
            try:
                if not pt.is_file() or pt.stat().st_size <= 10:
                    continue
                with open(pt, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                items = data.get('roster') if isinstance(data, dict) and isinstance(data.get('roster'), list) else data
                if isinstance(items, list) and any(_is_mock_roster_entry(x) for x in items):
                    with open(pt, 'w', encoding='utf-8') as f:
                        json.dump(merged_roster, f, ensure_ascii=False, indent=2)
            except Exception:
                pass
    return merged_roster

# Test runs must never touch the owner's real viewer list or platform settings. A script started from tests/
# (or named verify_/blind_/test_/debug_/soak_) gets a throw-away data folder for both, even when it forgets to
# patch them itself. The installed app (frozen exe) and `python launch_dev.py` are never affected.
def _bp3_is_test_run():
    try:
        if os.environ.get('BP3_TEST_ISOLATE') == '1':
            return True
        if getattr(_bp3_sys, 'frozen', False):
            return False
        main = Path(_bp3_sys.argv[0] or '')
        return main.parent.name.lower() == 'tests' or main.name.lower().startswith(('verify_', 'blind_', 'test_', 'debug_', 'soak_'))
    except Exception:
        return False


_BP3_TEST_DATA = Path(tempfile.mkdtemp(prefix='bp3-test-data-')) if _bp3_is_test_run() else None
if _BP3_TEST_DATA is not None:
    _get_user_roster_paths = lambda: [_BP3_TEST_DATA / 'user_roster.json']
    _get_platform_settings_paths = lambda: [_BP3_TEST_DATA / 'platform_settings.json']
    # tests never call the online translator unless they turn it on themselves (no network, stable chat text)
    try:
        chat_bridge.set_translate_mode('off')
    except Exception:
        pass


def _ui_lang_path():
    base = _BP3_TEST_DATA if _BP3_TEST_DATA is not None else Path(DATA_ROOT)
    return Path(base) / 'ui_lang.json'


def _read_ui_lang():
    try:
        v = json.loads(_ui_lang_path().read_text(encoding='utf-8')).get('lang')
        return 'en' if v == 'en' else 'th'
    except Exception:
        return 'th'


# ---- ASK poll results kept for the streamer: <data>/log/ask/<date_time>/result.jpg + result.json ----
import re as _ask_re
_ASK_ID_RE = _ask_re.compile(r'^\d{4}-\d{2}-\d{2}_\d{2}-\d{2}-\d{2}(?:_\d{1,3})?$')


def _ask_history_dir():
    base = _BP3_TEST_DATA if _BP3_TEST_DATA is not None else Path(DATA_ROOT)
    return Path(base) / 'log' / 'ask'


def _ask_history_save(payload):
    import base64
    poll = payload.get('poll') if isinstance(payload, dict) else None
    poll = poll if isinstance(poll, dict) else {}
    img = str((payload or {}).get('image') or '')
    if not img.startswith('data:image/jpeg;base64,'):
        raise ValueError('image must be a jpeg data url')
    raw = base64.b64decode(img.split(',', 1)[1], validate=True)
    if not raw or len(raw) > 3_000_000:
        raise ValueError('image size not allowed')
    root = _ask_history_dir()
    root.mkdir(parents=True, exist_ok=True)
    stamp = time.strftime('%Y-%m-%d_%H-%M-%S')
    pid, n = stamp, 2
    while (root / pid).exists() and n < 999:
        pid, n = f'{stamp}_{n}', n + 1
    d = root / pid
    d.mkdir()
    (d / 'result.jpg').write_bytes(raw)
    choices = []
    for c in (poll.get('choices') or [])[:30]:
        if isinstance(c, dict):
            choices.append({'label': str(c.get('label') or '')[:8], 'text': str(c.get('text') or '')[:200], 'votes': int(c.get('votes') or 0)})
    win = poll.get('winner') if isinstance(poll.get('winner'), dict) else None
    info = {'saved_at': time.strftime('%Y-%m-%d %H:%M:%S'), 'question': str(poll.get('question') or '')[:500],
            'choices': choices, 'total_votes': sum(c['votes'] for c in choices),
            'winner': {'label': str(win.get('label') or '')[:8], 'text': str(win.get('text') or '')[:200], 'votes': int(win.get('votes') or 0)} if win else None}
    voters = []
    for v in (poll.get('voters') or [])[:_ASK_MAX_VOTERS]:
        if isinstance(v, dict) and str(v.get('name') or '').strip():
            voters.append({'name': str(v.get('name'))[:100], 'platform': str(v.get('platform') or '')[:20], 'choice': str(v.get('choice') or '')[:8]})
    # result.json stays small (the list reads it for every poll); the names go in voters.json, read a page at a time
    info['voter_count'] = len(voters)
    (d / 'result.json').write_text(json.dumps(info, ensure_ascii=False, indent=1), encoding='utf-8')
    (d / 'voters.json').write_text(json.dumps(voters, ensure_ascii=False, separators=(',', ':')), encoding='utf-8')
    # the same list as plain text, grouped by choice, for reading without the app
    lines = [info['question'], f"{info['saved_at']} · {info['total_votes']} votes · {len(voters)} voters", '']
    by_choice = {}
    for v in voters:
        by_choice.setdefault(v['choice'], []).append(v)
    for c in choices:
        lines.append(f"{c['label']}. {c['text']} ({c['votes']})")
        lines += [f"  {v['name']}" + (f" ({v['platform']})" if v['platform'] else '') for v in by_choice.get(c['label'], [])]
        lines.append('')
    (d / 'voters.txt').write_text(chr(10).join(lines), encoding='utf-8-sig')
    info['id'] = pid
    return info


def _ask_history_list():
    root, out = _ask_history_dir(), []
    if root.is_dir():
        for d in root.iterdir():
            if not (d.is_dir() and _ASK_ID_RE.match(d.name)):
                continue
            try:
                info = json.loads((d / 'result.json').read_text(encoding='utf-8'))
                info = info if isinstance(info, dict) else {}
            except Exception:
                info = {}
            info['id'] = d.name
            info['has_image'] = (d / 'result.jpg').is_file()
            if isinstance(info.get('voters'), list):   # results saved before voters.json existed
                info['voter_count'] = len(info.pop('voters'))
            info.setdefault('voter_count', 0)
            out.append(info)
    out.sort(key=lambda x: x['id'], reverse=True)
    return out


_ASK_MAX_VOTERS = 50000
_ask_voters_cache = {'key': None, 'list': []}


def _ask_history_voters(pid, choice='', q='', offset=0, limit=100):
    # one page of who voted, filtered by choice and/or a name search; the file is kept in memory while paging
    d = _ask_history_item(pid)
    if d is None:
        raise ValueError('not found')
    f = d / 'voters.json'
    try:
        key = (str(f), f.stat().st_mtime_ns)
    except OSError:
        key = (str(d / 'result.json'), 0)
    if _ask_voters_cache['key'] != key:
        try:
            voters = json.loads(f.read_text(encoding='utf-8')) if f.is_file() else (json.loads((d / 'result.json').read_text(encoding='utf-8')).get('voters') or [])
        except Exception:
            voters = []
        _ask_voters_cache.update(key=key, list=[v for v in voters if isinstance(v, dict)])
    voters = _ask_voters_cache['list']
    counts = {}
    for v in voters:
        counts[v.get('choice', '')] = counts.get(v.get('choice', ''), 0) + 1
    q = str(q or '').strip().lower()
    sel = voters
    if choice:
        sel = [v for v in sel if v.get('choice') == choice]
    if q:
        sel = [v for v in sel if q in str(v.get('name', '')).lower()]
    offset = max(0, int(offset or 0))
    limit = max(1, min(500, int(limit or 100)))
    page = [dict(v, n=offset + i + 1) for i, v in enumerate(sel[offset:offset + limit])]
    return {'total': len(voters), 'matched': len(sel), 'counts': counts, 'offset': offset, 'items': page}


def _ask_history_item(pid):
    if not isinstance(pid, str) or not _ASK_ID_RE.match(pid):
        return None
    d = _ask_history_dir() / pid
    return d if d.is_dir() else None


def _ask_history_open(pid=None, what='image'):
    # open one result image, or the results folder; test runs never open windows
    if pid:
        d = _ask_history_item(pid)
        target = d / ('voters.txt' if what == 'voters' else 'result.jpg') if d is not None else None
        if target is None or not target.is_file():
            raise ValueError('not found')
    else:
        target = _ask_history_dir()
        target.mkdir(parents=True, exist_ok=True)
    if _BP3_TEST_DATA is None:
        os.startfile(str(target))
    return str(target)


def _ask_history_delete(pid):
    import shutil
    d = _ask_history_item(pid)
    if d is None:
        raise ValueError('not found')
    shutil.rmtree(d)
    return True


def _apply_translate_target(lang):
    # chat translation goes into the app language: Thai app -> Thai, English app -> English
    try:
        tr = getattr(chat_bridge, 'translator', None)
        if tr is not None:
            tr.target_lang = 'en' if lang == 'en' else 'th'
    except Exception:
        pass


def _write_ui_lang(lang):
    lang = 'en' if lang == 'en' else 'th'
    _apply_translate_target(lang)
    if _read_ui_lang() == lang and _ui_lang_path().is_file():
        return lang
    try:
        pt = _ui_lang_path()
        pt.parent.mkdir(parents=True, exist_ok=True)
        pt.write_text(json.dumps({'lang': lang}), encoding='utf-8')
    except Exception:
        pass
    return lang


try:
    _apply_translate_target(_read_ui_lang())
except Exception:
    pass


def _save_user_roster(roster_data):
    if not isinstance(roster_data, list):
        return
    existing = _load_user_roster()
    # Guard against accidental wipe: if incoming is empty, preserve existing
    if len(roster_data) == 0:
        if len(existing) > 0:
            return
        to_save = []
    else:
        to_save = _merge_user_rosters(existing, roster_data)
        
    for pt in _get_user_roster_paths():
        try:
            pt.parent.mkdir(parents=True, exist_ok=True)
            tmp = pt.with_suffix('.tmp')
            with open(tmp, 'w', encoding='utf-8') as f:
                json.dump(to_save, f, ensure_ascii=False, indent=2)
            tmp.replace(pt)
        except Exception:
            try:
                with open(pt, 'w', encoding='utf-8') as f:
                    json.dump(to_save, f, ensure_ascii=False, indent=2)
            except Exception:
                pass
    try:
        if _BP3_TEST_DATA is not None:
            raise RuntimeError('test run: no backup copy in the real data folder')
        lad = os.environ.get('LOCALAPPDATA', '') or str(Path.home() / 'AppData' / 'Local')
        bak = Path(lad) / 'BroadcastPlayroom3' / 'settings_backup' / 'user_roster.json'
        bak.parent.mkdir(parents=True, exist_ok=True)
        tmp = bak.with_suffix('.tmp')
        with open(tmp, 'w', encoding='utf-8') as f:
            json.dump(to_save, f, ensure_ascii=False, indent=2)
        tmp.replace(bak)
    except Exception:
        pass

_cand_layout = DATA_ROOT / 'composer_layout.json'


if not _cand_layout.exists() and os.path.exists(os.path.join(_APP_ROOT, 'composer_layout.json')):

    LAYOUT_FILE = os.path.abspath(os.path.join(_APP_ROOT, 'composer_layout.json'))


else:

    LAYOUT_FILE = os.path.abspath(os.path.join(os.environ.get('BP3_DATA_DIR', str(DATA_ROOT)), 'composer_layout.json'))


from bot_auth import BotAccounts


bot_account_dir = DATA_ROOT


from dns_settings import DnsSettings


dns_settings=DnsSettings(bot_account_dir / 'dns_settings.json')


tts_service.dns_settings=dns_settings


bot_accounts = BotAccounts(bot_account_dir / 'bot_accounts.dat', apply_account=chat_bridge.apply_bot_account)


chat_bridge.accounts = bot_accounts
try:
    from plugin_manager import plugin_manager
    plugin_manager.initialize(DATA_ROOT)
except Exception:
    pass
try:
    _saved_settings = _load_platform_settings()
    # test runs default to no online translation (see the test-data guard); a saved choice still applies
    _saved_trans_mode = _saved_settings.get('translate_mode', 'off' if _BP3_TEST_DATA is not None else 'translate')
    if _saved_trans_mode in ('translate', 'multilang'):
        chat_bridge.set_translate_mode(_saved_trans_mode)
except Exception:
    pass


_LAYOUT_CACHE = None


_LAYOUT_MTIME = 0


# Hover preview from the Composer style pickers: one widget drawn in another style on the OBS page while the
# mouse points at a style tile. Kept in memory only, never saved; it lapses by itself a few seconds after the
# Composer stops renewing it (mouse off, window closed, app crash), so the OBS page always falls back to the layout.
_COMPOSER_PREVIEW = {'widget': None, 'until': 0.0}
_COMPOSER_PREVIEW_LOCK = threading.Lock()
_COMPOSER_PREVIEW_TTL = 3.0

def set_composer_preview(widget):
    with _COMPOSER_PREVIEW_LOCK:
        if isinstance(widget, dict) and widget.get('id') not in (None, ''):
            _COMPOSER_PREVIEW['widget'] = widget; _COMPOSER_PREVIEW['until'] = time.monotonic() + _COMPOSER_PREVIEW_TTL
        else:
            _COMPOSER_PREVIEW['widget'] = None; _COMPOSER_PREVIEW['until'] = 0.0

def layout_with_preview(layout):
    """The layout as the OBS page should draw it: the previewed widget swapped in (a copy; the saved layout is untouched)."""
    with _COMPOSER_PREVIEW_LOCK:
        w = _COMPOSER_PREVIEW['widget'] if _COMPOSER_PREVIEW['until'] > time.monotonic() else None
    if not w or not isinstance(layout, dict): return layout
    wid = str(w.get('id'))
    for pi, page in enumerate(layout.get('pages') or []):
        ws = page.get('widgets') if isinstance(page, dict) else None
        if not isinstance(ws, list): continue
        for i, x in enumerate(ws):
            if isinstance(x, dict) and str(x.get('id')) == wid:
                out = dict(layout); pages = list(layout['pages']); np = dict(page); nws = list(ws)
                nws[i] = w; np['widgets'] = nws; pages[pi] = np; out['pages'] = pages
                return out
    return layout

def get_layout():
    global _LAYOUT_CACHE, _LAYOUT_MTIME
    if os.path.exists(LAYOUT_FILE):
        try:
            mtime = os.path.getmtime(LAYOUT_FILE)
            if _LAYOUT_CACHE is None or mtime > _LAYOUT_MTIME:
                with open(LAYOUT_FILE, 'r', encoding='utf-8') as f:
                    _LAYOUT_CACHE = normalize_layout(json.load(f))
                    _LAYOUT_MTIME = mtime
                return _LAYOUT_CACHE
        except Exception:
            pass
    if _LAYOUT_CACHE is not None:
        return _LAYOUT_CACHE
    _LAYOUT_CACHE = {
        "pages": [
            {
                "id": "page-1",
                "name": "หน้า 1 (มาตรฐาน)",
                "widgets": [
                    {
                        "id": "w-chat-1",
                        "type": "chat",
                        "title": "แชทสด",
                        "x": 40,
                        "y": 500,
                        "width": 440,
                        "height": 520,
                        "z": 10,
                        "chatTheme": "glass-dark",
                        "chatMode": "default"
                    },
                    {
                        "id": "w-clock-1",
                        "type": "clock",
                        "title": "นาฬิกาดิจิทัล",
                        "x": 1640,
                        "y": 40,
                        "width": 240,
                        "height": 70,
                        "z": 11,
                        "clockTheme": "neon-glow",
                        "clockFormat": "HH:MM:SS"
                    }
                ]
            }
        ],
        "activePageId": "page-1",
        "updatedAt": time.time()
    }
    return _LAYOUT_CACHE


_INPUT_DISPLAY_SAVE_LOCK = threading.Lock()


import re as _id_re
_ID_SET_GEOM = ('x', 'y', 'width', 'height')
_ID_SET_LOCK = threading.Lock()
def _id_look_key(k):
    return isinstance(k, str) and _id_re.match(r'^id[A-Z]', k) is not None and k not in ('idSets', 'idSetOn')
def apply_input_display_set(widget_id, set_id):
    """Dock button: put a saved Input Display set on the widget in the saved layout (OBS reads it on its next poll).
    Done here, not in a window, because each window holds its own copy of the layout and may be out of date.
    Returns the widget's new look for the open windows to copy, or None when the widget or set is gone."""
    with _ID_SET_LOCK:
        layout = copy.deepcopy(get_layout() or {})
        for page in layout.get('pages') or []:
            for w in page.get('widgets') or []:
                if not isinstance(w, dict) or str(w.get('id')) != str(widget_id) or w.get('type') != 'input_display':
                    continue
                sets = [x for x in (w.get('idSets') or []) if isinstance(x, dict) and isinstance(x.get('cfg'), dict)]
                found = next((x for x in sets if str(x.get('id')) == str(set_id)), None)
                if not found:
                    return None
                for k in [k for k in w if _id_look_key(k)]:
                    del w[k]
                for k, v in found['cfg'].items():
                    if _id_look_key(k):
                        w[k] = copy.deepcopy(v)
                    elif k in _ID_SET_GEOM and isinstance(v, (int, float)) and not isinstance(v, bool):
                        w[k] = v
                w['idSetOn'] = found['id']
                save_layout(layout)
                return {k: copy.deepcopy(v) for k, v in w.items() if _id_look_key(k) or k in _ID_SET_GEOM or k == 'idSetOn'}
        return None
def save_layout(data):
    global _LAYOUT_CACHE, _LAYOUT_MTIME
    normalized = normalize_layout(data)
    # Replace atomically so OBS polling never reads half a JSON document.
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(mode='w', encoding='utf-8', dir=os.path.dirname(LAYOUT_FILE), suffix='.json.tmp', delete=False) as stream:
            temporary = stream.name
            json.dump(normalized, stream, ensure_ascii=False, indent=2)
        os.replace(temporary, LAYOUT_FILE)
        _LAYOUT_CACHE = normalized
        _LAYOUT_MTIME = os.path.getmtime(LAYOUT_FILE)
    finally:
        if temporary and os.path.exists(temporary):
            os.remove(temporary)


from desktop_overlay_service import DesktopOverlays
desktop_overlays=DesktopOverlays(get_layout,save_layout,overlay_events.publish)


APP_PROJECT_ID=hashlib.sha256(os.path.normcase(os.path.realpath(os.path.dirname(__file__))).encode('utf-8')).hexdigest()
DOCK_STATE={}
from clip_markers import ClipMarkers
clip_markers = ClipMarkers(bot_account_dir / 'data')
from obs_connection import ObsConnection


obs_connection = ObsConnection(bot_account_dir / 'obs_connection.dat', clip_markers, source_ports=lambda: {PORT, *(item['port'] for item in LEGACY_STATUS if item.get('status')=='online')})
# Waveform widget: OBS audio levels over the same saved OBS link (opens only while a page shows the widget)
import obs_audio
obs_audio.audio = obs_audio.ObsAudio((lambda: {'enabled': False}) if _BP3_TEST_DATA is not None else (lambda: dict(obs_connection.config)))   # test runs never reach the owner's OBS
# Multistream relay (ไลฟ์หลายที่): OBS -> local RTMP ingest -> one copy per platform. Problems go to the in-app chat only.
import relay_service, speed_test
# YouTube and MyLive chat wait for the live room to open, and the room opens once the stream arrives: their chat counts as
# on while waiting, so the relay can start the stream that opens the room
RELAY_CHAT_CAN_WAIT = ('youtube', 'mylive')
relay = relay_service.RelayService((_BP3_TEST_DATA if _BP3_TEST_DATA is not None else bot_account_dir) / 'relay.dat',
    lambda text, level, src: chat_bridge.add_local_notice(text, level, src),
    lambda p: bool((chat_bridge.get_status().get(p) or {}).get('connected')) or (p in RELAY_CHAT_CAN_WAIT and chat_bridge.is_waiting(p)),
    (lambda: {'enabled': False}) if _BP3_TEST_DATA is not None else (lambda: dict(obs_connection.config)),
    test_mode=_BP3_TEST_DATA is not None,
    chat_waiting=lambda p: p in RELAY_CHAT_CAN_WAIT and chat_bridge.is_waiting(p))
relay_speed = speed_test.SpeedTest()
# donation services: test runs get their own empty folder, so a test never sees (or changes) the owner's real connections
_alerts_dir = _BP3_TEST_DATA if _BP3_TEST_DATA is not None else bot_account_dir
try:
    from easydonate_alerts import EasyDonateAlerts
    easydonate_alerts = EasyDonateAlerts(_alerts_dir / 'easydonate_alerts.dat', overlay_events.publish)
except Exception:  # missing module must never stop the app
    easydonate_alerts = None
try:
    from hiwdo_alerts import HiwdoAlerts
    hiwdo_alerts = HiwdoAlerts(_alerts_dir / 'hiwdo_alerts.dat', overlay_events.publish)
except Exception:  # missing module must never stop the app
    hiwdo_alerts = None
try:
    from tutorial_service import Tutorial
    from updater import CURRENT_VERSION as _tutorial_version
    tutorial = Tutorial((_BP3_TEST_DATA if _BP3_TEST_DATA is not None else DATA_ROOT) / 'tutorial', _tutorial_version)
except Exception:  # missing module must never stop the app
    tutorial = None
try:
    from men9ch_alerts import Men9chAlerts
    men9ch_alerts = Men9chAlerts(_alerts_dir / 'men9ch_alerts.dat', overlay_events.publish)
except Exception:  # missing module must never stop the app
    men9ch_alerts = None
try:
    from streamlabs_alerts import StreamlabsAlerts
    streamlabs_alerts = StreamlabsAlerts(_alerts_dir / 'streamlabs_alerts.dat', overlay_events.publish)
except Exception:  # missing module must never stop the app
    streamlabs_alerts = None


from clip_hotkey import ClipHotkey


clip_hotkey = ClipHotkey(bot_account_dir / 'clip_hotkey.json', clip_markers)


from legacy_secret_sounds import LegacySecretSounds


legacy_secret_sounds = LegacySecretSounds()


# In-memory LRU cache for TTS & RVC audio streams


_TTS_CACHE_LOCK = threading.Lock()


_TTS_AUDIO_CACHE = collections.OrderedDict()


# ── Save the read-aloud voice as a file (the "type a message and test listen" box) ──
# The voice is the one the program is set to: male/female Edge voice, and on Full the RVC model
# that is selected and switched on, the same path /api/tts takes for chat (shares its cache).
_TTS_SAVE_LOCK = threading.Lock()
TTS_SAVE_DIR = None   # tests point this at a temp folder; None = Downloads\Broadcast Playroom TTS

def _known_folder(guid_text):
    try:
        import ctypes, uuid
        fid = uuid.UUID(guid_text)
        guid = (ctypes.c_byte * 16).from_buffer_copy(fid.bytes_le)
        out = ctypes.c_wchar_p()
        if ctypes.windll.shell32.SHGetKnownFolderPath(ctypes.byref(guid), 0, None, ctypes.byref(out)) == 0:
            path = Path(out.value)
            ctypes.windll.ole32.CoTaskMemFree(out)
            return path
    except Exception:
        pass
    return None

def _tts_default_dir():
    """Desktop\[BP3]TTS-Record (the real Desktop, also when it lives in OneDrive)."""
    base = _known_folder('{B4BFCC3A-DB2C-424C-B029-7FE99A87C641}')   # FOLDERID_Desktop
    if not base or not base.exists():
        base = Path.home() / 'Desktop'
        if not base.exists():
            base = Path.home()
    return base / '[BP3]TTS-Record'

def _input_settings_file():
    root = _BP3_TEST_DATA if _BP3_TEST_DATA is not None else Path(os.environ.get('BP3_DATA_DIR', str(DATA_ROOT)))
    return Path(root) / 'input_display.json'

def _input_admin_wanted():
    try:
        return json.loads(_input_settings_file().read_text(encoding='utf-8')).get('admin') is not False
    except (OSError, ValueError, AttributeError):
        return True   # on unless the owner unticks it

def _tts_settings_file():
    root = _BP3_TEST_DATA if _BP3_TEST_DATA is not None else Path(os.environ.get('BP3_DATA_DIR', str(DATA_ROOT)))
    return Path(root) / 'tts_record.json'

def _tts_custom_dir():
    try:
        d = json.loads(_tts_settings_file().read_text(encoding='utf-8')).get('folder')
        return Path(d) if isinstance(d, str) and d.strip() and Path(d).is_absolute() else None
    except Exception:
        return None

def _tts_set_custom_dir(folder):
    f = _tts_settings_file(); f.parent.mkdir(parents=True, exist_ok=True)
    tmp = f.with_suffix('.tmp')
    tmp.write_text(json.dumps({'folder': str(folder) if folder else ''}, ensure_ascii=False), encoding='utf-8')
    os.replace(tmp, f)

def _tts_save_dir():
    if TTS_SAVE_DIR:
        return Path(TTS_SAVE_DIR)
    return _tts_custom_dir() or _tts_default_dir()

def _tts_folder_info():
    custom = None if TTS_SAVE_DIR else _tts_custom_dir()
    return {'folder': str(_tts_save_dir()), 'default': str(_tts_default_dir()), 'custom': bool(custom)}

_TTS_PICK_LOCK = threading.Lock()
_TTS_PICK_CS = r"""
using System; using System.Runtime.InteropServices;
public static class BP3FolderPick {
  [ComImport, Guid("DC1C5A9C-E88A-4dde-A5A1-60F82A20AEF7")] class FileOpenDialogRCW {}
  [ComImport, Guid("42f85136-db7e-439c-85f1-e4075d135fc8"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
  interface IFileDialog {
    [PreserveSig] int Show(IntPtr parent);
    void SetFileTypes(uint c, IntPtr f); void SetFileTypeIndex(uint i); void GetFileTypeIndex(out uint i);
    void Advise(IntPtr p, out uint c); void Unadvise(uint c);
    void SetOptions(uint fos); void GetOptions(out uint fos);
    void SetDefaultFolder(IShellItem i); void SetFolder(IShellItem i);
    void GetFolder(out IShellItem i); void GetCurrentSelection(out IShellItem i);
    void SetFileName([MarshalAs(UnmanagedType.LPWStr)] string n); void GetFileName(out IntPtr n);
    void SetTitle([MarshalAs(UnmanagedType.LPWStr)] string t); void SetOkButtonLabel([MarshalAs(UnmanagedType.LPWStr)] string t);
    void SetFileNameLabel([MarshalAs(UnmanagedType.LPWStr)] string t);
    void GetResult(out IShellItem i);
  }
  [ComImport, Guid("43826D1E-E718-42EE-BC55-A1E261C37BFE"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
  interface IShellItem {
    void BindToHandler(IntPtr pbc, ref Guid bhid, ref Guid riid, out IntPtr ppv); void GetParent(out IShellItem i);
    void GetDisplayName(uint sigdn, [MarshalAs(UnmanagedType.LPWStr)] out string name);
  }
  [DllImport("shell32.dll", CharSet = CharSet.Unicode, PreserveSig = false)]
  static extern void SHCreateItemFromParsingName(string path, IntPtr pbc, ref Guid riid, out IShellItem item);
  [DllImport("user32.dll")] static extern IntPtr GetForegroundWindow();
  public static string Pick(string start, string title) {
    IFileDialog d = (IFileDialog)new FileOpenDialogRCW();
    d.SetOptions(0x20 | 0x40 | 0x800);
    d.SetTitle(title);
    try { if (!String.IsNullOrEmpty(start) && System.IO.Directory.Exists(start)) { Guid g = typeof(IShellItem).GUID; IShellItem it; SHCreateItemFromParsingName(start, IntPtr.Zero, ref g, out it); d.SetFolder(it); } } catch { }
    if (d.Show(GetForegroundWindow()) != 0) return "";
    IShellItem r; d.GetResult(out r); string p; r.GetDisplayName(0x80058000, out p); return p;
  }
}
"""

def _tts_pick_folder(start, title):
    """Windows' own folder picker (works in Lite and Full: PowerShell is part of Windows). '' when cancelled."""
    import base64, subprocess
    def b64(t): return base64.b64encode(t.encode('utf-8')).decode('ascii')
    ps = ("$ErrorActionPreference='Stop';[Console]::OutputEncoding=[Text.Encoding]::UTF8;"
          "$d=[Text.Encoding]::UTF8;"
          "Add-Type -TypeDefinition $d.GetString([Convert]::FromBase64String('%s'));"
          "$r=[BP3FolderPick]::Pick($d.GetString([Convert]::FromBase64String('%s')),$d.GetString([Convert]::FromBase64String('%s')));"
          "[Console]::Out.Write('BP3PICK:'+$r)") % (b64(_TTS_PICK_CS), b64(str(start or '')), b64(title))
    enc = base64.b64encode(ps.encode('utf-16-le')).decode('ascii')
    exe = os.path.join(os.environ.get('SystemRoot', r'C:\Windows'), 'System32', 'WindowsPowerShell', 'v1.0', 'powershell.exe')
    if not os.path.exists(exe):
        exe = 'powershell.exe'
    out = subprocess.run([exe, '-NoProfile', '-NonInteractive', '-STA', '-ExecutionPolicy', 'Bypass', '-EncodedCommand', enc],
                         capture_output=True, timeout=900, creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
    text = out.stdout.decode('utf-8', 'replace')
    if 'BP3PICK:' not in text:
        raise RuntimeError((out.stderr.decode('utf-8', 'replace') or text)[-300:])
    return text.split('BP3PICK:', 1)[1].strip()

def _tts_render_voice(text, gender, rate, pitch, volume='+0%'):
    """-> (audio_bytes, mime, voice_info). Raises ValueError with a message for the user."""
    processed_text = dict_manager.apply_replace(text)
    rvc_on = bool(rvc_service and getattr(rvc_service, 'edition', '') == 'full' and (
        (getattr(rvc_service, 'data', {}).get('enabled') and getattr(rvc_service, 'data', {}).get('loaded')) or
        (getattr(rvc_service, 'data', {}).get('state') == 'loading' and getattr(rvc_service, 'data', {}).get('selected'))
    ))
    rvc_model = getattr(rvc_service, 'data', {}).get('selected') if rvc_on else None
    key = (processed_text, gender, rate, pitch, volume, False, rvc_on, rvc_model)
    with _TTS_CACHE_LOCK:
        hit = _TTS_AUDIO_CACHE.get(key)
    if hit:
        audio, mime = hit
    else:
        audio = tts_service.generate_audio_bytes(processed_text, gender, rate, pitch, volume)
        if not audio:
            raise ValueError('สร้างเสียงอ่านไม่สำเร็จ กรุณาตรวจการเชื่อมต่ออินเทอร์เน็ต')
        try:
            audio, mime = rvc_service.convert(audio)
        except Exception:
            raise ValueError('แปลงเสียงด้วย RVC ไม่สำเร็จ ลองอีกครั้ง')   # never save the plain voice as if it were the model
        with _TTS_CACHE_LOCK:
            _TTS_AUDIO_CACHE[key] = (audio, mime)
            if len(_TTS_AUDIO_CACHE) > _TTS_CACHE_MAX:
                _TTS_AUDIO_CACHE.popitem(last=False)
    used_rvc = bool(rvc_on and audio[:4] == b'RIFF')
    name = ''
    if used_rvc:
        try:
            name = next((m.get('name') for m in rvc_service.public_models() if str(m.get('id')) == str(rvc_model)), '') or str(rvc_model)
        except Exception:
            name = str(rvc_model)
    return audio, mime, {'engine': 'rvc' if used_rvc else 'edge', 'gender': gender, 'model': name}

# ── Voice profiles of the voice save page (separate from the chat voice) ──
_TTS_PROFILE_LOCK = threading.Lock()
_TTS_SPEC_CACHE = collections.OrderedDict()   # (text, spec) -> (audio, voice): save right after a test listen = same audio
_TTS_PROFILE_MAX = 50

def _tts_profiles_file():
    root = _BP3_TEST_DATA if _BP3_TEST_DATA is not None else Path(os.environ.get('BP3_DATA_DIR', str(DATA_ROOT)))
    return Path(root) / 'tts_profiles.json'

def _tts_profiles_read():
    try:
        d = json.loads(_tts_profiles_file().read_text(encoding='utf-8'))
        return [p for p in d.get('profiles', []) if isinstance(p, dict) and p.get('id')]
    except Exception:
        return []

def _tts_profiles_write(profiles):
    f = _tts_profiles_file(); f.parent.mkdir(parents=True, exist_ok=True)
    tmp = f.with_suffix('.tmp')
    tmp.write_text(json.dumps({'profiles': profiles}, ensure_ascii=False, indent=1), encoding='utf-8')
    os.replace(tmp, f)

def _tts_clean_spec(raw):
    """A profile's voice: Edge gender, speed, pitch, and an RVC model id ('' = Edge voice only)."""
    import re as _re
    raw = raw if isinstance(raw, dict) else {}
    gender = 'male' if raw.get('gender') == 'male' else 'female'
    rate = str(raw.get('rate') or '+0%'); pitch = str(raw.get('pitch') or '+0Hz')
    if not _re.fullmatch(r'[+-]\d{1,3}%', rate) or not _re.fullmatch(r'[+-]\d{1,3}Hz', pitch):
        raise ValueError('bad rate or pitch')
    if not (-50 <= int(rate[:-1]) <= 50) or not (-50 <= int(pitch[:-2]) <= 50):
        raise ValueError('bad rate or pitch')
    rvc = str(raw.get('rvc') or '')
    if rvc and (getattr(rvc_service, 'edition', '') != 'full' or rvc not in rvc_service.models()):
        raise ValueError('ไม่พบโมเดล RVC นี้แล้ว เลือกโมเดลใหม่')
    return {'gender': gender, 'rate': rate, 'pitch': pitch, 'rvc': rvc}

def _tts_render_spec(text, spec):
    """Read text with a profile's voice; the RVC part runs in the recorder slot, never the chat model."""
    processed = dict_manager.apply_replace(text)
    key = (processed, spec['gender'], spec['rate'], spec['pitch'], spec['rvc'])
    with _TTS_PROFILE_LOCK:
        hit = _TTS_SPEC_CACHE.get(key)
    if hit:
        return hit
    audio = tts_service.generate_audio_bytes(processed, spec['gender'], spec['rate'], spec['pitch'], '+0%')
    if not audio:
        raise ValueError('สร้างเสียงอ่านไม่สำเร็จ กรุณาตรวจการเชื่อมต่ออินเทอร์เน็ต')
    voice = {'engine': 'edge', 'gender': spec['gender'], 'model': ''}
    if spec['rvc']:
        try:
            audio = rvc_service.recorder_convert(spec['rvc'], audio)
        except ValueError:
            raise
        except Exception:
            logging.getLogger('tts_service').exception('recorder RVC conversion failed')
            raise ValueError('แปลงเสียงด้วย RVC ไม่สำเร็จ ลองอีกครั้ง')
        name = next((m.get('name') for m in rvc_service.public_models() if str(m.get('id')) == spec['rvc']), spec['rvc'])
        voice = {'engine': 'rvc', 'gender': spec['gender'], 'model': name}
    with _TTS_PROFILE_LOCK:
        _TTS_SPEC_CACHE[key] = (audio, voice)
        while len(_TTS_SPEC_CACHE) > 24:
            _TTS_SPEC_CACHE.popitem(last=False)
    return audio, voice

def _tts_to_format(audio, fmt):
    """Edge gives MP3, RVC gives WAV; write the asked format (same format = the bytes as they are)."""
    src = 'wav' if audio[:4] == b'RIFF' else 'mp3'
    if src == fmt:
        return audio
    import io, soundfile as sf
    data, sr = sf.read(io.BytesIO(audio), dtype='float32')
    out = io.BytesIO()
    if fmt == 'wav':
        sf.write(out, data, int(sr), format='WAV', subtype='PCM_16')
    else:
        ok_rates = (8000, 11025, 12000, 16000, 22050, 24000, 32000, 44100, 48000)   # the only rates MP3 allows
        if int(sr) not in ok_rates:   # RVC models often give 40000 Hz: resample to the next allowed rate
            import numpy as np
            new_sr = next((r for r in ok_rates if r >= int(sr)), 48000)
            n = max(1, int(round(len(data) * new_sr / float(sr))))
            t_old = np.arange(len(data)) / float(sr); t_new = np.arange(n) / float(new_sr)
            if data.ndim == 1:
                data = np.interp(t_new, t_old, data).astype('float32')
            else:
                data = np.stack([np.interp(t_new, t_old, data[:, c]) for c in range(data.shape[1])], axis=1).astype('float32')
            sr = new_sr
        sf.write(out, data, int(sr), format='MP3', subtype='MPEG_LAYER_III')
    return out.getvalue()

def _tts_file_name(text, fmt, folder):
    """Date and time only, e.g. 20261211_231502.mp3: editing programs that can't read Thai names open it as is."""
    stamp = time.strftime('%Y%m%d_%H%M%S')
    name = f'{stamp}.{fmt}'
    n = 2
    while (folder / name).exists() or (folder / (name + '.part')).exists():
        name = f'{stamp}_{n}.{fmt}'; n += 1
    return name


_TTS_CACHE_MAX = 128


_tool_popout_windows = {}
_window_close_lock = threading.Lock()
_closing_window_ids = set()

def safe_destroy_window(w):
    if not w:
        return False
    w_id = id(w)
    with _window_close_lock:
        if w_id in _closing_window_ids:
            return True
        _closing_window_ids.add(w_id)
    try:
        w.destroy()
        return True
    except Exception:
        return False

def normalize_tool_name(tool_name):
    name = (tool_name or '').strip().lower()
    aliases = {
        'voice': 'voice-settings',
        'voice-setting': 'voice-settings',
        'reply': 'popup-info',
        'replies': 'popup-info',
        'replie': 'popup-info',
        'users': 'user-manager',
        'usermanager': 'user-manager',
        'user': 'user-manager',
        'random': 'randomizer',
        'overlay+': 'overlay-plus-settings',
        'overlayplus': 'overlay-plus-settings',
        'overlay-plus': 'overlay-plus-settings',
    }
    return aliases.get(name, name)

def handle_tool_popout(tool_name, main_url, section=None):
    name = normalize_tool_name(tool_name)
    if not name:
        return {'ok': False, 'error': 'empty tool'}

    global _tool_popout_windows
    existing = _tool_popout_windows.get(name)
    if existing:
        # If it's a subprocess, check if alive
        if hasattr(existing, 'poll'):
            if existing.poll() is None:
                return {'ok': True, 'focused': True}
            else:
                _tool_popout_windows.pop(name, None)
        else:
            try:
                existing.show()
                existing.restore()
                return {'ok': True, 'focused': True}
            except Exception:
                _tool_popout_windows.pop(name, None)

    titles = {
        'giveaway': 'Giveaway Tool สุ่มแจกรางวัล',
        'ask': 'ASK Widget ตั้งคำถามโหวต',
        'popup-info': 'ตั้งค่า Popup Info',
        'randomizer': 'Quick Randomizer สุ่มชื่อ / เลข',
        'user-manager': 'จัดการผู้ชม (User Manager)',
        'settings': 'ตั้งค่าระบบ (Settings)',
        'voice-settings': 'ตั้งค่าเสียงอ่าน (Voice Settings)',
        'chat-widget': 'Chat Widget Customizer',
        'author-profile': 'โปรไฟล์ผู้ชม',
        'game-overlay': 'ตั้งค่า Game Overlay',
        'overlay-plus-settings': 'ตั้งค่า Overlay+ (เบราว์เซอร์ลอย)',
        'composer': 'Composer Studio จัดฉากถ่ายทอดสด',
        'alerts': 'ตั้งค่าแจ้งเตือน'
    }
    sizes = {
        'composer': (1280, 860),
        'chat-settings': (760, 640),
        'settings': (940, 700),
        'user-manager': (880, 640),
        'voice-settings': (760, 790),
        'giveaway': (760, 600),
        'ask': (700, 580),
        'popup-info': (620, 820),
        'randomizer': (660, 540),
        'chat-widget': (900, 680),
        'author-profile': (780, 800),
        'game-overlay': (760, 620),
        'overlay-plus-settings': (700, 480),
        'alerts': (1360, 860)
    }
    sz = sizes.get(name, (800, 600))
    title = titles.get(name, f'Broadcast Playroom - {name.capitalize()}')
    url = f"{main_url}/index.html?popout={name}"
    if section:
        url += f"&section={urllib.parse.quote(str(section))}"
    url += f"&_v={int(time.time() * 1000)}"

    # 1. Try launching via browser_bin (Chrome/Edge App Mode)
    browser_bin = find_browser()
    if browser_bin:
        app_profile_dir = app_browser_profile_dir(browser_bin)
        cmd = [
            browser_bin,
            f"--app={url}",
            f"--user-data-dir={app_profile_dir}",
            "--disable-popup-blocking",
            f"--window-size={sz[0]},{sz[1]}",
            "--disable-features=Translate,AutofillServerCommunication,PasswordGeneration",
            "--disable-save-password-bubble",
            "--no-first-run",
            "--no-default-browser-check"
        ]
        try:
            proc = subprocess.Popen(cmd)
            _tool_popout_windows[name] = proc
            return {'ok': True, 'created': True}
        except Exception as e:
            print(f"[ERROR] Failed to launch popout process for '{name}': {e}", flush=True)

    # 2. Try webview only if webview event loop is active
    try:
        import webview
        if getattr(webview, 'windows', None):
            tw = webview.create_window(title=title, url=url, width=sz[0], height=sz[1], min_size=(480, 360))
            _tool_popout_windows[name] = tw
            def on_closed():
                _tool_popout_windows.pop(name, None)
            tw.events.closed += on_closed
            return {'ok': True, 'created': True}
    except Exception:
        pass

    return {'ok': False, 'error': 'No launcher available'}

class _CountingWriter:
    """Response writer that counts bytes, so a kept-alive reply can be checked against its Content-Length."""
    def __init__(self, raw):
        self._raw = raw; self.count = 0
    def write(self, data):
        n = self._raw.write(data)
        self.count += len(data) if n is None else n
        return n
    def __getattr__(self, name):
        return getattr(self._raw, name)

def _read_clipboard_text():
    """Plain text on the Windows clipboard, or '' (never raises)."""
    try:
        import ctypes
        from ctypes import wintypes
        u32, k32 = ctypes.windll.user32, ctypes.windll.kernel32
        u32.GetClipboardData.restype = wintypes.HANDLE
        k32.GlobalLock.argtypes = [wintypes.HGLOBAL]; k32.GlobalLock.restype = wintypes.LPVOID
        k32.GlobalUnlock.argtypes = [wintypes.HGLOBAL]
        for _ in range(5):
            if u32.OpenClipboard(None):
                break
            time.sleep(0.03)
        else:
            return ''
        try:
            h = u32.GetClipboardData(13)  # CF_UNICODETEXT
            if not h:
                return ''
            ptr = k32.GlobalLock(h)
            if not ptr:
                return ''
            try:
                return ctypes.wstring_at(ptr)[:4000]
            finally:
                k32.GlobalUnlock(h)
        finally:
            u32.CloseClipboard()
    except Exception:
        return ''


def _truemoney_link_from_clipboard():
    m = _ask_re.search(r'https://gift\.truemoney\.com/campaign/?\?v=[A-Za-z0-9]+', _read_clipboard_text() or '')
    return m.group(0) if m else ''


# ── OBS Studio's own theme, for the Dock's "match OBS" option (OBS gives browser docks no way to ask) ──
# OBS 30+ keeps it in %APPDATA%\obs-studio\user.ini [Appearance] Theme=com.obsproject.Yami.Grey; older OBS in
# global.ini [General] CurrentTheme3/CurrentTheme2. Read-only, small files, cached by modified time.
_OBS_THEME_IDS = {'com.obsproject.yami.original': 'yami', 'com.obsproject.yami': 'yami', 'com.obsproject.yami.classic': 'classic',
                  'com.obsproject.yami.grey': 'grey', 'com.obsproject.yami.light': 'light', 'com.obsproject.yami.acri': 'acri',
                  'com.obsproject.yami.rachni': 'rachni', 'com.obsproject.system': 'system',
                  'yami': 'yami', 'dark': 'grey', 'acri': 'acri', 'rachni': 'rachni', 'system': 'system', 'light': 'light', 'grey': 'grey'}
_OBS_THEME_NAMES = {'yami': 'Yami', 'classic': 'Classic', 'grey': 'Grey', 'light': 'Light', 'acri': 'Acri', 'rachni': 'Rachni', 'system': 'System'}
_obs_theme_cache = {'key': None, 'val': None}
def _ini_value(path, section, keys):
    try:
        with open(path, 'r', encoding='utf-8-sig', errors='replace') as f: text = f.read(400000)
    except OSError:
        return None
    cur = None
    for line in text.splitlines():
        line = line.strip()
        if line.startswith('[') and line.endswith(']'): cur = line[1:-1].strip().lower(); continue
        if cur == section and '=' in line:
            k, v = line.split('=', 1)
            if k.strip().lower() in keys and v.strip(): return v.strip()
    return None
def read_obs_theme():
    base = os.path.join(os.environ.get('APPDATA') or '', 'obs-studio')
    user_ini, global_ini = os.path.join(base, 'user.ini'), os.path.join(base, 'global.ini')
    key = []
    for f in (user_ini, global_ini):
        try: key.append(os.path.getmtime(f))
        except OSError: key.append(None)
    key = tuple(key)
    if _obs_theme_cache['key'] == key: return _obs_theme_cache['val']
    raw = _ini_value(user_ini, 'appearance', ('theme',)) or _ini_value(global_ini, 'appearance', ('theme',)) \
        or _ini_value(global_ini, 'general', ('currenttheme3', 'currenttheme2', 'currenttheme'))
    tid = _OBS_THEME_IDS.get((raw or '').lower())
    val = {'found': bool(raw), 'raw': raw or '', 'theme': tid, 'name': _OBS_THEME_NAMES.get(tid, raw or '')}
    _obs_theme_cache.update(key=key, val=val)
    return val

class QuietHandler(SimpleHTTPRequestHandler):

    legacy_view = 'composer'

    def __init__(self, *args, **kwargs):

        super().__init__(*args, directory=DIST_DIR, **kwargs)

    # Keep-alive: the main window and every OBS page poll several times a second. With one TCP
    # connection (and one server thread) per request, an idle app kept ~900 closing sockets around
    # and the browser hit ERR_NO_BUFFER_SPACE. Only a GET with exactly one reply of a known length
    # keeps its connection; anything else (POST, streams, errors, no length) closes it as before.
    protocol_version = 'HTTP/1.1'
    timeout = 120   # a kept connection with no new request for 2 minutes is closed
    def setup(self):
        super().setup()
        self.wfile = _CountingWriter(self.wfile)
    def send_response(self, *args, **kwargs):
        self._bp3_replies = getattr(self, '_bp3_replies', 0) + 1
        super().send_response(*args, **kwargs)
    # Only the app's own pages may talk to this server. Without this, any web site open in the owner's browser could
    # read the app's data and send it commands (the port is on this PC, and the browser is on this PC too).
    @staticmethod
    def _bp3_local_name(host):
        host = str(host or '').lower().rstrip('.')
        return host in ('localhost', '127.0.0.1', '::1') or host.endswith('.localhost')
    def _bp3_from_app(self):
        def name(url):
            try: return urllib.parse.urlsplit(url).hostname
            except ValueError: return ''
        h = self.headers
        if h.get('Host') and not self._bp3_local_name(name('//' + h['Host'])): return False      # a site's name pointed at this PC
        if h.get('Origin') and not self._bp3_local_name(name(h['Origin'])): return False         # sent by another site's page
        if str(h.get('Sec-Fetch-Site', '')).lower() == 'cross-site' and not self._bp3_local_name(name(h.get('Referer', ''))):
            path = urllib.parse.urlsplit(self.path).path.lower()
            if str(h.get('Sec-Fetch-Mode', '')).lower() != 'navigate' or path.startswith(('/api/', '/plugins')): return False
            if str(h.get('Sec-Fetch-Dest', '')).lower() != 'document' and path in ('/index.html', '/dock', '/dock.html', '/editor'): return False   # the app shown inside another site
        return True
    def parse_request(self):
        if not super().parse_request(): return False
        if self._bp3_from_app(): return True
        self.close_connection = True
        self.send_response(403); body = b'{"error": "Invalid origin"}'
        self.send_header('Content-Type', 'application/json'); self.send_header('Content-Length', str(len(body))); self.end_headers()
        if self.command != 'HEAD': self.wfile.write(body)
        return False
    def handle_one_request(self):
        self._bp3_replies = 0; self._bp3_declared = None; self._bp3_body_from = None
        super().handle_one_request()
        if not self.close_connection:
            sent = self.wfile.count - self._bp3_body_from if self._bp3_body_from is not None else None
            if not (self.command == 'GET' and self._bp3_replies == 1 and self._bp3_declared is not None and sent == self._bp3_declared):
                self.close_connection = True

    def end_headers(self):
        # Force browser/WebView2 to never cache local assets so updates are 100% immediate
        buffer_str = b"".join(getattr(self, '_headers_buffer', [])).decode('latin1', errors='ignore')
        if 'cache-control' not in buffer_str.lower():
            self.send_header('Cache-Control', 'no-cache, no-store, must-revalidate, max-age=0')
            self.send_header('Pragma', 'no-cache')
            self.send_header('Expires', '0')
        declared = None
        for _line in buffer_str.split('\r\n'):
            if _line.lower().startswith('content-length:'):
                try: declared = int(_line.split(':', 1)[1].strip())
                except ValueError: declared = None
        keep = self.command == 'GET' and declared is not None and getattr(self, '_bp3_replies', 0) == 1 and 'connection:' not in buffer_str.lower()
        if not keep and 'connection:' not in buffer_str.lower():
            self.send_header('Connection', 'close')
        super().end_headers()
        self._bp3_declared = declared if keep else None
        self._bp3_body_from = self.wfile.count if isinstance(self.wfile, _CountingWriter) else None

    def handle(self):

        try:
            super().handle()
        except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
            # Browser navigation cancels in-flight polling/media requests normally.
            return

    def log_message(self, format, *args):
        pass

    def send_cors_headers(self):
        origin = self.headers.get('Origin') if getattr(self, 'headers', None) else None
        if origin and self._bp3_from_app():
            self.send_header('Access-Control-Allow-Origin', origin); self.send_header('Vary', 'Origin')
        self.send_header('Access-Control-Allow-Methods', 'GET, POST, OPTIONS')
        self.send_header('Access-Control-Allow-Headers', 'Content-Type, Cache-Control, X-Filename')

    def do_OPTIONS(self):
        self.send_response(200)
        self.send_cors_headers()
        self.end_headers()

    def do_GET(self):

        parsed = urllib.parse.urlparse(self.path)

        path = parsed.path
        # --- plugin system hook (isolated; any failure falls through to core handlers) ---
        try:
            from plugin_manager import plugin_manager as _plg_pm
            if path == '/plugins' or path.startswith('/plugins/') or path.startswith('/api/plugins'):
                _pb = None
                _plg_r = _plg_pm.handle_http('GET', path, parsed.query, _pb, self.headers)
                if _plg_r is not None:
                    self.send_response(_plg_r[0])
                    for _k, _v in _plg_r[1].items():
                        self.send_header(_k, _v)
                    self.send_header('Content-Length', str(len(_plg_r[2])))
                    self.end_headers()
                    self.wfile.write(_plg_r[2])
                    return
        except Exception:
            pass
        # --- end plugin system hook ---
        # ASK poll results kept on disk (list + image)
        if path == '/api/ask/history':
            try:
                self.send_json({'success': True, 'items': _ask_history_list(), 'folder': str(_ask_history_dir())})
            except Exception as e:
                self.send_json({'success': False, 'error': str(e)})
            return
        if path == '/api/ask/history/voters':
            try:
                qs = urllib.parse.parse_qs(parsed.query)
                g = lambda k, dv='': (qs.get(k) or [dv])[0]
                self.send_json(dict(success=True, **_ask_history_voters(g('id'), g('choice'), g('q'), g('offset', '0'), g('limit', '100'))))
            except Exception as e:
                self.send_json({'success': False, 'error': str(e)})
            return
        if path == '/api/ask/history/image':
            d = _ask_history_item((urllib.parse.parse_qs(parsed.query).get('id') or [''])[0])
            f = d / 'result.jpg' if d is not None else None
            if f is None or not f.is_file():
                self.send_response(404); self.end_headers(); return
            body = f.read_bytes()
            self.send_response(200)
            self.send_header('Content-Type', 'image/jpeg')
            self.send_header('Content-Length', str(len(body)))
            self.send_header('Cache-Control', 'no-store')
            self.end_headers()
            self.wfile.write(body)
            return

        # Layer 2: Guarantee immediate un-cached delivery of index.html so browser never runs stale cached UI
        # NOTE: only /index.html — "/" is the OBS overlay URL (/?p=N from Composer Studio) and must
        # keep falling through to the views table below (v3.78–v3.84 broke OBS overlays by catching "/").
        if path == '/index.html':
            idx_file = os.path.join(DIST_DIR, 'index.html')
            if os.path.isfile(idx_file):
                try:
                    with open(idx_file, 'rb') as f:
                        raw_html = f.read()
                    self.send_response(200)
                    self.send_header('Content-Type', 'text/html; charset=utf-8')
                    self.send_header('Content-Length', str(len(raw_html)))
                    self.send_header('Cache-Control', 'no-store, no-cache, must-revalidate, max-age=0')
                    self.send_header('Pragma', 'no-cache')
                    self.send_header('Expires', '0')
                    self.end_headers()
                    self.wfile.write(raw_html)
                    return
                except Exception:
                    pass

        if path == '/api/obs_theme':
            self.send_json(read_obs_theme())
            return

        if path == '/api/avatars/cache-info':
            import avatar_cache_service
            info = avatar_cache_service.get_cache_info(DATA_ROOT)
            self.send_json(info)
            return

        if path == '/api/avatar/fetch':
            import avatar_cache_service
            query = urllib.parse.parse_qs(parsed.query)
            plat = query.get('platform', ['twitch'])[0]
            uname = query.get('username', [''])[0]
            img_data = avatar_cache_service.get_or_fetch_avatar(DATA_ROOT, plat, uname)
            if img_data:
                self.send_response(200)
                self.send_header('Content-Type', 'image/png')
                self.send_header('Content-Length', str(len(img_data)))
                self.send_header('Cache-Control', 'public, max-age=86400')
                self.end_headers()
                self.wfile.write(img_data)
            else:
                self.send_response(404)
                self.end_headers()
            return

        if path in ('/favicon.ico', '/favicon.png', '/api/app-icon'):
            ed = getattr(rvc_service, 'edition', 'full')
            if path == '/favicon.png':
                cand = [
                    os.path.join(DIST_DIR, 'assets', 'icon.png'),
                    os.path.join(DIST_DIR, 'assets', f'bp-{ed}-icon.png'),
                    os.path.join(SRC_DIR, 'assets', 'icon.png'),
                    os.path.join(ROOT_DIR, 'assets', 'icons', f'bp-{ed}-icon.png'),
                ]
                content_type = 'image/png'
            else:
                icon_file = 'bp-full-icon.ico' if ed == 'full' else 'bp-lite-icon.ico'
                cand = [
                    os.path.join(DIST_DIR, 'assets', 'icon.ico'),
                    os.path.join(DIST_DIR, 'assets', f'icon_{ed}.ico'),
                    os.path.join(ROOT_DIR, 'assets', 'icons', icon_file),
                    os.path.join(SRC_DIR, 'assets', f'icon_{ed}.ico'),
                    os.path.join(SRC_DIR, 'assets', 'icon.ico'),
                ]
                content_type = 'image/x-icon'
            for c_path in cand:
                if os.path.isfile(c_path):
                    try:
                        with open(c_path, 'rb') as f_ico:
                            ico_data = f_ico.read()
                        self.send_response(200)
                        self.send_header('Content-Type', content_type)
                        self.send_header('Content-Length', str(len(ico_data)))
                        self.send_header('Cache-Control', 'public, max-age=86400')
                        self.end_headers()
                        self.wfile.write(ico_data)
                        return
                    except Exception:
                        pass

        if path in ('/manifest.json', '/manifest.webmanifest'):
            manifest_candidates = [
                os.path.join(DIST_DIR, 'manifest.json'),
                os.path.join(ROOT_DIR, 'public', 'manifest.json'),
                os.path.join(SRC_DIR, 'manifest.json'),
            ]
            for m_path in manifest_candidates:
                if os.path.isfile(m_path):
                    try:
                        with open(m_path, 'rb') as f_man:
                            man_data = f_man.read()
                        self.send_response(200)
                        self.send_header('Content-Type', 'application/manifest+json; charset=utf-8')
                        self.send_header('Content-Length', str(len(man_data)))
                        self.send_header('Cache-Control', 'public, max-age=86400')
                        self.end_headers()
                        self.wfile.write(man_data)
                        return
                    except Exception:
                        pass

        if path == '/api/chatbot/auth/status':
            origin = self.headers.get('Origin')
            if origin:
                parsed_origin = urllib.parse.urlparse(origin)
                if parsed_origin.scheme != 'http' or parsed_origin.hostname not in ('localhost', '127.0.0.1') or parsed_origin.port != self.server.server_port:
                    self.send_json({'error':'Invalid origin'},403); return
            data = bot_accounts.public()
            with chat_bridge._lock:
                for platform, info in data.items():
                    client = chat_bridge._clients.get(platform)
                    info['ready'] = bool(client and getattr(client,'is_connected',False) and getattr(client,'can_send',False))
            self.send_json(data); return

        if path == '/api/legacy/secret-sounds':
            origin=self.headers.get('Origin')
            if origin:
                parsed_origin=urllib.parse.urlparse(origin)
                if parsed_origin.scheme!='http' or parsed_origin.hostname not in ('localhost','127.0.0.1') or parsed_origin.port!=self.server.server_port:
                    self.send_json({'error':'Invalid origin'},403);return
            self.send_json(legacy_secret_sounds.read() if LEGACY_FILTER_IMPORT_ENABLED else {'found':False,'entries':[]});return
        if path.startswith('/legacy-secret-sound/'):
            origin=self.headers.get('Origin')
            if origin:
                parsed_origin=urllib.parse.urlparse(origin)
                if parsed_origin.scheme!='http' or parsed_origin.hostname not in ('localhost','127.0.0.1') or parsed_origin.port!=self.server.server_port:
                    self.send_json({'error':'Invalid origin'},403);return
            ident=path.removeprefix('/legacy-secret-sound/')
            target=legacy_secret_sounds.find(ident)
            if target:serve_media(self,target)
            else:self.send_error(404)
            return

        if path == '/api/dns/settings':
            origin=self.headers.get('Origin')
            if origin:
                parsed_origin=urllib.parse.urlparse(origin)
                if parsed_origin.scheme!='http' or parsed_origin.hostname not in ('localhost','127.0.0.1') or parsed_origin.port!=self.server.server_port:
                    self.send_json({'error':'Invalid origin'},403);return
            self.send_json({**dns_settings.public(),'has_saved':dns_settings.path.exists()});return

        if path == '/api/legacy/user-filters':
            origin=self.headers.get('Origin')
            if origin:
                parsed_origin=urllib.parse.urlparse(origin)
                if parsed_origin.scheme!='http' or parsed_origin.hostname not in ('localhost','127.0.0.1') or parsed_origin.port!=self.server.server_port:
                    self.send_json({'error':'Invalid origin'},403);return
            if not LEGACY_FILTER_IMPORT_ENABLED:self.send_json({});return
            from legacy_user_filters import load
            self.send_json(load());return

        if path == '/api/stream-title':
            qs = urllib.parse.parse_qs(parsed.query)
            plat = qs.get('platform', [''])[0].lower()
            chan = qs.get('channel', [''])[0].strip()
            if not chan:
                with chat_bridge._lock:
                    chan = chat_bridge._statuses.get(plat, {}).get('target', '')
            title = chat_bridge.fetch_stream_title(plat, chan)
            with chat_bridge._lock:
                if plat in chat_bridge._statuses and title:
                    chat_bridge._statuses[plat]['title'] = title
            self.send_json({'ok': True, 'platform': plat, 'channel': chan, 'title': title})
            return

        if path == '/api/translate/mode':
            self.send_json({'ok': True, 'mode': chat_bridge.get_translate_mode()})
            return

        if path == '/api/clip-hotkey/status':
            origin=self.headers.get('Origin')
            if origin:
                parsed_origin=urllib.parse.urlparse(origin)
                if parsed_origin.scheme!='http' or parsed_origin.hostname not in ('localhost','127.0.0.1') or parsed_origin.port!=self.server.server_port:
                    self.send_json({'error':'Invalid origin'},403);return
            self.send_json({'active':False,'suspended':True});return

        # Tutorial window (tutorial_service.py): the owner's pages from men9ch.com, kept on this PC
        if path == '/api/tutorial':
            if tutorial is None: self.send_json({'doc': None, 'online': False}); return
            self.send_json(tutorial.refresh() if 'refresh=1' in parsed.query.split('&') else tutorial.public()); return
        if path.startswith('/api/tutorial/media/'):
            found = tutorial.media(path.rsplit('/', 1)[1]) if tutorial is not None else None
            if not found: self.send_json({'error': 'not found'}, 404); return
            self.send_tutorial_file(*found); return

        if path == '/api/obs/status':
            origin=self.headers.get('Origin')
            if origin:
                parsed_origin=urllib.parse.urlparse(origin)
                if parsed_origin.scheme!='http' or parsed_origin.hostname not in ('localhost','127.0.0.1') or parsed_origin.port!=self.server.server_port:
                    self.send_json({'error':'Invalid origin'},403);return
            self.send_json(obs_connection.public()); return

        if path in ('/api/stream-summary', '/api/stream-summary/item', '/api/stream-summary/image'):
            ident = (urllib.parse.parse_qs(parsed.query).get('id') or [''])[0]
            try:
                if path.endswith('/item'): self.send_json(stream_summary.get(ident))
                elif path.endswith('/image'):
                    data = stream_summary._path(ident, '.png').read_bytes()
                    self.send_response(200); self.send_header('Content-Type', 'image/png'); self.send_header('Content-Length', str(len(data))); self.end_headers(); self.wfile.write(data)
                else: self.send_json(dict(stream_summary.state(), items=stream_summary.list() if 'list' in parsed.query else []))
            except (ValueError, FileNotFoundError): self.send_json({'error': 'not found'}, 404)
            return

        if path == '/api/supporters':
            from supporters_service import fetch
            self.send_json(fetch());return

        if path=='/api/app-instance':

            self.send_json({'application':'BroadcastPlayroom3','project':APP_PROJECT_ID,'edition':rvc_service.edition,'closing':app_presence.status()['closing']});return

        if path=='/api/input/admin':
            try:
                import input_monitor
                self.send_json(dict(input_monitor.elevated.status(), on=_input_admin_wanted()))
            except Exception as e:
                self.send_json({'error': str(e)[:200]}, 500)
            return
        if path=='/api/obs/audio/stream':
            # Waveform widget: OBS audio levels as server-sent events (refuses other websites)
            try: obs_audio.sse_handler(self, parsed.query)
            except Exception:
                try: self.send_json({'error':'audio levels unavailable'},500)
                except Exception: pass
            return
        if path.startswith('/api/relay/'):
            try:
                q = urllib.parse.parse_qs(parsed.query)
                if path == '/api/relay/status': self.send_json(relay.public())
                elif path == '/api/relay/compact': self.send_json(relay.compact())
                elif path == '/api/relay/twitch-servers': self.send_json({'servers': [{'url': u, 'name': n} for u, n in relay.twitch_servers()]})
                elif path == '/api/relay/obs': self.send_json(relay.obs_status())
                elif path == '/api/relay/obs-bitrate':
                    kbps, src = relay.obs_bitrate_kbps(); self.send_json({'kbps': kbps, 'source': src})
                elif path == '/api/relay/speedtest':
                    st = relay_speed.status(); r = st.get('result')
                    if r:
                        kbps, src = relay.obs_bitrate_kbps(); kbps = kbps or 6160
                        st['fits'] = speed_test.platforms_that_fit(r['upload_mbps'], kbps); st['stream_kbps'] = kbps; st['bitrate_source'] = src
                    self.send_json(st)
                else: self.send_json({'error': 'not found'}, 404)
            except Exception as e:
                self.send_json({'error': str(e)[:200]}, 500)
            return
        if path=='/api/obs/audio/sources':
            try: self.send_json(obs_audio.audio.sources())
            except Exception as e: self.send_json({'enabled':False,'state':'off','sources':[],'error':str(e)[:200]})
            return
        if path=='/api/input/stream':
            # Input Display widget: keys / mouse / controller state as server-sent events (refuses other websites)
            try:
                import input_monitor
                input_monitor.sse_handler(self, parsed.query)
            except Exception:
                try: self.send_json({'error':'input display unavailable'},500)
                except Exception: pass
            return
        if path=='/api/app-presence':

            self.send_json(app_presence.status());return

        if path=='/api/app-presence/stream':

            try:

                from app_window_frame import apply_icon_to_app_windows

                apply_icon_to_app_windows()

            except Exception:

                pass

            client=urllib.parse.parse_qs(parsed.query).get('client',[''])[0]

            if not client or len(client)>128:self.send_json({'error':'Invalid client'},400);return
            # Only real app windows (/index.html...) keep the program alive. v3.78-v3.84 served the
            # main page at "/" so OBS Browser Sources (/?p=N) registered as app windows and the
            # process never exited after the user closed the window. Ignore any other page path.
            _ref=self.headers.get('Referer') or ''
            if _ref and urllib.parse.urlparse(_ref).path!='/index.html':
                self.send_json({'error':'Not an app window'},403);return
            token=app_presence.open(client)
            if not token:self.send_json({'error':'Closed client'},410);return
            self.send_response(200);self.send_header('Content-Type','text/event-stream');self.send_header('Cache-Control','no-store');self.end_headers()
            self.connection.settimeout(3)
            try:
                while app_presence.touch(token):
                    self.wfile.write(b'data: ready\n\n');self.wfile.flush();time.sleep(1)
            except (OSError,TimeoutError):pass
            finally:app_presence.close(token)
            return

        if path=='/api/dock/status':
            layout=get_layout() or {};pages=layout.get('pages',[]);page=next((p for p in pages if p.get('id')==layout.get('activePageId')),pages[0] if pages else {})
            statuses=chat_bridge.get_status();counts={key:int(value.get('viewers') or 0) for key,value in statuses.items() if value.get('connected')}
            with overlay_events.lock:
                recent=[dict(item['payload'],id=item['payload'].get('id',item['id']),author=item['payload'].get('username',''),raw_author=item['payload'].get('username','')) for item in overlay_events.chat]
            state={**DOCK_STATE,'pages':[{'id':p.get('id'),'name':p.get('name',p.get('id'))} for p in pages],'active_page_id':page.get('id'),'active_widgets':[dict(w,enabled=not w.get('hidden',False),name=w.get('title',w['type'])) for w in page.get('widgets',[])],'viewers':{'total':sum(counts.values()),'platforms':counts},'recent_messages':recent,'game_result':game_result.state(),'speedrun':speedrun_state(),'widgets_installed':{'chat':any(w.get('type')=='chat' for w in page.get('widgets',[])),'replie':True,'ask':True,'giveaway':True}}  # ASK/Replie/Giveaway are built into the overlay: no widget needed, Dock controls always usable
            from obs_scene_info import dock_scene
            obs_status=obs_connection.public();state['scene_overlay']=dock_scene(layout,obs_status['scene']);state['obs_stream']=obs_status['stream']
            self.send_json({'status':state});return
        if path=='/api/giveaway-settings':
            self.send_json(((get_layout() or {}).get('legacyTools') or {}).get('giveaway') or {});return
        if path=='/api/desktop-overlays':
            self.send_json({**desktop_overlays.snapshot(),'settings':{key:value for key,value in ((get_layout() or {}).get('legacyTools') or {}).items() if key=='more_overlays' or key.startswith('game_overlay_') or key.startswith('viewer_overlay_')}});return
        if path=='/api/game-chat-settings':
            from game_chat_settings import snapshot
            layout=get_layout() or {};settings={**(layout.get('legacyChat') or {}),**(layout.get('legacyTools') or {})}
            self.send_json(snapshot(settings));return
        if path=='/legacy-game-chat.html':
            self.serve_custom_file(os.path.join(DIST_DIR,'legacy_game_chat.html'),'text/html; charset=utf-8');return
        if path in ('/game-chat-config','/game-theme','/game-custom-css'):
            settings={**((get_layout() or {}).get('legacyChat') or {}),**((get_layout() or {}).get('legacyTools') or {})}
            config=build_game_chat_config(settings)
            if path=='/game-chat-config':self.send_json(config)
            else:
                data=config['theme_css' if path=='/game-theme' else 'custom_css'].encode('utf-8');self.send_response(200);self.send_header('Content-Type','text/css; charset=utf-8');self.send_header('Content-Length',str(len(data)));self.end_headers();self.wfile.write(data)
            return
        if path == '/legacy-chat.html':
            self.serve_custom_file(os.path.join(DIST_DIR,'legacy_chat.html'),'text/html; charset=utf-8')
            return
        if path in ('/chat-config','/config'):
            layout=get_layout() or {};settings=layout.get('legacyChat') or {};query=urllib.parse.parse_qs(parsed.query);wid=query.get('id',[''])[0]
            if path=='/config' or wid=='__global__':
                self.send_json(build_global_chat_config(settings));return
            else:
                pages=layout.get('pages',[]);page_value=query.get('p',[layout.get('activePageId','')])[0]
                selected=next((page for page in pages if str(page.get('id'))==page_value or str(page.get('name','')).lower()==str(page_value).lower()),None)
                if selected is None and str(page_value).isdigit() and 1<=int(page_value)<=len(pages):selected=pages[int(page_value)-1]
                candidates=selected.get('widgets',[]) if selected else [widget for page in pages for widget in page.get('widgets',[])]
                widget=next((widget for widget in candidates if str(widget.get('id'))==wid),{})
            self.send_json(build_chat_config(widget,settings))
            return
        if path.startswith(('/emote/','/game-emote/')):
            layout=get_layout() or {}
            if path.startswith('/game-emote/'):
                settings={**(layout.get('legacyChat') or {}),**(layout.get('legacyTools') or {})}
                animated=settings.get('game_overlay_animated_emotes',False)
            else:animated=(layout.get('legacyChat') or {}).get('overlay_animated_emotes',True)
            result=emote_service.read(urllib.parse.unquote(path.rsplit('/',1)[-1]),animated)
            if result is None:self.send_error(404)
            else:
                data,mime=result;self.send_response(200);self.send_header('Content-Type',mime);self.send_header('Content-Length',str(len(data)));self.send_cors_headers();self.end_headers();self.wfile.write(data)
            return
        if path.startswith('/logo/'):

            platform=path.rsplit('/',1)[-1].lower()
            if platform in ('twitch','youtube','kick','tiktok','soop','mylive'):
                _logo_file=None
                for _logo_base in (DIST_DIR,SRC_DIR):
                    _logo_cand=os.path.join(_logo_base,'assets',platform+'.png')
                    if os.path.isfile(_logo_cand):_logo_file=_logo_cand;break
                if _logo_file:self.serve_custom_file(_logo_file,'image/png')
                else:self.send_error(404)
            else:self.send_error(404)
            return
        if path.startswith('/playroom-media/'):
            origin=self.headers.get('Origin')
            if origin:
                parsed_origin=urllib.parse.urlparse(origin)
                if parsed_origin.scheme!='http' or parsed_origin.hostname not in ('localhost','127.0.0.1') or parsed_origin.port!=self.server.server_port:
                    self.send_json({'error':'Invalid origin'},403);return
            media=playroom_media.find(path)
            if media is None:self.send_error(404)
            else:serve_media(self,media)
            return
        if path == '/api/avatar/sync':
            avatar_mic_service.sync(get_layout())
            self.send_json({'ok':True})
            return
        if path == '/api/donation-goals':
            donation_goal_service.sync(get_layout())
            self.send_json(donation_goal_service.snapshot())
            return
        if path in ('/api/now-playing', '/api/now-playing/thumbnail'):
            source = urllib.parse.parse_qs(parsed.query).get('source', ['auto'])[0]
            if path.endswith('/thumbnail'):
                target = now_playing_service.thumbnail(source)
                if target:
                    serve_media(self, target)
                else:
                    self.send_error(404)
            else:
                state = now_playing_service.snapshot(source)
                state['thumbnail'] = ('/api/now-playing/thumbnail?source=' + urllib.parse.quote(source)) if state['thumbnail'] else ''
                self.send_json(state)
            return
        if path == '/api/viewer-overlay':
            from viewer_overlay_config import snapshot
            self.send_json(snapshot(get_layout(),chat_bridge.get_status()));return
        if path == '/api/capabilities':
            self.send_json(rvc_service.capabilities())
            return
        if path == '/api/ui/heartbeat':   # v3.81: must live outside the /api/rvc/ block (v3.76 put it inside, so it never ran)
            try:
                import power_guard
                _hq = urllib.parse.parse_qs(parsed.query)
                _hb = _hq.get('mem', ['-1'])[0]
                _geo = None
                try:
                    _vals = [int(float(_hq[k][0])) for k in ('x', 'y', 'w', 'h')]
                    if _vals[2] >= 300 and _vals[3] >= 200 and all(-20000 < v < 20000 for v in _vals):
                        _geo = tuple(_vals)
                except Exception:
                    _geo = None
                _hid = _hq.get('hid', [''])[0]
                power_guard.beat(int(_hb) if _hb.lstrip('-').isdigit() else None, _geo,
                                 (_hid == '1') if _hid in ('0', '1') else None)
            except Exception:
                pass
            self.send_json({'ok': True})
            return
        if path.startswith('/api/rvc/'):

            try:

                if path == '/api/rvc/models':self.send_json({'models':rvc_service.public_models(),'status':rvc_service.status()})

                elif path == '/api/rvc/catalog':self.send_json({'models':rvc_service.public_catalog()})

                elif path == '/api/rvc/status':self.send_json(rvc_service.status())
                elif path == '/api/rvc/preview':
                    # Read a test message with one specific model (catalog "test listen" button);
                    # does not change the active model. Edge-TTS first, then that model.
                    _q=urllib.parse.parse_qs(parsed.query)
                    _model_id=_q.get('id',[''])[0]
                    _text=(_q.get('text',[''])[0] or 'สวัสดีครับ ยินดีต้อนรับทุกคนเข้าสู่ห้องแชทไลฟ์สตรีม!')[:200]
                    _gender=_q.get('gender',['female'])[0];_rate=_q.get('rate',['+0%'])[0];_pitch=_q.get('pitch',['+0Hz'])[0]
                    try:
                        _base=tts_service.generate_audio_bytes(_text,_gender,_rate,_pitch,'+0%')
                        if not _base:raise ValueError('สร้างเสียงอ่านไม่สำเร็จ กรุณาตรวจการเชื่อมต่ออินเทอร์เน็ต')
                        _audio=rvc_service.preview(_model_id,_base)
                    except ValueError as error:
                        self.send_json({'error':str(error)},400);return
                    self.send_response(200);self.send_header('Content-Type','audio/wav');self.send_header('Content-Length',str(len(_audio)))
                    self.send_header('Cache-Control','no-store');self.end_headers();self.wfile.write(_audio)

                else:self.send_json({'error':'Unknown RVC endpoint'},404)
            except PermissionError as error:self.send_json({'error':str(error)},403)
            except Exception as error:self.send_json({'error':str(error)},500)
            return

        if path.startswith(('/widget-image/' , '/widget-video/', '/character/', '/avatar-preset/')):
            media = find_media(path, get_layout())
            if media is None:
                self.send_error(404, 'Migrated media not found')
            else:
                serve_media(self, media)
            return

        if path == '/editor':
            self.send_response(302)
            suffix = ('&' + parsed.query) if parsed.query else ''
            self.send_header('Location', '/index.html?tool=composer' + suffix)
            self.end_headers()
            return
        views = {'/': self.legacy_view, '/composer': 'composer', '/composer.html': 'composer',
                 '/overlay.html': self.legacy_view, '/chat-widget': 'chat',
                 '/giveaway': 'giveaway', '/giveaway_overlay.html': 'giveaway',
                 '/playroom-widget': 'playroom', '/playroom.html': 'playroom',
                 '/viewer_overlay.html': 'viewer'}
        if path in views:
            if views[path]=='viewer':
                self.serve_custom_file(os.path.join(DIST_DIR,'legacy_viewer.html'),'text/html; charset=utf-8');return
            self.serve_overlay(views[path])
            return
        if path in ('/dock', '/dock-offline.html'):
            self.serve_custom_file(os.path.join(DIST_DIR, 'dock.html'), 'text/html; charset=utf-8')
            return
        if path == '/dock-sw.js':
            body = b"self.addEventListener('install',()=>self.skipWaiting());self.addEventListener('activate',e=>e.waitUntil(self.registration.unregister()));"
            self.send_response(200)
            self.send_header('Content-Type', 'application/javascript')
            self.send_header('Content-Length', str(len(body)))
            self.send_header('Cache-Control', 'no-store')
            self.end_headers()
            self.wfile.write(body)
            return

        if path == '/api/overlay/events':
            qs = urllib.parse.parse_qs(parsed.query)
            try:
                after = int(qs['after'][0]) if 'after' in qs else None
                data = overlay_events.read(after, qs.get('epoch', [None])[0])
                self.send_json(data)
            except (ValueError, TypeError):
                self.send_json({'error': 'Invalid cursor'}, 400)
            return

        # 1. API: Composer Layout Sync for OBS

        if path == '/api/streamlabs/status':
            self.send_json(streamlabs_alerts.public() if streamlabs_alerts is not None else {'connected': False, 'state': 'unavailable'}); return
        if path == '/api/easydonate/status':
            self.send_json(easydonate_alerts.public() if easydonate_alerts is not None else {'connected': False, 'state': 'unavailable'}); return
        if path == '/api/men9ch/status':
            self.send_json(men9ch_alerts.public() if men9ch_alerts is not None else {'enabled': False, 'connected': False, 'state': 'unavailable'}); return
        if path == '/api/hiwdo/status':
            self.send_json(hiwdo_alerts.public() if hiwdo_alerts is not None else {'connected': False, 'state': 'unavailable'}); return
        if path == '/api/event-alerts/config':
            if event_alert_store is None:
                self.send_json({'error': 'event alerts unavailable'}, 503); return
            self.send_json(event_alert_store.load(LAYOUT_FILE)); return
        if path == '/api/event-list':
            self.send_json(overlay_events.event_list()); return
        if path == '/api/game-result':
            self.send_json(game_result.state()); return
        if path == '/api/speedrun':
            self.send_json(speedrun_state()); return
        if path == '/api/gacha':
            self.send_json({'commands': gacha.command_list()}); return
        if path == '/api/game-result/log':
            self.send_json(game_result.log()); return
        if path == '/api/rank-img':
            self.send_json({'imgs': rank_images.listing(), 'games': custom_games.list()}); return
        if path == '/api/rank-img/file':
            try:
                _q = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
                _f = rank_images.path((_q.get('g') or [''])[0], (_q.get('k') or [''])[0])
            except ValueError:
                self.send_json({'error': 'bad picture'}, 400); return
            if not _f.is_file():
                self.send_json({'error': 'no picture'}, 404); return
            self.serve_custom_file(str(_f), 'image/webp'); return
        if path == '/api/goal-counts':
            _gc = overlay_events.goal_counts()
            if men9ch_alerts is not None:
                try: _gc.update(men9ch_alerts.goal_numbers())
                except Exception: pass
            self.send_json(_gc); return
        if path == '/api/composer/layout':

            layout_data = get_layout()
            if 'preview=1' in (parsed.query or ''): layout_data = layout_with_preview(layout_data)   # OBS pages only, never the editor
            payload = json.dumps(layout_data, ensure_ascii=False).encode('utf-8')
            self.send_response(200)
            self.send_header('Content-Type', 'application/json; charset=utf-8')
            self.send_header('Content-Length', str(len(payload)))
            self.send_header('Cache-Control', 'no-store, no-cache, must-revalidate')
            self.send_cors_headers()
            self.end_headers()
            self.wfile.write(payload)
            return

        # 2. API: Server status & OBS URLs
        if path == '/api/server_status':
            status_data = {
                'status': 'online',
                'port': PORT,
                'version': get_current_version(),
                'obs_composer_url': f"http://localhost:{PORT}/",
                'legacy_listeners': LEGACY_STATUS,
                'obs_overlay_url': f"http://127.0.0.1:{PORT}/overlay.html",
                'obs_dock_url': f"http://127.0.0.1:{PORT}/dock.html"
            }
            payload = json.dumps(status_data, ensure_ascii=False).encode('utf-8')
            self.send_response(200)
            self.send_header('Content-Type', 'application/json; charset=utf-8')
            self.send_header('Content-Length', str(len(payload)))
            self.send_cors_headers()
            self.end_headers()
            self.wfile.write(payload)
            return

        # 3. Other APIs
        if path.startswith('/api/'):
            self.handle_api(parsed)
            return

        # 4. Fallback File Routing (Overlay / Composer / Dock from dist or src)
        clean_path = path.lstrip('/')
        if clean_path in ['composer.html', 'overlay.html']:
            # Prefer dist/composer.html, fallback to src/composer.html
            target = os.path.join(DIST_DIR, 'composer.html')
            if not os.path.exists(target):
                target = os.path.join(SRC_DIR, 'composer.html')
            if os.path.exists(target):
                self.serve_custom_file(target, 'text/html; charset=utf-8')
                return

        if clean_path == 'dock.html':
            target = os.path.join(DIST_DIR, 'dock.html')
            if not os.path.exists(target):
                target = os.path.join(SRC_DIR, 'dock.html')
            if os.path.exists(target):
                self.serve_custom_file(target, 'text/html; charset=utf-8')
                return

        # Never reuse a cached application shell after a Dev restart.
        if clean_path in ('', 'index.html'):
            self.serve_custom_file(os.path.join(DIST_DIR, 'index.html'), 'text/html; charset=utf-8')
            return

        # 5. Direct Un-Cached Delivery for all frontend assets (CSS, JS, images, fonts, icons)
        # Guarantees ZERO 304 Not Modified and immediate updates without browser cache lockups
        target_file = None
        # "/C:/..." and "/../" would reach any file on the PC: only names inside dist/ and src/ are served
        if ':' in clean_path or '\\' in clean_path or '..' in clean_path.split('/') or clean_path.startswith('/'):
            self.send_error(404); return
        dist_candidate = os.path.join(DIST_DIR, clean_path)
        if os.path.exists(dist_candidate) and os.path.isfile(dist_candidate):
            target_file = dist_candidate
        elif clean_path:
            src_candidate = os.path.join(SRC_DIR, clean_path)
            if os.path.exists(src_candidate) and os.path.isfile(src_candidate):
                target_file = src_candidate

        if target_file:
            mime = 'application/octet-stream'
            if clean_path.endswith('.js'): mime = 'application/javascript; charset=utf-8'
            elif clean_path.endswith('.css'): mime = 'text/css; charset=utf-8'
            elif clean_path.endswith('.png'): mime = 'image/png'
            elif clean_path.endswith('.jpg') or clean_path.endswith('.jpeg'): mime = 'image/jpeg'
            elif clean_path.endswith('.svg'): mime = 'image/svg+xml'
            elif clean_path.endswith('.ico'): mime = 'image/x-icon'
            elif clean_path.endswith('.gif'): mime = 'image/gif'
            elif clean_path.endswith('.webp'): mime = 'image/webp'
            elif clean_path.endswith('.mp3'): mime = 'audio/mpeg'
            elif clean_path.endswith('.wav'): mime = 'audio/wav'
            elif clean_path.endswith('.ogg'): mime = 'audio/ogg'
            elif clean_path.endswith('.mp4'): mime = 'video/mp4'
            elif clean_path.endswith('.webm'): mime = 'video/webm'
            elif clean_path.endswith('.json') or clean_path.endswith('.webmanifest'): mime = 'application/json; charset=utf-8'
            elif clean_path.endswith('.html'): mime = 'text/html; charset=utf-8'
            elif clean_path.endswith('.woff2'): mime = 'font/woff2'
            elif clean_path.endswith('.woff'): mime = 'font/woff'
            elif clean_path.endswith('.ttf'): mime = 'font/ttf'
            self.serve_custom_file(target_file, mime)
            return

        super().do_GET()

    def do_POST(self):

        parsed = urllib.parse.urlparse(self.path)

        path = parsed.path
        if path == '/api/composer/preview':
            try:
                size = int(self.headers.get('Content-Length', 0))
                if not 0 < size <= 4194304: raise ValueError()
                body = json.loads(self.rfile.read(size))
                set_composer_preview(body.get('widget') if isinstance(body, dict) else None)
                self.send_json({'ok': True})
            except (ValueError, TypeError):
                self.send_json({'error': 'bad preview'}, 400)
            return
        # --- plugin system hook (isolated; any failure falls through to core handlers) ---
        try:
            from plugin_manager import plugin_manager as _plg_pm
            if path == '/plugins' or path.startswith('/plugins/') or path.startswith('/api/plugins'):
                _pb = self.rfile.read(int(self.headers.get('Content-Length', 0) or 0))
                _plg_r = _plg_pm.handle_http('POST', path, parsed.query, _pb, self.headers)
                if _plg_r is not None:
                    self.send_response(_plg_r[0])
                    for _k, _v in _plg_r[1].items():
                        self.send_header(_k, _v)
                    self.send_header('Content-Length', str(len(_plg_r[2])))
                    self.end_headers()
                    self.wfile.write(_plg_r[2])
                    return
        except Exception:
            pass
        # --- end plugin system hook ---

        if path.startswith('/api/relay/'):
            # Relay settings and controls: this app's own pages only (stream keys live here)
            try:
                origin = urllib.parse.urlparse(self.headers.get('Origin', ''))
                if origin.scheme != 'http' or origin.hostname not in ('localhost', '127.0.0.1') or origin.port != self.server.server_port:
                    self.send_json({'error': 'Invalid origin'}, 403); return
                size = int(self.headers.get('Content-Length', 0) or 0)
                if not 0 <= size <= 65536: raise ValueError('invalid')
                data = json.loads(self.rfile.read(size) or b'{}') if size else {}
                if not isinstance(data, dict): raise ValueError('invalid')
                if path == '/api/relay/settings': self.send_json(relay.save_settings(data))
                elif path == '/api/relay/enable': self.send_json(relay.set_enabled(bool(data.get('on'))))
                elif path == '/api/relay/reveal': self.send_json({'key': relay.reveal_key(str(data.get('id', '')))})
                elif path == '/api/relay/target/stop': self.send_json(relay.stop_target(str(data.get('id', ''))))
                elif path == '/api/relay/target/start': self.send_json(relay.start_target(str(data.get('id', ''))))
                elif path == '/api/relay/obs/point': self.send_json(relay.obs_point_here())
                elif path == '/api/relay/obs/restore': self.send_json(relay.obs_restore())
                elif path == '/api/relay/obs/stream': relay.obs_stream(bool(data.get('start'))); self.send_json({'ok': True})
                elif path == '/api/relay/speedtest/start': self.send_json(relay_speed.start())
                elif path == '/api/relay/speedtest/stop': relay_speed.stop(); self.send_json({'ok': True})
                else: self.send_json({'error': 'not found'}, 404)
            except ValueError as e:
                self.send_json({'error': str(e)[:200]}, 400)
            except Exception as e:
                self.send_json({'error': str(e)[:200]}, 500)
            return
        if path == '/api/avatars/clear-cache':
            import avatar_cache_service
            avatar_cache_service.clear_cache(DATA_ROOT)
            info = avatar_cache_service.get_cache_info(DATA_ROOT)
            self.send_json({'success': True, 'info': info})
            return

        if path == '/api/app/ready':
            global _app_frontend_ready
            _app_frontend_ready = True
            self.send_json({'ok': True, 'ready': True})
            return

        if path == '/api/platform/settings':
            try:
                size = int(self.headers.get('Content-Length', 0))
                data = json.loads(self.rfile.read(size).decode('utf-8'))
                _save_platform_settings(data)
                self.send_json({'success': True})
            except Exception as e:
                self.send_json({'success': False, 'error': str(e)})
            return

        if path in ('/api/ask/history', '/api/ask/history/open', '/api/ask/history/delete'):
            try:
                size = int(self.headers.get('Content-Length', 0))
                if size > 6_000_000:
                    raise ValueError('request too large')
                payload = json.loads(self.rfile.read(size).decode('utf-8') or '{}')
                if path == '/api/ask/history':
                    self.send_json({'success': True, 'item': _ask_history_save(payload)})
                elif path == '/api/ask/history/open':
                    self.send_json({'success': True, 'path': _ask_history_open(payload.get('id'), payload.get('what') or 'image')})
                else:
                    self.send_json({'success': _ask_history_delete(payload.get('id'))})
            except Exception as e:
                self.send_json({'success': False, 'error': str(e)})
            return

        if path == '/api/ui-lang':
            try:
                size = int(self.headers.get('Content-Length', 0))
                payload = json.loads(self.rfile.read(size).decode('utf-8') or '{}')
                self.send_json({'success': True, 'lang': _write_ui_lang(payload.get('lang'))})
            except Exception as e:
                self.send_json({'success': False, 'error': str(e)})
            return

        if path == '/api/user-roster':
            try:
                size = int(self.headers.get('Content-Length', 0))
                payload = json.loads(self.rfile.read(size).decode('utf-8'))
                roster = payload.get('roster') if isinstance(payload, dict) and 'roster' in payload else payload
                if isinstance(roster, list):
                    _save_user_roster(roster)
                    self.send_json({'success': True, 'count': len(roster)})
                else:
                    self.send_json({'success': False, 'error': 'Invalid roster format'})
            except Exception as e:
                self.send_json({'success': False, 'error': str(e)})
            return

        if path == '/api/messages/inject':
            try:
                size = int(self.headers.get('Content-Length', 0))
                data = json.loads(self.rfile.read(size).decode('utf-8'))
                from chat_twitch import ChatMessage
                plat = data.get('platform', 'twitch').lower()
                extra = data.get('extra', {})
                if 'gift_name' in data: extra['gift_name'] = data['gift_name']
                if 'count' in data: extra['count'] = data['count']
                if 'months' in data: extra['months'] = data['months']
                if 'viewers' in data: extra['viewers'] = data['viewers']
                msg = ChatMessage(
                    platform=plat,
                    author=data.get('author') or data.get('username') or 'Viewer',
                    text=data.get('text', ''),
                    event=data.get('event', 'message'),
                    amount=data.get('amount'),
                    extra=extra
                )
                chat_bridge._on_message(plat, msg)
                self.send_json({'success': True, 'id': chat_bridge._msg_id_counter})
            except Exception as e:
                self.send_json({'success': False, 'error': str(e)}, 400)
            return

        if path == '/api/dictionary/import':
            try:
                size = int(self.headers.get('Content-Length', 0))
                raw_body = self.rfile.read(size).decode('utf-8')
                data = json.loads(raw_body)
                res = dict_manager.import_dict(data)
                self.send_json(res)
            except Exception as e:
                self.send_json({'success': False, 'error': str(e)}, 400)
            return

        if path in ('/api/clip-hotkey','/api/clip-markers'):

            self.send_json({'ok':False,'error':'พักการใช้งานมาร์กคลิปชั่วคราว'},410);return

        if path=='/api/dictionary/auto-sync':
            # Replace page switch: fetch new words from the Men9ch Wiki by itself each time the program opens
            origin=self.headers.get('Origin')
            if origin:
                parsed_origin=urllib.parse.urlparse(origin)
                if parsed_origin.scheme!='http' or parsed_origin.hostname not in ('localhost','127.0.0.1') or parsed_origin.port!=self.server.server_port:
                    self.send_json({'error':'Invalid origin'},403);return
            try:
                size=int(self.headers.get('Content-Length',0))
                if not 0<size<=1024:raise ValueError('Invalid request size')
                data=json.loads(self.rfile.read(size))
                self.send_json(dict_manager.set_auto_sync(bool(data.get('on'))))
            except Exception as e:
                self.send_json({'success':False,'error':str(e)},400)
            return
        if path=='/api/game-chat-settings':
            try:
                origin=self.headers.get('Origin')
                if origin:
                    parsed_origin=urllib.parse.urlparse(origin)
                    if parsed_origin.scheme!='http' or parsed_origin.hostname not in ('localhost','127.0.0.1') or parsed_origin.port!=self.server.server_port:
                        self.send_json({'error':'Invalid origin'},403);return
                size=int(self.headers.get('Content-Length',0))
                if not 0<size<=32768:raise ValueError('Invalid request size')
                data=json.loads(self.rfile.read(size))
                from game_chat_settings import update, snapshot
                with GAME_CHAT_LOCK:
                    layout=get_layout(); old=dict(layout.get('legacyTools') or {})
                    for inherited_key,inherited_value in (layout.get('legacyChat') or {}).items():
                        if inherited_key.startswith(('game_overlay_','character_')) and inherited_key not in old:
                            old[inherited_key]=inherited_value
                    changed=update(old,data.get('mode'),data.get('key'),data.get('value'))
                    if data.get('key') in ('hotkey','hotkey_edit'):
                        desktop_overlays.rebind_game_hotkey('edit' if data['key']=='hotkey_edit' else 'toggle',data['value'],f'http://127.0.0.1:{self.server.server_port}')
                    layout['legacyTools']=changed;save_layout(layout)
                    merged={**(layout.get('legacyChat') or {}),**changed}
                    result=snapshot(merged)
                overlay_events.publish({'event':'DESKTOP_OVERLAY_STATE','payload':changed})
                self.send_json(result)
            except (ValueError,TypeError,OSError,AttributeError,RuntimeError) as error:self.send_json({'error':str(error)},400)
            return

        if path=='/api/viewer-overlay-settings':
            try:
                origin=self.headers.get('Origin')
                if origin:
                    parsed_origin=urllib.parse.urlparse(origin)
                    if parsed_origin.scheme!='http' or parsed_origin.hostname not in ('localhost','127.0.0.1') or parsed_origin.port!=self.server.server_port:
                        self.send_json({'error':'Invalid origin'},403);return
                size=int(self.headers.get('Content-Length',0))
                if not 0<size<=4096:raise ValueError('Invalid request size')
                values=json.loads(self.rfile.read(size))
                if not isinstance(values,dict):raise ValueError('Invalid viewer settings')
                from viewer_overlay_config import configure
                with GAME_CHAT_LOCK:
                    layout=get_layout();settings=layout.setdefault('legacyTools',{});configure(settings,values);save_layout(layout)
                overlay_events.publish({'event':'DESKTOP_OVERLAY_STATE','payload':settings})
                for item in desktop_overlays.instances.values():
                    if item['kind']=='viewer' and item['process'].poll() is None:
                        if 'alpha' in values:desktop_overlays.command(item,'set_alpha',alpha=settings.get('viewer_overlay_alpha',1))
                        if 'width' in values or 'height' in values:desktop_overlays.command(item,'set_size',width=settings.get('viewer_overlay_width',400),height=settings.get('viewer_overlay_height',80))
                self.send_json({'ok':True})
            except (ValueError,TypeError,OSError,AttributeError) as error:self.send_json({'error':str(error)},400)
            return

        if path in ('/api/dns/settings','/api/dns/test','/api/dns/clear'):
            try:
                origin=urllib.parse.urlparse(self.headers.get('Origin',''))
                if origin.scheme!='http' or origin.hostname not in ('localhost','127.0.0.1') or origin.port!=self.server.server_port:
                    self.send_json({'error':'Invalid origin'},403);return
                size=int(self.headers.get('Content-Length',0))
                if not 0<size<=4096:raise ValueError('invalid')
                data=json.loads(self.rfile.read(size))
                if path=='/api/dns/settings':self.send_json(dns_settings.save(data))
                elif path=='/api/dns/clear':
                    from network_dns import clear_dns_cache
                    clear_dns_cache();self.send_json({'ok':True})
                else:
                    from network_dns import test_dns_connection
                    config=dns_settings._validate(data)
                    ok,latency,ip,_=test_dns_connection(config['service'],config['custom'])
                    self.send_json({'ok':bool(ok),'latency_ms':round(latency),'message':'เชื่อมต่อบริการเสียงสำเร็จ' if ok else 'ทดสอบการเชื่อมต่อไม่สำเร็จ'})
            except (ValueError,TypeError,AttributeError):self.send_json({'error':'ข้อมูล DNS ไม่ถูกต้อง'},400)
            except Exception:self.send_json({'error':'ไม่สามารถทำรายการ DNS ได้'},500)
            return

        if path == '/api/logs/clear':
            log_capture.clear()
            self.send_json({'ok': True}); return

        if path == '/api/open-external':
            try:
                client_ip = self.client_address[0] if hasattr(self, 'client_address') and self.client_address else ''
                origin = urllib.parse.urlparse(self.headers.get('Origin', ''))
                is_local = client_ip in ('127.0.0.1', '::1', 'localhost') or origin.hostname in ('localhost', '127.0.0.1')
                if not is_local:
                    self.send_json({'error': 'Invalid origin'}, 403); return

                size = int(self.headers.get('Content-Length', 0))

                if not 0 < size <= 4096: raise ValueError('invalid size')

                data = json.loads(self.rfile.read(size))

                url = str(data.get('url', '')).strip()

                if not (url.startswith('http://') or url.startswith('https://')):

                    self.send_json({'error': 'Invalid URL scheme'}, 400); return

                opened = False
                if os.name == 'nt':
                    try:
                        os.startfile(url)
                        opened = True
                    except Exception:
                        pass
                if not opened:
                    import webbrowser
                    webbrowser.open(url)
                self.send_json({'ok': True})

            except Exception as e:

                self.send_json({'error': str(e)}, 500)

            return

        if path in ['/api/apply-update', '/api/updater/apply']:
            try:
                res = restart_and_apply_update()
                self.send_json(res)
            except Exception as e:
                self.send_json({'success': False, 'message': str(e)}, 500)
            return
        if path in ['/api/updater/start-download']:
            try:
                up_info = check_for_update_if_allowed()
                if up_info.get('has_update'):
                    start_background_download(up_info)
                self.send_json({'success': True, 'update_info': up_info})
            except Exception as e:
                self.send_json({'success': False, 'message': str(e)}, 500)
            return

        if path == '/api/shutdown':
            self.send_json({'ok': True, 'message': 'โปรแกรมกำลังปิดตัวลง...'})
            def _delayed_exit():
                time.sleep(0.4)
                try:
                    app_presence.begin_shutdown()
                except Exception:
                    pass
                os._exit(0)
            threading.Thread(target=_delayed_exit, daemon=True).start()
            return

        if path == '/api/defender/apply':
            try:
                success = DefenderExclusionManager.apply_one_click_exclusion()
                self.send_json({'success': success, 'info': DefenderExclusionManager.get_status_info()})
            except Exception as e:
                self.send_json({'success': False, 'message': str(e)}, 500)
            return

        if path == '/api/chatbot/blocklist':
            try:
                origin=urllib.parse.urlparse(self.headers.get('Origin',''))
                if origin.scheme!='http' or origin.hostname not in ('localhost','127.0.0.1') or origin.port!=self.server.server_port:
                    self.send_json({'error':'Invalid origin'},403);return
                size=int(self.headers.get('Content-Length',0))
                if not 0<size<=65536:raise ValueError('invalid')
                data=json.loads(self.rfile.read(size));names=data.get('names');words=data.get('banned_words',[])
                if not isinstance(names,list) or len(names)>2000 or any(not isinstance(name,str) or len(name)>200 for name in names):raise ValueError('invalid')
                if not isinstance(words,list) or len(words)>2000 or any(not isinstance(word,str) or len(word)>200 for word in words):raise ValueError('invalid')
                chat_bridge.set_bot_blocklist(names,words);self.send_json({'ok':True})
            except (ValueError,TypeError,AttributeError):self.send_json({'error':'Invalid request'},400)
            return

        if path == '/api/clip-hotkey':
            try:
                origin=urllib.parse.urlparse(self.headers.get('Origin',''))
                if origin.scheme!='http' or origin.hostname not in ('localhost','127.0.0.1') or origin.port!=self.server.server_port:
                    self.send_json({'error':'Invalid origin'},403);return
                size=int(self.headers.get('Content-Length',0))
                if not 0<size<=1024:raise ValueError('ข้อมูลไม่ถูกต้อง')
                data=json.loads(self.rfile.read(size));self.send_json(clip_hotkey.set(data.get('shortcut','')))
            except (ValueError,TypeError,AttributeError) as error:self.send_json({'error':str(error) or 'ข้อมูลไม่ถูกต้อง'},400)
            except Exception:self.send_json({'error':'บันทึกปุ่มลัดไม่สำเร็จ'},500)
            return

        if path == '/api/obs/config':
            try:
                origin=urllib.parse.urlparse(self.headers.get('Origin',''))
                if origin.scheme!='http' or origin.hostname not in ('localhost','127.0.0.1') or origin.port!=self.server.server_port:
                    self.send_json({'error':'Invalid origin'},403);return
                size=int(self.headers.get('Content-Length',0))
                if not 0<size<=4096:raise ValueError('invalid')
                data=json.loads(self.rfile.read(size))
                self.send_json(obs_connection.save(data))
            except (ValueError,TypeError,AttributeError):self.send_json({'error':'ข้อมูล OBS ไม่ถูกต้อง'},400)
            except Exception:self.send_json({'error':'บันทึกการตั้งค่า OBS ไม่สำเร็จ'},500)
            return

        if path in ('/api/stream-summary', '/api/stream-summary/image'):
            try:
                size = int(self.headers.get('Content-Length', 0))
                if path.endswith('/image'):
                    if not 0 < size <= 4 * 1024 * 1024: raise ValueError('bad size')
                    stream_summary.save_image((urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query).get('id') or [''])[0], self.rfile.read(size))
                    self.send_json({'ok': True}); return
                if not 0 < size <= 4096: raise ValueError('bad size')
                req = json.loads(self.rfile.read(size)); action = req.get('action'); out = {'ok': True}
                if action == 'signal': stream_summary.page_signal(req.get('streaming') is True)
                elif action == 'answer':
                    out['id'] = stream_summary.answer(req.get('yes') is True)
                    if req.get('never') is True: stream_summary.set_ask(False)
                elif action == 'ask': stream_summary.set_ask(req.get('on') is True)
                elif action == 'hide-money': out['item'] = stream_summary.set_hide_money(req.get('id'), req.get('on') is True)
                elif action == 'delete': stream_summary.delete(req.get('id'))
                elif action == 'folder':
                    folder = Path(stream_summary.folder()); folder.mkdir(parents=True, exist_ok=True)
                    if _BP3_TEST_DATA is None: os.startfile(str(folder))
                else: raise ValueError('bad action')
                self.send_json(out)
            except (ValueError, TypeError, AttributeError, FileNotFoundError): self.send_json({'error': 'Invalid request'}, 400)
            except Exception:
                logging.getLogger('stream_summary').exception('stream summary request failed'); self.send_json({'error': 'failed'}, 500)
            return

        if path in ('/api/obs/scenes', '/api/obs/add-overlay', '/api/obs/undo-overlay'):
            from obs_connection import ObsAddError
            from obs_scene_info import same_page
            try:
                origin=urllib.parse.urlparse(self.headers.get('Origin',''))
                if origin.scheme!='http' or origin.hostname not in ('localhost','127.0.0.1') or origin.port!=self.server.server_port:
                    self.send_json({'error':'Invalid origin'},403);return
                size=int(self.headers.get('Content-Length',0))
                if not 0<size<=4096:raise ValueError('invalid')
                data=json.loads(self.rfile.read(size))
                if path=='/api/obs/scenes':result=obs_connection.list_scenes()
                elif path=='/api/obs/undo-overlay':result=obs_connection.undo_overlay()
                else:
                    layout=get_layout() or {};pages=layout.get('pages') or []
                    index=next((i for i,p in enumerate(pages) if str(p.get('id',''))==str(data.get('page_id',''))),-1)
                    scene=data.get('scene')
                    if index<0 or not isinstance(scene,str) or not scene:raise ValueError('invalid')
                    size_of=lambda key,default:(lambda v:v if 16<=v<=8192 else default)(int(layout.get(key) or default))
                    result=obs_connection.add_overlay(scene,index+1,lambda pin:same_page(layout,pin,index),f'BP3 Overlay Page {index+1}' if data.get('lang')=='en' else f'BP3 Overlay หน้า {index+1}',self.server.server_port,size_of('canvasWidth',1920),size_of('canvasHeight',1080))
                self.send_json({'ok':True,**result})
            except ObsAddError as error:self.send_json({'error':str(error)},409)
            except (ValueError,TypeError,AttributeError):self.send_json({'error':'ข้อมูล OBS ไม่ถูกต้อง'},400)
            except Exception:self.send_json({'error':'OBS ไม่ตอบ ลองใหม่อีกครั้ง'},502)
            return

        if path == '/api/obs/test':
            try:
                origin = urllib.parse.urlparse(self.headers.get('Origin', ''))
                if origin.scheme != 'http' or origin.hostname not in ('localhost', '127.0.0.1') or origin.port != self.server.server_port:
                    self.send_json({'ok': False, 'message': 'Invalid origin'}, 403); return
                size = int(self.headers.get('Content-Length', 0))
                if not 0 < size <= 4096: raise ValueError('Invalid request')
                data = json.loads(self.rfile.read(size))
                host = data.get('host', '').strip()
                port = int(data.get('port', 0))
                password = data.get('password', '')
                if not host or len(host) > 253 or any(c in host for c in '/\\@?#') or not 1 <= port <= 65535 or not isinstance(password, str): raise ValueError('Invalid request')
                if not password and not data.get('clear_password'): password = obs_connection.password_for(host, port)
                import obsws_python as obs
                client = None
                try:
                    client = obs.ReqClient(host=host, port=port, password=password, timeout=3)
                    version = client.get_version()
                    clip_markers.configure(host, port, password)
                    self.send_json({'ok': True, 'message': 'เชื่อมต่อ OBS สำเร็จ (OBS ' + str(getattr(version, 'obs_version', '')) + ')'})
                finally:
                    if client is not None:
                        try: client.base_client.ws.close()
                        except Exception: pass
            except (ValueError, TypeError, AttributeError, json.JSONDecodeError):
                self.send_json({'ok': False, 'message': 'ข้อมูลการเชื่อมต่อไม่ถูกต้อง'}, 400)
            except ImportError:
                self.send_json({'ok': False, 'message': 'ไม่พบส่วนเชื่อมต่อ OBS WebSocket ในโปรแกรม'}, 503)
            except Exception:
                self.send_json({'ok': False, 'message': 'เชื่อมต่อ OBS ไม่สำเร็จ ตรวจสอบ OBS, พอร์ต และรหัสผ่าน'}, 502)
            return

        if path == '/api/clip-markers':
            try:
                origin = urllib.parse.urlparse(self.headers.get('Origin', ''))
                if origin.scheme != 'http' or origin.hostname not in ('localhost', '127.0.0.1') or origin.port != self.server.server_port:
                    self.send_json({'ok': False, 'message': 'Invalid origin'}, 403); return
                size = int(self.headers.get('Content-Length', 0))
                if not 0 < size <= 1024: raise ValueError('Invalid request')
                data = json.loads(self.rfile.read(size))
                self.send_json(clip_markers.action(data.get('action')))
            except (ValueError, TypeError, AttributeError):
                self.send_json({'ok': False, 'message': 'คำสั่งไม่ถูกต้อง'}, 400)
            except OSError:
                self.send_json({'ok': False, 'message': 'เปิดหรือบันทึกไฟล์มาร์กคลิปไม่สำเร็จ'}, 500)
            return

        if path == '/api/supporters/paste-voucher':
            # the support page's paste button: read the clipboard here so the browser shows no permission bubble.
            # Only the app's own page may ask, and only a TrueMoney gift link is ever returned (nothing else from the clipboard).
            try:
                origin=self.headers.get('Origin','');parsed_origin=urllib.parse.urlparse(origin)
                if parsed_origin.scheme!='http' or parsed_origin.hostname not in ('localhost','127.0.0.1') or parsed_origin.port!=self.server.server_port:
                    self.send_json({'ok':False,'error':'Invalid origin'},403);return
                self.send_json({'ok':True,'link':_truemoney_link_from_clipboard()})
            except Exception:
                self.send_json({'ok':False,'link':''})
            return
        if path == '/api/supporters/action':
            try:

                origin=self.headers.get('Origin','');parsed_origin=urllib.parse.urlparse(origin)

                if parsed_origin.scheme!='http' or parsed_origin.hostname not in ('localhost','127.0.0.1') or parsed_origin.port!=self.server.server_port:

                    self.send_json({'ok':False,'error':'Invalid origin'},403);return

                size=int(self.headers.get('Content-Length',0))

                if not 0<size<=8*1024*1024:raise ValueError('Invalid request')

                data=json.loads(self.rfile.read(size))

                if not isinstance(data,dict):raise ValueError('Invalid request')

                from supporters_service import action

                self.send_json(action(data))

            except (ValueError,TypeError,AttributeError):self.send_json({'ok':False,'error':'ข้อมูลไม่ถูกต้อง'},400)

            return

        if path == '/api/window/popout':
            try:
                size = int(self.headers.get('Content-Length', 0))
                data = json.loads(self.rfile.read(size)) if size > 0 else {}
                query = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
                tool = data.get('tool') or query.get('tool', [''])[0]
                section = data.get('section') or query.get('section', [''])[0]
                main_url = f"http://127.0.0.1:{self.server.server_port}"
                res = handle_tool_popout(tool, main_url, section=section)
                self.send_json(res)
            except Exception as e:
                self.send_json({'error': str(e)}, 500)
            return

        if path == '/api/window/popout/close':
            try:
                size = int(self.headers.get('Content-Length', 0))
                data = json.loads(self.rfile.read(size)) if size > 0 else {}
                query = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
                tool = data.get('tool') or query.get('tool', [''])[0]
                tool = normalize_tool_name(tool)
                
                # Send JSON response immediately to prevent HTTP/COM deadlock with client fetch
                self.send_json({'ok': True, 'closing': tool})
                
                def _do_close():
                    tw = _tool_popout_windows.pop(tool, None)
                    if tw:
                        safe_destroy_window(tw)
                    try:
                        import webview
                        tool_no_hyphen = (tool or '').replace('-', ' ')
                        for w in list(getattr(webview, 'windows', [])):
                            w_title = (getattr(w, 'title', '') or '').lower()
                            w_url = (getattr(w, 'url', '') or '').lower()
                            # Never close main window
                            if 'broadcast playroom 3' in w_title and 'popout=' not in w_url:
                                continue
                            if tool and (tool in w_title or tool_no_hyphen in w_title or f"popout={tool}" in w_url):
                                safe_destroy_window(w)
                    except Exception:
                        pass
                threading.Thread(target=_do_close, daemon=True).start()
            except Exception as e:
                self.send_json({'error': str(e)}, 500)
            return

        if path == '/api/window/frame':
            origin=urllib.parse.urlparse(self.headers.get('Origin',''))
            if origin.scheme!='http' or origin.hostname not in ('localhost','127.0.0.1') or origin.port!=self.server.server_port:
                self.send_json({'ok':False},403);return
            try:
                size=int(self.headers.get('Content-Length',0))
                if not 0<size<512:raise ValueError('Invalid request')
                data=json.loads(self.rfile.read(size))
                from app_window_frame import action
                self.send_json(action(data.get('action'), data))
            except Exception:self.send_json({'ok':False},400)
            return

        if path == '/api/window/owner':
            try:
                origin=self.headers.get('Origin')
                if origin:
                    parsed_origin=urllib.parse.urlparse(origin)
                    if parsed_origin.scheme!='http' or parsed_origin.hostname not in ('localhost','127.0.0.1') or parsed_origin.port!=self.server.server_port:
                        self.send_json({'error':'Invalid origin'},403);return
                size=int(self.headers.get('Content-Length',0))
                if not 0<size<=1024:raise ValueError('Invalid request')
                data=json.loads(self.rfile.read(size))
                from app_window_ownership import set_tool_owner
                _name=str(data.get('name',''))
                # find the windows in the background: the tool window may need a few seconds to load and take its title,
                # and holding this request (and the server) that long is not needed
                threading.Thread(target=set_tool_owner,args=(_name,),kwargs={'data_root':str(DATA_ROOT)},daemon=True).start()
                self.send_json({'ok':True,'pending':True})
            except (ValueError,TypeError,AttributeError):self.send_json({'error':'Invalid request'},400)
            return

        if path == '/api/chatbot/auth':
            try:
                origin = self.headers.get('Origin')
                if origin:
                    parsed_origin = urllib.parse.urlparse(origin)
                    if parsed_origin.scheme != 'http' or parsed_origin.hostname not in ('localhost', '127.0.0.1') or parsed_origin.port != self.server.server_port:
                        self.send_json({'error':'Invalid origin'},403); return
                size=int(self.headers.get('Content-Length',0))
                if not 0 < size <= 4096: raise ValueError('Invalid request')
                data=json.loads(self.rfile.read(size)); platform=data.get('platform');action=data.get('action')
                if platform not in ('twitch','kick') or action not in ('start','disconnect'):raise ValueError('Invalid request')
                if action == 'start':bot_accounts.start(platform)
                else:bot_accounts.disconnect(platform)
                self.send_json({'ok':True})
            except (ValueError, TypeError, AttributeError) as error:self.send_json({'error':str(error) or 'ไม่สามารถเริ่มเชื่อมต่อบัญชีได้'},400)
            return

        if path == '/api/chatbot/send':
            try:
                origin=self.headers.get('Origin')
                if origin:
                    parsed_origin=urllib.parse.urlparse(origin)
                    if parsed_origin.scheme!='http' or parsed_origin.hostname not in ('localhost','127.0.0.1') or parsed_origin.port!=self.server.server_port:
                        self.send_json({'error':'Invalid origin'},403);return
                size=int(self.headers.get('Content-Length',0))
                if not 0<size<=8192: raise ValueError('Invalid request')
                data=json.loads(self.rfile.read(size));message=data.get('message');targets=data.get('targets')
                if not isinstance(message,str) or not message.strip() or len(message)>480 or any(c in message for c in '\r\n') or not isinstance(targets,list) or not targets or len(set(targets))!=len(targets) or any(p not in ('twitch','kick') for p in targets): raise ValueError('ข้อความหรือแพลตฟอร์มไม่ถูกต้อง')
                results={}
                for platform in targets:
                    with chat_bridge._lock: client=chat_bridge._clients.get(platform)
                    if not client or not client.is_connected or not client.can_send:
                        results[platform]={'ok':False,'error':'บัญชีหรือแชทยังไม่พร้อม'};continue
                    try: results[platform]={'ok':bool(client.send_message(message.strip()))}
                    except Exception: results[platform]={'ok':False,'error':'ส่งข้อความไม่สำเร็จ'}
                self.send_json({'results':results})
            except (ValueError,TypeError,AttributeError): self.send_json({'error':'ข้อความหรือแพลตฟอร์มไม่ถูกต้อง'},400)
            return

        if path == '/api/translate/mode':
            try:
                size = int(self.headers.get('Content-Length', 0))
                data = json.loads(self.rfile.read(size)) if size else {}
                mode = data.get('mode', 'translate')
                chat_bridge.set_translate_mode(mode)
                if mode in ('translate', 'multilang'):
                    _save_platform_settings({'translate_mode': mode})
                self.send_json({'ok': True, 'mode': mode})
            except Exception as e:
                self.send_json({'error': str(e)}, 400)
            return

        if path == '/api/test/chat':
            try:
                size = int(self.headers.get('Content-Length', 0))
                data = json.loads(self.rfile.read(size)) if size else {}
                plat = data.get('platform', 'Twitch')
                author = data.get('author', 'Viewer')
                text = data.get('text', '')
                from chat_bridge import ChatMessage
                chat_bridge._on_message(plat, ChatMessage(plat.lower(), author, text))
                self.send_json({'ok': True})
            except Exception as e:
                self.send_json({'error': str(e)}, 400)
            return

        if path == '/api/chatbot/config':
            try:
                origin = self.headers.get('Origin')
                if origin:
                    parsed_origin = urllib.parse.urlparse(origin)
                    if parsed_origin.scheme != 'http' or parsed_origin.hostname not in ('localhost', '127.0.0.1') or parsed_origin.port != self.server.server_port:
                        self.send_json({'error': 'Invalid origin'}, 403); return
                size = int(self.headers.get('Content-Length', 0))
                if not 0 < size <= 65536: raise ValueError('Invalid configuration')
                data = json.loads(self.rfile.read(size))
                if not isinstance(data, dict): raise ValueError('Invalid configuration')
                chat_bridge.bot.configure(data)
                self.send_json({'ok': True})
            except (ValueError, TypeError, AttributeError): self.send_json({'error': 'Invalid configuration'}, 400)
            return

        if path=='/api/app-instance/reopen':
            try:
                size=int(self.headers.get('Content-Length',0))
                if not 0<size<=4096:raise ValueError()
                data=json.loads(self.rfile.read(size))
                if data.get('project')!=APP_PROJECT_ID:raise ValueError()
                if not app_presence.reserve_launch():self.send_json({'error':'Instance is closing'},503);return
                _brought=False
                try:
                    from app_window_frame import bring_main_window_to_front
                    _brought=bool(bring_main_window_to_front())
                except Exception as e:
                    print(f"[REOPEN] Could not bring window to front: {e}", flush=True)
                if not _brought:
                    # No app window left (e.g. the user closed it): open a new one instead of doing nothing.
                    print('[REOPEN] No app window found; opening a new one', flush=True)
                    _reopen_url=f"http://127.0.0.1:{PORT}/index.html?v={get_current_version()}"
                    threading.Thread(target=open_app_window,args=(_reopen_url,),daemon=True).start()
                self.send_json({'ok':True})
            except (ValueError,TypeError,AttributeError):self.send_json({'error':'Invalid instance'},400)
            return

        if path=='/api/app-presence/leave':
            try:
                size=int(self.headers.get('Content-Length',0))
                if not 0<size<=4096:raise ValueError()
                data=json.loads(self.rfile.read(size));client=data.get('client')
                if not isinstance(client,str) or len(client)>128:raise ValueError()
                app_presence.leave(client);self.send_json({'ok':True})
            except (ValueError,TypeError,AttributeError):self.send_json({'error':'Invalid client'},400)
            return

        if path=='/api/chat/delete':
            try:
                size=int(self.headers.get('Content-Length',0))
                if not 0<size<=4096:raise ValueError()
                data=json.loads(self.rfile.read(size));target=str(data['id'])
                with chat_bridge._lock:chat_bridge._messages=[msg for msg in chat_bridge._messages if str(msg['id'])!=target]
                overlay_events.publish({'event':'CHAT_DELETE','payload':{'id':target}})
                self.send_json({'ok':True})
            except (ValueError,TypeError,KeyError):self.send_json({'error':'Invalid message'},400)
            return

        if path in ('/api/dock/action','/api/dock/state'):
            try:
                size=int(self.headers.get('Content-Length',0))
                if not 0<size<=1048576:raise ValueError()
                data=json.loads(self.rfile.read(size))
                if not isinstance(data,dict):raise ValueError()
                if path.endswith('/state'):DOCK_STATE.clear();DOCK_STATE.update(data)
                elif data.get('action')=='input_display_set':
                    fields=apply_input_display_set(data.get('widget_id'),data.get('set_id'))
                    if fields is None:self.send_json({'error':'Input Display set not found'},404);return
                    overlay_events.publish({'event':'DOCK_CONTROL','payload':dict(data,fields=fields)})
                else:overlay_events.publish({'event':'DOCK_CONTROL','payload':data})
                self.send_json({'ok':True})
            except (ValueError,TypeError):self.send_json({'error':'Invalid Dock data'},400)
            return

        if path=='/api/chat-config/preview':
            try:
                size=int(self.headers.get('Content-Length',0))
                if not 0<size<=1048576:raise ValueError()
                widget=json.loads(self.rfile.read(size))
                if not isinstance(widget,dict):raise ValueError()
                self.send_json(build_chat_config(widget,(get_layout() or {}).get('legacyChat') or {}))
            except (ValueError,TypeError):self.send_json({'error':'Invalid chat settings'},400)
            return

        if path=='/api/giveaway-settings':
            try:
                size=int(self.headers.get('Content-Length',0))
                if not 0<size<=5*1024*1024:raise ValueError('Invalid settings size')
                data=json.loads(self.rfile.read(size))
                if not isinstance(data,dict) or not isinstance(data.get('code'),str) or len(data.get('code',''))>100:raise ValueError('Invalid settings')
                data={key:data[key] for key in ('code','duration','display','imageUrl') if key in data};layout=get_layout();layout.setdefault('legacyTools',{})['giveaway']=data;save_layout(layout);self.send_json({'saved':True})
            except (ValueError,OSError) as error:self.send_json({'error':str(error)},400)
            return
        if path=='/api/desktop-overlays':
            try:
                size=int(self.headers.get('Content-Length',0))
                if not 0<size<=65536:raise ValueError('Invalid request')
                data=json.loads(self.rfile.read(size))
                if data.get('action')=='configure':
                    layout=get_layout();settings=layout.setdefault('legacyTools',{})
                    entries=data.get('overlays')
                    if entries is not None:
                        if not isinstance(entries,list) or len(entries)>3:raise ValueError('Overlay+ รองรับสูงสุด 3 หน้าต่าง')
                        for entry in entries:
                            if not isinstance(entry,dict) or (entry.get('url') and urllib.parse.urlparse(entry['url']).scheme not in ('http','https')):raise ValueError('URL ไม่ถูกต้อง')
                        settings['more_overlays']=entries
                    game=data.get('game') or {}
                    for key,low,high in [('game_overlay_width',120,3840),('game_overlay_height',80,2160),('game_overlay_font_size',8,120),('game_overlay_alpha',0,1)]:
                        if key in game:settings[key]=max(low,min(high,float(game[key]))) if key.endswith('alpha') else int(max(low,min(high,float(game[key]))))
                    if 'game_overlay_text_color' in game:
                        import re
                        if not re.fullmatch(r'#[0-9a-fA-F]{6}',str(game['game_overlay_text_color'])):raise ValueError('สีไม่ถูกต้อง')
                        settings['game_overlay_text_color']=game['game_overlay_text_color']
                    from viewer_overlay_config import configure
                    viewer=data.get('viewer') or {}
                    configure(settings,viewer)
                    save_layout(layout);overlay_events.publish({'event':'DESKTOP_OVERLAY_STATE','payload':settings})
                    for item in desktop_overlays.instances.values():
                        if game and item['kind']=='game' and item['process'].poll() is None:
                            desktop_overlays.command(item,'set_alpha',alpha=settings.get('game_overlay_alpha',.85))
                            desktop_overlays.command(item,'set_size',width=settings.get('game_overlay_width',360),height=settings.get('game_overlay_height',500))
                        elif viewer and item['kind']=='viewer' and item['process'].poll() is None:
                            desktop_overlays.command(item,'set_alpha',alpha=settings.get('viewer_overlay_alpha',1))
                            desktop_overlays.command(item,'set_size',width=settings.get('viewer_overlay_width',400),height=settings.get('viewer_overlay_height',80))
                    self.send_json({'saved':True})
                else:self.send_json(desktop_overlays.act(data.get('action'),data.get('kind'),f'http://127.0.0.1:{self.server.server_port}'))
            except (ValueError,OSError) as error:self.send_json({'error':str(error)},400)
            return
        if path == '/api/playroom/import':
            try:
                origin=self.headers.get('Origin')
                if origin:
                    parsed_origin=urllib.parse.urlparse(origin)
                    if parsed_origin.scheme!='http' or parsed_origin.hostname not in ('localhost','127.0.0.1') or parsed_origin.port!=self.server.server_port:
                        self.send_json({'error':'Invalid origin'},403);return
                size=int(self.headers.get('Content-Length',0))
                result=playroom_media.import_file(self.rfile,size,self.headers.get('X-Filename',''))
                self.send_json(result)
            except (ValueError,OSError) as error:self.send_json({'error':str(error)},400)
            return
        if path.startswith('/api/rvc/'):
            try:
                rvc_service.require_full()
                origin = self.headers.get('Origin')
                if origin and origin != 'null' and urllib.parse.urlparse(origin).hostname not in ('localhost','127.0.0.1','tauri.localhost'):
                    self.send_json({'error':'Forbidden origin'},403)
                    return
                if path == '/api/rvc/import':
                    original_name = urllib.parse.unquote(self.headers.get('X-Filename',''))
                    name = os.path.basename(original_name)
                    if name != original_name or not name.lower().endswith(('.pth','.index')):
                        raise ValueError('Choose a .pth or .index model file')
                    size = int(self.headers.get('Content-Length',0))
                    if not 0 < size <= 2147483648:raise ValueError('Invalid model size')
                    rvc_service.model_dir.mkdir(parents=True,exist_ok=True)
                    target=rvc_service.model_dir/name
                    if target.exists():raise ValueError('A file with this name already exists')
                    temporary=None
                    try:
                        with tempfile.NamedTemporaryFile(dir=rvc_service.model_dir,suffix='.partial',delete=False) as stream:
                            temporary=stream.name
                            remaining=size
                            while remaining:
                                chunk=self.rfile.read(min(1048576,remaining))
                                if not chunk:raise ValueError('Upload incomplete')
                                stream.write(chunk);remaining-=len(chunk)
                        from rvc_service import file_problem
                        if name.lower().endswith('.pth') and not rvc_service.engine_factory and file_problem(temporary,full=True):raise ValueError('ไฟล์โมเดลนี้เสีย จึงไม่ได้นำเข้า')
                        os.replace(temporary,target)
                    finally:
                        if temporary and os.path.isfile(temporary):os.remove(temporary)
                    self.send_json({'ok':True,'models':rvc_service.public_models()})
                    return
                length=int(self.headers.get('Content-Length',0))
                if length>1048576:raise ValueError('Invalid request size')
                body=json.loads(self.rfile.read(length)) if length else {}
                if path == '/api/rvc/select':
                    result=rvc_service.select(body.get('id'),body.get('enabled',True))
                    with _TTS_CACHE_LOCK:
                        _TTS_AUDIO_CACHE.clear()
                elif path == '/api/rvc/download':result=rvc_service.download(body.get('id'))
                elif path == '/api/rvc/cancel':result=rvc_service.cancel()
                elif path == '/api/rvc/delete':
                    result=rvc_service.delete_model(body.get('id'))
                    with _TTS_CACHE_LOCK:
                        _TTS_AUDIO_CACHE.clear()
                elif path == '/api/rvc/open-folder':
                    rvc_service.model_dir.mkdir(parents=True,exist_ok=True)
                    os.startfile(str(rvc_service.model_dir))
                    result={'ok':True}
                else:
                    self.send_json({'error':'Unknown RVC endpoint'},404)
                    return
                self.send_json(result)
            except PermissionError as error:self.send_json({'error':str(error)},403)
            except (ValueError,TypeError,OSError) as error:self.send_json({'error':str(error)},400)
            except Exception as error:self.send_json({'error':str(error)},500)
            return

        if path == '/api/composer/normalize':
            try:
                size = int(self.headers.get('Content-Length', 0))
                if not 0 < size <= 8388608:
                    raise ValueError('Invalid layout size')
                self.send_json(normalize_layout(json.loads(self.rfile.read(size))))
            except (ValueError, TypeError, KeyError):
                self.send_json({'error': 'Invalid Composer profile'}, 400)
            return

        if path == '/api/overlay/events':
            try:
                size = int(self.headers.get('Content-Length', 0))
                if not 0 < size <= 1048576:
                    self.send_json({'error': 'Invalid event size'}, 400)
                    return

                item = json.loads(self.rfile.read(size))
                # the main window sends what piled up in one request ({"items": [...]}) during a chat burst;
                # one bad item is skipped instead of blocking the rest
                batch = item.get('items') if isinstance(item, dict) and isinstance(item.get('items'), list) else None
                if batch is not None:
                    sequence, done = None, 0
                    for one in batch[:500]:
                        try:
                            sequence = overlay_events.publish(one)
                            gacha.on_chat(one)
                            done += 1
                            if one.get('event') == 'CHAT_CLEAR':
                                chat_bridge.clear_messages()
                        except (ValueError, TypeError, AttributeError):
                            pass
                    self.send_json({'ok': True, 'cursor': sequence, 'published': done})
                    return
                sequence = overlay_events.publish(item)
                gacha.on_chat(item)
                if item.get('event') == 'CHAT_CLEAR':
                    chat_bridge.clear_messages()
                self.send_json({'ok': True, 'cursor': sequence})

            except (ValueError, TypeError, AttributeError):

                self.send_json({'error': 'Invalid event'}, 400)

            return

        if path in ('/api/streamlabs/connect', '/api/streamlabs/disconnect', '/api/streamlabs/login'):
            _o = self.headers.get('Origin')
            if _o and urllib.parse.urlparse(_o).hostname not in ('localhost', '127.0.0.1'):
                self.send_json({'error': 'Forbidden origin'}, 403); return
            if streamlabs_alerts is None:
                self.send_json({'error': 'Streamlabs unavailable'}, 503); return
            try:
                size = int(self.headers.get('Content-Length', 0))
                data = json.loads(self.rfile.read(size).decode('utf-8')) if 0 < size <= 8192 else {}
                if path.endswith('/login'):
                    self.send_json(streamlabs_alerts.start_login())
                elif path.endswith('/connect'):
                    self.send_json(streamlabs_alerts.connect(data.get('token', '')))
                else:
                    self.send_json(streamlabs_alerts.disconnect())
            except Exception as error:
                self.send_json({'error': str(error)[:300] or 'เชื่อมต่อไม่สำเร็จ'}, 400)
            return
        if path in ('/api/hiwdo/prepare', '/api/hiwdo/connect', '/api/hiwdo/disconnect', '/api/hiwdo/test'):
            _o = self.headers.get('Origin')
            if _o and urllib.parse.urlparse(_o).hostname not in ('localhost', '127.0.0.1'):
                self.send_json({'error': 'Forbidden origin'}, 403); return
            if hiwdo_alerts is None:
                self.send_json({'error': 'Hiwdo unavailable'}, 503); return
            try:
                size = int(self.headers.get('Content-Length', 0))
                data = json.loads(self.rfile.read(size).decode('utf-8')) if 0 < size <= 4096 else {}
                if not isinstance(data, dict):
                    data = {}
                action = path.rsplit('/', 1)[1]
                if action == 'prepare':
                    self.send_json(hiwdo_alerts.prepare(data.get('relay_url', '')))
                elif action == 'connect':
                    self.send_json(hiwdo_alerts.connect(data.get('secret', '')))
                elif action == 'test':
                    self.send_json(hiwdo_alerts.send_test())
                else:
                    self.send_json(hiwdo_alerts.disconnect())
            except Exception as error:
                self.send_json({'error': str(error)[:300] or 'เชื่อมต่อไม่สำเร็จ'}, 400)
            return
        if path in ('/api/men9ch/connect', '/api/men9ch/disconnect', '/api/men9ch/test', '/api/men9ch/refresh'):
            _o = self.headers.get('Origin')
            if _o and urllib.parse.urlparse(_o).hostname not in ('localhost', '127.0.0.1'):
                self.send_json({'error': 'Forbidden origin'}, 403); return
            if men9ch_alerts is None or not men9ch_alerts.enabled():
                self.send_json({'error': 'men9ch unavailable'}, 503); return
            try:
                size = int(self.headers.get('Content-Length', 0))
                data = json.loads(self.rfile.read(size).decode('utf-8')) if 0 < size <= 4096 else {}
                if not isinstance(data, dict):
                    data = {}
                action = path.rsplit('/', 1)[1]
                if action == 'connect':
                    self.send_json(men9ch_alerts.connect(data.get('secret', '')))
                elif action == 'test':
                    self.send_json(men9ch_alerts.test())
                elif action == 'refresh':
                    self.send_json(men9ch_alerts.refresh())
                else:
                    self.send_json(men9ch_alerts.disconnect())
            except Exception as error:
                self.send_json({'error': str(error)[:300] or 'เชื่อมต่อไม่สำเร็จ'}, 400)
            return
        if path in ('/api/easydonate/connect', '/api/easydonate/disconnect', '/api/easydonate/test'):
            _o = self.headers.get('Origin')
            if _o and urllib.parse.urlparse(_o).hostname not in ('localhost', '127.0.0.1'):
                self.send_json({'error': 'Forbidden origin'}, 403); return
            if easydonate_alerts is None:
                self.send_json({'error': 'EasyDonate unavailable'}, 503); return
            try:
                size = int(self.headers.get('Content-Length', 0))
                data = json.loads(self.rfile.read(size).decode('utf-8')) if 0 < size <= 4096 else {}
                if path.endswith('/connect'):
                    self.send_json(easydonate_alerts.connect(data.get('api_key', '')))
                elif path.endswith('/test'):
                    self.send_json(easydonate_alerts.test())
                else:
                    self.send_json(easydonate_alerts.disconnect())
            except Exception as error:
                self.send_json({'error': str(error)[:300] or 'เชื่อมต่อไม่สำเร็จ'}, 400)
            return
        if path == '/api/input/admin':
            # Input Display: read keys while a game that runs as administrator is in front (the owner's switch)
            _o = self.headers.get('Origin')
            if _o and urllib.parse.urlparse(_o).hostname not in ('localhost', '127.0.0.1'):
                self.send_json({'error': 'Forbidden origin'}, 403); return
            try:
                size = int(self.headers.get('Content-Length', 0))
                if not 0 < size <= 1024:
                    raise ValueError('bad size')
                on = json.loads(self.rfile.read(size).decode('utf-8')).get('on') is True
                f = _input_settings_file()
                try:
                    cfg = json.loads(f.read_text(encoding='utf-8'))
                    if not isinstance(cfg, dict): cfg = {}
                except (OSError, ValueError):
                    cfg = {}
                cfg['admin'] = on
                f.parent.mkdir(parents=True, exist_ok=True)
                tmp = f.with_suffix('.tmp'); tmp.write_text(json.dumps(cfg), encoding='utf-8'); os.replace(tmp, f)
                import input_monitor
                st = input_monitor.elevated.enable() if on else input_monitor.elevated.disable()
                self.send_json(dict(st, on=on))
            except (ValueError, OSError, AttributeError) as error:
                self.send_json({'error': str(error)[:200]}, 400)
            return
        if path == '/api/game-result':
            _o = self.headers.get('Origin')
            if _o and urllib.parse.urlparse(_o).hostname not in ('localhost', '127.0.0.1'):
                self.send_json({'error': 'Forbidden origin'}, 403); return
            try:
                size = int(self.headers.get('Content-Length', 0))
                if not 0 < size <= 4096:
                    raise ValueError('bad size')
                body = json.loads(self.rfile.read(size).decode('utf-8'))
                st = game_result.act(body)
                overlay_events.publish({'event': 'GAME_RESULT_UPDATE', 'payload': {'state': st}})
                self.send_json(st)
            except (ValueError, OSError, AttributeError, TypeError) as error:
                self.send_json({'error': str(error)[:200]}, 400)
            return
        if path == '/api/gacha':   # the Composer's test button
            _o = self.headers.get('Origin')
            if _o and urllib.parse.urlparse(_o).hostname not in ('localhost', '127.0.0.1'):
                self.send_json({'error': 'Forbidden origin'}, 403); return
            try:
                size = int(self.headers.get('Content-Length', 0))
                if not 0 < size <= 4194304:
                    raise ValueError('bad size')
                body = json.loads(self.rfile.read(size).decode('utf-8'))
                gacha.test(str(body.get('id') or '')[:80], str(body.get('name') or ''), body.get('settings'))
                self.send_json({'ok': True})
            except (ValueError, AttributeError, TypeError) as error:
                self.send_json({'error': str(error)[:200]}, 400)
            return
        if path == '/api/speedrun':
            _at = speedrun.clock()   # the moment of the press, before anything else
            _o = self.headers.get('Origin')
            if _o and urllib.parse.urlparse(_o).hostname not in ('localhost', '127.0.0.1'):
                self.send_json({'error': 'Forbidden origin'}, 403); return
            try:
                size = int(self.headers.get('Content-Length', 0))
                if not 0 < size <= 32768:
                    raise ValueError('bad size')
                body = json.loads(self.rfile.read(size).decode('utf-8'))
                act = body.get('action')
                if act == 'key_hold':
                    speedrun_keys.hold(bool(body.get('on')))
                elif act == 'key_set':
                    speedrun.set_key(str(body.get('key')), speedrun_chord(body.get('chord')))
                    speedrun_keys.hold(False)
                elif act == 'keys_on':
                    speedrun.set_keys_on(body.get('on')); speedrun_keys.sync()
                else:
                    speedrun.act(body, _at)
                st = speedrun_state()
                overlay_events.publish({'event': 'SPEEDRUN_UPDATE', 'payload': {'rev': st['rev']}})
                self.send_json(st)
            except (ValueError, OSError, AttributeError, TypeError) as error:
                self.send_json({'error': str(error)[:200]}, 400)
            return
        if path == '/api/rank-img':
            _o = self.headers.get('Origin')
            if _o and urllib.parse.urlparse(_o).hostname not in ('localhost', '127.0.0.1'):
                self.send_json({'error': 'Forbidden origin'}, 403); return
            try:
                size = int(self.headers.get('Content-Length', 0))
                if not 0 < size <= 700 * 1024:
                    raise ValueError('bad size')
                body = json.loads(self.rfile.read(size).decode('utf-8'))
                if body.get('action') == 'set':
                    import base64
                    _d = str(body.get('data') or '')
                    _d = _d.split(',', 1)[1] if _d.startswith('data:') else _d
                    imgs = rank_images.save(body.get('g'), body.get('k'), base64.b64decode(_d, validate=True))
                elif body.get('action') == 'del':
                    imgs = rank_images.delete(body.get('g'), body.get('k'))
                else:
                    raise ValueError('unknown action')
                try: overlay_events.publish({'event': 'RANK_IMG_UPDATE', 'payload': {'imgs': imgs, 'games': custom_games.list()}})   # pages also look again on their own
                except Exception: pass
                self.send_json({'imgs': imgs})
            except (ValueError, OSError, AttributeError, TypeError) as error:
                self.send_json({'error': str(error)[:200]}, 400)
            return
        if path == '/api/rank-games':
            # the owner's own games (name + ranks); pictures go through /api/rank-img with key t<rank id>
            _o = self.headers.get('Origin')
            if _o and urllib.parse.urlparse(_o).hostname not in ('localhost', '127.0.0.1'):
                self.send_json({'error': 'Forbidden origin'}, 403); return
            try:
                size = int(self.headers.get('Content-Length', 0))
                if not 0 < size <= 64 * 1024:
                    raise ValueError('bad size')
                body = json.loads(self.rfile.read(size).decode('utf-8'))
                one = None
                if body.get('action') == 'save':
                    games, one = custom_games.save(body.get('game'))
                elif body.get('action') == 'del':
                    games = custom_games.delete(body.get('id'))
                else:
                    raise ValueError('unknown action')
                imgs = rank_images.listing()
                try: overlay_events.publish({'event': 'RANK_IMG_UPDATE', 'payload': {'imgs': imgs, 'games': games}})
                except Exception: pass
                self.send_json({'games': games, 'game': one, 'imgs': imgs})
            except (ValueError, OSError, AttributeError, TypeError) as error:
                self.send_json({'error': str(error)[:200]}, 400)
            return
        if path == '/api/event-list':
            _o = self.headers.get('Origin')
            if _o and urllib.parse.urlparse(_o).hostname not in ('localhost', '127.0.0.1'):
                self.send_json({'error': 'Forbidden origin'}, 403); return
            try:
                size = int(self.headers.get('Content-Length', 0))
                if not 0 < size <= 4096:
                    raise ValueError('bad size')
                body = json.loads(self.rfile.read(size).decode('utf-8'))
                self.send_json(overlay_events.event_list_change(str(body.get('action') or '')))
            except (ValueError, OSError, AttributeError) as error:
                self.send_json({'error': str(error)[:200]}, 400)
            return
        if path == '/api/event-alerts/config':
            _o = self.headers.get('Origin')
            if _o and urllib.parse.urlparse(_o).hostname not in ('localhost', '127.0.0.1'):
                self.send_json({'error': 'Forbidden origin'}, 403); return
            if event_alert_store is None:
                self.send_json({'error': 'event alerts unavailable'}, 503); return
            try:
                size = int(self.headers.get('Content-Length', 0))
                if not 0 < size <= 2 * 1024 * 1024:
                    raise ValueError('bad size')
                self.send_json(event_alert_store.save(LAYOUT_FILE, json.loads(self.rfile.read(size).decode('utf-8'))))
            except (ValueError, OSError) as error:
                self.send_json({'error': str(error)}, 400)
            return
        if path in ('/api/tts/profiles', '/api/tts/recorder', '/api/tts/speak'):
            # voice save page: profiles, the recorder's RVC slot, and test listen with a (draft) profile
            _o = self.headers.get('Origin', '')
            if _o and urllib.parse.urlparse(_o).hostname not in ('localhost', '127.0.0.1'):
                self.send_json({'error': 'Forbidden origin'}, 403); return
            try:
                size = int(self.headers.get('Content-Length', 0))
                if not 0 <= size <= 64 * 1024:
                    raise ValueError('bad size')
                req = json.loads(self.rfile.read(size).decode('utf-8')) if size else {}
                full = getattr(rvc_service, 'edition', '') == 'full'
                if path == '/api/tts/speak':
                    text = str(req.get('text') or '').strip()
                    if not text: raise ValueError('กรุณาพิมพ์ข้อความก่อน')
                    if len(text) > 2000: raise ValueError('ข้อความยาวเกิน 2000 ตัวอักษร')
                    audio, voice = _tts_render_spec(text, _tts_clean_spec(req.get('spec')))
                    self.send_response(200)
                    self.send_header('Content-Type', 'audio/wav' if audio[:4] == b'RIFF' else 'audio/mpeg')
                    self.send_header('Content-Length', str(len(audio)))
                    self.send_header('Cache-Control', 'no-store')
                    self.end_headers()
                    try: self.wfile.write(audio)
                    except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError): pass
                    return
                if path == '/api/tts/recorder':
                    action = req.get('action') or 'status'
                    if not full:
                        self.send_json({'model': '', 'state': 'idle', 'error': '', 'full': False}); return
                    if action == 'load':
                        st = rvc_service.recorder_load(str(req.get('model') or ''))
                    elif action == 'unload':
                        st = rvc_service.recorder_unload()
                    else:
                        st = rvc_service.recorder_status()
                    self.send_json(dict(st, full=True)); return
                # /api/tts/profiles
                action = req.get('action') or 'list'
                with _TTS_PROFILE_LOCK:
                    profiles = _tts_profiles_read()
                    if action == 'save':
                        raw = req.get('profile') if isinstance(req.get('profile'), dict) else {}
                        name = str(raw.get('name') or '').strip()[:40]
                        if not name: raise ValueError('กรุณาตั้งชื่อโปรไฟล์')
                        spec = _tts_clean_spec(raw)
                        pid = str(raw.get('id') or '')
                        if any(p['name'] == name and p['id'] != pid for p in profiles):
                            raise ValueError('มีโปรไฟล์ชื่อนี้แล้ว')
                        if pid and any(p['id'] == pid for p in profiles):
                            profiles = [dict(p, name=name, **spec) if p['id'] == pid else p for p in profiles]
                        else:
                            if len(profiles) >= _TTS_PROFILE_MAX: raise ValueError('มีโปรไฟล์ครบ 50 อันแล้ว')
                            import uuid
                            pid = 'p' + uuid.uuid4().hex[:10]
                            profiles.append(dict(id=pid, name=name, **spec))
                        _tts_profiles_write(profiles)
                    elif action == 'delete':
                        pid = str(req.get('id') or '')
                        profiles = [p for p in profiles if p['id'] != pid]
                        _tts_profiles_write(profiles)
                    elif action != 'list':
                        raise ValueError('bad action')
                models = rvc_service.public_models() if full else []
                self.send_json({'ok': True, 'profiles': profiles, 'saved': pid if action == 'save' else '',
                                'full': full, 'models': [{'id': m.get('id'), 'name': m.get('name')} for m in models if not m.get('bad')]})
            except ValueError as error:
                self.send_json({'error': str(error)}, 400)
            except Exception as error:
                logging.getLogger('tts_service').exception('voice profile request failed')
                self.send_json({'error': 'บันทึกไฟล์เสียงไม่สำเร็จ'}, 500)
            return
        if path == '/api/tts/folder':
            # where saved voice files go: {action:'get'|'pick'|'reset', lang}
            _o = self.headers.get('Origin', '')
            if _o and urllib.parse.urlparse(_o).hostname not in ('localhost', '127.0.0.1'):
                self.send_json({'error': 'Forbidden origin'}, 403); return
            try:
                size = int(self.headers.get('Content-Length', 0))
                req = json.loads(self.rfile.read(size).decode('utf-8')) if 0 < size <= 4096 else {}
                action = req.get('action') or 'get'
                if action == 'reset':
                    _tts_set_custom_dir(None)
                elif action == 'pick':
                    if not _TTS_PICK_LOCK.acquire(blocking=False):
                        self.send_json({'error': 'busy', 'busy': True}, 409); return
                    try:
                        title = 'Choose the folder for audio files' if req.get('lang') == 'en' else 'เลือกโฟลเดอร์ที่จะเก็บไฟล์เสียง'
                        chosen = _tts_pick_folder(str(_tts_save_dir()), title)
                    finally:
                        _TTS_PICK_LOCK.release()
                    if not chosen:
                        self.send_json(dict(_tts_folder_info(), cancelled=True)); return
                    p = Path(chosen)
                    if not p.is_absolute() or not p.is_dir():
                        raise ValueError('ใช้โฟลเดอร์นี้ไม่ได้ เลือกโฟลเดอร์อื่น')
                    _tts_set_custom_dir(None if p == _tts_default_dir() else p)
                elif action != 'get':
                    raise ValueError('bad action')
                self.send_json(dict(_tts_folder_info(), ok=True))
            except ValueError as error:
                self.send_json({'error': str(error)}, 400)
            except Exception as error:
                logging.getLogger('tts_service').exception('TTS folder pick failed')
                self.send_json({'error': 'เปิดหน้าต่างเลือกโฟลเดอร์ไม่สำเร็จ'}, 500)
            return
        if path == '/api/tts/save':
            # "type a message and test listen" box: save what it reads as MP3 or WAV
            _o = self.headers.get('Origin', '')
            if _o and urllib.parse.urlparse(_o).hostname not in ('localhost', '127.0.0.1'):
                self.send_json({'error': 'Forbidden origin'}, 403); return
            try:
                size = int(self.headers.get('Content-Length', 0))
                if not 0 < size <= 64 * 1024:
                    raise ValueError('bad size')
                req = json.loads(self.rfile.read(size).decode('utf-8'))
                text = str(req.get('text') or '').strip()
                fmt = str(req.get('format') or '').lower()
                if not text:
                    raise ValueError('กรุณาพิมพ์ข้อความก่อน')
                if len(text) > 2000:
                    raise ValueError('ข้อความยาวเกิน 2000 ตัวอักษร')
                if fmt not in ('mp3', 'wav'):
                    raise ValueError('bad format')
                gender = 'male' if req.get('gender') == 'male' else 'female'
                import re as _re
                rate = str(req.get('rate') or '+0%'); pitch = str(req.get('pitch') or '+0Hz')
                if not _re.fullmatch(r'[+-]\d{1,3}%', rate) or not _re.fullmatch(r'[+-]\d{1,3}Hz', pitch):
                    raise ValueError('bad rate or pitch')
                if isinstance(req.get('spec'), dict):        # a voice profile of the voice save page
                    audio, voice = _tts_render_spec(text, _tts_clean_spec(req['spec']))
                else:
                    audio, _mime, voice = _tts_render_voice(text, gender, rate, pitch)
                data = _tts_to_format(audio, fmt)
                with _TTS_SAVE_LOCK:
                    folder = _tts_save_dir()
                    try:
                        folder.mkdir(parents=True, exist_ok=True)
                    except OSError:
                        raise ValueError('ใช้โฟลเดอร์ที่เลือกไว้ไม่ได้ เลือกโฟลเดอร์ใหม่ หรือกดใช้ค่าเริ่มต้น')
                    name = _tts_file_name(text, fmt, folder)
                    tmp = folder / (name + '.part')
                    tmp.write_bytes(data); os.replace(tmp, folder / name)
                self.send_json({'ok': True, 'name': name, 'folder': str(folder), 'bytes': len(data), 'voice': voice})
            except ValueError as error:
                self.send_json({'error': str(error)}, 400)
            except Exception as error:
                logging.getLogger('tts_service').exception('TTS save failed')
                self.send_json({'error': 'บันทึกไฟล์เสียงไม่สำเร็จ'}, 500)   # details are in the log
            return
        if path == '/api/tts/open-saved':
            # show a saved voice file in Explorer (only files inside the save folder)
            _o = self.headers.get('Origin', '')
            if _o and urllib.parse.urlparse(_o).hostname not in ('localhost', '127.0.0.1'):
                self.send_json({'error': 'Forbidden origin'}, 403); return
            try:
                size = int(self.headers.get('Content-Length', 0))
                req = json.loads(self.rfile.read(size).decode('utf-8')) if 0 < size <= 4096 else {}
                folder = _tts_save_dir(); folder.mkdir(parents=True, exist_ok=True)
                name = str(req.get('name') or '')
                target = (folder / name) if name else None
                if target is not None and (target.resolve().parent != folder.resolve() or not target.is_file()):
                    target = None
                if os.environ.get('BP3_TEST_ISOLATE') == '1':
                    self.send_json({'ok': True, 'opened': str(target or folder), 'test': True}); return
                import subprocess
                if target is not None:
                    subprocess.Popen(['explorer', '/select,', str(target)])
                else:
                    os.startfile(str(folder))
                self.send_json({'ok': True})
            except Exception as error:
                self.send_json({'error': str(error)}, 400)
            return
        if path == '/api/composer/input-display':
            # the Input Display key editor saves its own layout here: one widget, two fields, without the Composer window
            _o = self.headers.get('Origin', '')
            if _o and urllib.parse.urlparse(_o).hostname not in ('localhost', '127.0.0.1'):
                self.send_json({'error': 'Forbidden origin'}, 403); return
            try:
                size = int(self.headers.get('Content-Length', 0))
                if not 0 < size <= 512 * 1024:
                    raise ValueError('bad size')
                req = json.loads(self.rfile.read(size).decode('utf-8'))
                wid = str(req.get('id') or '')
                fields = {k: v for k, v in (req.get('fields') or {}).items() if k in ('idLayout', 'idCustom')}
                if fields.get('idLayout', 'custom') != 'custom' or not isinstance(fields.get('idCustom', {}), dict):
                    raise ValueError('bad fields')
                with _INPUT_DISPLAY_SAVE_LOCK:
                    layout = copy.deepcopy(get_layout())
                    hit = None
                    for pg in layout.get('pages') or []:
                        for w in pg.get('widgets') or []:
                            if isinstance(w, dict) and str(w.get('id')) == wid and w.get('type') == 'input_display':
                                hit = w
                    if hit is None:
                        self.send_json({'error': 'widget not found'}, 404); return
                    hit.update(fields)
                    save_layout(layout)
                self.send_json({'ok': True, 'saved': True})
            except (ValueError, OSError, AttributeError) as error:
                self.send_json({'error': str(error)}, 400)
            return
        if path == '/api/composer/layout':

            content_length = int(self.headers.get('Content-Length', 0))
            body = self.rfile.read(content_length).decode('utf-8')
            try:
                data = json.loads(body)
                save_layout(data)
                resp = {'status': 'ok', 'saved': True, 'timestamp': time.time()}
            except Exception as e:
                resp = {'status': 'error', 'message': str(e)}

            payload = json.dumps(resp, ensure_ascii=False).encode('utf-8')
            self.send_response(200)
            self.send_header('Content-Type', 'application/json; charset=utf-8')
            self.send_header('Content-Length', str(len(payload)))
            self.send_cors_headers()
            self.end_headers()
            self.wfile.write(payload)
            return

        self.send_response(404)
        self.send_cors_headers()
        self.end_headers()

    def serve_overlay(self, view='composer'):
        if view=='playroom':   # removed in v3.180: OBS sources still pointing here get an empty see-through page, not an error
            body=b'<!doctype html><meta charset="utf-8"><title>Broadcast Playroom</title>'
            self.send_response(200);self.send_header('Content-Type','text/html; charset=utf-8');self.send_header('Content-Length',str(len(body)))
            self.send_header('Cache-Control','no-store');self.end_headers();self.wfile.write(body);return
        if view=='chat' and (get_layout() or {}).get('legacyChat'):
            self.serve_custom_file(os.path.join(DIST_DIR,'legacy_chat.html'),'text/html; charset=utf-8')
            return
        target = os.path.join(DIST_DIR, 'composer.html')
        if not os.path.isfile(target):
            target = os.path.join(SRC_DIR, 'composer.html')
        with open(target, 'r', encoding='utf-8') as stream:
            html = stream.read()
        html = html.replace('<head>', '<head><script>window.BP3LegacyView=' + json.dumps(view) + ';</script>', 1)
        body = html.encode('utf-8')
        self.send_response(200)
        self.send_header('Content-Type', 'text/html; charset=utf-8')
        self.send_header('Content-Length', str(len(body)))
        self.send_header('Cache-Control', 'no-store')
        self.send_cors_headers()
        self.end_headers()
        self.wfile.write(body)

    def send_json(self, data, status=200):
        body = json.dumps(data, ensure_ascii=False).encode('utf-8')
        self.send_response(status)
        self.send_header('Content-Type', 'application/json; charset=utf-8')
        self.send_header('Content-Length', str(len(body)))
        self.send_header('Cache-Control', 'no-store')
        self.send_cors_headers()
        self.end_headers()
        self.wfile.write(body)

    def send_tutorial_file(self, path, mime):
        # the name is the file's SHA-256, so the page may keep it; clips loop by asking for a part of the file again
        try: data = path.read_bytes()
        except OSError: self.send_json({'error': 'not found'}, 404); return
        total = len(data); start, end, part = 0, total - 1, False
        m = _id_re.fullmatch(r'bytes=(\d*)-(\d*)', self.headers.get('Range', '').strip())
        if m and (m[1] or m[2]):
            if m[1]: start = int(m[1]); end = min(int(m[2]), total - 1) if m[2] else total - 1
            else: start = max(0, total - int(m[2]))
            if start > end:
                self.send_response(416); self.send_header('Content-Range', f'bytes */{total}'); self.send_header('Content-Length', '0'); self.end_headers(); return
            part = True
        self.send_response(206 if part else 200)
        self.send_header('Content-Type', mime); self.send_header('Content-Length', str(end - start + 1)); self.send_header('Accept-Ranges', 'bytes')
        if part: self.send_header('Content-Range', f'bytes {start}-{end}/{total}')
        self.send_header('X-Content-Type-Options', 'nosniff'); self.send_header('Cache-Control', 'private, max-age=31536000, immutable'); self.end_headers()
        try: self.wfile.write(data[start:end + 1])
        except OSError: pass   # the window moved on to another page

    def serve_custom_file(self, filepath, mime_type):
        try:
            with open(filepath, 'rb') as f:
                content = f.read()
            self.send_response(200)
            self.send_header('Content-Type', mime_type)
            self.send_header('Content-Length', str(len(content)))
            self.send_header('Cache-Control', 'no-store, no-cache, must-revalidate')
            self.send_cors_headers()
            self.end_headers()
            self.wfile.write(content)
        except Exception as e:
            self.send_response(500)
            self.end_headers()

    def handle_api(self, parsed):
        qs = urllib.parse.parse_qs(parsed.query)
        path = parsed.path

        # 1. Handle TTS Audio streaming (with high-speed LRU memory cache)
        if path == '/api/tts':
            text = qs.get('text', [''])[0]
            gender = qs.get('gender', ['female'])[0]
            rate = qs.get('rate', ['+0%'])[0]
            pitch = qs.get('pitch', ['+0Hz'])[0]
            volume = qs.get('volume', ['+0%'])[0]

            try:
                preview = qs.get('preview', ['0'])[0] == '1'
                processed_text = text if preview else dict_manager.apply_replace(text)

                # Check RVC state for accurate caching
                rvc_enabled = bool(rvc_service and getattr(rvc_service, 'edition', '') == 'full' and (
                    (getattr(rvc_service, 'data', {}).get('enabled') and getattr(rvc_service, 'data', {}).get('loaded')) or
                    (getattr(rvc_service, 'data', {}).get('state') == 'loading' and getattr(rvc_service, 'data', {}).get('selected'))
                ))
                rvc_model = getattr(rvc_service, 'data', {}).get('selected') if rvc_enabled else None
                cache_key = (processed_text, gender, rate, pitch, volume, preview, rvc_enabled, rvc_model)

                cached_hit = None
                with _TTS_CACHE_LOCK:
                    if cache_key in _TTS_AUDIO_CACHE:
                        cached_hit = _TTS_AUDIO_CACHE[cache_key]
                        _TTS_AUDIO_CACHE.move_to_end(cache_key)

                if cached_hit:
                    audio_bytes, audio_mime = cached_hit
                else:
                    _rvc_convert_failed = False
                    audio_bytes = tts_service.generate_audio_bytes(processed_text, gender, rate, pitch, volume)
                    if audio_bytes:
                        if preview:
                            audio_mime = 'audio/wav' if audio_bytes[:4] == b'RIFF' else 'audio/mpeg'
                        else:
                            try:
                                audio_bytes, audio_mime = rvc_service.convert(audio_bytes)
                            except Exception:
                                import logging
                                logging.getLogger('tts_service').exception('RVC conversion failed; returning original Edge-TTS audio')
                                _rvc_convert_failed = True  # do not cache unconverted audio as if it were RVC output
                                audio_mime = 'audio/wav' if audio_bytes[:4] == b'RIFF' else 'audio/mpeg'
                        with _TTS_CACHE_LOCK:
                            if not _rvc_convert_failed:
                                _TTS_AUDIO_CACHE[cache_key] = (audio_bytes, audio_mime)
                            if len(_TTS_AUDIO_CACHE) > _TTS_CACHE_MAX:
                                _TTS_AUDIO_CACHE.popitem(last=False)

                if audio_bytes:
                    self.send_response(200)
                    self.send_header('Content-Type', audio_mime)
                    self.send_header('Content-Length', str(len(audio_bytes)))
                    self.send_cors_headers()
                    self.end_headers()
                    try:self.wfile.write(audio_bytes)
                    except (BrokenPipeError,ConnectionResetError,ConnectionAbortedError):pass
                    return
                else:
                    import logging
                    logging.getLogger('tts_service').warning('TTS synthesis returned no audio')
                    self.send_response(500)
                    self.send_cors_headers()
                    self.end_headers()
                    return
            except Exception:
                import logging
                logging.getLogger('tts_service').exception('TTS request failed')
                self.send_response(500)
                self.send_cors_headers()
                self.end_headers()
                return

        response_data = {}
        if path == '/api/connect':
            platform = qs.get('platform', [''])[0]
            target = qs.get('target', [''])[0]
            response_data = chat_bridge.connect(platform, target)
        elif path == '/api/disconnect':
            platform = qs.get('platform', [''])[0]
            response_data = chat_bridge.disconnect(platform)
        elif path == '/api/chat/comment-count':
            response_data = {'count': chat_bridge.comment_count()}   # Viewer widget: comments since the app started
        elif path == '/api/status':
            response_data = chat_bridge.get_status()
        elif path == '/api/messages':
            last_id = int(qs.get('last_id', [0])[0])
            _pid = (qs.get('pid', [''])[0] or '')[:64]
            _msgs, _delivered, _superseded = chat_bridge.poll_for_app(last_id, _pid)
            response_data = {'messages': _msgs, 'delivered_upto': _delivered, 'superseded': _superseded}
        elif path == '/api/dictionary':
            response_data = dict_manager.get_all()
        elif path == '/api/dictionary/sync':
            response_data = dict_manager.sync_remote()
        elif path == '/api/dictionary/add':
            find_w = qs.get('find', [''])[0]
            rep_w = qs.get('replace', [''])[0]
            response_data = dict_manager.add_word(find_w, rep_w)
        elif path == '/api/dictionary/delete':
            word = qs.get('word', [''])[0]
            response_data = dict_manager.delete_word(word)
        elif path == '/api/platform/settings':
            response_data = _load_platform_settings()
        elif path == '/api/user-roster':
            response_data = {'success': True, 'roster': _load_user_roster()}
        elif path == '/api/ui-lang':
            # app language for the OBS pages, which have their own browser storage
            response_data = {'lang': _read_ui_lang()}

        elif path == '/api/plugins':
            try:
                from plugin_manager import plugin_manager
                response_data = {'plugins': plugin_manager.get_plugin_list()}
            except Exception:
                response_data = {'plugins': []}
        elif path == '/api/version':

            response_data = {'version': get_current_version(), 'product': 'broadcast-playroom-3', 'build_type': get_build_type()}

        elif path == '/api/check-update':
            up_info = check_for_update_if_allowed()
            if up_info.get('has_update'):
                try:
                    start_background_download(up_info)
                except Exception as exc:
                    pass
            up_info['download_status'] = get_update_runtime_status()
            response_data = up_info

        elif path in ['/api/update-status', '/api/updater/status']:
            response_data = get_update_runtime_status()
        elif path == '/api/apply-update':
            response_data = restart_and_apply_update()
        elif path == '/api/defender/status':
            response_data = DefenderExclusionManager.get_status_info()
        elif path == '/api/logs':
            query = urllib.parse.parse_qs(parsed.query)
            try:
                since = float(query.get('since', ['0'])[0])
            except (ValueError, TypeError):
                since = 0.0
            logs = log_capture.get_logs(since=since)
            latest_time = logs[-1]['time'] if logs else since
            response_data = {'logs': logs, 'latest_time': latest_time}
        elif path == '/api/open-external':
            query = urllib.parse.parse_qs(parsed.query)
            url = query.get('url', [''])[0].strip()
            if url.startswith('http://') or url.startswith('https://'):
                opened = False
                if os.name == 'nt':
                    try:
                        os.startfile(url)
                        opened = True
                    except Exception:
                        pass
                if not opened:
                    import webbrowser
                    webbrowser.open(url)
                response_data = {'ok': True}
            else:

                response_data = {'error': 'Invalid URL scheme'}

        else:

            response_data = {'error': 'Unknown endpoint'}

        payload = json.dumps(response_data, ensure_ascii=False).encode('utf-8')

        self.send_response(200)

        self.send_header('Content-Type', 'application/json; charset=utf-8')

        self.send_header('Content-Length', str(len(payload)))
        self.send_cors_headers()
        self.end_headers()
        self.wfile.write(payload)


def is_port_in_use(port):
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        try:
            s.bind(('127.0.0.1', int(port)))
            return False
        except OSError:
            return True


def start_server():
    global PORT
    config_file = os.path.join(os.path.dirname(__file__), 'legacy_compat.json')
    if os.path.isfile(config_file):
        with open(config_file, 'r', encoding='utf-8') as stream:
            configured = json.load(stream)
        if 'composer' in configured:
            candidate = int(configured['composer'])
            if not 1 <= candidate <= 65535:
                raise ValueError('Invalid Composer port')
            PORT = candidate
    HTTPServer.allow_reuse_address = True
    if is_port_in_use(PORT):
        raise OSError(f'Composer port {PORT} is busy. Close the previous Broadcast Playroom instance; the OBS URL will not be silently changed.')

    from loopback_server import LoopbackServer
    server = LoopbackServer(('127.0.0.1', PORT), QuietHandler)
    return server


_EDGE_CANDIDATES = [
    r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
    r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
    os.path.expandvars(r"%LOCALAPPDATA%\Microsoft\Edge\Application\msedge.exe"),
]
_CHROME_CANDIDATES = [
    r"C:\Program Files\Google\Chrome\Application\chrome.exe",
    r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
    os.path.expandvars(r"%LOCALAPPDATA%\Google\Chrome\Application\chrome.exe"),
]
def _browser_preference():
    """'edge' (default — ships with every Windows 10/11) or 'chrome'.
    Override: env BP3_BROWSER, or {"browser": "chrome"} in <data>/power_settings.json."""
    pref = (os.environ.get('BP3_BROWSER') or '').strip().lower()
    if not pref:
        try:
            _ps_file = os.path.join(str(DATA_ROOT), 'power_settings.json')
            if os.path.isfile(_ps_file):
                with open(_ps_file, 'r', encoding='utf-8') as _f:
                    pref = str(json.load(_f).get('browser', '') or '').strip().lower()
        except Exception:
            pref = ''
    return 'chrome' if pref == 'chrome' else 'edge'
def find_browser():
    order = (_CHROME_CANDIDATES + _EDGE_CANDIDATES) if _browser_preference() == 'chrome' else (_EDGE_CANDIDATES + _CHROME_CANDIDATES)
    for c in order:
        if os.path.isfile(c):
            return c
    return None
def _seed_profile_storage(source, target):
    """First switch to a new browser profile: carry over the app's saved settings
    (localStorage / IndexedDB of http://127.0.0.1:8801) from the previous profile."""
    try:
        import shutil
        os.makedirs(os.path.join(target, 'Default'), exist_ok=True)
        for sub in ('Local Storage', 'IndexedDB'):
            src = os.path.join(source, 'Default', sub)
            dst = os.path.join(target, 'Default', sub)
            if os.path.isdir(src) and not os.path.exists(dst):
                shutil.copytree(src, dst, ignore=shutil.ignore_patterns('LOCK'))
        print(f"[LAUNCH] Copied app settings from {source} to {target}", flush=True)
    except Exception as error:
        print(f"[WARN] Could not copy app settings into the new browser profile: {error}", flush=True)
# Owner rule (2026-12-16): no browser prompts ever show inside the app: save password, translate, autofill,
# "restore pages". Set in the app's own profile only (the user's normal Edge/Chrome is untouched). Best effort:
# never blocks the launch. Runs before the window opens, while the browser is not holding the file.
_APP_BROWSER_QUIET_PREFS = {
    'credentials_enable_service': False, 'credentials_enable_autosignin': False,
    'profile': {'password_manager_enabled': False, 'password_manager_leak_detection': False,
                'exit_type': 'Normal', 'exited_cleanly': True},
    'translate': {'enabled': False},
    'autofill': {'enabled': False, 'profile_enabled': False, 'credit_card_enabled': False},
}
def quiet_app_browser_prefs(profile_dir):
    try:
        prefs_path = os.path.join(profile_dir, 'Default', 'Preferences')
        data = {}
        if os.path.isfile(prefs_path):
            with open(prefs_path, 'r', encoding='utf-8') as f:
                data = json.load(f)
            if not isinstance(data, dict):
                return False
        def merge(dst, src):
            changed = False
            for k, v in src.items():
                if isinstance(v, dict):
                    if not isinstance(dst.get(k), dict):
                        dst[k] = {}; changed = True
                    changed = merge(dst[k], v) or changed
                elif dst.get(k) != v:
                    dst[k] = v; changed = True
            return changed
        if not merge(data, _APP_BROWSER_QUIET_PREFS):
            return True
        os.makedirs(os.path.dirname(prefs_path), exist_ok=True)
        tmp = prefs_path + '.bp3tmp'
        with open(tmp, 'w', encoding='utf-8') as f:
            json.dump(data, f, ensure_ascii=False, separators=(',', ':'))
        os.replace(tmp, prefs_path)
        return True
    except Exception as e:
        print(f"[LAUNCH] browser prompt settings skipped: {e}", flush=True)
        return False

def app_browser_profile_dir(browser_bin=None):
    """Edge and Chrome must not share one --user-data-dir: Edge gets browser_profile_edge
    (seeded once from browser_profile so users keep their settings); Chrome keeps browser_profile."""
    base = str(DATA_ROOT)
    legacy = os.path.join(base, 'browser_profile')
    if browser_bin and os.path.basename(browser_bin).lower() == 'msedge.exe':
        edge = os.path.join(base, 'browser_profile_edge')
        if not os.path.isdir(edge) and os.path.isdir(legacy):
            _seed_profile_storage(legacy, edge)
        return edge
    return legacy


def _minimize_app_window_when_shown(proc, timeout=25.0, settle=6.0):
    """Minimize (without activating) the app window of `proc` once it appears; keep it minimized while
    the page finishes loading, then leave it to the user."""
    try:
        import ctypes
        from ctypes import wintypes
        import psutil
        u32 = ctypes.windll.user32
        SW_SHOWMINNOACTIVE = 7
        def windows():
            try:
                pids = {proc.pid} | {c.pid for c in psutil.Process(proc.pid).children(recursive=True)}
            except Exception:
                return []
            found = []
            @ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
            def cb(hwnd, _l):
                pid = wintypes.DWORD()
                u32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
                if pid.value in pids and u32.IsWindowVisible(hwnd) and u32.GetWindowTextLengthW(hwnd) > 0:
                    found.append(hwnd)
                return True
            u32.EnumWindows(cb, 0)
            return found
        start = time.time()
        first = None
        while time.time() - start < timeout and proc.poll() is None:
            for hwnd in windows():
                if not u32.IsIconic(hwnd):
                    u32.ShowWindow(hwnd, SW_SHOWMINNOACTIVE)
                if first is None:
                    first = time.time()
            if first is not None and time.time() - first > settle:
                return
            time.sleep(0.25)
    except Exception:
        pass


def open_app_window(main_url, minimized=False, geometry=None):
    curr_ver = get_current_version()
    browser_bin = find_browser()
    launched = False

    app_profile_dir = app_browser_profile_dir(browser_bin)
    os.makedirs(app_profile_dir, exist_ok=True)
    # Purge stale browser cache to guarantee immediate UI update without requiring Ctrl+Shift+R
    for cache_sub in ['Default/Cache', 'Default/Code Cache', 'Default/GPUCache', 'ShaderCache', 'GrShaderCache']:
        cp = os.path.join(app_profile_dir, *cache_sub.split('/'))
        if os.path.isdir(cp):
            try:
                import shutil
                shutil.rmtree(cp, ignore_errors=True)
            except Exception:
                pass

    cache_delim = '&' if '?' in main_url else '?'
    main_url_busted = f"{main_url}{cache_delim}_v={curr_ver}_{int(time.time())}"

    if browser_bin:
        quiet_app_browser_prefs(app_profile_dir)
        cmd = [
            browser_bin,
            f"--app={main_url_busted}",
            f"--user-data-dir={app_profile_dir}",
            "--disable-popup-blocking",
            "--new-window",
            "--disable-gpu-process-crash-limit",
            "--disable-gpu-watchdog",
            "--disable-background-timer-throttling",
            "--disable-backgrounding-occluded-windows",
            "--disable-renderer-backgrounding",
            "--disable-features=CalculateNativeWinOcclusion,IntensiveWakeUpThrottling,QuickIntensiveWakeUpThrottlingAfterLoading,WebAppWindowControlsOverlay,Translate,AutofillServerCommunication,AutofillEnableAccountWalletStorage,PasswordGeneration,HighEfficiencyModeAvailable,BatterySaverModeAvailable,AutomaticTabDiscarding,ProactiveTabFreezeAndDiscard,FreezingOnBatterySaver,msSleepingTabs,msSleepingTabsBlockedForUrls,msPerformanceMode,msEdgeEfficiencyMode,FreezeHungWorkers",
            "--disable-http-cache",
            "--disable-application-cache",
            "--disk-cache-size=1",
            "--media-cache-size=1",
            "--autoplay-policy=no-user-gesture-required",
            "--disable-extensions",
            "--disable-plugins",
            "--disable-component-extensions-with-background-pages",
            "--disable-default-apps",
            "--disable-save-password-bubble",
            "--disable-single-click-autofill",
            "--disable-autofill-keyboard-accessory-view",
            "--password-store=basic",
            "--no-default-browser-check",
            "--no-first-run",
            # watchdog restart: reopen where the user had the window (e.g. on a second monitor)
            "--window-size=%d,%d" % ((geometry[2], geometry[3]) if geometry else (1600, 950)),
            "--window-position=%d,%d" % ((geometry[0], geometry[1]) if geometry else (100, 50))
        ]
        # Allow user to completely disable GPU acceleration via setting or env if graphics driver is buggy
        _disable_gpu = os.environ.get('BP3_DISABLE_GPU') == '1'
        try:
            _ps_file = os.path.join(str(DATA_ROOT), 'power_settings.json')
            if os.path.isfile(_ps_file):
                with open(_ps_file, 'r', encoding='utf-8') as _f:
                    _disable_gpu = bool(json.load(_f).get('disable_gpu', _disable_gpu))
        except Exception:
            pass
        if _disable_gpu:
            cmd.append('--disable-gpu')
            print("[LAUNCH] Hardware acceleration disabled via settings (--disable-gpu)", flush=True)

        if minimized:
            cmd.append('--start-minimized')
        print(f"[LAUNCH] Opening Desktop App window via {os.path.basename(browser_bin)} (Popouts & Title Bar Native)...", flush=True)
        try:
            proc = subprocess.Popen(cmd)
            launched = True
            try:
                import power_guard
                power_guard.register_browser_process(proc)
            except Exception:
                pass
            if minimized and os.name == 'nt':
                # Edge/Chrome ignore --start-minimized for --app windows: minimize it ourselves (no focus steal),
                # e.g. after a watchdog restart of a window the user had minimized on another screen.
                threading.Thread(target=_minimize_app_window_when_shown, args=(proc,), daemon=True).start()
            def _watch_app_window_icon():
                start_t = time.time()
                while time.time() - start_t < 35:
                    try:
                        from app_window_frame import apply_icon_to_app_windows
                        if apply_icon_to_app_windows():
                            time.sleep(1.0)
                        else:
                            time.sleep(0.3)
                    except Exception:
                        time.sleep(0.5)
            threading.Thread(target=_watch_app_window_icon, daemon=True).start()
            time.sleep(1.0)
            if proc.poll() is not None and proc.returncode != 0:
                print(f"[WARN] App mode exited unexpectedly (code {proc.returncode}), opening browser...", flush=True)
                webbrowser.open(main_url_busted)
        except Exception as e:
            print(f"[WARN] Failed to open app mode ({e}), falling back to default browser...", flush=True)
            webbrowser.open(main_url_busted)
            launched = True

    if not launched:
        print("[LAUNCH] Opening in default web browser...", flush=True)
        webbrowser.open(main_url_busted)

    # v3.77: keep the program running for hours (no system sleep / efficiency mode) + restart a hung app window
    try:
        import power_guard
        def _watchdog_relaunch():
            # reopen at the last reported place/size, and stay minimized if the user had it minimized
            geo, was_hidden = power_guard.last_window()
            open_app_window(main_url, minimized=was_hidden, geometry=geo)
        power_guard.start(app_profile_dir, str(DATA_ROOT), _watchdog_relaunch)
    except Exception as _pg_err:
        print(f"[WARN] power_guard unavailable: {_pg_err}", flush=True)


def _app_browser_alive():
    """Is the app's own browser (the --app window process) still running?"""
    try:
        import power_guard
        return power_guard.browser_alive()
    except Exception:
        return False
def _log_presence_hold():
    try:
        import power_guard
        power_guard._log('presence: app page disconnected but its browser is still running (grey/crashed/frozen page?) '
                         '-> staying up so the UI watchdog can restart the window')
        power_guard.page_lost()
    except Exception:
        pass
def _log_app_exit():
    try:
        import power_guard
        held=getattr(app_presence,'hold_since',None)
        power_guard._log('app exit: no app window connected%s' % (
            ' (browser still running after the hold limit)' if held is not None and _app_browser_alive() else ' and browser closed'))
    except Exception:
        pass
class ExistingInstanceClosing(Exception):

    pass


def reuse_existing_server():
    base=f'http://127.0.0.1:{PORT}';verified=False
    try:
        with urllib.request.urlopen(base+'/api/app-instance',timeout=2) as response:
            data=json.load(response)
        if data.get('application')!='BroadcastPlayroom3' or data.get('project')!=APP_PROJECT_ID or data.get('edition')!=rvc_service.edition:return False
        verified=True
        if data.get('closing'):raise ExistingInstanceClosing()
        request=urllib.request.Request(base+'/api/app-instance/reopen',data=json.dumps({'project':APP_PROJECT_ID}).encode(),headers={'Content-Type':'application/json'},method='POST')
        with urllib.request.urlopen(request,timeout=2) as response:
            return json.load(response).get('ok') is True
    except OSError:
        if verified:raise ExistingInstanceClosing()
        return False
    except (ValueError,AttributeError):return False


# The fortune clips early v2 packages shipped in playroom/media (42 MB). Playroom was removed in v3.180, so they go too.
# Only the program's own copies: the name, the size and the SHA-256 must all match, so a clip the user made is never touched.
OLD_FORTUNE_CLIPS = {
    'good.mp4': (14251751, '0d2434fe481e010e265d1378fa30619fc47eefcae019df57523ae98ed30ac9c1'),
    'normal.mp4': (14055335, '7f9cd7e2e0005a73e46874045ca11b0302603a5bca4e92316c86b87c469b3ff8'),
    'bad.mp4': (14068538, '4e3075109273070e6f76b4f5139ea04c76911e3fb9d7f02e0b060885717aec86'),
}


def remove_old_fortune_clips(app_root=None):
    import hashlib
    app = Path(app_root or _APP_ROOT)
    install = app.parent if app.name == '_internal' else app
    removed = 0
    for base in (install, install / '_internal'):
        for folder in (base / 'playroom' / 'media', base / 'media'):
            try:
                if not folder.is_dir() or folder.is_symlink():
                    continue
                for name, (size, digest) in OLD_FORTUNE_CLIPS.items():
                    clip = folder / name
                    try:
                        if not clip.is_file() or clip.stat().st_size != size:
                            continue
                        found = hashlib.sha256()
                        with clip.open('rb') as stream:
                            while chunk := stream.read(1 << 20):
                                found.update(chunk)
                        if found.hexdigest() == digest:
                            clip.unlink()
                            removed += 1
                    except OSError:
                        pass   # in use or read-only: tried again at the next start
                folder.rmdir()   # only when nothing else is left in it
                if folder.parent.name == 'playroom':
                    folder.parent.rmdir()
            except OSError:
                pass
    if removed:
        print(f'[CLEANUP] Removed {removed} old fortune clip(s) of the program', flush=True)
    return removed


def main():
    global LEGACY_STATUS, LEGACY_FILTER_IMPORT_ENABLED
    is_headless = '--headless' in sys.argv

    _single_instance_mutex = None
    if not is_headless and os.name == 'nt':
        import ctypes
        from ctypes import wintypes
        kernel32 = ctypes.windll.kernel32
        kernel32.CreateMutexW.argtypes = [wintypes.LPCVOID, wintypes.BOOL, wintypes.LPCWSTR]
        kernel32.CreateMutexW.restype = wintypes.HANDLE
        mutex_name = f"Local\\BroadcastPlayroom3_App_Mutex_{APP_PROJECT_ID}"
        _single_instance_mutex = kernel32.CreateMutexW(None, True, mutex_name)
        if kernel32.GetLastError() == 183:  # ERROR_ALREADY_EXISTS
            print('[INFO] Another instance of Broadcast Playroom is already running. Focusing existing window and exiting cleanly...', flush=True)
            deadline = time.monotonic() + 3.0
            while time.monotonic() < deadline:
                try:
                    if reuse_existing_server():
                        break
                except Exception:
                    pass
                time.sleep(0.2)
            try:
                from app_window_frame import bring_main_window_to_front
                bring_main_window_to_front()
            except Exception:
                pass
            return 0

    try:

        if apply_pending_update_on_startup():
            print("[UPDATER] Successfully applied pending update on startup!", flush=True)
    except Exception as exc:
        print(f"[UPDATER] Startup update check failed: {exc}", flush=True)
    deadline=time.monotonic()+12
    while True:
        try:
            server = start_server()
            break
        except OSError as error:
            try:
                if reuse_existing_server():
                    print('[INFO] Broadcast Playroom is already running on port 8801. Re-opening app window...', flush=True)
                    print('[INFO] ตรวจพบว่าเซิร์ฟเวอร์ Broadcast Playroom 3 กำลังทำงานอยู่แล้วที่พอร์ต 8801 กำลังเปิดหน้าต่างโปรแกรมขึ้นมาให้ครับ', flush=True)

                    try:
                        from app_window_frame import bring_main_window_to_front
                        bring_main_window_to_front()
                    except Exception:
                        pass
                    return 0
            except ExistingInstanceClosing:
                if time.monotonic()<deadline:

                    time.sleep(.2)

                    continue

            print(f'[ERROR] {error}',flush=True)

            return 1

    donation_goal_service.sync(get_layout())
    if easydonate_alerts is not None and easydonate_alerts.public()['connected']:
        easydonate_alerts.start()
    if hiwdo_alerts is not None and hiwdo_alerts.public()['connected']:
        hiwdo_alerts.start()
    if streamlabs_alerts is not None and streamlabs_alerts.public()['connected']:
        streamlabs_alerts.start()
    if men9ch_alerts is not None and men9ch_alerts.public()['connected']:
        men9ch_alerts.start()

    avatar_mic_service.sync(get_layout())

    server_thread = threading.Thread(target=server.serve_forever, daemon=True)

    server_thread.start()
    # Input Display: read keys inside games that run as administrator. On unless unticked; the key reader starts
    # (Windows asks) the first time a widget with keys or the mouse shows, not at startup
    if _BP3_TEST_DATA is None:
        try:
            import input_monitor
            input_monitor.elevated.wanted = _input_admin_wanted
        except Exception:
            logging.getLogger(__name__).exception('Input Display key reader setting could not load')
    try: dict_manager.start_auto_sync()   # new Men9ch Wiki words in the background (Replace page switch, default on)
    except Exception: logging.getLogger(__name__).exception('Dictionary auto-sync could not start')
    threading.Thread(target=remove_old_fortune_clips, daemon=True).start()
    legacy_servers, LEGACY_STATUS = start_legacy_servers(QuietHandler, PORT, os.path.join(os.path.dirname(__file__), 'legacy_compat.json'))
    LEGACY_FILTER_IMPORT_ENABLED = True
    try:
        from legacy_obs_settings import migrate as migrate_legacy_obs
        migrate_legacy_obs(obs_connection)
    except Exception:
        import logging
        logging.getLogger('obs_connection').warning('Could not import legacy OBS settings')
    obs_connection.start()
    # Clip Marker is temporarily suspended; do not register a global hotkey.

    desktop_overlays._ensure_hotkeys('game',f'http://127.0.0.1:{PORT}')
    desktop_overlays._ensure_hotkeys('overlay+',f'http://127.0.0.1:{PORT}')
    speedrun_keys.start()   # held only while a timer widget is on an Overlay page
    main_url = f"http://127.0.0.1:{PORT}/index.html?v={get_current_version()}"
    dock_url = f"http://127.0.0.1:{PORT}/dock.html"
    comp_url = f"http://127.0.0.1:{PORT}/composer.html"
    over_url = f"http://127.0.0.1:{PORT}/overlay.html"

    print("============================================================", flush=True)
    print("   Broadcast Playroom 3 (Live Dev & OBS Server)", flush=True)
    print("============================================================", flush=True)
    print(f"   [1] หน้าต่างหลักโปรแกรม:      {main_url}", flush=True)
    print(f"   [2] OBS Custom Dock:         {dock_url}", flush=True)
    print(f"   [3] OBS Live Overlay:        {comp_url}", flush=True)
    print(f"   [4] OBS Overlay (Alias):     {over_url}", flush=True)
    print("============================================================", flush=True)
    print("   * Close the last main app window or press Ctrl+C here to stop.", flush=True)
    print("============================================================\n", flush=True)

    try: overlay_events.prune_chat_log()
    except Exception: logging.getLogger(__name__).exception('Unable to prune chat log')   # never stops start-up or chat

    if not is_headless:
        open_app_window(main_url)

    # Closing the last main window releases owned servers after a short reopen grace.
    try:
        while True:
            if app_presence.should_exit(browser_alive=_app_browser_alive,on_hold=_log_presence_hold):
                _log_app_exit()
                print('[INFO] Main app closed; stopping owned services and releasing ports.',flush=True)
                break
            if time.time() - overlay_events._last_log_cleanup >= 3600:
                try: overlay_events.prune_chat_log()
                except Exception: logging.getLogger(__name__).exception('Unable to prune chat log')   # never stops start-up or chat
            time.sleep(.5)
    except KeyboardInterrupt:
        print("\n[INFO] Stopping Dev Server...")
    finally:
        clip_hotkey.stop()
        obs_connection.stop()
        stream_summary.stop()
        try: relay.shutdown()
        except Exception: pass
        app_presence.begin_shutdown()
        chat_bridge.bot.stop()
        desktop_overlays.stop()
        speedrun_keys.stop()
        now_playing_service.stop()
        donation_goal_service.stop()
        if easydonate_alerts is not None: easydonate_alerts.stop()
        if men9ch_alerts is not None: men9ch_alerts.stop()
        if hiwdo_alerts is not None: hiwdo_alerts.stop()
        if streamlabs_alerts is not None: streamlabs_alerts.stop()
        avatar_mic_service.stop()
        for legacy_server in legacy_servers:
            legacy_server.shutdown()
            legacy_server.server_close()
        server.shutdown()
        server.server_close()
        sys.exit(0)


# Keep chat history beside the active profile, including isolated test profiles.


overlay_events.chat_log_path=lambda: Path(LAYOUT_FILE).resolve().parent / "log.txt"   # old single file: moved into the daily files once
overlay_events.chat_log_dir=lambda: Path(LAYOUT_FILE).resolve().parent / "log" / "chat"   # one file per day, kept 7 days
overlay_events.event_list_path=lambda: Path(LAYOUT_FILE).resolve().parent / "event_list.json"   # Event List widget (private, not in git)
overlay_events.goal_counts_path=lambda: Path(LAYOUT_FILE).resolve().parent / "goal_counts.json"   # Goal widget running totals (private, not in git)
game_result=game_result_store.GameResultStore(lambda: Path(LAYOUT_FILE).resolve().parent / "game_result.json")
rank_images=game_result_store.RankImages(lambda: Path(LAYOUT_FILE).resolve().parent / "rank_images"); custom_games=game_result_store.CustomGames(lambda: Path(LAYOUT_FILE).resolve().parent / "rank_images")   # the owner's own rank pictures (private, not in git)   # Game Result widget: wins/losses + log (private, not in git)

# Stream summary: counts from OBS start to stop, asks when the stream stops (names and donations: private, not in git)
from stream_summary import StreamSummary
def _summary_known_viewers():
    return {f"{str(v.get('platform') or '').strip()}:{str(v.get('username') or '').strip()}".lower() for v in _load_user_roster()}
stream_summary=StreamSummary(lambda: Path(LAYOUT_FILE).resolve().parent / "live_summaries", _summary_known_viewers,
    lambda: {k: v.get('target') for k, v in chat_bridge.get_status().items()},
    lambda: overlay_events.publish({'event': 'STREAM_SUMMARY', 'payload': {}}))
overlay_events.on_event=stream_summary.on_event
obs_connection.on_stream=stream_summary.obs_poll

speedrun=speedrun_store.SpeedrunStore(lambda: Path(LAYOUT_FILE).resolve().parent / "speedrun.json")   # speedrun timer widget: games, points, best times (private, not in git)
def _speedrun_wanted():
    return any(w.get('type') == 'speedrun' for p in (get_layout() or {}).get('pages', []) for w in p.get('widgets', []))
speedrun_keys=speedrun_store.SpeedrunKeys(speedrun, _speedrun_wanted)
speedrun.on_change=lambda st: overlay_events.publish({'event': 'SPEEDRUN_UPDATE', 'payload': {'rev': st['rev']}})
def _gacha_used_up(platform, viewer, limit):
    """The chat bot tells a viewer that today's gacha plays are used up (only when the bot is on and signed in there)."""
    name = ' '.join(str(viewer or '').split()).lstrip('@')[:60]
    if not name: return False
    with chat_bridge._lock:
        if name.lower() in chat_bridge._bot_blocked_names: return True   # the bot never answers this viewer
    if getattr(getattr(chat_bridge, 'translator', None), 'target_lang', 'th') == 'en':
        text = f"@{name} You've used all {limit} of today's gacha plays. Come back another day for a new fortune!"
    else:
        text = f'@{name} คุณทำนายครบ {limit} ครั้งของวันนี้แล้ว ไว้วันหลังค่อยมาทำนายใหม่นะ'
    return chat_bridge.bot.say(platform, text)
gacha=gacha_widget.Gacha(lambda: get_layout(), overlay_events.publish, notify=_gacha_used_up,
    path_fn=lambda: Path(LAYOUT_FILE).resolve().parent / "gacha_daily.json")   # Gacha widget: chat command -> one result for every page; plays of today (private, not in git)
def speedrun_state():
    return {**speedrun.state(), 'keyInfo': speedrun_keys.public()}
def speedrun_chord(v):
    """'' or a chord Windows can hold. A plain letter, digit or arrow is refused: it would stop working everywhere else."""
    from desktop_hotkeys import NAMED
    parts = [x for x in str(v or '').lower().split('+') if x]
    if not parts:
        return ''
    key, mods = parts[-1], parts[:-1]
    fkey = key[:1] == 'f' and key[1:].isdigit() and 1 <= int(key[1:]) <= 24
    plain = len(key) == 1 and key.isascii() and key.isalnum()
    if len(mods) != len(set(mods)) or any(m not in ('ctrl', 'shift', 'alt') for m in mods) or not (fkey or plain or key in NAMED):
        raise ValueError('key not supported')
    free = fkey or key.startswith('num') or key in ('pause', 'scrolllock', 'insert', 'home', 'end', 'pageup', 'pagedown', 'backquote')
    if not free and not ({'ctrl', 'alt'} & set(mods)):
        raise ValueError('needs ctrl or alt')
    return '+'.join([m for m in ('ctrl', 'shift', 'alt') if m in mods] + [key])


if __name__ == '__main__':
    sys.exit(main() or 0)







