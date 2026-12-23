"""Server keep-alive: plain GET replies reuse one connection; anything else still closes it."""
import http.client, json, os, socket, sys, tempfile, threading, time
from pathlib import Path
sys.dont_write_bytecode = True; sys.stdout.reconfigure(encoding='utf-8', errors='replace')
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import launch_dev
from http.server import ThreadingHTTPServer
tmp = tempfile.mkdtemp()
launch_dev.LAYOUT_FILE = str(Path(tmp) / 'layout.json'); launch_dev._LAYOUT_CACHE = None
launch_dev._get_user_roster_paths = lambda _p=Path(tmp) / 'user_roster.json': [_p]
launch_dev._save_user_roster = lambda data: None
srv = ThreadingHTTPServer(('127.0.0.1', 0), launch_dev.QuietHandler); threading.Thread(target=srv.serve_forever, daemon=True).start()
PORT = srv.server_port
res = []
def check(name, ok):
    res.append(bool(ok)); print(('PASS ' if ok else 'FAIL ') + name, flush=True)

c = http.client.HTTPConnection('127.0.0.1', PORT, timeout=10)
socks = set()
for path in ['/api/status', '/api/messages?last_id=0&pid=ka', '/api/overlay/events', '/index.html', '/overlay_transport.js', '/api/status']:
    c.request('GET', path); r = c.getresponse(); body = r.read()
    socks.add(c.sock.getsockname() if c.sock else None)
    ok = r.status == 200 and len(body) == int(r.getheader('Content-Length') or -1) and (r.getheader('Connection') or '').lower() != 'close'
    check(f'GET {path} -> {r.status}, {len(body)} bytes, kept open', ok)
check('6 GETs went over ONE connection', len(socks) == 1 and None not in socks)

c.request('GET', '/no/such/file.xyz'); r = c.getresponse(); r.read()
check(f'404 reply closes the connection ({r.status}, Connection={r.getheader("Connection")})', (r.getheader('Connection') or '').lower() == 'close')

c = http.client.HTTPConnection('127.0.0.1', PORT, timeout=10)
body = json.dumps({'platform': 'twitch', 'author': 'ka', 'text': 'keepalive test'}).encode()
c.request('POST', '/api/messages/inject', body=body, headers={'Content-Type': 'application/json'}); r = c.getresponse(); data = r.read()
check(f'POST works and closes ({r.status}, Connection={r.getheader("Connection")})', r.status == 200 and json.loads(data).get('success') and (r.getheader('Connection') or '').lower() == 'close')

c = http.client.HTTPConnection('127.0.0.1', PORT, timeout=10)
c.request('GET', '/api/messages?last_id=0&pid=ka'); r = c.getresponse(); msgs = json.loads(r.read())['messages']
check('injected message readable over a fresh kept connection', any(m.get('text') == 'keepalive test' for m in msgs))
c.request('GET', '/api/status'); r = c.getresponse(); r.read(); check('second request on that connection ok', r.status == 200)

# HTTP/1.0 client still gets a normal closed reply
s = socket.create_connection(('127.0.0.1', PORT), timeout=10); s.sendall(b'GET /api/status HTTP/1.0\r\nHost: localhost\r\n\r\n')
buf = b''
while True:
    d = s.recv(65536)
    if not d: break
    buf += d
check('HTTP/1.0 request answered and closed by the server', buf.startswith(b'HTTP/1.1 200') and b'\r\n\r\n' in buf)

# idle kept connection is closed by the server after the timeout (shortened for the test)
launch_dev.QuietHandler.timeout = 2
c = http.client.HTTPConnection('127.0.0.1', PORT, timeout=10); c.request('GET', '/api/status'); c.getresponse().read()
time.sleep(3.5)
try:
    c.sock.settimeout(2); closed = c.sock.recv(1) == b''
except Exception: closed = True
check('idle kept connection closed by server after its timeout', closed)
launch_dev.QuietHandler.timeout = 120

# many polls: few sockets
import psutil
before = sum(1 for x in psutil.net_connections('tcp') if x.laddr and x.laddr.port == PORT or (x.raddr and x.raddr.port == PORT))
c = http.client.HTTPConnection('127.0.0.1', PORT, timeout=10)
for _ in range(300): c.request('GET', '/api/overlay/events'); c.getresponse().read()
after = sum(1 for x in psutil.net_connections('tcp') if x.laddr and x.laddr.port == PORT or (x.raddr and x.raddr.port == PORT))
check(f'300 polls leave few sockets ({before} -> {after})', after - before < 10)
srv.shutdown()
print('ALL PASS' if all(res) else 'SOME FAILED'); os._exit(0 if all(res) else 1)
