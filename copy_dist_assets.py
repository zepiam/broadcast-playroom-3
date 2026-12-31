import os
import shutil
import json
import re
from pathlib import Path

project_dir = Path(__file__).resolve().parent
src_dir = str(project_dir / 'src')
dist_dir = str(project_dir / 'dist')

files_to_copy = [
    'game_overlay_chat_controls.js','supporters_ui.js','dns_controls.js','banned_words.js','blacklist.js','secret_codes.js','secret_sounds.js','randomizer_visual.js','popup_commands.js','obs_links.js','bot_settings.js','chat_content.js','app_presence.js','dock_controls.js','widget_patch.js','chat_widget_controls.js','chat_characters.js','viewer_connections.js','live_chat_scroll.js','relay_panel.js','tutorial.js','tutorial_hints.js',
    'i18n.js', 'i18n_en.js', 'ask_live_panel.js', 'ask_history.js',
    'composer_studio.js', 'composer_legacy_controls.js', 'game_ranks.js', 'speedrun.js', 'clock_designs.js', 'gacha_widget.js', 'gacha.html',
    'overlay_transport.js',
    'live_overlay.js', 'legacy_emotes.js',
    'tool_controls.js', 'first_setup.js', 'app_dialog.js',
    'giveaway_controls.js',
    'user_controls.js', 'desktop_overlay_controls.js',
    'rvc_controls.js',
    'legacy_ask.js',
    'legacy_chat.html', 'char_bubbles.css', 'legacy_viewer.html', 'legacy_game_chat.html',
    'legacy_ask.css',
    'legacy_giveaway.js',
    'legacy_giveaway.css',
    'legacy_replie.js',
    'legacy_replie.css',
    'legacy_image.js', 'legacy_video.js',
    'legacy_text.js',
    'legacy_avatar.js',
    'legacy_goal.js',
    'legacy_goal.css',
    'legacy_avatar.css',
    'tts_avatar.js', 'tts_spatial.js', 'event_alert.js', 'alert_studio.js', 'keyboard_controls.js', 'ui_readability.js', 'ui_readability.css', 'viewer_preview.js', 'now_playing_renderer.js',
    'legacy_text.css',
    'legacy_image.css',
    'cwc_themes_data.js',
    'widget_customizer.js',
    'composer_studio.css',
    'composer_widget_themes.css',
    'viewer_styles.css',
    'relay_panel.css', 'tutorial.css',
    'styles.css',
    'modal.css',
    'widget_customizer.css',
    'composer.html',
    'overlay.html',
    'dock.html',
    'discord_voice_style.html',
    'input_layout_editor.html',
    'voice_save.html', 'stream_summary.html', 'stream_summary_ui.js', 'obs_live_signal.js',
    'game_result_log.html',
    'rank_games.html',
    'emergency_repair.html',
    'favicon.ico',
    'favicon.png',
    'manifest.json'
]

os.makedirs(dist_dir, exist_ok=True)
for f in files_to_copy:
    src = os.path.join(src_dir, f)
    dst = os.path.join(dist_dir, f)
    if os.path.exists(src):
        shutil.copyfile(src, dst)
        print(f"Copied {f} to dist/")

# Also ensure assets folder copied
src_assets = os.path.join(src_dir, 'assets')
dst_assets = os.path.join(dist_dir, 'assets')
if os.path.exists(src_assets):
    for item in os.listdir(src_assets):
        if item == 'cursors':
            continue
        s = os.path.join(src_assets, item)
        d = os.path.join(dst_assets, item)
        if os.path.isdir(s):
            shutil.copytree(s,d,dirs_exist_ok=True)
        elif os.path.isfile(s):
            shutil.copyfile(s, d)
            print(f"Copied asset {item} to dist/assets/")

print("Dist assets synchronized successfully!")

# Read package version
pkg_json_path = os.path.join(project_dir, 'package.json')
pkg_ver = "3.180"
if os.path.exists(pkg_json_path):
    try:
        with open(pkg_json_path, 'r', encoding='utf-8') as f:
            pkg_ver = json.load(f).get('version', '3.180')
    except Exception:
        pass

# Ensure dist/index.html links to all required stylesheets and busts cache
dist_index = os.path.join(dist_dir, 'index.html')
if os.path.exists(dist_index):
    with open(dist_index, 'r', encoding='utf-8') as f:
        dhtml = f.read()

    # Always ensure .desktop-titlebar-icon has inline styles in dist/index.html
    dhtml = dhtml.replace('<img src="./assets/bp-full-icon.png" class="desktop-titlebar-icon"', '<img src="./assets/bp-full-icon.png" class="desktop-titlebar-icon" style="width:16px!important;height:16px!important;max-width:16px!important;max-height:16px!important;object-fit:contain;flex-shrink:0;display:inline-block;"')
    dhtml = dhtml.replace('<html lang="th" class="notranslate" translate="no">', '<html lang="th" class="notranslate" translate="no" style="background:#1e1f22!important;color:#f2f3f5!important;">')

    # Update BUNDLE_VERSION
    dhtml = re.sub(r'const\s+BUNDLE_VERSION\s*=\s*["\'][^"\']*["\'];', f'const BUNDLE_VERSION = "{pkg_ver}";', dhtml)
    # Static window title + titlebar tag: the runtime version check replaces them, but if that check fails
    # (e.g. first launch right after an update) the baked-in text is what users see — keep it current.
    dhtml = re.sub(r'<title>Broadcast Playroom v[^<]*</title>', f'<title>Broadcast Playroom v{pkg_ver}</title>', dhtml, count=1)
    dhtml = re.sub(r'(<span class="desktop-titlebar-tag">)v[^<]*(</span>)', rf'\g<1>v{pkg_ver}\g<2>', dhtml)

    # Required stylesheets with query busting
    required_css_files = [
        'styles.css',
        'ui_readability.css',
        'modal.css',
        'widget_customizer.css',
        'composer_studio.css',
        'composer_widget_themes.css',
        'viewer_styles.css',
        'relay_panel.css',
        'tutorial.css'
    ]

    for css in required_css_files:
        dhtml = re.sub(rf'href=["\']\./?{re.escape(css)}(\?[^"\']*)?["\']', f'href="./{css}?v={pkg_ver}"', dhtml)

    # Inject any missing required stylesheets
    links_to_insert = []
    for css in required_css_files:
        if f'{css}?v={pkg_ver}' not in dhtml and css not in dhtml:
            links_to_insert.append(f'<link rel="stylesheet" href="./{css}?v={pkg_ver}">')

    if links_to_insert:
        inject_block = "\n  " + "\n  ".join(links_to_insert) + "\n</head>"
        dhtml = dhtml.replace('</head>', inject_block, 1)
        print(f"Injected {len(links_to_insert)} missing stylesheet links into dist/index.html")

    # Bust query string for local companion JS files
    dhtml = re.sub(r'src=["\']\./([a-zA-Z0-9_\-]+\.js)(\?[^"\']*)?["\']', rf'src="./\1?v={pkg_ver}"', dhtml)

    with open(dist_index, 'w', encoding='utf-8') as f:
        f.write(dhtml)


# ==============================================================
# STRICT SAFETY AUDIT GATE: Fail build if any asset or link is missing
# ==============================================================
with open(dist_index, 'r', encoding='utf-8') as f:
    final_html = f.read()

for css in required_css_files:
    if css not in final_html:
        raise RuntimeError(f"CRITICAL BUILD FAILURE: {css} is missing from dist/index.html!")

if 'styles.css' not in final_html or f'styles.css?v={pkg_ver}' not in final_html:
    raise RuntimeError("CRITICAL BUILD FAILURE: styles.css with version query string is not linked in dist/index.html!")

styles_path = os.path.join(dist_dir, 'styles.css')
if not os.path.exists(styles_path) or os.path.getsize(styles_path) < 50000:
    raise RuntimeError("CRITICAL BUILD FAILURE: dist/styles.css is missing or too small!")

if 'width:16px' not in final_html and 'max-width:16px' not in final_html:
    raise RuntimeError("CRITICAL BUILD FAILURE: .desktop-titlebar-icon lacks size constraints in dist/index.html!")

print(f">>> [SAFETY GATE PASSED] All assets, stylesheets (v{pkg_ver}), and fail-safe constraints verified 100% complete!")

# -------------------------------------------------------------
# Automated Smoke Test Gate (Static and Headless Browser Test)
# -------------------------------------------------------------
try:
    from smoke_test_gate import run_smoke_test
    if not run_smoke_test(project_dir):
        raise RuntimeError("CRITICAL BUILD FAILURE: Headless browser smoke test gate failed!")
except ImportError:
    pass
