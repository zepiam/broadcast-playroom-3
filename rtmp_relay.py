"""Multistream relay core, pure Python (no ffmpeg): a local RTMP ingest that OBS streams to, and one
pusher per destination that copies the same packets out (no re-encode, so almost no CPU).

Ingest   OBS -> rtmp://127.0.0.1:<port>/live/<anything>   (one publisher at a time)
Pushers  each has its own socket, thread, queue and reconnect loop; one failing never touches the others.
"""
import os, socket, ssl, struct, threading, time, collections, random
from urllib.parse import urlsplit

# ---------------------------------------------------------------- AMF0
class AmfError(Exception): pass

def amf_encode(v):
    if v is None: return b'\x05'
    if isinstance(v, bool): return b'\x01' + (b'\x01' if v else b'\x00')
    if isinstance(v, (int, float)): return b'\x00' + struct.pack('>d', float(v))
    if isinstance(v, str):
        b = v.encode('utf-8')
        return (b'\x02' + struct.pack('>H', len(b)) + b) if len(b) < 65536 else (b'\x0c' + struct.pack('>I', len(b)) + b)
    if isinstance(v, dict):
        out = [b'\x03']
        for k, x in v.items():
            kb = str(k).encode('utf-8'); out.append(struct.pack('>H', len(kb)) + kb + amf_encode(x))
        out.append(b'\x00\x00\x09'); return b''.join(out)
    if isinstance(v, (list, tuple)):
        return b'\x0a' + struct.pack('>I', len(v)) + b''.join(amf_encode(x) for x in v)
    raise AmfError('type')

def amf_decode_all(buf):
    out, i = [], 0
    while i < len(buf):
        v, i = _amf_decode(buf, i); out.append(v)
    return out

def _amf_str(buf, i):
    n = struct.unpack_from('>H', buf, i)[0]; i += 2
    return buf[i:i + n].decode('utf-8', 'replace'), i + n

def _amf_decode(buf, i):
    t = buf[i]; i += 1
    if t == 0: return struct.unpack_from('>d', buf, i)[0], i + 8
    if t == 1: return bool(buf[i]), i + 1
    if t == 2: return _amf_str(buf, i)
    if t in (3, 8):
        if t == 8: i += 4
        obj = {}
        while i + 3 <= len(buf):
            if buf[i:i + 3] == b'\x00\x00\x09': return obj, i + 3
            k, i = _amf_str(buf, i); obj[k], i = _amf_decode(buf, i)
        return obj, i
    if t in (5, 6): return None, i
    if t == 10:
        n = struct.unpack_from('>I', buf, i)[0]; i += 4; arr = []
        for _ in range(n): v, i = _amf_decode(buf, i); arr.append(v)
        return arr, i
    if t == 11: return struct.unpack_from('>d', buf, i)[0], i + 10
    if t == 12:
        n = struct.unpack_from('>I', buf, i)[0]; i += 4
        return buf[i:i + n].decode('utf-8', 'replace'), i + n
    raise AmfError('amf0 type %d' % t)

# ---------------------------------------------------------------- chunk stream I/O
class Closed(Exception): pass

class Message:
    __slots__ = ('type', 'ts', 'sid', 'body')
    def __init__(self, mtype, ts, sid, body): self.type, self.ts, self.sid, self.body = mtype, ts, sid, body

class ChunkReader:
    def __init__(self, sock, on_bytes=None):
        self.sock = sock; self.chunk = 128; self.cs = {}; self.on_bytes = on_bytes; self.buf = bytearray()

    def _read(self, n):
        while len(self.buf) < n:
            d = self.sock.recv(65536)
            if not d: raise Closed()
            self.buf += d
            if self.on_bytes: self.on_bytes(len(d))
        out = bytes(self.buf[:n]); del self.buf[:n]; return out

    def read_raw(self, n): return self._read(n)

    def next(self):
        """Return the next complete message (protocol control already applied for chunk size)."""
        while True:
            b0 = self._read(1)[0]; fmt = b0 >> 6; csid = b0 & 0x3f
            if csid == 0: csid = 64 + self._read(1)[0]
            elif csid == 1: x = self._read(2); csid = 64 + x[0] + x[1] * 256
            st = self.cs.get(csid)
            if st is None: st = self.cs[csid] = {'ts': 0, 'delta': 0, 'len': 0, 'type': 0, 'sid': 0, 'buf': bytearray(), 'ext': False}
            if fmt == 0:
                h = self._read(11); ts = int.from_bytes(h[0:3], 'big')
                st['len'] = int.from_bytes(h[3:6], 'big'); st['type'] = h[6]; st['sid'] = struct.unpack('<I', h[7:11])[0]
                st['ext'] = ts == 0xFFFFFF
                if st['ext']: ts = struct.unpack('>I', self._read(4))[0]
                st['ts'] = ts; st['delta'] = 0; st['abs'] = True
            elif fmt in (1, 2):
                h = self._read(7 if fmt == 1 else 3); d = int.from_bytes(h[0:3], 'big')
                if fmt == 1: st['len'] = int.from_bytes(h[3:6], 'big'); st['type'] = h[6]
                st['ext'] = d == 0xFFFFFF
                if st['ext']: d = struct.unpack('>I', self._read(4))[0]
                st['delta'] = d
                if not st['buf']: st['ts'] = (st['ts'] + d) & 0xFFFFFFFF
            else:
                if st['ext']: self._read(4)
                if not st['buf'] and not st.get('abs'): st['ts'] = (st['ts'] + st['delta']) & 0xFFFFFFFF
            if fmt != 0: st['abs'] = False
            need = st['len'] - len(st['buf'])
            st['buf'] += self._read(min(self.chunk, need))
            if len(st['buf']) >= st['len']:
                msg = Message(st['type'], st['ts'], st['sid'], bytes(st['buf'])); st['buf'] = bytearray()
                if msg.type == 1 and len(msg.body) >= 4:
                    self.chunk = max(1, struct.unpack('>I', msg.body[:4])[0] & 0x7FFFFFFF)
                return msg

def chunk_message(csid, mtype, ts, sid, body, chunk):
    ext = ts >= 0xFFFFFF; tsf = 0xFFFFFF if ext else ts
    head = bytes([csid & 0x3f]) + tsf.to_bytes(3, 'big') + len(body).to_bytes(3, 'big') + bytes([mtype]) + struct.pack('<I', sid)
    if ext: head += struct.pack('>I', ts)
    parts = [head, body[:chunk]]
    for i in range(chunk, len(body), chunk):
        parts.append(bytes([0xC0 | (csid & 0x3f)]) + (struct.pack('>I', ts) if ext else b''))
        parts.append(body[i:i + chunk])
    return b''.join(parts)

def command(name, txn, *args): return amf_encode(name) + amf_encode(txn) + b''.join(amf_encode(a) for a in args)

# ---------------------------------------------------------------- media helpers
def is_video_keyframe(body): return len(body) > 0 and ((body[0] >> 4) & 0x07) == 1

def is_video_seq_header(body):
    if len(body) < 2: return False
    if body[0] & 0x80: return (body[0] & 0x0F) == 0          # Enhanced RTMP: PacketTypeSequenceStart
    return (body[0] & 0x0F) in (7, 12, 13) and body[1] == 0  # AVC / HEVC / AV1 legacy sequence header

def is_audio_seq_header(body): return len(body) >= 2 and (body[0] >> 4) == 10 and body[1] == 0

# ---------------------------------------------------------------- ingest (OBS -> BP3)
class Ingest:
    """Local RTMP server. One publisher (OBS) at a time; every media message goes to on_media."""
    def __init__(self, port, on_publish, on_media, on_unpublish, host='127.0.0.1'):
        self.host, self.port = host, port; self.on_publish, self.on_media, self.on_unpublish = on_publish, on_media, on_unpublish
        self.sock = None; self.thread = None; self.stopped = threading.Event(); self.active = None
        self.bytes_in = 0; self.frames_in = 0; self.started_at = 0

    def start(self):
        s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        s.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE if hasattr(socket, 'SO_EXCLUSIVEADDRUSE') else socket.SO_REUSEADDR, 1)
        s.bind((self.host, self.port)); s.listen(4); s.settimeout(1.0); self.sock = s
        self.port = s.getsockname()[1]
        self.thread = threading.Thread(target=self._accept_loop, name='Relay-ingest', daemon=True); self.thread.start()

    def stop(self):
        self.stopped.set()
        try: self.sock and self.sock.close()
        except Exception: pass
        a = self.active
        if a:
            try: a.close()
            except Exception: pass

    def _accept_loop(self):
        while not self.stopped.is_set():
            try: conn, addr = self.sock.accept()
            except socket.timeout: continue
            except OSError: break
            if addr[0] not in ('127.0.0.1', '::1'): conn.close(); continue
            if self.active is not None:            # someone is already publishing: refuse the second one
                conn.close(); continue
            threading.Thread(target=self._serve, args=(conn,), name='Relay-ingest-conn', daemon=True).start()

    def _serve(self, conn):
        self.active = conn; publishing = False
        conn.settimeout(30); conn.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
        out_chunk = 4096; win = 2500000; recv_total = [0]; last_ack = [0]
        def counted(n): recv_total[0] += n; self.bytes_in += n
        r = ChunkReader(conn, counted)
        send = lambda b: conn.sendall(b)
        try:
            c0c1 = r.read_raw(1537)
            s1 = struct.pack('>II', 0, 0) + os.urandom(1528)
            send(b'\x03' + s1 + c0c1[1:]); r.read_raw(1536)
            while not self.stopped.is_set():
                m = r.next()
                if recv_total[0] - last_ack[0] >= win // 2:
                    last_ack[0] = recv_total[0]; send(chunk_message(2, 3, 0, 0, struct.pack('>I', recv_total[0] & 0xFFFFFFFF), 128))
                if m.type in (8, 9):
                    if publishing: self.frames_in += (m.type == 9); self.on_media(m)
                    continue
                if m.type == 18:
                    if publishing: self.on_media(m)
                    continue
                if m.type == 5 and len(m.body) >= 4: win = struct.unpack('>I', m.body[:4])[0] or win; continue
                if m.type == 4 and len(m.body) >= 6 and struct.unpack('>H', m.body[:2])[0] == 6:   # ping request
                    send(chunk_message(2, 4, 0, 0, b'\x00\x07' + m.body[2:6], 128)); continue
                if m.type not in (20, 17): continue
                body = m.body[1:] if m.type == 17 else m.body
                try: args = amf_decode_all(body)
                except Exception: continue
                if not args: continue
                name = args[0]; txn = args[1] if len(args) > 1 else 0
                if name == 'connect':
                    send(chunk_message(2, 5, 0, 0, struct.pack('>I', 2500000), 128))
                    send(chunk_message(2, 6, 0, 0, struct.pack('>IB', 2500000, 2), 128))
                    send(chunk_message(2, 1, 0, 0, struct.pack('>I', out_chunk), 128))
                    send(chunk_message(3, 20, 0, 0, command('_result', txn, {'fmsVer': 'FMS/3,0,1,123', 'capabilities': 31},
                        {'level': 'status', 'code': 'NetConnection.Connect.Success', 'description': 'Connection succeeded.', 'objectEncoding': 0}), out_chunk))
                elif name in ('releaseStream', 'FCPublish', '_checkbw'):
                    send(chunk_message(3, 20, 0, 0, command('_result', txn, None, None), out_chunk))
                elif name == 'createStream':
                    send(chunk_message(3, 20, 0, 0, command('_result', txn, None, 1), out_chunk))
                elif name == 'publish':
                    send(chunk_message(5, 20, 0, 1, command('onStatus', 0, None,
                        {'level': 'status', 'code': 'NetStream.Publish.Start', 'description': 'Publishing.'}), out_chunk))
                    publishing = True; self.started_at = time.time(); self.bytes_in = 0; self.frames_in = 0
                    self.on_publish()
                elif name in ('FCUnpublish', 'deleteStream', 'closeStream'):
                    if publishing: publishing = False; self.on_unpublish('obs-stopped')
        except (Closed, OSError, socket.timeout):
            pass
        except Exception:
            pass
        finally:
            try: conn.close()
            except Exception: pass
            self.active = None
            if publishing: self.on_unpublish('obs-disconnected')

# ---------------------------------------------------------------- pusher (BP3 -> platform)
def split_rtmp_url(url, key):
    """Return (scheme, host, port, app, tcUrl, stream_name). URL is the server part, key the stream key."""
    u = urlsplit(url.strip())
    scheme = (u.scheme or 'rtmp').lower()
    if scheme not in ('rtmp', 'rtmps'): raise ValueError('scheme')
    host = u.hostname
    if not host: raise ValueError('host')
    port = u.port or (443 if scheme == 'rtmps' else 1935)
    app = u.path.strip('/')
    if u.query: app = app + '?' + u.query
    tc = f"{scheme}://{host}{'' if u.port is None else ':' + str(u.port)}/{app}"
    return scheme, host, port, app, tc, key.strip()

class PushError(Exception): pass

class Pusher:
    """Sends one copy of the stream to one destination. Owns its socket, queue, thread and reconnect loop."""
    MAX_QUEUE_SECONDS = 4.0

    def __init__(self, tid, label, urls, key, source, on_event, timeout=10, delay=0, after=None):
        # delay: seconds this destination runs behind OBS. The encoded stream waits in the queue; the message bodies are
        # shared by every destination, so several delayed ones cost the memory of the longest one only.
        self.delay = delay; self.after = after; self.ending = False; self.ever_live = False; self.created = time.monotonic()
        self.tid, self.label, self.urls, self.key = tid, label, list(urls), key
        self.source = source; self.on_event = on_event; self.timeout = timeout
        self.q = collections.deque(); self.q_bytes = 0; self.cv = threading.Condition()
        self.stopped = threading.Event(); self.thread = None; self.sock = None
        self.state = 'starting'; self.url_index = 0; self.server = ''; self.error = ''
        self.bytes_sent = 0; self.connected_at = 0; self.reconnects = 0; self.fail_streak = 0
        self.frames_sent = 0; self.frames_dropped = 0; self.dropping = False
        self.window = collections.deque()     # (time, sent, dropped) samples for the 30 s drop rate
        self.need_keyframe = True; self.base_ts = None; self.started_at = time.time(); self.hdr = None

    # -- called by the ingest thread; must never block
    def feed(self, m):
        if self.stopped.is_set(): return
        if self.delay:
            now = time.monotonic()
            with self.cv:
                if self.ending: return
                self.q.append((now, m)); self.q_bytes += len(m.body)
                while self.q[0][0] < now - self.delay - 10: self.q_bytes -= len(self.q.popleft()[1].body)   # not connected for long: too old to send
                if len(self.q) == 1: self.cv.notify()
            return
        if self.state != 'live': return
        with self.cv:
            if m.type == 9:
                key = is_video_keyframe(m.body)
                if self.dropping and key: self.dropping = False
                if not self.dropping and self.q_bytes > self._budget():
                    self.dropping = True
                if self.dropping:
                    self.frames_dropped += 1; return
            elif self.dropping:
                return
            self.q.append((0, m)); self.q_bytes += len(m.body); self.cv.notify()

    def drain(self):
        """OBS has stopped: send what is still waiting, then end."""
        with self.cv: self.ending = True; self.cv.notify_all()

    def seconds_left(self):
        """Until the first picture goes out (waiting) or the last one does (ending)."""
        now = time.monotonic()
        if not self.ending: return max(0, self.created + self.delay - now)
        with self.cv: return max(0, self.q[-1][0] + self.delay - now) if self.q else 0

    def _budget(self):
        rate = max(self.source.bitrate_bps() / 8, 250000)
        return int(rate * self.MAX_QUEUE_SECONDS)

    def start(self):
        self.thread = threading.Thread(target=self._run, name=f'Relay-push-{self.tid}', daemon=True); self.thread.start()

    def stop(self):
        self.stopped.set()
        with self.cv: self.cv.notify_all()
        s = self.sock
        if s:
            try: s.shutdown(socket.SHUT_RDWR)
            except Exception: pass
            try: s.close()
            except Exception: pass

    def _emit(self, kind, **kw):
        try: self.on_event(self, kind, kw)
        except Exception: pass

    def _run(self):
        delay = 2
        if self.delay:
            self.state = 'delaying'
            if self.stopped.wait(max(0, self.created + self.delay - 2 - time.monotonic())): self.state = 'stopped'; return
            t = self.after.thread if self.after else None      # the last session's delayed end uses the same key: let it finish
            until = time.monotonic() + 15
            while t and t.is_alive() and time.monotonic() < until:
                if self.stopped.wait(0.2): self.state = 'stopped'; return
            self.after = None
        while not self.stopped.is_set():
            url = self.urls[self.url_index % len(self.urls)]
            self.server = url; self.state = 'connecting' if self.reconnects == 0 and self.fail_streak == 0 else 'reconnecting'
            try:
                if self._session(url) == 'ended': self.state = 'stopped'; self._emit('ended'); return
                if self.stopped.is_set(): break
                raise PushError('closed by server')
            except Exception as e:
                if self.stopped.is_set(): break
                was_live = self.state == 'live'
                self.error = str(e) or e.__class__.__name__; self.state = 'reconnecting'; self.fail_streak += 1
                if was_live: self.reconnects += 1; self._emit('dropped', error=self.error)
                else: self._emit('connect_failed', error=self.error, server=url)
                if len(self.urls) > 1 and self.fail_streak >= 2:
                    self.url_index += 1; self.fail_streak = 0
                    self._emit('switched', server=self.urls[self.url_index % len(self.urls)])
                with self.cv:
                    if not self.delay: self.q.clear(); self.q_bytes = 0
                    over = self.ending and (not self.q or time.monotonic() > self.q[-1][0] + self.delay)
                if over: self.state = 'stopped'; self._emit('ended'); return
                if self.stopped.wait(delay): break
                delay = min(delay * 2, 15)
                continue
        self.state = 'stopped'

    def _session(self, url):
        scheme, host, port, app, tc, name = split_rtmp_url(url, self.key)
        raw = socket.create_connection((host, port), timeout=self.timeout)
        raw.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
        sock = ssl.create_default_context().wrap_socket(raw, server_hostname=host) if scheme == 'rtmps' else raw
        self.sock = sock; sock.settimeout(self.timeout)
        try:
            send_lock = threading.Lock(); chunk = 4096
            def send(b):
                with send_lock: sock.sendall(b)
            c1 = struct.pack('>II', int(time.time()) & 0xFFFFFFFF, 0) + os.urandom(1528)
            send(b'\x03' + c1)
            r = ChunkReader(sock)
            s0s1 = r.read_raw(1537); r.read_raw(1536); send(s0s1[1:])
            send(chunk_message(2, 1, 0, 0, struct.pack('>I', chunk), 128))
            send(chunk_message(3, 20, 0, 0, command('connect', 1, {'app': app, 'type': 'nonprivate', 'flashVer': 'FMLE/3.0 (compatible; FMSc/1.0)',
                                                                   'swfUrl': tc, 'tcUrl': tc}), chunk))
            stream_id = None; published = False; deadline = time.time() + self.timeout
            while not published:
                if time.time() > deadline: raise PushError('server did not answer')
                m = r.next()
                if m.type == 5: send(chunk_message(2, 5, 0, 0, m.body[:4], 128)); continue
                if m.type == 4 and len(m.body) >= 6 and struct.unpack('>H', m.body[:2])[0] == 6:
                    send(chunk_message(2, 4, 0, 0, b'\x00\x07' + m.body[2:6], 128)); continue
                if m.type not in (20, 17): continue
                try: args = amf_decode_all(m.body[1:] if m.type == 17 else m.body)
                except Exception: continue
                if not args: continue
                cmd = args[0]; txn = args[1] if len(args) > 1 else 0
                info = next((a for a in args[2:] if isinstance(a, dict) and 'code' in a), {}) if len(args) > 2 else {}
                if cmd == '_error' or (cmd == 'onStatus' and str(info.get('level')) == 'error'):
                    raise PushError(str(info.get('description') or info.get('code') or 'rejected'))
                if cmd == '_result' and txn == 1:
                    send(chunk_message(3, 20, 0, 0, command('releaseStream', 2, None, name), chunk))
                    send(chunk_message(3, 20, 0, 0, command('FCPublish', 3, None, name), chunk))
                    send(chunk_message(3, 20, 0, 0, command('createStream', 4, None), chunk))
                elif cmd == '_result' and txn == 4:
                    stream_id = int(args[3]) if len(args) > 3 and isinstance(args[3], (int, float)) else 1
                    send(chunk_message(8, 20, 0, stream_id, command('publish', 5, None, name, 'live'), chunk))
                elif cmd == 'onStatus' and str(info.get('code')) == 'NetStream.Publish.Start':
                    published = True
            sock.settimeout(self.timeout)
            # live: start from the next keyframe so the platform gets a clean picture
            with self.cv:
                self.dropping = False
                if not self.delay: self.q.clear(); self.q_bytes = 0
            self.base_ts = None; self.need_keyframe = True
            if not self.ending or self.hdr is None: self.hdr = self.source.headers()   # kept: OBS may be gone while the end is still being sent
            meta, vseq, aseq = self.hdr
            if meta is not None: send(chunk_message(5, 18, 0, stream_id, meta, chunk))
            if vseq is not None: send(chunk_message(6, 9, 0, stream_id, vseq, chunk))
            if aseq is not None: send(chunk_message(4, 8, 0, stream_id, aseq, chunk))
            self.ever_live = True; self.state = 'live'; self.connected_at = time.time(); self.error = ''; self.fail_streak = 0
            self._emit('live', server=url)
            reader = threading.Thread(target=self._drain_server, args=(r, send), daemon=True); reader.start()
            ended = False; skipping = False
            while not self.stopped.is_set():
                late = 0
                with self.cv:
                    while not self.stopped.is_set():
                        if self.q:
                            late = time.monotonic() - self.q[0][0] - self.delay if self.delay else 0
                            if late >= 0: break
                        elif self.ending: ended = True; break
                        self.cv.wait(min(1.0, -late) if self.q else 1.0)
                        if not reader.is_alive(): raise PushError('connection lost')
                    if self.stopped.is_set() or ended: break
                    m = self.q.popleft()[1]; self.q_bytes -= len(m.body)
                if m.type == 18:
                    continue                              # metadata updates mid-stream are not forwarded
                if m.type == 9 and is_video_seq_header(m.body):
                    send(chunk_message(6, 9, 0 if self.base_ts is None else max(0, m.ts - self.base_ts) & 0xFFFFFFFF, stream_id, m.body, chunk)); continue
                if m.type == 8 and is_audio_seq_header(m.body):
                    send(chunk_message(4, 8, 0 if self.base_ts is None else max(0, m.ts - self.base_ts) & 0xFFFFFFFF, stream_id, m.body, chunk)); continue
                if self.delay:            # too slow an upload, or back after a drop: jump to a keyframe that is on time
                    if late > self.MAX_QUEUE_SECONDS: skipping = True
                    if (skipping or self.need_keyframe) and not (m.type == 9 and is_video_keyframe(m.body) and late <= 1.5):
                        if skipping and m.type == 9: self.frames_dropped += 1
                        continue
                    skipping = False
                if self.need_keyframe:
                    if m.type != 9 or not is_video_keyframe(m.body): continue
                    self.need_keyframe = False; self.base_ts = m.ts
                ts = m.ts - self.base_ts
                if ts < 0: continue
                send(chunk_message(6 if m.type == 9 else 4, m.type, ts & 0xFFFFFFFF, stream_id, m.body, chunk))
                self.bytes_sent += len(m.body)
                if m.type == 9: self.frames_sent += 1
            if self.stopped.is_set() or ended:
                try:
                    send(chunk_message(3, 20, 0, 0, command('FCUnpublish', 6, None, name), chunk))
                    send(chunk_message(3, 20, 0, 0, command('deleteStream', 7, None, stream_id or 1), chunk))
                except Exception: pass
            return 'ended' if ended else ''
        finally:
            self.sock = None
            try: sock.close()
            except Exception: pass

    def _drain_server(self, r, send):
        """Answer pings and notice when the platform closes the connection."""
        import select
        sock = self.sock
        try:
            while not self.stopped.is_set():
                # platforms stay silent for long stretches while receiving: wait for data, never time out on silence
                if not r.buf and not (hasattr(sock, 'pending') and sock.pending()):
                    ready, _, _ = select.select([sock], [], [], 1.0)
                    if not ready: continue
                m = r.next()
                if m.type == 4 and len(m.body) >= 6 and struct.unpack('>H', m.body[:2])[0] == 6:
                    send(chunk_message(2, 4, 0, 0, b'\x00\x07' + m.body[2:6], 128))
        except Exception:
            pass
