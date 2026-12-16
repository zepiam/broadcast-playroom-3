"""Relay end-to-end on this PC only (no internet, no OBS):
ffmpeg's RTMP client (PyAV) plays OBS and streams a test picture into BP3's ingest; BP3 pushes copies to two
local ffmpeg RTMP servers (PyAV listen mode) that decode what arrives. Also: a dead target must not hurt the
live ones, a target that comes back is reconnected, notices reach the chat callback, and stopping works."""
import os, sys, threading, time, socket, tempfile
from fractions import Fraction
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT))
import relay_service as rs

results = []
def check(name, ok, detail=''):
    results.append(ok); print(('PASS ' if ok else 'FAIL ') + name + (f'  [{detail}]' if detail else ''), flush=True)

def free_port():
    s = socket.socket(); s.bind(('127.0.0.1', 0)); p = s.getsockname()[1]; s.close(); return p

import subprocess, json
HELPER = str(ROOT / 'tests' / '_relay_av_helper.py')
class Sink:
    """A local 'platform' in its own process: ffmpeg RTMP server that decodes what it receives."""
    def __init__(self, port):
        self.out = Path(tempfile.mkdtemp()) / 'sink.json'
        self.proc = subprocess.Popen([sys.executable, HELPER, 'sink', str(port), str(self.out)])
    def wait(self, t=20):
        try: self.proc.wait(t)
        except Exception: self.proc.kill()
        try: return json.loads(self.out.read_text())
        except Exception: return {}

def start_publish(port, seconds):
    return subprocess.Popen([sys.executable, HELPER, 'publish', str(port), str(seconds)])

notices = []
connected = {'twitch': True, 'youtube': True, 'kick': False, 'tiktok': False, 'mylive': False, 'soop': False}
tmp = Path(tempfile.mkdtemp())
svc = rs.RelayService(tmp / 'relay.dat', lambda text, level, tid: notices.append((tid, level, text)), lambda p: connected.get(p, False),
                      lambda: {'enabled': False}, protect=lambda b: b, unprotect=lambda b: b, test_mode=True)
p1, p2, dead = free_port(), free_port(), free_port()
svc.save_settings({'targets': {
    'twitch': {'enabled': True, 'key': 'k1', 'server': f'rtmp://127.0.0.1:{p1}/app'},
    'youtube': {'enabled': True, 'key': 'k2', 'url': f'rtmp://127.0.0.1:{p2}/app'},
    'kick': {'enabled': True, 'key': 'k3', 'url': f'rtmp://127.0.0.1:{dead}/app'}},   # chat not connected: must be skipped
    'customs': [{'name': 'ปลายทางที่ปิดอยู่', 'url': f'rtmp://127.0.0.1:{dead}/app', 'key': 'k4', 'enabled': True}]})
pub = svc.public()
check('keys are not sent to the page', all('key' not in t for t in pub['targets']) and any(t['key_tail'] == 'k1' for t in pub['targets']))
check('kick skipped: chat not connected', next(t for t in pub['targets'] if t['id'] == 'kick')['skip'] == 'no_chat')
svc.set_enabled(True)
port = svc.ingest.port
check('ingest listens on 127.0.0.1 only', svc.ingest.sock.getsockname()[0] == '127.0.0.1')

s1, s2 = Sink(p1), Sink(p2)
time.sleep(1.0)
t0 = time.time()
pt = start_publish(port, 25)
time.sleep(6)
st = svc.public(); rows = {t['id']: t for t in st['targets']}
check('OBS input seen', st['obs_streaming_in'] and st['in_bitrate'] > 200000, f"in={st['in_bitrate']}")
check('twitch live', rows['twitch'].get('state') == 'live', rows['twitch'].get('state'))
check('youtube live', rows['youtube'].get('state') == 'live', rows['youtube'].get('state'))
check('dead custom target keeps retrying, others unaffected', rows[next(k for k in rows if k.startswith('custom:'))].get('state') in ('reconnecting', 'connecting'))
check('per-target bitrate measured', rows['twitch'].get('bitrate', 0) > 200000, str(rows['twitch'].get('bitrate')))
c = svc.compact()
check('compact status: 2 live, 1 failing -> warn', c['live'] == 2 and c['level'] == 'warn', str(c))
pt.wait(40)
r1, r2 = s1.wait(), s2.wait()
check('sink 1 decoded the picture', r1.get('decoded', 0) > 100 and r1.get('size') == [640, 360], str(r1))
check('sink 2 decoded the picture', r2.get('decoded', 0) > 100 and r2.get('size') == [640, 360], str(r2))
check('sink got audio too', r1.get('audio', 0) > 100 and r2.get('audio', 0) > 100)
check('stream starts on a keyframe', r1.get('first_key') is True and r2.get('first_key') is True and r1.get('keys', 0) >= 3)
time.sleep(1.5)
st = svc.public()
for e in list(svc._log): print('LOG', round(e['t']-t0,1), e['level'], e['text'], flush=True)
check('no false disconnect notices while live', not any(e['level']=='error' for e in svc._log))
check('OBS stop -> every pusher stopped', not svc.pushers and not st['obs_streaming_in'])
check('connect-failure notice posted for the dead target', any(n[1] == 'warn' and 'เชื่อมต่อไม่สำเร็จ' in n[2] for n in notices), str(notices[:3]))
check('notice not repeated within a minute', sum(1 for n in notices if 'เชื่อมต่อไม่สำเร็จ' in n[2]) == 1)

# reconnect: a sink that appears after the stream started is picked up
p3 = free_port()
svc.save_settings({'targets': {'youtube': {'enabled': False}, 'kick': {'enabled': False}}, 'customs': []})
svc.save_settings({'targets': {'twitch': {'server': f'rtmp://127.0.0.1:{p3}/app'}}})
notices.clear()
pt = start_publish(port, 14)
time.sleep(3)
s3 = Sink(p3)
time.sleep(8)
rows = {t['id']: t for t in svc.public()['targets']}
check('target that came up later is reconnected', rows['twitch'].get('state') == 'live', rows['twitch'].get('state'))
pt.wait(40); r3 = s3.wait()
check('late sink decoded the picture', r3.get('decoded', 0) > 30 and r3.get('first_key') is True, str(r3))
check('recovery notice posted', any(n[1] == 'ok' and 'เชื่อมต่อกลับมา' in n[2] for n in notices), str(notices))

# second publisher is refused while one is live
pt = start_publish(port, 6); time.sleep(2)
second = start_publish(port, 1)
try: rc = second.wait(20)
except Exception: second.kill(); rc = -9
check('a second publisher is refused', rc != 0, f'rc={rc}')
pt.wait(40)
svc.set_enabled(False)
check('relay off closes the port', svc.ingest is None)
print(f'\n{sum(results)}/{len(results)} passed', flush=True)
os._exit(0 if all(results) else 1)
