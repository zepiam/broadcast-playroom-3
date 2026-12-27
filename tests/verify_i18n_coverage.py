"""Every Thai text the app can show has English in src/i18n_en.js (new features are written in Thai first).
Texts that must stay as they are (code fragments, banned-word samples, Thai-only regex) are listed in tests/i18n_ignore.json.
On failure it prints the Thai texts that still need English."""
import json, os, subprocess, sys, tempfile
from pathlib import Path
sys.dont_write_bytecode = True; sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = Path(__file__).resolve().parents[1]; os.chdir(ROOT)
APP = ['src/index.html'] + sorted({'src/' + f for f in __import__('re').findall(r'src="\./([^"?]+\.js)', open('src/index.html', encoding='utf-8').read())})   # several scripts can share one line
OBS = ['src/composer.html', 'src/rank_games.html', 'src/discord_voice_style.html', 'src/input_layout_editor.html', 'src/overlay.html', 'src/dock.html', 'src/legacy_chat.html', 'src/legacy_game_chat.html', 'src/legacy_viewer.html',
       'src/live_overlay.js', 'src/legacy_ask.js', 'src/legacy_avatar.js', 'src/legacy_emotes.js', 'src/legacy_goal.js', 'src/legacy_image.js',
       'src/legacy_replie.js', 'src/legacy_text.js', 'src/legacy_video.js', 'src/now_playing_renderer.js', 'src/viewer_connections.js',
       'src/widget_patch.js', 'src/chat_content.js', 'src/event_alert.js', 'src/randomizer_visual.js', 'src/legacy_giveaway.js']
PY = ['chat_bridge.py', 'chat_twitch.py', 'chat_kick.py', 'chat_youtube.py', 'chat_tiktok.py', 'chat_soop.py', 'chat_mylive.py', 'launch_dev.py',
      'streamlabs_alerts.py', 'easydonate_alerts.py', 'hiwdo_alerts.py', 'bot_auth.py', 'updater.py', 'twitch_oauth.py', 'kick_oauth.py', 'streamlabs_oauth.py',
      'plugin_manager.py', 'overlay_events.py', 'dns_settings.py', 'translator.py']
tmp = Path(tempfile.mkdtemp())
files = [f for f in APP + OBS if Path(f).is_file() and not f.endswith(('i18n.js', 'i18n_en.js'))]
subprocess.run([sys.executable, 'tools_i18n_extract.py', str(tmp / 'a.json')] + files, check=True, capture_output=True)
subprocess.run([sys.executable, 'tools_i18n_extract_py.py', str(tmp / 'b.json')] + [f for f in PY if Path(f).is_file()], check=True, capture_output=True)
found = {}
for f in ('a.json', 'b.json'):
    found.update(json.load(open(tmp / f, encoding='utf-8')))
s = open('src/i18n_en.js', encoding='utf-8').read(); d = json.loads(s[s.index('{'):s.rindex('}') + 1])
ignore = set(json.load(open('tests/i18n_ignore.json', encoding='utf-8')))
missing = sorted(k for k in found if k not in d and k not in ignore)
bad_slots = [k for k, v in d.items() if sorted(__import__('re').findall(r'\{\d+\}', k)) != sorted(__import__('re').findall(r'\{\d+\}', v))]
print(f'{len(found)} Thai texts found, {len(d)} in the dictionary')
ok = not missing and not bad_slots
if missing:
    print(f'FAIL {len(missing)} Thai texts have no English (add them to src/i18n_en.js):')
    for k in missing: print('   ', k, '<-', ', '.join(found[k])[:60])
if bad_slots:
    print('FAIL placeholders differ between Thai and English:', bad_slots[:10])
print('ALL PASS' if ok else 'SOME FAILED'); sys.exit(0 if ok else 1)
