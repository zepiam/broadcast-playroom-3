"""Waveform widget backend: live audio levels of OBS sources, read over the OBS link the app already has.

OBS (obs-websocket 5) sends every audio source's level about 20 times a second when asked for the
InputVolumeMeters event. That is a level only (how loud each channel is), not the sound itself, so the widget's
bar shapes are drawn by the page and only their height follows the real level.

Cost: nothing runs while no page shows a Waveform widget. The OBS event link opens when the first page listens and
closes about 10 s after the last one leaves. If OBS is closed or restarts it retries forever, never hanging the app.
The stream endpoint refuses other websites, like the Input Display stream.
"""
import json
import math
import queue
import select
import socket
import threading
import time

FLOOR_DB = -100.0
LINGER_S = 10.0          # keep the OBS link open this long after the last page leaves
SEND_EVERY = 0.05        # push to pages at most 20 times a second


def mul_to_db(v):
    try:
        v = float(v)
    except (TypeError, ValueError):
        return FLOOR_DB
    return max(FLOOR_DB, 20.0 * math.log10(v)) if v > 0 else FLOOR_DB


def levels_of(channels):
    """inputLevelsMul for one source: [[magnitude, peak, inputPeak], ...] per channel -> (peak dB, magnitude dB)."""
    peak, mag = FLOOR_DB, FLOOR_DB
    for ch in channels or []:
        if not isinstance(ch, (list, tuple)) or len(ch) < 2:
            continue
        mag = max(mag, mul_to_db(ch[0]))
        peak = max(peak, mul_to_db(ch[1]))
    return round(peak, 1), round(mag, 1)


class _Listener:
    def __init__(self, names):
        self.names = set(names)      # '*' = every source (the widget then uses the loudest)
        self.q = queue.Queue(maxsize=40)
        self.last = None


class ObsAudio:
    def __init__(self, get_config):
        """get_config() -> {'enabled','host','port','password'} (the app's saved OBS link)."""
        self.get_config = get_config
        self.lock = threading.Lock()
        self.listeners = set()
        self.levels = {}             # source name -> (peak dB, magnitude dB, monotonic time)
        self.names = []              # sources seen in the meters, in OBS order
        self.state = 'off'           # off | waiting | connected
        self.client = None
        self.client_cfg = None
        self.thread = None
        self.last_leave = 0.0
        self.wake = threading.Event()

    # ---- levels from OBS (also used by tests) ----
    def on_levels(self, inputs):
        now = time.monotonic()
        names = []
        with self.lock:
            for it in inputs or []:
                if not isinstance(it, dict):
                    continue
                name = str(it.get('inputName') or '')
                if not name:
                    continue
                p, m = levels_of(it.get('inputLevelsMul'))
                self.levels[name] = (p, m, now)
                names.append(name)
            if names and names != self.names:
                self.names = names
        self.wake.set()

    # ---- listeners ----
    def subscribe(self, names):
        lst = _Listener(names)
        with self.lock:
            self.listeners.add(lst)
        self._ensure_thread()
        self.wake.set()
        return lst

    def unsubscribe(self, lst):
        with self.lock:
            self.listeners.discard(lst)
            if not self.listeners:
                self.last_leave = time.monotonic()

    def _ensure_thread(self):
        with self.lock:
            if self.thread and self.thread.is_alive():
                return
            self.thread = threading.Thread(target=self._run, name='OBS-audio', daemon=True)
            self.thread.start()

    def _frame(self, lst, now):
        lv = {}
        with self.lock:
            items = list(self.levels.items())
        for name, (p, m, t) in items:
            if '*' not in lst.names and name not in lst.names:
                continue
            if now - t > 1.0:            # OBS stopped sending this source (removed, muted output): silence
                p, m = FLOOR_DB, FLOOR_DB
            lv[name] = [p, m]
        return {'ok': self.state == 'connected', 'st': self.state, 'lv': lv}

    def _run(self):
        backoff = 2.0
        next_try = 0.0
        last_send = 0.0
        while True:
            now = time.monotonic()
            with self.lock:
                busy = bool(self.listeners)
                idle_for = now - self.last_leave if not busy else 0.0
            if not busy and idle_for > LINGER_S:
                self._close()
                with self.lock:
                    if not self.listeners:
                        self.thread = None
                        self.state = 'off'
                        return
            cfg = self._config()
            if self.client is not None and (cfg != self.client_cfg or not self._alive()):
                self._close()
                next_try = now + backoff
            if self.client is None:
                if not cfg or not cfg['enabled']:
                    self.state = 'off'
                elif now >= next_try:
                    if self._open(cfg):
                        backoff = 2.0
                    else:
                        next_try = now + backoff
                        backoff = min(backoff * 2, 15.0)
            if now - last_send >= SEND_EVERY:
                last_send = now
                with self.lock:
                    lsts = list(self.listeners)
                for lst in lsts:
                    f = self._frame(lst, now)
                    key = json.dumps(f, separators=(',', ':'))
                    if key == lst.last:           # nothing changed (silence): send nothing
                        continue
                    lst.last = key
                    try:
                        lst.q.put_nowait(key)
                    except queue.Full:
                        pass
            self.wake.wait(SEND_EVERY)
            self.wake.clear()

    def _config(self):
        try:
            c = dict(self.get_config() or {})
            return {'enabled': bool(c.get('enabled')), 'host': str(c.get('host') or ''), 'port': int(c.get('port') or 0), 'password': str(c.get('password') or '')}
        except Exception:
            return None

    def _alive(self):
        try:
            return self.client.worker.is_alive()
        except Exception:
            return False

    def _open(self, cfg):
        self.state = 'waiting'
        try:
            import obsws_python as obs
            from obsws_python.subs import Subs
            client = obs.EventClient(host=cfg['host'], port=cfg['port'], password=cfg['password'], timeout=3, subs=Subs.INPUTVOLUMEMETERS)
        except Exception:
            return False
        def on_input_volume_meters(data):
            try:
                self.on_levels(getattr(data, 'inputs', None) or [])
            except Exception:
                pass
        client.callback.register(on_input_volume_meters)
        self.client, self.client_cfg, self.state = client, cfg, 'connected'
        return True

    def _close(self):
        c, self.client, self.client_cfg = self.client, None, None
        if c is not None:
            try:
                c.base_client.ws.close()
            except Exception:
                pass
        if self.state == 'connected':
            self.state = 'waiting'

    # ---- source list for the settings panel ----
    def sources(self, wait=2.0):
        """Audio sources OBS has: OBS's own meters report every source with sound, in mixer order. If no page is
        listening yet, listen for a moment to hear them (only when the OBS link is on)."""
        cfg = self._config()
        on = bool(cfg and cfg['enabled'])
        with self.lock:
            seen = list(self.names)
        if on and not seen:
            lst = self.subscribe(['*'])
            try:
                end = time.monotonic() + wait
                while time.monotonic() < end:
                    with self.lock:
                        seen = list(self.names)
                    if seen:
                        break
                    time.sleep(0.1)
            finally:
                self.unsubscribe(lst)
        return {'enabled': on, 'state': self.state, 'sources': seen}


audio = None


def sse_handler(handler, query):
    """GET /api/obs/audio/stream?src=Mic,Desktop%20Audio  (src=* for every source): server-sent level frames."""
    import urllib.parse
    origin = handler.headers.get('Origin', '')
    site = handler.headers.get('Sec-Fetch-Site', '')
    if origin:
        o = urllib.parse.urlparse(origin)
        if o.scheme != 'http' or o.hostname not in ('localhost', '127.0.0.1') or o.port != handler.server.server_port:
            handler.send_response(403); handler.end_headers(); return
    if site and site not in ('same-origin', 'none'):
        handler.send_response(403); handler.end_headers(); return
    q = urllib.parse.parse_qs(query or '')
    names = [n for n in (q.get('src', [''])[0]).split('\n') if n][:40]
    handler.send_response(200)
    handler.send_header('Content-Type', 'text/event-stream')
    handler.send_header('Cache-Control', 'no-store')
    handler.end_headers()
    lst = audio.subscribe(names)
    try:
        handler.connection.settimeout(5)
        last_ping = time.time()
        while True:
            try:
                d = lst.q.get(timeout=1.0)
                handler.wfile.write(b'data: ' + d.encode('utf-8') + b'\n\n'); handler.wfile.flush()
            except queue.Empty:
                try:
                    r, _, _ = select.select([handler.connection], [], [], 0)
                    if r and not handler.connection.recv(1, socket.MSG_PEEK):
                        break
                except (OSError, ValueError):
                    break
                if time.time() - last_ping > 10:
                    handler.wfile.write(b': ping\n\n'); handler.wfile.flush(); last_ping = time.time()
    except Exception:
        pass
    finally:
        audio.unsubscribe(lst)
