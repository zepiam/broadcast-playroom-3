"""Upload speed test for the relay page: ~10 s of real uploads to Cloudflare's public speed test
(speed.cloudflare.com, nearest city chosen by Cloudflare). If it can't be reached, the page offers
fast.com in the browser and a box to type the number in by hand."""
import http.client, os, ssl, threading, time

HOST = 'speed.cloudflare.com'
CITY_TH = {'BKK': 'กรุงเทพ', 'SIN': 'สิงคโปร์', 'HKG': 'ฮ่องกง', 'NRT': 'โตเกียว', 'KIX': 'โอซาก้า', 'TPE': 'ไทเป',
           'ICN': 'โซล', 'KUL': 'กัวลาลัมเปอร์', 'CGK': 'จาการ์ตา', 'MNL': 'มะนิลา', 'SGN': 'โฮจิมินห์', 'HAN': 'ฮานอย',
           'CNX': 'เชียงใหม่', 'URT': 'สุราษฎร์ธานี', 'PNH': 'พนมเปญ', 'RGN': 'ย่างกุ้ง', 'VTE': 'เวียงจันทน์'}


class SpeedTest:
    def __init__(self, duration=10.0, streams=4, host=HOST, port=443, use_tls=True):
        self.duration = duration; self.streams = streams; self.host, self.port, self.use_tls = host, port, use_tls
        self.lock = threading.Lock(); self.thread = None; self.cancel = threading.Event()
        self.state = {'running': False, 'progress': 0.0, 'mbps_now': 0.0, 'result': None, 'error': '', 'provider': 'cloudflare', 'city': '', 'colo': ''}

    def status(self):
        with self.lock: return dict(self.state)

    def start(self):
        with self.lock:
            if self.state['running']: return self.status()
            self.state.update(running=True, progress=0.0, mbps_now=0.0, result=None, error='', city='', colo='')
        self.cancel.clear()
        self.thread = threading.Thread(target=self._run, name='SpeedTest', daemon=True); self.thread.start()
        return self.status()

    def stop(self): self.cancel.set()

    def _conn(self):
        if self.use_tls: return http.client.HTTPSConnection(self.host, self.port, timeout=8, context=ssl.create_default_context())
        return http.client.HTTPConnection(self.host, self.port, timeout=8)

    def _where(self):
        try:
            c = self._conn(); c.request('GET', '/cdn-cgi/trace', headers={'User-Agent': 'BroadcastPlayroom'})
            txt = c.getresponse().read(4096).decode('utf-8', 'replace'); c.close()
            kv = dict(line.split('=', 1) for line in txt.splitlines() if '=' in line)
            colo = kv.get('colo', '')
            return colo, CITY_TH.get(colo, colo)
        except Exception:
            return '', ''

    def _run(self):
        sent = [0]; lock = threading.Lock(); stop_at = [0.0]; errors = []
        colo, city = self._where()
        with self.lock: self.state.update(colo=colo, city=city)
        piece = os.urandom(64 * 1024); body_size = 8 * 1024 * 1024

        def worker():
            while time.time() < stop_at[0] and not self.cancel.is_set():
                c = None
                try:
                    c = self._conn()
                    c.putrequest('POST', '/__up'); c.putheader('Content-Type', 'application/octet-stream')
                    c.putheader('Content-Length', str(body_size)); c.putheader('User-Agent', 'BroadcastPlayroom'); c.endheaders()
                    left = body_size
                    while left > 0 and time.time() < stop_at[0] and not self.cancel.is_set():
                        n = min(left, len(piece)); c.send(piece[:n]); left -= n
                        with lock: sent[0] += n
                    if left == 0: c.getresponse().read()
                except Exception as e:
                    errors.append(str(e)); time.sleep(0.3)
                finally:
                    try: c and c.close()
                    except Exception: pass

        t0 = time.time(); stop_at[0] = t0 + self.duration
        ws = [threading.Thread(target=worker, daemon=True) for _ in range(self.streams)]
        for w in ws: w.start()
        samples = []; warm = 2.0; last = (t0, 0)
        while time.time() < stop_at[0] and not self.cancel.is_set():
            time.sleep(0.25); now = time.time()
            with lock: s = sent[0]
            inst = (s - last[1]) * 8 / max(0.001, now - last[0]) / 1e6; last = (now, s)
            if now - t0 >= warm: samples.append((now, s))
            with self.lock: self.state.update(progress=min(1.0, (now - t0) / self.duration), mbps_now=round(inst, 1))
        for w in ws: w.join(3)
        mbps = 0.0
        if len(samples) >= 2:
            (ta, sa), (tb, sb) = samples[0], samples[-1]
            mbps = (sb - sa) * 8 / max(0.001, tb - ta) / 1e6
        with self.lock:
            if self.cancel.is_set(): self.state.update(running=False, error='cancelled')
            elif mbps <= 0.05: self.state.update(running=False, progress=1.0, error='unreachable' if errors else 'no-data')
            else: self.state.update(running=False, progress=1.0, result={'upload_mbps': round(mbps, 1), 'provider': 'cloudflare', 'colo': colo, 'city': city, 'at': time.time()})


def platforms_that_fit(upload_mbps, stream_kbps, headroom=0.25):
    """How many copies of a stream_kbps stream fit in upload_mbps, keeping `headroom` free."""
    if not upload_mbps or not stream_kbps: return 0
    per = stream_kbps * 1.05 / 1000.0
    return max(0, int((upload_mbps * (1 - headroom)) // per))
