"""Relay: changes made while OBS is already streaming in take effect at once (owner found on 2026-12-16 that a
switch turned on mid-live did nothing until the relay was restarted). Local only: PyAV plays OBS and the platforms.
- custom RTMP added + switched on mid-live -> streams within seconds, and the platform really gets the picture
- Twitch switched on but chat not connected -> waits; chat connects mid-live -> starts by itself
- key changed mid-live -> reconnects with the new key
- switch off mid-live -> only that destination stops
- row stop, then switch off and on again -> streams again
- OBS not streaming -> switching on starts nothing"""
import os, sys, time, socket, tempfile, json, subprocess
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT))
import relay_service as rs
results = []
def check(name, ok, detail=''):
    results.append(ok); print(('PASS ' if ok else 'FAIL ') + name + (f'  [{detail}]' if detail else ''), flush=True)
def free_port():
    s = socket.socket(); s.bind(('127.0.0.1', 0)); p = s.getsockname()[1]; s.close(); return p
HELPER = str(ROOT / 'tests' / '_relay_av_helper.py')
class Sink:
    def __init__(self, port):
        self.out = Path(tempfile.mkdtemp()) / 'sink.json'
        self.proc = subprocess.Popen([sys.executable, HELPER, 'sink', str(port), str(self.out)])
    def wait(self, t=20):
        try: self.proc.wait(t)
        except Exception: self.proc.kill()
        try: return json.loads(self.out.read_text())
        except Exception: return {}
def state(svc, tid):
    return next((t.get('state') for t in svc.public()['targets'] if t['id'] == tid), None)
def wait_for(fn, t=8):
    end = time.time() + t
    while time.time() < end:
        if fn(): return True
        time.sleep(0.2)
    return fn()

connected = {'twitch': False}
notices = []
svc = rs.RelayService(Path(tempfile.mkdtemp()) / 'relay.dat', lambda text, level, tid: notices.append((tid, text)),
                      lambda p: connected.get(p, False), lambda: {'enabled': False},
                      protect=lambda b: b, unprotect=lambda b: b, test_mode=True)
svc.set_enabled(True)
pa, pb = free_port(), free_port()
sa, sb = Sink(pa), Sink(pb)
time.sleep(1.0)
pub = subprocess.Popen([sys.executable, HELPER, 'publish', str(svc.ingest.port), '40'])
check('OBS streaming in, nothing set up yet', wait_for(lambda: svc.public()['obs_streaming_in']) and not svc.pushers)

t0 = time.time()
svc.save_settings({'customs': [{'id': 'c1', 'name': 'ทดสอบ', 'url': f'rtmp://127.0.0.1:{pa}/app', 'key': 'ka', 'enabled': True}]})
check('custom RTMP switched on mid-live goes live at once', wait_for(lambda: state(svc, 'custom:c1') == 'live'), f'{time.time() - t0:.1f}s')

svc.save_settings({'targets': {'twitch': {'enabled': True, 'key': 'kb', 'server': f'rtmp://127.0.0.1:{pb}/app'}}})
time.sleep(2.5)
check('Twitch on but chat not connected: waits', 'twitch' not in svc.pushers)
t0 = time.time(); connected['twitch'] = True
check('chat connects mid-live: Twitch starts by itself', wait_for(lambda: state(svc, 'twitch') == 'live'), f'{time.time() - t0:.1f}s')
time.sleep(4)

connected['twitch'] = False; time.sleep(2.5)
check('chat dropping does not cut a live stream', state(svc, 'twitch') == 'live')
connected['twitch'] = True

old = svc.pushers.get('custom:c1')
svc.save_settings({'customs': [{'id': 'c1', 'name': 'ทดสอบ', 'url': f'rtmp://127.0.0.1:{pa}/app', 'key': 'ka2', 'enabled': True}]})
newp = svc.pushers.get('custom:c1')
check('key changed mid-live: reconnects with the new key', newp is not None and newp is not old and newp.key == 'ka2')

svc.save_settings({'customs': [{'id': 'c1', 'name': 'ทดสอบ', 'url': f'rtmp://127.0.0.1:{pa}/app', 'enabled': False}]})
check('switch off mid-live stops only that one', 'custom:c1' not in svc.pushers and state(svc, 'twitch') == 'live')

svc.stop_target('twitch')
check('row stop works', 'twitch' not in svc.pushers)
svc.save_settings({'targets': {'twitch': {'enabled': True}}}); time.sleep(1.5)
check('after row stop, the switch alone does not restart it', 'twitch' not in svc.pushers)
svc.save_settings({'targets': {'twitch': {'enabled': False}}})
svc.save_settings({'targets': {'twitch': {'enabled': True}}})
check('switch off then on again: streams again', wait_for(lambda: 'twitch' in svc.pushers))

pub.wait(60)
check('OBS stopped: all destinations stop', wait_for(lambda: not svc.pushers, 10))
svc.save_settings({'customs': [{'id': 'c1', 'name': 'ทดสอบ', 'url': f'rtmp://127.0.0.1:{pa}/app', 'enabled': True}]}); time.sleep(2)
check('OBS not streaming: switching on starts nothing', not svc.pushers)

ra, rb = sa.wait(), sb.wait()
check('custom platform really received the picture', ra.get('decoded', 0) > 30 and ra.get('first_key') is True, ra)
check('Twitch platform really received the picture', rb.get('decoded', 0) > 30 and rb.get('first_key') is True, rb)
svc.shutdown()
print('ALL PASS' if all(results) else f'{results.count(False)} FAILED', flush=True); os._exit(0 if all(results) else 1)
