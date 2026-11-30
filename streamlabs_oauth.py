"""Streamlabs login: open Streamlabs in the browser, the user approves, Streamlabs redirects back to the app.

OAuth 2 authorization code flow (https://dev.streamlabs.com/docs/connecting-to-an-account):
  /api/v2.0/authorize (scope socket.token) -> http://localhost:17565/callback?code=... -> /api/v2.0/token
  -> GET /api/v2.0/socket/token -> the socket token used by streamlabs_alerts.
Needs the program's registered Streamlabs app (client id + secret via bot_oauth_credentials or
BP3_STREAMLABS_CLIENT_ID / BP3_STREAMLABS_CLIENT_SECRET). Until Streamlabs approves the app only its
whitelisted accounts (max 10) can log in.
"""
import json
import logging
import secrets
import time
import urllib.error
import urllib.parse
import urllib.request
import webbrowser
from http.server import BaseHTTPRequestHandler, HTTPServer

from bot_oauth_credentials import get_client_credential

logger = logging.getLogger('streamlabs_oauth')
API_ROOT = 'https://streamlabs.com/api'
# The app may still be on API v1.0 until Streamlabs grants v2.0 access: login uses v2.0 when Streamlabs knows the app there,
# otherwise v1.0. (A v1.0-only app gets "invalid_client" from /api/v2.0/authorize.) Tests may set the three URLs directly.
AUTH_URL = TOKEN_URL = SOCKET_TOKEN_URL = None
REDIRECT_PORT = 17565
REDIRECT_URI = f'http://localhost:{REDIRECT_PORT}/callback'
SCOPES = ['socket.token']
# Streamlabs sits behind a bot filter that refuses Python's default User-Agent (HTTP 403)
UA = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) BroadcastPlayroom/3'


def client_id():
    return get_client_credential('streamlabs', 'DEFAULT_CLIENT_ID')


def client_secret():
    return get_client_credential('streamlabs', 'DEFAULT_CLIENT_SECRET')


def available():
    return bool(client_id() and client_secret())


class _Callback(BaseHTTPRequestHandler):
    def do_GET(self):
        q = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
        if not self.path.startswith('/callback'):
            self.send_response(404); self.end_headers(); return
        if q.get('state', [''])[0] != getattr(self.server, 'oauth_state', None):
            self.server.oauth_error = 'state'; self._page('เข้าสู่ระบบไม่สำเร็จ ลองใหม่จากโปรแกรมอีกครั้ง'); return
        if 'code' in q:
            self.server.oauth_code = q['code'][0]; self._page('เชื่อม Streamlabs แล้ว กลับไปที่โปรแกรมได้เลย')
        else:
            self.server.oauth_error = q.get('error', ['denied'])[0]; self._page('ยกเลิกการเชื่อม Streamlabs แล้ว')

    def _page(self, text):
        body = ('<!doctype html><meta charset="utf-8"><title>Broadcast Playroom</title>'
                '<body style="font-family:sans-serif;background:#1e1f22;color:#f2f3f5;display:flex;align-items:center;justify-content:center;height:90vh">'
                f'<h2>{text}</h2></body>').encode('utf-8')
        self.send_response(200); self.send_header('Content-Type', 'text/html; charset=utf-8')
        self.send_header('Content-Length', str(len(body))); self.end_headers(); self.wfile.write(body)

    def log_message(self, *a):
        pass


def _endpoints(cid):
    if AUTH_URL:
        return AUTH_URL, TOKEN_URL, SOCKET_TOKEN_URL
    import requests
    for ver in ('v2.0', 'v1.0'):
        try:
            r = requests.get(f'{API_ROOT}/{ver}/authorize', params={'client_id': cid, 'redirect_uri': REDIRECT_URI, 'response_type': 'code',
                             'scope': ' '.join(SCOPES)}, headers={'User-Agent': 'Mozilla/5.0'}, allow_redirects=False, timeout=15)
        except Exception:
            continue
        if r.status_code in (200, 302):
            return f'{API_ROOT}/{ver}/authorize', f'{API_ROOT}/{ver}/token', f'{API_ROOT}/{ver}/socket/token'
    raise RuntimeError('Streamlabs ยังไม่รู้จักแอปของโปรแกรม ตรวจการตั้งค่าแอปใน Streamlabs หรือใช้วิธีวาง token แทน')


def _post_form(url, data):
    req = urllib.request.Request(url, data=urllib.parse.urlencode(data).encode('utf-8'), method='POST',
                                 headers={'Accept': 'application/json', 'User-Agent': UA, 'Content-Type': 'application/x-www-form-urlencoded'})
    with urllib.request.urlopen(req, timeout=15) as r:
        return json.loads(r.read().decode('utf-8'))


def _get_json(url, token):
    req = urllib.request.Request(url, headers={'Authorization': f'Bearer {token}', 'Accept': 'application/json', 'User-Agent': UA})
    with urllib.request.urlopen(req, timeout=15) as r:
        return json.loads(r.read().decode('utf-8'))


def login(timeout=300, open_browser=webbrowser.open):
    """Run the whole login. Returns the socket token, or raises with a Thai message."""
    cid, secret = client_id(), client_secret()
    if not (cid and secret):
        raise ValueError('ยังไม่ได้ตั้งค่าแอป Streamlabs ของโปรแกรม ใช้วิธีวาง Socket API Token แทน')
    auth_url, token_url, socket_url = _endpoints(cid)
    state = secrets.token_urlsafe(24)
    try:
        server = HTTPServer(('127.0.0.1', REDIRECT_PORT), _Callback)
    except OSError:
        raise RuntimeError(f'พอร์ต {REDIRECT_PORT} ถูกโปรแกรมอื่นใช้อยู่ ปิดหน้าต่างเข้าสู่ระบบที่ค้างไว้แล้วลองใหม่ หรือใช้วิธีวาง token')
    server.oauth_code = None; server.oauth_error = None; server.oauth_state = state; server.timeout = 1
    try:
        url = auth_url + '?' + urllib.parse.urlencode({'client_id': cid, 'redirect_uri': REDIRECT_URI, 'response_type': 'code',
                                                        'scope': ' '.join(SCOPES), 'state': state})
        open_browser(url)
        deadline = time.time() + timeout
        while time.time() < deadline and not (server.oauth_code or server.oauth_error):
            server.handle_request()
    finally:
        server.server_close()
    if server.oauth_error:
        raise PermissionError('ยกเลิกการเชื่อม Streamlabs แล้ว' if server.oauth_error != 'state' else 'เข้าสู่ระบบไม่สำเร็จ ลองใหม่อีกครั้ง')
    if not server.oauth_code:
        raise TimeoutError('หมดเวลารอเข้าสู่ระบบ Streamlabs')
    try:
        tok = _post_form(token_url, {'grant_type': 'authorization_code', 'client_id': cid, 'client_secret': secret,
                                     'redirect_uri': REDIRECT_URI, 'code': server.oauth_code})
        access = tok.get('access_token')
        if not access:
            raise RuntimeError('no access token')
        socket_token = (_get_json(socket_url + '?' + urllib.parse.urlencode({'access_token': access}), access) or {}).get('socket_token')
    except urllib.error.HTTPError as e:
        step = 'socket token' if 'socket' in str(getattr(e, 'url', '') or e.geturl() or '') else 'token exchange'
        body = ''
        try: body = e.read().decode('utf-8', 'replace')[:160]
        except Exception: pass
        logger.error('Streamlabs %s failed: HTTP %s %s', step, e.code, body)
        raise RuntimeError(f'Streamlabs ตอบกลับ HTTP {e.code} ตอน{"ขอ socket token" if step == "socket token" else "แลกสิทธิ์"}')
    except Exception as e:
        logger.error('Streamlabs token exchange failed: %s', e)
        raise RuntimeError('ขอสิทธิ์จาก Streamlabs ไม่สำเร็จ')
    if not socket_token:
        raise RuntimeError('Streamlabs ไม่ได้ส่ง socket token มา')
    return socket_token
