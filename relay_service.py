"""Multistream relay manager: saved targets (keys DPAPI-protected), the local ingest, one pusher per target,
stats for the UI, and short problem notices for the in-app chat. OBS is pointed at the ingest through the
app's saved obs-websocket link, and pointed back when the relay is turned off."""
import json, os, tempfile, threading, time, collections, urllib.request
from pathlib import Path
from rtmp_relay import Ingest, Pusher, split_rtmp_url, amf_decode_all

DEFAULT_PORT = 1935
# Platforms with a fixed server: the user only pastes the key.
FIXED = {
    'youtube': {'label': 'YouTube', 'servers': [('rtmp://a.rtmp.youtube.com/live2', 'YouTube หลัก'), ('rtmp://b.rtmp.youtube.com/live2?backup=1', 'YouTube สำรอง')],
                'key_link': 'https://studio.youtube.com/channel/UC/livestreaming/stream'},
    'mylive':  {'label': 'MyLive', 'servers': [('rtmp://stream.mylive.in.th/live', 'MyLive')], 'key_link': 'https://mylive.in.th/cp/streamkey'},
    'kick':    {'label': 'KICK', 'servers': [('rtmps://fa723fc1b171.global-contribute.live-video.net', 'KICK'),
                                             ('rtmps://fa723fc1b171.global-contribute.live-video.net:443/app', 'KICK /app')],
                'key_link': 'https://dashboard.kick.com/channel/stream'},
}
# Platforms where the user pastes both URL and key.
PASTE = {
    'tiktok': {'label': 'TikTok', 'key_link': 'https://livecenter.tiktok.com/producer'},
    'soop':   {'label': 'SOOP', 'key_link': 'https://dashboard.sooplive.co.kr/'},
}
TWITCH_KEY_LINK = 'https://dashboard.twitch.tv/settings/stream'
# Twitch's own list (ingest.twitch.tv/ingests, 2026-12-16); refreshed from the web, this is the offline fallback.
TWITCH_FALLBACK = [
    ('rtmp://ingest.global-contribute.live-video.net/app', 'อัตโนมัติ'),
    ('rtmp://aps10.contribute.live-video.net/app', 'Asia Pacific (Singapore)'),
    ('rtmp://apn10.contribute.live-video.net/app', 'Asia Pacific (Tokyo)'),
    ('rtmp://apn20.contribute.live-video.net/app', 'Asia Pacific (Seoul)'),
    ('rtmp://aps30.contribute.live-video.net/app', 'Asia Pacific (Mumbai)'),
    ('rtmp://aps20.contribute.live-video.net/app', 'Asia Pacific (Sydney)'),
    ('rtmp://usw20.contribute.live-video.net/app', 'US West (Oregon)'),
    ('rtmp://euc10.contribute.live-video.net/app', 'Europe (Frankfurt)'),
]
CHAT_PLATFORMS = ('twitch', 'youtube', 'kick', 'tiktok', 'mylive', 'soop')
MAX_CUSTOM = 8
RESUME_SECONDS = 60        # OBS back within this after a lost line = the same stream
NOTICE_GAP = 60          # the same problem on the same target is posted at most once a minute
DROP_ALERT = 0.05        # more than 5% of frames dropped in 30 s


def _valid_url(url):
    try: split_rtmp_url(url, 'x'); return True
    except Exception: return False


MAX_DELAY = 300                      # seconds a destination may run behind OBS

def _delay(v, old=0):
    try: return max(1, min(MAX_DELAY, int(float(v))))
    except Exception: return old

def _span(sec): return f'{int(sec) // 60}:{int(sec) % 60:02d}'

class RelayService:
    def __init__(self, path, notify, chat_connected, obs_config, protect=None, unprotect=None, test_mode=False, chat_waiting=None):
        # chat_connected: the platform's chat counts as on (YouTube / MyLive also while waiting for the live room to open)
        # chat_waiting: on, but still waiting for the room (shown as its own label)
        self.path = Path(path); self.notify = notify; self.chat_connected = chat_connected; self.obs_config = obs_config
        self.chat_waiting = chat_waiting or (lambda p: False)
        self.test_mode = test_mode
        if protect is None or unprotect is None:
            import win32crypt
            protect = lambda d: win32crypt.CryptProtectData(d, 'Broadcast Playroom Relay', None, None, None, 0)
            unprotect = lambda d: win32crypt.CryptUnprotectData(d, None, None, None, 0)[1]
        self.protect, self.unprotect = protect, unprotect
        self.lock = threading.RLock()
        self.cfg = {'enabled': False, 'port': DEFAULT_PORT, 'targets': {}, 'customs': [], 'obs_backup': None, 'bitrate_kbps': 0, 'hold': False}
        self._load()
        self.ingest = None; self.pushers = {}; self.draining = {}   # draining: OBS stopped, the delayed end is still being sent
        self.live_since = 0; self.error = ''
        # hold: OBS starting sends nothing until the user presses send. Fixed when OBS starts, so the switch never cuts or starts a live one
        self._holding = False; self._go = set(); self.out_since = 0; self._dropped_at = 0
        self.headers_lock = threading.Lock(); self._meta = None; self._vseq = None; self._aseq = None
        self._in_samples = collections.deque(maxlen=4); self._history = collections.defaultdict(lambda: collections.deque(maxlen=120))
        self._notice_at = {}; self._log = collections.deque(maxlen=200); self._stopped_here = set()
        self._twitch_servers = None; self._twitch_at = 0
        self._stats_thread = None; self._stats_stop = threading.Event()
        if self.cfg['enabled']:
            try: self._start_ingest()
            except Exception as e: self.error = str(e)

    # ------------------------------------------------------------ storage
    def _load(self):
        try:
            if self.path.exists():
                v = json.loads(self.unprotect(self.path.read_bytes()).decode('utf-8'))
                if isinstance(v, dict): self.cfg.update(v)
        except Exception:
            pass

    def _save(self):
        blob = self.protect(json.dumps(self.cfg, ensure_ascii=False).encode('utf-8'))
        self.path.parent.mkdir(parents=True, exist_ok=True); tmp = None
        try:
            with tempfile.NamedTemporaryFile(dir=self.path.parent, delete=False) as f: tmp = f.name; f.write(blob)
            os.replace(tmp, self.path); tmp = None
        finally:
            if tmp and os.path.exists(tmp): os.unlink(tmp)

    # ------------------------------------------------------------ targets
    def twitch_servers(self):
        now = time.time()
        if self._twitch_servers and now - self._twitch_at < 6 * 3600: return self._twitch_servers
        servers = None
        if not self.test_mode:
            try:
                req = urllib.request.Request('https://ingest.twitch.tv/ingests', headers={'User-Agent': 'BroadcastPlayroom'})
                with urllib.request.urlopen(req, timeout=6) as r: data = json.loads(r.read().decode('utf-8'))
                servers = []
                for i in sorted(data.get('ingests', []), key=lambda x: x.get('priority', 99)):
                    url = str(i.get('url_template', '')).replace('/{stream_key}', '')
                    if url.startswith('rtmp'): servers.append((url, 'อัตโนมัติ' if i.get('priority') == 0 else str(i.get('name', url))))
            except Exception:
                servers = None
        self._twitch_servers = servers or list(TWITCH_FALLBACK); self._twitch_at = now
        return self._twitch_servers

    def _target_cfg(self, tid):
        return self.cfg['targets'].setdefault(tid, {'enabled': False, 'key': '', 'url': '', 'server': '', 'backup': ''})

    def _urls_for(self, tid, t):
        if tid in FIXED:
            if t.get('url'): return [t['url']]
            return [u for u, _ in FIXED[tid]['servers']]
        if tid == 'twitch':
            first = t.get('server') or TWITCH_FALLBACK[0][0]
            urls = [first]
            if t.get('backup') and t['backup'] != first: urls.append(t['backup'])
            return urls
        return [t['url']] if t.get('url') else []

    def _all_targets(self):
        """[(tid, label, kind, cfg)] in display order."""
        out = []
        for tid in CHAT_PLATFORMS:
            label = FIXED.get(tid, PASTE.get(tid, {'label': 'Twitch'}))['label']
            out.append((tid, label, 'chat', self._target_cfg(tid)))
        for c in self.cfg['customs']:
            out.append(('custom:' + c['id'], c.get('name') or 'Custom RTMP', 'custom', c))
        return out

    def _skip_reason(self, tid, kind, t):
        if not t.get('enabled'): return 'off'
        if not t.get('key'): return 'no_key'
        if not self._urls_for(tid, t): return 'no_url'
        if kind == 'chat' and not self.chat_connected(tid): return 'no_chat'
        if tid in self._stopped_here: return 'stopped_here'
        if self._holding and self.live_since and tid not in self._go: return 'held'
        return ''

    def save_settings(self, data):
        with self.lock:
            if 'hold' in data: self.cfg['hold'] = bool(data['hold'])
            if 'bitrate_kbps' in data:
                try: self.cfg['bitrate_kbps'] = max(0, min(100000, int(data['bitrate_kbps'] or 0)))
                except Exception: pass
            for tid, v in (data.get('targets') or {}).items():
                if tid not in CHAT_PLATFORMS or not isinstance(v, dict): continue
                t = self._target_cfg(tid)
                if 'enabled' in v:
                    if v['enabled'] and not t.get('enabled'): self._stopped_here.discard(tid)   # switched back on = wanted again
                    t['enabled'] = bool(v['enabled'])
                if 'hidden' in v:                      # a hidden card never streams unseen
                    t['hidden'] = bool(v['hidden'])
                    if t['hidden']: t['enabled'] = False
                if isinstance(v.get('key'), str) and v['key'].strip() and len(v['key']) < 512: t['key'] = v['key'].strip()
                if v.get('clear_key'): t['key'] = ''
                if 'delay_on' in v: t['delay_on'] = bool(v['delay_on'])
                if 'delay' in v: t['delay'] = _delay(v['delay'], t.get('delay', 0))
                for f in ('url', 'server', 'backup'):
                    if f in v:
                        s = str(v[f] or '').strip()
                        if s and (len(s) > 512 or not _valid_url(s)): raise ValueError('url:' + tid)
                        t[f] = s
            if isinstance(data.get('customs'), list):
                old = {c['id']: c for c in self.cfg['customs']}; new = []
                for c in data['customs'][:MAX_CUSTOM]:
                    if not isinstance(c, dict): continue
                    cid = str(c.get('id') or '')[:24] or os.urandom(4).hex()
                    prev = old.get(cid, {})
                    url = str(c.get('url') or '').strip()
                    if url and (len(url) > 512 or not _valid_url(url)): raise ValueError('url:custom')
                    key = c.get('key') if isinstance(c.get('key'), str) and c['key'].strip() else prev.get('key', '')
                    if c.get('clear_key'): key = ''
                    if c.get('enabled') and not prev.get('enabled'): self._stopped_here.discard('custom:' + cid)
                    new.append({'id': cid, 'name': str(c.get('name') or '')[:40], 'url': url, 'key': (key or '').strip()[:512], 'enabled': bool(c.get('enabled')),
                                'delay_on': bool(c.get('delay_on', prev.get('delay_on'))), 'delay': _delay(c.get('delay'), prev.get('delay', 0))})
                self.cfg['customs'] = new
            self._save()
            self._reconcile()
        return self.public()

    def reveal_key(self, tid):
        with self.lock:
            for t_id, _, _, t in self._all_targets():
                if t_id == tid: return t.get('key', '')
        return ''

    # ------------------------------------------------------------ on / off
    def set_enabled(self, on):
        with self.lock:
            on = bool(on)
            if on and not self.ingest: self._start_ingest()
            if not on: self._stop_all('relay-off'); self._stop_ingest()
            self.cfg['enabled'] = on; self._save()
        return self.public()

    def _start_ingest(self):
        port = int(self.cfg.get('port') or DEFAULT_PORT); last = None
        for p in ([port] + [p for p in range(1935, 1945) if p != port]) if not self.test_mode else [0]:
            try:
                ing = Ingest(p, self._on_publish, self._on_media, self._on_unpublish); ing.start()
                self.ingest = ing; self.cfg['port'] = ing.port if not self.test_mode else self.cfg.get('port', DEFAULT_PORT); self.error = ''
                break
            except OSError as e:
                last = e
        else:
            self.error = 'port'; raise RuntimeError('no free port') from last
        self._stats_stop.clear()
        self._stats_thread = threading.Thread(target=self._stats_loop, name='Relay-stats', daemon=True); self._stats_thread.start()

    def _stop_ingest(self):
        if self.ingest: self.ingest.stop(); self.ingest = None
        self._stats_stop.set()

    def ingest_url(self):
        port = self.ingest.port if self.ingest else int(self.cfg.get('port') or DEFAULT_PORT)
        return f'rtmp://127.0.0.1:{port}/live'

    # ------------------------------------------------------------ ingest callbacks
    def headers(self):
        with self.headers_lock: return self._meta, self._vseq, self._aseq

    def in_info(self):
        """What OBS is sending, from its onMetaData: size, fps, codecs. Empty until OBS sends metadata."""
        with self.headers_lock: meta = self._meta
        if not meta: return {}
        try:
            obj = next((v for v in amf_decode_all(meta) if isinstance(v, dict)), {})
        except Exception:
            return {}
        def num(k):
            try: return round(float(obj.get(k) or 0), 2)
            except Exception: return 0
        def codec(k, names):
            v = obj.get(k)
            if isinstance(v, (int, float)): return names.get(int(v), str(int(v)))
            return str(v or '')[:16]
        return {'width': int(num('width')), 'height': int(num('height')), 'fps': num('framerate'),
                'vcodec': codec('videocodecid', {7: 'H.264', 12: 'HEVC'}), 'acodec': codec('audiocodecid', {10: 'AAC', 2: 'MP3'}),
                'encoder': str(obj.get('encoder') or '')[:40]}

    def bitrate_bps(self):
        s = list(self._in_samples)
        return s[-1] if s else 0

    def _on_publish(self):
        with self.headers_lock: self._meta = self._vseq = self._aseq = None
        with self.lock:
            # OBS lost the line and came straight back: what was sent goes on, what was stopped stays stopped
            back = self._holding and time.time() - self._dropped_at < RESUME_SECONDS
            if not back: self._stopped_here.clear(); self._go.clear(); self.out_since = 0; self._holding = bool(self.cfg.get('hold'))
            self._dropped_at = 0; self.live_since = time.time()
        self._log_event('', 'info', 'ได้รับสัญญาณจาก OBS แล้ว')
        with self.lock:
            for tid, label, kind, t in self._all_targets():
                if self._skip_reason(tid, kind, t): continue
                self._start_pusher(tid, label, t)

    def _start_pusher(self, tid, label, t):
        old = self.pushers.pop(tid, None)
        if old: old.stop()
        delay = _delay(t.get('delay') or 30, 30) if t.get('delay_on') else 0
        before = self.draining.get(tid)
        if before and delay < before.delay: self.draining.pop(tid, None); before.stop(); before = None      # the new one would start before the old end is out
        p = Pusher(tid, label, self._urls_for(tid, t), t['key'], self, self._on_pusher_event, delay=delay, after=before)
        self.pushers[tid] = p; p.start()
        if delay: self._log_event(tid, 'info', f'{label}: ตั้งดีเลย์ไว้ จะเริ่มถ่ายทอดสดในอีก {_span(delay)}')

    def _on_media(self, m):
        if m.type == 18:
            with self.headers_lock: self._meta = m.body
        elif m.type == 9 and _seq_v(m.body):
            with self.headers_lock: self._vseq = m.body
        elif m.type == 8 and _seq_a(m.body):
            with self.headers_lock: self._aseq = m.body
        for p in list(self.pushers.values()):
            p.feed(m)

    def _on_unpublish(self, why):
        with self.lock:
            tail = []
            for tid, p in list(self.pushers.items()):
                if not p.delay: continue
                if p.ever_live:
                    self.pushers.pop(tid); old = self.draining.pop(tid, None)
                    if old: old.stop()
                    self.draining[tid] = p; p.drain(); tail.append(p.label)
                else: self._log_event(tid, 'info', f'{p.label}: OBS หยุดก่อนครบเวลาดีเลย์ จึงไม่ได้เริ่มถ่ายทอดสด')
        self._stop_all(why, keep_tail=True); self.live_since = 0; self._dropped_at = time.time() if why == 'obs-disconnected' else 0
        if tail: self._log_event('', 'info', f'สัญญาณจาก OBS หยุดแล้ว กำลังส่งส่วนที่ดีเลย์ไว้จนครบ: {", ".join(tail)}')
        else: self._log_event('', 'info', 'OBS หยุดสตรีมแล้ว การถ่ายทอดสดทุกปลายทางสิ้นสุดลง' if why == 'obs-stopped' else 'การเชื่อมต่อจาก OBS ขาดหาย การถ่ายทอดสดทุกปลายทางหยุดลง')

    def _stop_all(self, why, keep_tail=False):
        with self.lock:
            ps = list(self.pushers.values()); self.pushers.clear()
            if not keep_tail: ps += list(self.draining.values()); self.draining.clear()
        for p in ps: p.stop()

    def stop_target(self, tid):
        """Stop streaming to one target for the rest of this OBS session (chat card modal: 'stop live here')."""
        with self.lock:
            if self.live_since: self._stopped_here.add(tid)      # with OBS stopped there is nothing to go on with
            tail = self.draining.pop(tid, None); p = self.pushers.pop(tid, None)
            if p and tail: tail.stop()
            p = p or tail
        if p:
            p.stop(); self._log_event(tid, 'info', f'{p.label}: หยุดยิงสตรีมแล้ว', post=True)
        return self.public()

    def _reconcile(self):
        """While OBS is streaming in, make the running destinations match the settings, so a switch turned on,
        a key added or a chat connected mid-live starts at once (before, only OBS starting did that).
        Switch off / key removed / target deleted stops that one; a key or URL change reconnects it.
        A changed delay waits until the user stops and starts that destination again.
        A chat that drops does NOT stop a live destination (stability; the chat modal asks the user instead)."""
        with self.lock:
            rows = {tid: (label, kind, t) for tid, label, kind, t in self._all_targets()}
            for tid, p in list(self.draining.items()):
                if tid not in rows or self._skip_reason(tid, rows[tid][1], rows[tid][2]) in ('off', 'no_key', 'no_url'):
                    self.draining.pop(tid, None); p.stop(); self._log_event(tid, 'info', f'{p.label}: หยุดยิงสตรีมแล้ว', post=True)
            if not (self.ingest and self.ingest.active and self.live_since): return
            for tid, p in list(self.pushers.items()):
                row = rows.get(tid)
                why = self._skip_reason(tid, row[1], row[2]) if row else 'gone'
                if why in ('off', 'no_key', 'no_url', 'gone'):
                    self.pushers.pop(tid, None); p.stop()
                    self._log_event(tid, 'info', f'{p.label}: หยุดยิงสตรีมแล้ว', post=True)
                elif row and (p.key != row[2].get('key') or p.urls != self._urls_for(tid, row[2])):
                    self._start_pusher(tid, row[0], row[2])
            for tid, (label, kind, t) in rows.items():
                if tid not in self.pushers and not self._skip_reason(tid, kind, t):
                    self._start_pusher(tid, label, t)

    def start_target(self, tid):
        with self.lock:
            self._stopped_here.discard(tid)
            if not (self.ingest and self.ingest.active and self.live_since): return self.public()
            self._go.add(tid)
            for t_id, label, kind, t in self._all_targets():
                if t_id == tid and not self._skip_reason(t_id, kind, t) and t_id not in self.pushers:
                    self._start_pusher(t_id, label, t)
        return self.public()

    # ------------------------------------------------------------ events -> chat notices
    def _log_event(self, tid, level, text, post=False, key=None):
        item = {'t': time.time(), 'target': tid, 'level': level, 'text': text}
        self._log.append(item)
        if not post: return
        k = (tid, key or text)
        now = time.time()
        if key and now - self._notice_at.get(k, 0) < NOTICE_GAP: return
        self._notice_at[k] = now
        try: self.notify(text, level, tid)
        except Exception: pass

    def _short(self, url):
        for tid, info in FIXED.items():
            for u, name in info['servers']:
                if u == url: return name
        for u, name in (self._twitch_servers or TWITCH_FALLBACK):
            if u == url: return name
        try: return split_rtmp_url(url, 'x')[1]
        except Exception: return url

    def _shown(self):
        """The sender to show for each destination: while the delayed end of the last stream is still going out, that one."""
        return {**self.pushers, **self.draining}

    @staticmethod
    def _state(p): return 'ending' if p.ending and p.state == 'live' else p.state

    def _on_pusher_event(self, p, kind, kw):
        name = p.label
        if kind == 'ended':
            with self.lock:
                if self.draining.get(p.tid) is p: self.draining.pop(p.tid)
            self._log_event(p.tid, 'info', f'{name}: ส่งส่วนที่ดีเลย์ไว้ครบแล้ว จบการถ่ายทอดสด')
        elif kind == 'live':
            if not self.out_since: self.out_since = time.time()
            if p.reconnects or getattr(p, '_was_down', 0):
                down = time.time() - p._was_down if getattr(p, '_was_down', 0) else 0
                self._log_event(p.tid, 'ok', f'{name}: เชื่อมต่อกลับมาแล้ว' + (f' ขาดหายไป {int(down)} วินาที' if down else ''), post=True)
                self._notice_at.pop((p.tid, 'down'), None)
            else:
                self._log_event(p.tid, 'ok', f'{name}: เริ่มถ่ายทอดสดแล้ว · {self._short(kw.get("server", ""))}')
            p._was_down = 0
        elif kind == 'dropped':
            p._was_down = time.time()
            self._log_event(p.tid, 'error', f'{name}: การเชื่อมต่อขาดหาย กำลังเชื่อมต่อใหม่', post=True, key='down')
        elif kind == 'connect_failed':
            if not getattr(p, '_was_down', 0): p._was_down = time.time()
            self._log_event(p.tid, 'warn', f'{name} {self._short(kw.get("server", ""))}: เชื่อมต่อไม่สำเร็จ กำลังลองใหม่', post=True, key='connect')
        elif kind == 'switched':
            self._log_event(p.tid, 'warn', f'{name}: เปลี่ยนไปใช้เซิร์ฟเวอร์ {self._short(kw.get("server", ""))}', post=True)

    # ------------------------------------------------------------ stats
    def _stats_loop(self):
        last_in = 0; last = {}
        while not self._stats_stop.wait(1.0):
            ing = self.ingest
            if not ing: continue
            try: self._reconcile()
            except Exception: pass
            bi = ing.bytes_in; self._in_samples.append(max(0, bi - last_in) * 8 if bi >= last_in else 0); last_in = bi
            now = time.time()
            for tid, p in list(self._shown().items()):
                prev = last.get(tid, (0, 0, 0, None))
                if prev[3] is not p: prev = (p.bytes_sent, p.frames_sent, p.frames_dropped, p)
                rate = max(0, p.bytes_sent - prev[0]) * 8 if p.state == 'live' else 0
                self._history[tid].append(rate)
                p.window.append((now, p.frames_sent - prev[1], p.frames_dropped - prev[2]))
                while p.window and now - p.window[0][0] > 30: p.window.popleft()
                sent = sum(w[1] for w in p.window); dropped = sum(w[2] for w in p.window)
                p.drop_rate = dropped / (sent + dropped) if sent + dropped else 0
                if p.state == 'live' and sent + dropped > 60 and p.drop_rate > DROP_ALERT:
                    self._log_event(tid, 'warn', f'{p.label}: เฟรมตก {round(p.drop_rate * 100)}% ใน 30 วินาทีล่าสุด ความเร็วอัปโหลดอาจไม่เพียงพอ', post=True, key='drop')
                last[tid] = (p.bytes_sent, p.frames_sent, p.frames_dropped, p)
            for tid in list(last):
                if tid not in self.pushers and tid not in self.draining: last.pop(tid, None)

    def public(self):
        with self.lock:
            ing = self.ingest; obs_in = bool(ing and ing.active and self.live_since)
            targets = []; shown = self._shown()
            for tid, label, kind, t in self._all_targets():
                p = shown.get(tid)
                row = {'id': tid, 'label': label, 'kind': kind, 'enabled': bool(t.get('enabled')), 'has_key': bool(t.get('key')),
                       'key_tail': (t.get('key') or '')[-4:] if t.get('key') else '', 'url': t.get('url', ''),
                       'skip': self._skip_reason(tid, kind, t), 'chat_connected': bool(kind == 'chat' and self.chat_connected(tid)),
                       'chat_waiting': bool(kind == 'chat' and self.chat_waiting(tid)),
                       'delay_on': bool(t.get('delay_on')), 'delay': t.get('delay') or 30}
                if kind == 'chat': row['hidden'] = bool(t.get('hidden'))
                if tid == 'twitch': row.update(server=t.get('server', ''), backup=t.get('backup', ''))
                if kind == 'custom': row['name'] = t.get('name', '')
                if p:
                    hist = list(self._history.get(tid, ()))
                    row.update(run_delay=p.delay, left=int(p.seconds_left() + 0.99) if p.delay and (p.ending or p.state == 'delaying') else 0)
                    row.update(state=self._state(p), server=self._short(p.server), bitrate=hist[-1] if hist else 0, history=hist[-60:],
                               bytes_sent=p.bytes_sent, uptime=int(time.time() - p.connected_at) if p.state == 'live' and p.connected_at else 0,
                               reconnects=p.reconnects, drop_rate=round(getattr(p, 'drop_rate', 0), 4), error=p.error)
                else:
                    row.update(state='stopped_here' if tid in self._stopped_here else 'idle')
                targets.append(row)
            live = [r for r in targets if r.get('state') in ('live', 'ending')]
            total = sum(r.get('bitrate', 0) for r in targets if r.get('state') in ('live', 'ending', 'reconnecting', 'connecting'))
            return {'enabled': bool(self.cfg['enabled']), 'listening': bool(ing), 'ingest_url': self.ingest_url(), 'port': ing.port if ing else self.cfg.get('port'),
                    'error': self.error, 'obs_streaming_in': obs_in, 'live_since': self.live_since, 'in_bitrate': self.bitrate_bps(), 'in_info': self.in_info() if obs_in else {},
                    'out_bitrate': total, 'live_count': len(live), 'targets': targets, 'bitrate_kbps': self.cfg.get('bitrate_kbps', 0), 'hold': bool(self.cfg.get('hold')),
                    'obs_pointed_saved': bool(self.cfg.get('obs_backup')), 'log': list(self._log)[-60:],
                    'fixed': {k: {'label': v['label'], 'key_link': v['key_link']} for k, v in FIXED.items()},
                    'paste': PASTE, 'twitch_key_link': TWITCH_KEY_LINK}

    def compact(self):
        """Small status for the menu badge, top bar and OBS dock."""
        with self.lock:
            shown = self._shown()
            states = [p.state for p in shown.values() if p.state != 'delaying']       # one waiting for its delay is no fault
            total = sum((self._history.get(t) or [0])[-1] for t, p in shown.items() if p.state == 'live')
            rows = {}
            for t, p in shown.items():
                rows[t] = {'state': self._state(p), 'left': int(p.seconds_left() + 0.99) if p.delay and (p.ending or p.state == 'delaying') else 0, 'server': self._short(p.server), 'bitrate': (self._history.get(t) or [0])[-1] if p.state == 'live' else 0,
                           'uptime': int(time.time() - p.connected_at) if p.state == 'live' and p.connected_at else 0,
                           'down_for': int(time.time() - p._was_down) if getattr(p, '_was_down', 0) else 0}
            for t in self._stopped_here: rows.setdefault(t, {'state': 'stopped_here'})
            for t in rows: rows[t]['chat'] = bool(t in CHAT_PLATFORMS and self.chat_connected(t))
            obs_in = bool(self.ingest and self.ingest.active and self.live_since); panel = None
            if obs_in or shown:                       # the live panel above the chat: every destination switched on, sending or not
                info = self.in_info() if obs_in else {}; dest = []
                for tid, label, kind, t in self._all_targets():
                    p = shown.get(tid)
                    if not p and not (obs_in and t.get('enabled')): continue
                    dest.append({'id': tid, 'label': (t.get('name') or 'Custom RTMP') if kind == 'custom' else label, 'kind': kind,
                                 'skip': '' if p else self._skip_reason(tid, kind, t), 'state': rows[tid]['state'] if p else '',
                                 'left': rows[tid]['left'] if p else 0, 'bitrate': rows[tid]['bitrate'] if p else 0,
                                 'drop_rate': round(getattr(p, 'drop_rate', 0), 3) if p else 0})
                panel = {'dest': dest, 'out_since': self.out_since, 'height': info.get('height', 0), 'fps': info.get('fps', 0),
                         'in_bitrate': self.bitrate_bps() if obs_in else 0, 'holding': self._holding}
        level = 'off'
        if self.cfg['enabled']: level = 'ready'
        if states:
            level = 'live' if all(s == 'live' for s in states) else ('warn' if any(s == 'live' for s in states) else 'down')
        return {'enabled': bool(self.cfg['enabled']), 'level': level, 'live': states.count('live'), 'targets': len(states),
                'out_bitrate': total, 'live_since': self.live_since, 'obs_in': obs_in, 'targets_state': rows, 'panel': panel}

    # ------------------------------------------------------------ OBS
    def _obs_client(self):
        if self.test_mode: raise RuntimeError('test')
        c = dict(self.obs_config() or {})
        if not c.get('enabled'): raise RuntimeError('obs-link-off')
        import obsws_python as obs
        return obs.ReqClient(host=c['host'], port=c['port'], password=c.get('password', ''), timeout=4)

    def obs_status(self):
        try: cl = self._obs_client()
        except Exception as e: return {'linked': False, 'reason': str(e)}
        try:
            ss = cl.get_stream_service_settings()
            settings = dict(getattr(ss, 'stream_service_settings', {}) or {})
            stype = getattr(ss, 'stream_service_type', '')
            st = cl.get_stream_status()
            pointed = stype == 'rtmp_custom' and str(settings.get('server', '')).rstrip('/') == self.ingest_url()
            return {'linked': True, 'pointed': pointed, 'streaming': bool(getattr(st, 'output_active', False)),
                    'service': settings.get('service') or stype, 'multitrack': bool(settings.get('multitrack_video_configuration_url') or settings.get('enhanced'))}
        except Exception as e:
            return {'linked': False, 'reason': str(e)}
        finally:
            try: cl.base_client.ws.close()
            except Exception: pass

    def obs_point_here(self):
        cl = self._obs_client()
        try:
            if getattr(cl.get_stream_status(), 'output_active', False): raise RuntimeError('obs-streaming')
            ss = cl.get_stream_service_settings()
            stype = getattr(ss, 'stream_service_type', ''); settings = dict(getattr(ss, 'stream_service_settings', {}) or {})
            if not (stype == 'rtmp_custom' and str(settings.get('server', '')).rstrip('/') == self.ingest_url()):
                with self.lock: self.cfg['obs_backup'] = {'type': stype, 'settings': settings}; self._save()
            cl.set_stream_service_settings('rtmp_custom', {'server': self.ingest_url(), 'key': 'bp3', 'use_auth': False})
        finally:
            try: cl.base_client.ws.close()
            except Exception: pass
        return self.obs_status()

    def obs_restore(self):
        b = self.cfg.get('obs_backup')
        if not b: return self.obs_status()
        cl = self._obs_client()
        try:
            if getattr(cl.get_stream_status(), 'output_active', False): raise RuntimeError('obs-streaming')
            cl.set_stream_service_settings(b['type'], b['settings'])
            with self.lock: self.cfg['obs_backup'] = None; self._save()
        finally:
            try: cl.base_client.ws.close()
            except Exception: pass
        return self.obs_status()

    def obs_stream(self, start):
        cl = self._obs_client()
        try:
            (cl.start_stream if start else cl.stop_stream)()
        finally:
            try: cl.base_client.ws.close()
            except Exception: pass
        return True

    def obs_bitrate_kbps(self):
        """Best effort: OBS's configured video+audio bitrate (Simple output, or the profile's streamEncoder.json)."""
        if self.cfg.get('bitrate_kbps'): return int(self.cfg['bitrate_kbps']), 'manual'
        try: cl = self._obs_client()
        except Exception: return 0, ''
        try:
            mode = str(cl.get_profile_parameter('Output', 'Mode').parameter_value or '')
            if mode.lower() == 'simple':
                v = int(cl.get_profile_parameter('SimpleOutput', 'VBitrate').parameter_value or 0)
                a = int(cl.get_profile_parameter('SimpleOutput', 'ABitrate').parameter_value or 160)
                return (v + a, 'obs') if v else (0, '')
            name = cl.get_profile_list().current_profile_name
            root = Path(os.environ.get('APPDATA', '')) / 'obs-studio' / 'basic' / 'profiles'
            for d in root.iterdir() if root.exists() else []:
                ini = d / 'basic.ini'
                try: txt = ini.read_text('utf-8', 'replace')
                except Exception: continue
                if f'Name={name}' in txt.splitlines():
                    enc = d / 'streamEncoder.json'
                    v = int(json.loads(enc.read_text('utf-8')).get('bitrate', 0)) if enc.exists() else 0
                    return (v + 160, 'obs') if v else (0, '')
        except Exception:
            pass
        finally:
            try: cl.base_client.ws.close()
            except Exception: pass
        return 0, ''

    def shutdown(self):
        self._stop_all('app-exit'); self._stop_ingest()


def _seq_v(body):
    from rtmp_relay import is_video_seq_header
    return is_video_seq_header(body)

def _seq_a(body):
    from rtmp_relay import is_audio_seq_header
    return is_audio_seq_header(body)
