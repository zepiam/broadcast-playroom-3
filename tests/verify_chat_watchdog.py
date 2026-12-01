"""Real-network check of the silent-connection watchdog (Twitch + Kick), with shortened thresholds.
  1. quiet but healthy room: no false reconnect (our ping gets answered)
  2. connection that goes silent while chat is flowing (recv never returns data, sends go nowhere):
     detected, reconnected, chat flows again
Usage: python tests/verify_chat_watchdog.py [<live_twitch> <quiet_twitch> <live_kick> <quiet_kick>]  (none given: picks live/offline channels itself)"""
import os, socket, sys, tempfile, time
from pathlib import Path
sys.dont_write_bytecode = True; sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT)); os.chdir(ROOT)
import launch_dev, chat_twitch, chat_kick
tmp = tempfile.mkdtemp()
launch_dev._get_user_roster_paths = lambda _p=Path(tmp) / 'user_roster.json': [_p]
launch_dev._save_user_roster = lambda data: None
def _pick():
    """No channels given: find a live and an offline one on each platform right now."""
    import urllib.request
    tw = ['summit1g', 'xqc', 'lirik', 'hasanabi', 'zackrawrr', 'jynxzi', 'tarik', 'sodapoppin', 'loltyler1', 'pestily', 'kaicenat', 'shroud', 'cohhcarnage', 'moonmoon']
    kk = ['xqc', 'adinross', 'trainwreckstv', 'roshtein', 'westcol', 'amouranth', 'destiny', 'n3on', 'iceposeidon', 'classybeef']
    live_t = quiet_t = live_k = quiet_k = None
    for ch in tw:
        try: up = urllib.request.urlopen(urllib.request.Request('https://decapi.me/twitch/uptime/' + ch, headers={'User-Agent': 'Mozilla/5.0'}), timeout=8).read().decode()
        except Exception: continue
        if 'offline' in up.lower(): quiet_t = quiet_t or ch
        else: live_t = live_t or ch
        if live_t and quiet_t: break
    for slug in kk:
        try: info = chat_kick._resolve_channel(slug) or {}
        except Exception: continue
        if info.get('is_live'): live_k = live_k or slug
        else: quiet_k = quiet_k or slug
        if live_k and quiet_k: break
    return live_t, quiet_t, live_k, quiet_k
LIVE_T, QUIET_T, LIVE_K, QUIET_K = sys.argv[1:5] if len(sys.argv) >= 5 else _pick()
print('channels:', LIVE_T, QUIET_T, LIVE_K, QUIET_K, flush=True)
if not all((LIVE_T, QUIET_T, LIVE_K, QUIET_K)):
    print('FAIL could not find a live and an offline channel on Twitch and Kick right now'); os._exit(1)
NEW = hasattr(chat_twitch.TwitchChat, 'IDLE_PING_AFTER')
chat_twitch.TwitchChat.IDLE_PING_AFTER, chat_twitch.TwitchChat.IDLE_DEAD_AFTER = 10.0, 20.0
chat_kick.KickChat.IDLE_PING_AFTER, chat_kick.KickChat.IDLE_DEAD_AFTER = 10.0, 20.0
cb = launch_dev.chat_bridge
try: cb.set_translate_mode('off')
except Exception: pass
res = []
def check(name, ok, detail=''):
    res.append(bool(ok)); print(('PASS ' if ok else 'FAIL ') + name + (f'  [{detail}]' if detail else ''), flush=True)
def last_id():
    m = cb.get_messages(0); return m[-1]['id'] if m else 0
def count_since(i, plat):
    return sum(1 for m in cb.get_messages(i) if (m.get('platform_key') or '').lower() == plat)
def status(plat):
    return (cb.get_status().get(plat) or {})
print('watchdog code present:', NEW, flush=True)

class Silent:
    """Socket/ws stand-in for a connection that died without a close: nothing ever arrives, sends vanish."""
    def __init__(self, real, kind): self.real, self.kind = real, kind
    def recv(self, *a):
        time.sleep(1.0)
        if self.kind == 'twitch': raise socket.timeout('timed out')
        raise Exception('timed out')
    def sendall(self, *a): return None
    def send(self, *a): return None
    def settimeout(self, *a): return None
    def close(self):
        try: self.real.close()
        except Exception: pass
    def __getattr__(self, n): return getattr(self.real, n)

for plat, live, quiet in (('twitch', LIVE_T, QUIET_T), ('kick', LIVE_K, QUIET_K)):
    # 1) quiet healthy room
    r = cb.connect(plat, quiet); time.sleep(8)
    st0 = status(plat); client = cb._clients.get(plat)
    print(f'{plat} quiet connect:', r.get('success'), st0.get('status', '')[:60], flush=True)
    sock0 = (client._sock if plat == 'twitch' else client._ws) if client else None
    time.sleep(60)
    client = cb._clients.get(plat); sock1 = (client._sock if plat == 'twitch' else client._ws) if client else None
    check(f'{plat}: quiet healthy room ({quiet}) kept the same connection for 60 s (no false reconnect)',
          status(plat).get('connected') and sock0 is not None and sock0 is sock1, status(plat).get('status', '')[:60])
    cb.disconnect(plat); time.sleep(3)
    # 2) live room goes silent
    r = cb.connect(plat, live); time.sleep(15)
    i0 = last_id(); time.sleep(15); n_before = count_since(i0, plat)
    check(f'{plat}: live room ({live}) chat flowing before the drop', n_before > 0, f'{n_before} msgs in 15 s')
    client = cb._clients.get(plat)
    if plat == 'twitch': client._sock = Silent(client._sock, 'twitch')
    else:   # the read loop holds its own `ws` reference: patch that object's methods
        real = client._ws; real.recv = Silent(real, 'kick').recv; real.send = lambda *a: None
    t_drop = time.time(); time.sleep(6); i1 = last_id()   # let a read already in flight finish first
    recovered_at = None
    while time.time() - t_drop < 120:
        time.sleep(2)
        if count_since(i1, plat) > 0:   # nothing can arrive on the dead connection: any new message = reconnected
            recovered_at = time.time() - t_drop; break
    n_after = count_since(i1, plat)
    check(f'{plat}: silent connection detected and chat flows again', recovered_at is not None,
          f'recovered after {round(recovered_at) if recovered_at else None} s, {n_after} msgs, status: {status(plat).get("status", "")[:50]}')
    cb.disconnect(plat); time.sleep(3)
print('ALL PASS' if all(res) else 'SOME FAILED'); os._exit(0 if all(res) else 1)
