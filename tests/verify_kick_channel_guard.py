"""KICK must never show or join a channel other than the one asked for (owner 2026-12-16: men9ch showed an Arabic
stream with 18,403 viewers). Fake KICK answers: a wrong answer then the right one, always wrong, underscore names,
title and viewer refresh given another channel. Plus one real lookup of men9ch."""
import sys, os, json
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT)); os.chdir(ROOT)
import chat_kick, chat_bridge
import requests
results = []
def check(name, ok, info=''):
    results.append(bool(ok)); print(('PASS ' if ok else 'FAIL ') + name + (f'  [{info}]' if info != '' else ''), flush=True)

def chan(slug, username, room, live=None):
    return {'slug': slug, 'id': room + 1, 'user_id': room + 2, 'user': {'username': username, 'bio': ''}, 'chatroom': {'id': room},
            'livestream': live}
OTHER = chan('arab-big', 'ArabBig', 999, {'session_title': 'الخراطيم قبل السفر', 'viewer_count': 18403})
MINE = chan('men9ch', 'MeN9CH', 63587070, None)
class R:
    def __init__(self, d, code=200): self.d, self.status_code, self.text = d, code, json.dumps(d)
    def json(self): return self.d
calls = []
def fake(seq):
    it = iter(seq)
    def get(url, headers=None, params=None, timeout=None):
        calls.append((url, dict(headers or {}), params)); return R(next(it))
    return get
real_get = requests.get
chat_kick.time.sleep = lambda s: None

calls.clear(); requests.get = fake([OTHER, MINE])
info = chat_kick._resolve_channel('men9ch')
check('wrong answer then right: joins men9ch room, not the other', info['chatroom_id'] == 63587070, info)
check('second try asks past the cache', len(calls) == 2 and calls[1][2] and 'no-cache' in calls[1][1].get('Cache-Control', ''), calls[1][1:])

calls.clear(); requests.get = fake([OTHER, OTHER, OTHER])
try: chat_kick._resolve_channel('men9ch'); err = ''
except RuntimeError as e: err = str(e)
check('always wrong: refuses with a clear message', 'ช่องอื่น' in err and 'men9ch' in err and len(calls) == 3, err)

errors = []; requests.get = fake([OTHER, OTHER, OTHER])
c = chat_kick.KickChat(on_message=lambda m: None, on_status=lambda s: None, on_error=errors.append, on_viewer_count=lambda p, n: None)
ok = c.connect('men9ch')
check('client does not connect to the other channel', ok is False and c._chatroom_id is None and errors and 'ช่องอื่น' in errors[-1], errors)

requests.get = fake([chan('men-9ch', 'Men_9ch', 5, None)])
check('underscore name matches its dash slug', chat_kick._resolve_channel('Men_9ch')['chatroom_id'] == 5)
requests.get = fake([MINE])
check('case does not matter', chat_kick._resolve_channel('MEN9CH')['chatroom_id'] == 63587070)

counts = []; requests.get = fake([OTHER, OTHER, OTHER])
c = chat_kick.KickChat(on_message=lambda m: None, on_status=lambda s: None, on_error=lambda e: None, on_viewer_count=lambda p, n: counts.append(n))
c._slug = 'men9ch'; c._last_viewer_poll = 0; c._poll_viewer_count()
check('viewer refresh ignores another channel (no 18,403)', counts == [], counts)

import urllib.request, io
class U:
    def __init__(self, d): self.b = json.dumps(d).encode()
    def read(self): return self.b
    def __enter__(self): return self
    def __exit__(self, *a): return False
real_open = urllib.request.urlopen
urllib.request.urlopen = lambda req, timeout=None, context=None: U(OTHER)
check('title ignores another channel', chat_bridge.fetch_stream_title('kick', 'men9ch') == '')
urllib.request.urlopen = lambda req, timeout=None, context=None: U(chan('men9ch', 'MeN9CH', 1, {'session_title': 'ไลฟ์ของเรา', 'viewer_count': 3}))
check('title of the right channel still shows', chat_bridge.fetch_stream_title('kick', 'kick.com/men9ch') == 'ไลฟ์ของเรา')
urllib.request.urlopen = real_open

requests.get = real_get
try:
    info = chat_kick._resolve_channel('men9ch')
    check('real KICK: men9ch resolves to MeN9CH', info['chatroom_id'] == 63587070 and info['username'].lower() == 'men9ch', info)
except RuntimeError as e:
    check('real KICK: men9ch resolves to MeN9CH', False, str(e))
print('ALL PASS' if all(results) else f'{results.count(False)} FAILED', flush=True); os._exit(0 if all(results) else 1)
