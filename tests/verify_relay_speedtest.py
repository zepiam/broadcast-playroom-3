"""Speed test logic against a local stand-in for speed.cloudflare.com (no internet): progress, the measured
upload, the city name, the 'unreachable' path, and the platforms-that-fit sum."""
import os, sys, threading, time
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import speed_test

results = []
def check(name, ok, detail=''):
    results.append(bool(ok)); print(('PASS ' if ok else 'FAIL ') + name + (f'  [{detail}]' if detail else ''), flush=True)

RATE = 4_000_000  # bytes/s the fake server accepts (32 Mbps)
class H(BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def do_GET(self):
        body = b'fl=1\ncolo=BKK\nloc=TH\n'
        self.send_response(200); self.send_header('Content-Length', str(len(body))); self.end_headers(); self.wfile.write(body)
    def do_POST(self):
        n = int(self.headers.get('Content-Length', 0)); got = 0; t0 = time.time()
        while got < n:
            d = self.rfile.read(min(65536, n - got))
            if not d: return
            got += len(d)
            ahead = got / (RATE / 4) - (time.time() - t0)       # 4 workers share RATE
            if ahead > 0: time.sleep(ahead)
        self.send_response(200); self.send_header('Content-Length', '0'); self.end_headers()

srv = ThreadingHTTPServer(('127.0.0.1', 0), H); threading.Thread(target=srv.serve_forever, daemon=True).start()
st = speed_test.SpeedTest(duration=5, host='127.0.0.1', port=srv.server_port, use_tls=False)
st.start(); time.sleep(2.5); mid = st.status()
check('progress moves while running', mid['running'] and 0.3 < mid['progress'] < 0.8 and mid['mbps_now'] > 5, str(mid))
check('city name from the server code', mid['city'] == 'กรุงเทพ')
st.thread.join(15); r = st.status()
up = (r.get('result') or {}).get('upload_mbps', 0)
check('measured upload close to the real rate (32 Mbps)', 26 <= up <= 36, str(r))
check('finished, progress full', not r['running'] and r['progress'] == 1.0)
srv.shutdown(); srv.server_close()
dead = speed_test.SpeedTest(duration=3, host='127.0.0.1', port=srv.server_port, use_tls=False)
dead.start(); dead.thread.join(15); d = dead.status()
check('unreachable server -> error, no fake number', d['result'] is None and d['error'] in ('unreachable', 'no-data'), str(d))
check('fits: 40 Mbps at 6160 kbps -> 4', speed_test.platforms_that_fit(40, 6160) == 4)
check('fits: 8 Mbps at 6160 kbps -> 0', speed_test.platforms_that_fit(8, 6160) == 0)
check('fits: 100 Mbps at 3000 kbps -> 23', speed_test.platforms_that_fit(100, 3000) == 23)
print(f'\n{sum(results)}/{len(results)} passed', flush=True)
os._exit(0 if all(results) else 1)
