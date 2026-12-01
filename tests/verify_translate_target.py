"""Chat translation goes into the app language: Thai app -> Thai, English app -> English.
The translation service is faked (no network): we only check what is asked of it."""
import json, os, sys
from pathlib import Path
from unittest import mock
sys.dont_write_bytecode = True; sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT)); os.chdir(ROOT)
import launch_dev   # started from tests/: settings go to a temp folder
from translator import Translator
res = []
def check(name, ok, detail=''):
    res.append(bool(ok)); print(('PASS ' if ok else 'FAIL ') + name + (f'  [{detail}]' if detail else ''), flush=True)
calls = []
class FakeResp:
    def __init__(self, url): self.url = url
    def __enter__(self): return self
    def __exit__(self, *a): return False
    def read(self):
        tl = 'en' if 'tl=en' in self.url else 'th'
        src = 'th' if '%E0%B8' in self.url else 'ja'
        return json.dumps([[['TRANSLATED-' + tl, 'x']], None, src]).encode()
def fake_urlopen(req, timeout=5):
    url = req.full_url if hasattr(req, 'full_url') else str(req)
    calls.append(url); return FakeResp(url)
with mock.patch('urllib.request.urlopen', fake_urlopen):
    t = Translator()
    check('default target is Thai', t.target_lang == 'th')
    calls.clear(); out = t.translate('สวัสดีครับทุกคน')
    check('Thai app: Thai chat is not sent for translation', out[0] is None and not calls, str(out))
    calls.clear(); out = t.translate('こんにちは')
    check('Thai app: Japanese chat is translated into Thai', out[0] == 'TRANSLATED-th' and calls and 'tl=th' in calls[0], str(out))
    t2 = Translator(); t2.target_lang = 'en'
    calls.clear(); out = t2.translate('hello everyone, nice stream')
    check('English app: plain English chat is not sent for translation', out[0] is None and not calls, str(out))
    calls.clear(); out = t2.translate('สวัสดีครับทุกคน')
    check('English app: Thai chat is translated into English', out[0] == 'TRANSLATED-en' and calls and 'tl=en' in calls[0], str(out))
    calls.clear(); out = t2.translate('こんにちは')
    check('English app: Japanese chat is translated into English', out[0] == 'TRANSLATED-en' and 'tl=en' in calls[0], str(out))
# the app language switch moves the chat translator's target
tr = getattr(launch_dev.chat_bridge, 'translator', None)
if tr is None:
    check('chat translator present', False)
else:
    launch_dev._write_ui_lang('en'); check('switching the app to English: chat translates into English', tr.target_lang == 'en')
    launch_dev._write_ui_lang('th'); check('switching back to Thai: chat translates into Thai', tr.target_lang == 'th')
print('ALL PASS' if all(res) else 'SOME FAILED'); os._exit(0 if all(res) else 1)
