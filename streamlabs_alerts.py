"""Streamlabs -> our own alerts, used only for what our chat readers cannot see: follows (Twitch / Kick) and YouTube subscribers.

Read-only. Streamlabs Socket API (socket.io v2 / Engine.IO 3) at wss://sockets.streamlabs.com with the user's
"Socket API Token". Events look like {"type": "follow", "for": "twitch_account", "message": [{"name": ..., "_id": ...}]}.
Each follow is published as EVENT_ALERT {platform, event: 'follow'}; the main window saves it to User Manager.
The token is stored with Windows DPAPI. Written on websocket-client (already used by the Kick reader).
"""
import json
import os
import tempfile
import threading
import time
from pathlib import Path
from urllib.parse import quote

SOCKET_URL = 'wss://sockets.streamlabs.com/socket.io/?EIO=3&transport=websocket&token={token}'
FOR_PLATFORM = {'twitch_account': 'twitch', 'youtube_account': 'youtube', 'kick_account': 'kick'}


def _platform_of(target):
    t = str(target or '').lower()
    if t in FOR_PLATFORM:
        return FOR_PLATFORM[t]
    for key in ('twitch', 'youtube', 'kick'):
        if key in t:
            return key
    return ''


def _open_socket(url):
    import websocket
    ws = websocket.WebSocket()
    ws.settimeout(10)
    ws.connect(url)
    return ws


class StreamlabsAlerts:
    def __init__(self, path, publish, protect=None, unprotect=None, socket_factory=_open_socket, oauth=None):
        self.path = Path(path); self.publish = publish; self.socket_factory = socket_factory
        self.lock = threading.RLock(); self.stopped = threading.Event(); self.thread = None; self.ws = None
        self.token = ''; self.state = 'disabled'; self.error = ''; self.generation = 0; self.last_event = 0
        self.seen = set(); self.seen_order = []; self.oauth = oauth; self.login_busy = False
        if protect is None or unprotect is None:
            try:
                import win32crypt
                protect = lambda data: win32crypt.CryptProtectData(data, 'Broadcast Playroom Streamlabs', None, None, None, 0)
                unprotect = lambda data: win32crypt.CryptUnprotectData(data, None, None, None, 0)[1]
            except Exception:
                protect = unprotect = None
        self.protect = protect; self.unprotect = unprotect
        try:
            if self.path.exists() and self.unprotect:
                value = json.loads(self.unprotect(self.path.read_bytes()).decode('utf-8'))
                self.token = str(value.get('token') or '')
                if self.token:
                    self.state = 'waiting'
        except Exception:
            self.state = 'error'; self.error = 'อ่านการตั้งค่า Streamlabs ไม่ได้'

    def public(self):
        with self.lock:
            return {'connected': bool(self.token), 'state': 'authorizing' if self.login_busy else self.state, 'error': self.error,
                    'last_event': self.last_event, 'can_store': bool(self.protect), 'login_available': self._login_available()}

    # ---- login on streamlabs.com (opens the browser, comes back to the app) ----
    def _oauth(self):
        if self.oauth is None:
            import streamlabs_oauth
            self.oauth = streamlabs_oauth
        return self.oauth

    def _login_available(self):
        try:
            return bool(self._oauth().available())
        except Exception:
            return False

    def start_login(self):
        if not self._login_available():
            raise ValueError('ยังไม่ได้ตั้งค่าแอป Streamlabs ของโปรแกรม ใช้วิธีวาง Socket API Token แทน')
        with self.lock:
            if self.login_busy:
                raise ValueError('กำลังรอเข้าสู่ระบบ Streamlabs อยู่')
            self.login_busy = True; self.error = ''
        def work():
            try:
                self.connect(self._oauth().login())
            except Exception as e:
                with self.lock:
                    self.error = str(e)[:200] or 'เข้าสู่ระบบ Streamlabs ไม่สำเร็จ'
                    if not self.token: self.state = 'disabled'
            finally:
                with self.lock:
                    self.login_busy = False
        threading.Thread(target=work, name='Streamlabs-login', daemon=True).start()
        return self.public()

    # ---- connect / disconnect ----
    def connect(self, token):
        token = str(token or '').strip()
        if not token or len(token) > 4096 or any(c.isspace() for c in token):
            raise ValueError('ใส่ Socket API Token ของ Streamlabs')
        if not self.protect:
            raise ValueError('เครื่องนี้เก็บ token แบบเข้ารหัสไม่ได้')
        self._check(token)                          # raises when Streamlabs refuses the token
        self._store({'token': token})
        with self.lock:
            self.token = token; self.state = 'waiting'; self.error = ''; self.generation += 1
        self._close_ws()
        self.start()
        return self.public()

    def disconnect(self):
        with self.lock:
            self.token = ''; self.state = 'disabled'; self.error = ''; self.generation += 1
        self._close_ws()
        try:
            if self.path.exists():
                self.path.unlink()
        except OSError:
            pass
        return self.public()

    def start(self):
        with self.lock:
            if self.thread and self.thread.is_alive():
                return
            self.stopped.clear()
            self.thread = threading.Thread(target=self._run, name='Streamlabs-alerts', daemon=True); self.thread.start()

    def stop(self):
        self.stopped.set(); self._close_ws()

    # ---- internals ----
    def _store(self, value):
        blob = self.protect(json.dumps(value).encode('utf-8'))
        self.path.parent.mkdir(parents=True, exist_ok=True); temp = None
        try:
            with tempfile.NamedTemporaryFile(dir=self.path.parent, delete=False) as f:
                temp = f.name; f.write(blob)
            os.replace(temp, self.path); temp = None
        finally:
            if temp and os.path.exists(temp):
                os.unlink(temp)

    def _close_ws(self):
        ws, self.ws = self.ws, None
        if ws:
            try: ws.close()
            except Exception: pass

    def _handshake(self, ws):
        """Engine.IO open packet, then socket.io connect ('40'); an error packet ('44') means a refused token."""
        opened = ws.recv()
        if not str(opened).startswith('0'):
            raise RuntimeError('Streamlabs ไม่ตอบรับการเชื่อมต่อ')
        try:
            interval = json.loads(str(opened)[1:]).get('pingInterval', 25000) / 1000
        except ValueError:
            interval = 25
        deadline = time.time() + 8
        while time.time() < deadline:
            pkt = str(ws.recv())
            if pkt.startswith('40'):
                return interval
            if pkt.startswith('44'):
                raise PermissionError('Streamlabs ไม่ยอมรับ token นี้')
            if pkt == '' or pkt.startswith('41'):
                raise PermissionError('Streamlabs ไม่ยอมรับ token นี้')
        raise RuntimeError('Streamlabs ไม่ตอบรับการเชื่อมต่อ')

    def _check(self, token):
        try:
            ws = self.socket_factory(SOCKET_URL.format(token=quote(token, safe='')))
        except Exception as e:
            raise RuntimeError(f'เชื่อมต่อ Streamlabs ไม่ได้: {e}'[:200])
        try:
            self._handshake(ws)
            # Streamlabs drops a bad token right after connecting: wait briefly for that
            ws.settimeout(2.5)
            try:
                pkt = str(ws.recv())
                if pkt == '' or pkt.startswith('44') or pkt.startswith('41'):
                    raise PermissionError('Streamlabs ไม่ยอมรับ token นี้')
            except PermissionError:
                raise
            except Exception:
                pass                                  # quiet = accepted
        finally:
            try: ws.close()
            except Exception: pass

    def _remember(self, ident):
        self.seen.add(ident); self.seen_order.append(ident)
        while len(self.seen_order) > 500:
            self.seen.discard(self.seen_order.pop(0))

    def handle_packet(self, pkt):
        """Turn one socket.io '42["event",{...}]' packet into follow alerts. Returns the payloads published."""
        if not pkt.startswith('42'):
            return []
        try:
            name, data = json.loads(pkt[2:])[:2]
        except (ValueError, TypeError):
            return []
        if name != 'event' or not isinstance(data, dict) or data.get('type') != 'follow':
            return []
        platform = _platform_of(data.get('for'))
        if not platform:
            return []
        out = []
        items = data.get('message') if isinstance(data.get('message'), list) else [data.get('message')]
        for m in items:
            if not isinstance(m, dict):
                continue
            who = str(m.get('name') or m.get('display_name') or m.get('from') or '').strip()
            if not who:
                continue
            ident = str(m.get('_id') or m.get('id') or data.get('event_id') or f'{platform}:{who}:{int(time.time())}')
            is_test = bool(m.get('isTest') or m.get('isPreview'))
            if is_test:
                ident += ':test:' + str(time.time())          # Streamlabs test buttons reuse ids: let each press show
            with self.lock:
                if ident in self.seen:
                    continue
                self._remember(ident); self.last_event = time.time()
            payload = {'id': 'streamlabs:' + ident, 'event': 'follow', 'platform': platform, 'username': who[:80], 'source': 'streamlabs'}
            if is_test:
                payload['test'] = True                        # shown on screen, never saved to User Manager
            try:
                self.publish({'event': 'EVENT_ALERT', 'id': 'streamlabs:' + ident, 'client': 'streamlabs', 'payload': payload})
            except Exception:
                pass
            out.append(payload)
        return out

    def _run(self):
        backoff = 2
        while not self.stopped.is_set():
            with self.lock:
                token, gen = self.token, self.generation
            if not token:
                self.stopped.wait(2); continue
            try:
                ws = self.socket_factory(SOCKET_URL.format(token=quote(token, safe='')))
                self.ws = ws
                interval = self._handshake(ws)
                with self.lock:
                    if gen == self.generation: self.state = 'connected'; self.error = ''
                backoff = 2
                ws.settimeout(1)
                next_ping = time.time() + interval
                while not self.stopped.is_set() and gen == self.generation:
                    if time.time() >= next_ping:
                        ws.send('2'); next_ping = time.time() + interval
                    try:
                        pkt = str(ws.recv())
                    except Exception as e:
                        if 'timed out' in str(e).lower() or type(e).__name__ in ('WebSocketTimeoutException', 'timeout', 'TimeoutError'):
                            continue
                        raise
                    if pkt == '':
                        raise RuntimeError('Streamlabs ปิดการเชื่อมต่อ')
                    if pkt.startswith('44'):
                        raise PermissionError('Streamlabs ไม่ยอมรับ token นี้')
                    self.handle_packet(pkt)
            except PermissionError as e:
                with self.lock:
                    if gen == self.generation: self.state = 'error'; self.error = str(e)
            except Exception as e:
                with self.lock:
                    if gen == self.generation and self.token: self.state = 'waiting'; self.error = str(e)[:200]
            finally:
                self._close_ws()
            self.stopped.wait(backoff); backoff = min(60, backoff * 2)
