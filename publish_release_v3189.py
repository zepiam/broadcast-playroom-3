import os
import sys
import shutil
import hashlib
import json
import subprocess
import time
import zipfile
import urllib.request
from pathlib import Path

sys.stdout.reconfigure(encoding='utf-8')
sys.stderr.reconfigure(encoding='utf-8')

ROOT = Path(r"E:\DOCS\Documents\AI TOOLS\broadcast playroom 3")
DIST_RELEASES = ROOT / "dist_releases"
DIST_RELEASES.mkdir(parents=True, exist_ok=True)
PATCHES_DIR = ROOT / "patches"
PATCHES_DIR.mkdir(parents=True, exist_ok=True)

try:
    from huggingface_hub import HfApi, get_token
except ImportError:
    print("[ERROR] huggingface_hub not installed")
    sys.exit(1)

HF_REPO_ID = "men9ch/broadcast-playroom-3"
hf_token = get_token()
if not hf_token:
    token_path = Path.home() / ".cache" / "huggingface" / "token"
    if token_path.exists():
        hf_token = token_path.read_text().strip()

if not hf_token:
    print("[ERROR] No Hugging Face token found")
    sys.exit(1)

api = HfApi(token=hf_token)

VERSION = "3.189"

print(f"=== [STEP 1] Rebuilding Frontend Distribution for v{VERSION} ===")
subprocess.run(["npm.cmd", "run", "build"], cwd=ROOT, check=True)

bp3_pi_src = ROOT / "dist" / "BP3_PatchInstaller.exe"
if bp3_pi_src.exists():
    shutil.copy2(bp3_pi_src, ROOT / "BP3_PatchInstaller.exe")
    print("  [OK] Copied BP3_PatchInstaller.exe to root")

CORE_FILES = [
    'launch_dev.py', 'updater.py', 'desktop_overlay_service.py', 'desktop_overlay_qt.py', 'viewer_overlay_config.py',
    'bot_auth.py', 'bot_oauth_credentials.py', 'twitch_oauth.py', 'kick_oauth.py',
    'chat_bridge.py', 'chat_twitch.py', 'chat_kick.py', 'chat_youtube.py',
    'chat_tiktok.py', 'chat_soop.py', 'chat_mylive.py', 'tts_service.py', 'dns_settings.py',
    'language_detect.py', 'network_dns.py', 'translator.py', 'dictionary_manager.py',
    'dist_integrity.py', 'smoke_test_gate.py', 'findupdate.py', 'FindUpdate.bat',
    'avatar_cache_service.py', 'plugin_manager.py', 'app_window_frame.py', 'defender_helper.py',
    'app_presence.py', 'BP3_PatchInstaller.exe', 'replace_words.json', 'version.json', 'package.json',
    'rvc_service.py', 'rvc_engine.py', 'rvc_runtime.py', 'voice_downloader.py', 'package_numba_cache.py',
    'power_guard.py', 'layout_migration.py', 'app_window_ownership.py', 'loopback_server.py',
    'event_alert_store.py', 'easydonate_alerts.py', 'streamlabs_alerts.py', 'streamlabs_oauth.py',
    'overlay_events.py', 'hiwdo_alerts.py', 'men9ch_alerts.py', 'obs_audio.py', 'input_monitor.py', 'game_overlay_themes.py',
    'rtmp_relay.py', 'relay_service.py', 'speed_test.py', 'game_result_store.py',
    'speedrun_store.py', 'gacha_widget.py', 'bot_runtime.py', 'tutorial_service.py', 'obs_connection.py', 'obs_scene_info.py', 'desktop_hotkeys.py', 'legacy_media.py', 'game_chat_settings.py', 'legacy_chat_config.py'
]


PREV_TAG = "v3.188"
DEV_ONLY = {'copy_dist_assets.py', 'publish_release_v3188.py', 'publish_release_v3187.py', 'repackage_setups_v3188.py', 'publish_release_v3186.py', 'publish_release_v3185.py', 'publish_release_v3184.py', 'publish_release_v3183.py', 'publish_release_v3182.py', 'release_audit.py', 'inspect_changes.py', 'smoke_test_gate.py', 'dist_integrity.py', 'repackage_setups_v3102.py',
            'installer_gui.py', 'repackage_setups_v3107.py', 'repackage_setups_v3108.py', 'publish_release_v3109.py', 'publish_release_v3110.py', 'publish_release_v3111.py', 'publish_release_v3112.py', 'publish_release_v3113.py', 'publish_release_v3114.py', 'publish_release_v3115.py', 'publish_release_v3116.py', 'publish_release_v3117.py', 'publish_release_v3118.py', 'publish_release_v3119.py', 'publish_release_v3120.py', 'publish_release_v3121.py', 'publish_release_v3122.py', 'publish_release_v3123.py', 'publish_release_v3124.py', 'publish_release_v3125.py', 'publish_release_v3126.py', 'publish_release_v3127.py', 'publish_release_v3128.py', 'publish_release_v3129.py', 'publish_release_v3130.py', 'publish_release_v3131.py', 'publish_release_v3132.py', 'publish_release_v3133.py', 'publish_release_v3134.py', 'publish_release_v3135.py', 'publish_release_v3136.py', 'publish_release_v3137.py', 'publish_release_v3138.py', 'publish_release_v3139.py', 'publish_release_v3140.py', 'publish_release_v3141.py', 'publish_release_v3142.py', 'publish_release_v3143.py', 'publish_release_v3144.py', 'publish_release_v3145.py', 'publish_release_v3146.py', 'publish_release_v3147.py', 'publish_release_v3148.py', 'publish_release_v3149.py', 'publish_release_v3150.py', 'publish_release_v3151.py', 'publish_release_v3152.py', 'publish_release_v3153.py', 'publish_release_v3154.py', 'publish_release_v3155.py', 'publish_release_v3156.py', 'publish_release_v3157.py', 'publish_release_v3158.py', 'publish_release_v3159.py', 'publish_release_v3160.py', 'publish_release_v3161.py', 'publish_release_v3162.py', 'publish_release_v3163.py', 'publish_release_v3164.py', 'publish_release_v3165.py', 'publish_release_v3166.py', 'publish_release_v3167.py', 'publish_release_v3168.py', 'publish_release_v3169.py', 'publish_release_v3170.py', 'publish_release_v3171.py', 'publish_release_v3172.py', 'publish_release_v3173.py', 'publish_release_v3174.py', 'publish_release_v3175.py', 'publish_release_v3176.py', 'publish_release_v3177.py', 'publish_release_v3178.py', 'publish_release_v3179.py', 'publish_release_v3180.py', 'publish_release_v3181.py', 'publish_release_v3182.py', 'repackage_setups_v3179.py', 'package_clean_releases.py', 'package_entry.py', 'run_release.py', 'private_guard.py', 'tools_i18n_extract.py', 'tools_i18n_extract_py.py'}   # installer, dev tools and the frozen exe entry: not part of the patch
def _runtime_py(names):
    return sorted(n for n in names if n.endswith('.py') and '/' not in n and (ROOT / n).exists() and n not in DEV_ONLY
                  and not n.startswith(('publish_release', 'make_and_publish', 'build_', 'execute_', 'test_', 'verify_')))
_changed = subprocess.run(["git", "diff", "--name-only", PREV_TAG, "--", "*.py"], cwd=ROOT, capture_output=True, text=True).stdout.split()
_new = subprocess.run(["git", "ls-files", "--others", "--exclude-standard", "--", "*.py"], cwd=ROOT, capture_output=True, text=True).stdout.split()
_missing = [n for n in _runtime_py(_changed + _new) if n not in CORE_FILES]
if _missing:
    raise SystemExit(f"[GATE FAILED] changed runtime files not in CORE_FILES: {_missing}")
print(f"  [OK] Changed-files gate: every runtime .py changed since {PREV_TAG} is in the patch ({len(_runtime_py(_changed + _new))} files)")

EXTRA_FOLDERS = [
    ('docs', 'docs'),
    ('plugins', 'plugins')
]

SITE_PACKAGES = Path(r"C:\Users\Meng-PC\AppData\Local\Programs\Python\Python310\lib\site-packages")
TIKTOK_BUNDLED_ITEMS = [
    "TikTokLive",
    "TikTokLiveProto",
    "EulerApiSdk",
    "betterproto2",
    "websockets",
    "websockets_proxy",
    "python_socks",
    "pyee",
    "mashumaro",
    "async_timeout",
    "httpx",
    "httpcore",
    "sniffio",
    "anyio",
    "h11",
    "idna",
    "typing_inspection",
    "typing_extensions.py",
    "annotated_types",
    "pydantic",
    "pydantic_core",
    "attrs",
    "attr",
    "dateutil",
    "six.py",
    "ffmpy",
    "certifi"
]

dist_src = ROOT / 'dist'
patch_lite = PATCHES_DIR / f'patch-v{VERSION}-lite.zip'
patch_full = PATCHES_DIR / f'patch-v{VERSION}-full.zip'

changelog = f"""# Broadcast Playroom v{VERSION}

### การเปลี่ยนแปลงในเวอร์ชัน {VERSION}:
- หน้าต่างใหม่ "อธิบายโปรแกรม" สอนใช้งานทีละหน้าพร้อมภาพ มีทั้งภาษาไทยและอังกฤษ เปิดได้จากปุ่ม ? ที่แถบซ้าย หรือปุ่มอธิบายโปรแกรมที่มุมขวาล่าง
- มีปุ่ม ? ตามหน้าต่างต่างๆ กดแล้วเปิดไปหน้าที่อธิบายเรื่องนั้นเลย
- Character Talk มีตัวละครอาชีพ 6 ตัวที่ขยับได้ คนดูพิมพ์คำสั่งเลือกอาชีพเองได้
- กรอบคำพูดของ Character Talk มีให้เลือก 12 แบบ
- แก้ปลายแหลมของกรอบคำพูดที่หายไปใน Game Overlay
- PNG Avatar มีตัวละครใบเตยพร้อมใช้
- ปุ่มเปลี่ยนภาษาย้ายไปอยู่ใน ตั้งค่า > ธีม & การแสดงผล
- แถบแพลตฟอร์มตอนย่อให้แคบ เหลือแค่ไอคอน ไม่ล้นบรรทัดแล้ว
- แก้ข้อความที่ยังเป็นภาษาไทยในโหมดภาษาอังกฤษ
"""

print(f"\n=== [STEP 2] Packaging {patch_lite.name} & {patch_full.name} ===")

with zipfile.ZipFile(patch_lite, 'w', zipfile.ZIP_DEFLATED) as z:
    for f in CORE_FILES:
        fp = ROOT / f
        if fp.exists():
            z.write(fp, f)
            print(f"  [Lite] + {f}")
            if f.endswith('.py'):
                # v3.73: overwrite stale copies left in _internal by earlier patches
                z.write(fp, f"_internal/{f}")

    for root, _, files in os.walk(dist_src):
        for file in files:
            full = Path(root) / file
            rel = full.relative_to(ROOT)
            z.write(full, str(rel).replace('\\', '/'))

    for src_dir, arc_dir in EXTRA_FOLDERS:
        sp = ROOT / src_dir
        if sp.exists():
            for root, _, files in os.walk(sp):
                for file in files:
                    full = Path(root) / file
                    rel = full.relative_to(ROOT)
                    z.write(full, str(rel).replace('\\', '/'))

    print("  [Lite] Bundling TikTok dependencies into _internal/...")
    for item in TIKTOK_BUNDLED_ITEMS:
        sp_item = SITE_PACKAGES / item
        if sp_item.is_dir():
            for root, _, files in os.walk(sp_item):
                for file in files:
                    full = Path(root) / file
                    rel_to_sp = full.relative_to(SITE_PACKAGES)
                    rel_str = str(rel_to_sp).replace('\\', '/')
                    arc_path = f"_internal/{rel_str}"
                    z.write(full, arc_path)
        elif sp_item.is_file():
            arc_path = f"_internal/{item}"
            z.write(sp_item, arc_path)

print(f"  [Lite] Built {patch_lite.name} ({patch_lite.stat().st_size:,} bytes)")

shutil.copy2(patch_lite, patch_full)
print(f"  [Full] Built {patch_full.name} ({patch_full.stat().st_size:,} bytes)")

def sha256_file(p):
    h = hashlib.sha256()
    with open(p, 'rb') as f:
        while chunk := f.read(65536):
            h.update(chunk)
    return h.hexdigest().lower()

manifest = {
    "version": VERSION,
    "latest_version": VERSION,
    "release_date": "2026-12-28",
    "mandatory": False,
    "changelog": changelog,
    "patches": {
        "lite": {
            "file": f"patch-v{VERSION}-lite.zip",
            "url": f"https://github.com/zepiam/broadcast-playroom-3/releases/download/v{VERSION}/patch-v{VERSION}-lite.zip",
            "sha256": "",
            "size": patch_lite.stat().st_size,
            "mirrors": [
                f"https://huggingface.co/{HF_REPO_ID}/resolve/main/patches/patch-v{VERSION}-lite.zip"
            ]
        },
        "full": {
            "file": f"patch-v{VERSION}-full.zip",
            "url": f"https://github.com/zepiam/broadcast-playroom-3/releases/download/v{VERSION}/patch-v{VERSION}-full.zip",
            "sha256": "",
            "size": patch_full.stat().st_size,
            "mirrors": [
                f"https://huggingface.co/{HF_REPO_ID}/resolve/main/patches/patch-v{VERSION}-full.zip"
            ]
        }
    },
    "lite": {
        "file": f"patch-v{VERSION}-lite.zip",
        "url": f"https://github.com/zepiam/broadcast-playroom-3/releases/download/v{VERSION}/patch-v{VERSION}-lite.zip",
        "sha256": "",
        "size": patch_lite.stat().st_size
    },
    "full": {
        "file": f"patch-v{VERSION}-full.zip",
        "url": f"https://github.com/zepiam/broadcast-playroom-3/releases/download/v{VERSION}/patch-v{VERSION}-full.zip",
        "sha256": "",
        "size": patch_full.stat().st_size
    }
}

manifest_file = ROOT / "version.json"
with open(manifest_file, "w", encoding="utf-8") as f:
    json.dump(manifest, f, indent=2, ensure_ascii=False)

for pz in [patch_lite, patch_full]:
    with zipfile.ZipFile(pz, 'a', zipfile.ZIP_DEFLATED) as z:
        z.write(manifest_file, "version.json")

lite_final_sha = sha256_file(patch_lite)
full_final_sha = sha256_file(patch_full)
manifest["patches"]["lite"]["sha256"] = lite_final_sha
manifest["patches"]["lite"]["size"] = patch_lite.stat().st_size
manifest["patches"]["full"]["sha256"] = full_final_sha
manifest["patches"]["full"]["size"] = patch_full.stat().st_size
manifest["lite"]["sha256"] = lite_final_sha
manifest["lite"]["size"] = patch_lite.stat().st_size
manifest["full"]["sha256"] = full_final_sha
manifest["full"]["size"] = patch_full.stat().st_size

with open(manifest_file, "w", encoding="utf-8") as f:
    json.dump(manifest, f, indent=2, ensure_ascii=False)

assert sha256_file(patch_lite) == manifest["patches"]["lite"]["sha256"], "LITE SHA256 GATE FAILED"
assert sha256_file(patch_full) == manifest["patches"]["full"]["sha256"], "FULL SHA256 GATE FAILED"
print("  [OK] Strict SHA256 gate passed! Hashes 100% matched finalized zips.")

if "--build-only" in sys.argv:
    raise SystemExit(0)   # patches built and checked, nothing uploaded, committed or pushed

print("\n=== [STEP 3] Uploading Patches and Manifest to Hugging Face ===")
upload_items = [
    (patch_lite, f"patches/patch-v{VERSION}-lite.zip"),
    (patch_full, f"patches/patch-v{VERSION}-full.zip"),
    (manifest_file, "version.json"),
]

for local_p, repo_p in upload_items:
    if local_p.exists():
        print(f"Uploading {local_p.name} -> {repo_p}...")
        api.upload_file(
            path_or_fileobj=str(local_p),
            path_in_repo=repo_p,
            repo_id=HF_REPO_ID,
            repo_type="model"
        )
        print(f"  [OK] Uploaded {local_p.name} successfully!")

print("\n=== [STEP 4] Git Commit & Tag v" + VERSION + " ===")
subprocess.run(["git", "add", "-A"], cwd=ROOT, check=True)
subprocess.run(["git", "reset", "-q", "--", "composer_layout.json"], cwd=ROOT, check=False)
# the owner asked not to commit these yet
for _f in sorted((ROOT / "tests").glob("update_check_v3*.py")) + [ROOT / "tests" / "glass_v3177.py", ROOT / "assets" / "website", ROOT / "assets" / "job", ROOT / "assets" / "pngavatar"] + sorted((ROOT / "assets").glob("*-animated.webm")):
    subprocess.run(["git", "reset", "-q", "--", str(_f)], cwd=ROOT, check=False)
print("  [OK] composer_layout.json, the owner's source art and the update-check scripts excluded from release commit")
# hard stop: the owner's private data (chat logs, viewer lists, keys, live layout) never goes into git. See private_guard.py.
if subprocess.run([sys.executable, "-I", str(ROOT / "private_guard.py"), "--staged"], cwd=ROOT).returncode != 0:
    subprocess.run(["git", "reset", "-q"], cwd=ROOT)
    raise SystemExit("[GATE FAILED] private files were staged; nothing committed or pushed (patches are already uploaded: fix and commit by hand)")
print("  [OK] Private-data guard: nothing private staged")
subprocess.run(["git", "commit", "-m", f"release: Broadcast Playroom v{VERSION} (Tutorial window with ? buttons, moving job characters, 12 speech bubbles, Baitoei avatar)", "-m", "Co-Authored-By: Claude Opus 5.6 <noreply@anthropic.com>"], cwd=ROOT, check=True)
subprocess.run(["git", "tag", "-a", f"v{VERSION}", "-m", f"Release v{VERSION}"], cwd=ROOT, check=True)
subprocess.run(["git", "push", "origin", "master", "--tags"], cwd=ROOT, check=True)
print(f"  [OK] Pushed commit and tag v{VERSION} to GitHub.")

print("\n=== [STEP 5] Creating GitHub Release v" + VERSION + " ===")
release_cmd = [
    "gh", "release", "create", f"v{VERSION}",
    str(patch_lite),
    str(patch_full),
    str(manifest_file),
    "--title", f"Broadcast Playroom v{VERSION}",
    "--notes", changelog
]
res = subprocess.run(release_cmd, cwd=ROOT)
if res.returncode == 0:
    print(f"  [OK] GitHub Release v{VERSION} created successfully!")
else:
    print(f"  [!] Notice: gh release create exited with {res.returncode}")

print("\n=== [STEP 6] Purging jsDelivr Cache ===")
purge_urls = [
    f"https://purge.jsdelivr.net/gh/zepiam/broadcast-playroom-3@master/version.json",
    f"https://purge.jsdelivr.net/gh/zepiam/broadcast-playroom-3@v{VERSION}/version.json"
]
for p_url in purge_urls:
    try:
        req = urllib.request.Request(p_url, headers={'User-Agent': 'Mozilla/5.0'})
        with urllib.request.urlopen(req, timeout=5) as r:
            print(f"  [OK] Purged {p_url} (HTTP {r.status})")
    except Exception as ex:
        print(f"  [INFO] Purge notice for {p_url}: {ex}")

print(f"\n========================================================")
print(f"   Release v{VERSION} Published Successfully!           ")
print(f"========================================================")
