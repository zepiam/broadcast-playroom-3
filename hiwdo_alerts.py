"""Hiwdo -> our own donation alert (the same one EasyDonate uses), through the BP3 Hiwdo relay (server/hiwdo-relay).

Hiwdo only sends webhooks (HTTP POST to a public https URL), which can't reach this PC. The relay receives them and
holds them; this module asks the relay for them with a "long pull" (the request waits up to 25 s on the relay and
answers the moment a donation arrives), so alerts show at once without asking every few seconds.

Trust: the relay is only a mailbox. It never sees the streamer's Hiwdo secret. Every donation is checked here with
HMAC-SHA256 over the exact bytes Hiwdo sent (header "X-Hiwdo-Signature: sha256=<hex>"); anything that fails is
dropped, so nobody can fake a donation through the relay.

Pieces kept on this PC (Windows DPAPI, like the EasyDonate key): the relay address, a random read key (the webhook
URL is derived from it one way on the relay) and the Hiwdo secret. Donation refs already shown are kept in a small
plain file so a restart never shows the same donation twice.
"""
import base64
import hashlib
import hmac
import json
import os
import re
import secrets
import tempfile
import threading
import time
from pathlib import Path
from urllib.parse import urlparse

# Address of the relay the owner runs (server/hiwdo-relay, hosted by a friend). Users can still type another one.
DEFAULT_RELAY_URL = 'https://bp-relay.mylive.in.th'
RELAY_API = 1
PULL_WAIT = 25              # seconds the relay may hold a pull open
PULL_TIMEOUT = PULL_WAIT + 15
STALE_SECONDS = 15 * 60     # a donation older than this when it arrives (BP3 was closed) is not shown as an alert
SEEN_KEEP = 1000
BACKOFF = (2, 5, 10, 30, 60)
SECRET_RE = re.compile(r'^hw_[A-Za-z0-9_-]{8,200}$')
TEST_NAMES = {'ทดสอบจาก Hiwdo', 'ทดสอบจาก BP3'}


class RelayError(Exception):
    pass


class _Relay:
    """HTTP calls to the relay (replaced by a fake in tests)."""

    def __init__(self, base_url):
        self.base = base_url.rstrip('/')

    def _req(self, method, path, key=None, timeout=15, **kw):
        import requests
        headers = {'Accept': 'application/json', 'User-Agent': 'BroadcastPlayroom3-Hiwdo/1'}
        if key:
            headers['Authorization'] = 'Bearer ' + key
        try:
            r = requests.request(method, self.base + path, headers={**headers, **kw.pop('headers', {})}, timeout=timeout, **kw)
        except requests.exceptions.Timeout:
            raise RelayError('เซิร์ฟเวอร์รับโดเนทตอบช้าเกินไป')
        except requests.exceptions.RequestException:
            raise RelayError('ติดต่อเซิร์ฟเวอร์รับโดเนทไม่ได้')
        if r.status_code == 429:
            raise RelayError('เรียกเซิร์ฟเวอร์รับโดเนทถี่เกินไป')
        try:
            body = r.json()
        except ValueError:
            body = None
        if r.status_code != 200 or not isinstance(body, dict):
            raise RelayError(f'เซิร์ฟเวอร์รับโดเนทตอบกลับ HTTP {r.status_code}')
        return body

    def health(self):
        return self._req('GET', '/health')

    def status(self, key):
        return self._req('GET', '/bp3/status', key)

    def pull(self, key, after, wait):
        return self._req('GET', '/bp3/pull', key, timeout=wait + 15, params={'after': str(int(after)), 'wait': str(int(wait))})

    def post_webhook(self, path, body, signature):
        return self._req('POST', path, data=body, headers={'Content-Type': 'application/json', 'X-Hiwdo-Signature': signature})


def normalize_relay_url(value):
    url = str(value or '').strip().rstrip('/')
    if not url:
        raise ValueError('ใส่ที่อยู่เซิร์ฟเวอร์รับโดเนท')
    parts = urlparse(url)
    local = parts.hostname in ('127.0.0.1', 'localhost')
    if parts.scheme not in ('https', 'http') or not parts.hostname or (parts.scheme == 'http' and not local) or parts.query or parts.fragment:
        raise ValueError('ที่อยู่เซิร์ฟเวอร์ต้องขึ้นต้นด้วย https://')
    return url


def verify(body_bytes, signature, secret):
    """True when `signature` is Hiwdo's HMAC-SHA256 of the exact body with this secret."""
    m = re.fullmatch(r'sha256=([0-9a-fA-F]{64})', str(signature or '').strip())
    if not m or not secret:
        return False
    expected = hmac.new(secret.encode('utf-8'), body_bytes, hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected, m.group(1).lower())


def decode(body_bytes):
    """Hiwdo body {"data": base64(JSON)} -> the donation dict (or None)."""
    try:
        outer = json.loads(body_bytes.decode('utf-8'))
        data = outer.get('data') if isinstance(outer, dict) else None
        inner = json.loads(base64.b64decode(data, validate=False).decode('utf-8')) if isinstance(data, str) else None
        return inner if isinstance(inner, dict) else None
    except (ValueError, TypeError, UnicodeDecodeError):
        return None


def normalize(d):
    ref = str(d.get('ref') or '').strip()
    if not ref:
        return None
    name = str(d.get('donatorName') or '').strip() or 'ไม่ระบุชื่อ'
    try:
        amount = float(d.get('amount') or 0)
    except (TypeError, ValueError):
        amount = 0.0
    try:
        t = float(d.get('time') or 0)
        t = t / 1000 if t > 1e11 else t
    except (TypeError, ValueError):
        t = 0.0
    whole = amount == int(amount)
    return {'ref': ref[:80], 'name': name[:80], 'amount': amount, 'message': str(d.get('message') or '').strip()[:500],
            'amountText': f'฿{amount:,.0f}' if whole else f'฿{amount:,.2f}',
            'method': str(d.get('paymentMethod') or '')[:30], 'time': t}


class HiwdoAlerts:
    def __init__(self, path, publish, protect=None, unprotect=None, relay_factory=_Relay, now=time.time):
        self.path = Path(path); self.seen_path = self.path.with_name('hiwdo_seen.json')
        self.publish = publish; self.relay_factory = relay_factory; self.now = now
        self.lock = threading.RLock(); self.stopped = threading.Event(); self.wake = threading.Event(); self.thread = None
        self.relay_url = ''; self.read_key = ''; self.secret = ''; self.webhook_url = ''
        self.state = 'disabled'; self.error = ''; self.generation = 0; self.after = 0
        self.last_ok = 0.0; self.last_donation = 0.0; self.bad_signatures = 0; self.skipped_old = 0
        self.seen = []; self.seen_set = set()
        if protect is None or unprotect is None:
            try:
                import win32crypt
                protect = lambda data: win32crypt.CryptProtectData(data, 'Broadcast Playroom Hiwdo', None, None, None, 0)
                unprotect = lambda data: win32crypt.CryptUnprotectData(data, None, None, None, 0)[1]
            except Exception:
                protect = unprotect = None
        self.protect = protect; self.unprotect = unprotect
        try:
            if self.path.exists() and self.unprotect:
                v = json.loads(self.unprotect(self.path.read_bytes()).decode('utf-8'))
                self.relay_url = str(v.get('relay_url') or ''); self.read_key = str(v.get('read_key') or '')
                self.secret = str(v.get('secret') or ''); self.webhook_url = str(v.get('webhook_url') or '')
                if self.relay_url and self.read_key:
                    self.state = 'waiting' if self.secret else 'setup'
        except Exception:
            self.state = 'error'; self.error = 'อ่านการตั้งค่า Hiwdo ไม่ได้'
        try:
            v = json.loads(self.seen_path.read_text(encoding='utf-8'))
            self.seen = [str(x) for x in v.get('refs', [])][-SEEN_KEEP:]; self.seen_set = set(self.seen)
            self.last_donation = float(v.get('last_donation') or 0)
        except Exception:
            pass

    # ---- public --------------------------------------------------------------------------------------------------
    def public(self):
        with self.lock:
            return {'connected': bool(self.secret and self.read_key), 'state': self.state, 'error': self.error,
                    'relay_url': self.relay_url or DEFAULT_RELAY_URL, 'default_relay_url': DEFAULT_RELAY_URL,
                    'webhook_url': self.webhook_url if self.read_key else '', 'last_ok': self.last_ok,
                    'last_donation': self.last_donation, 'bad_signatures': self.bad_signatures,
                    'skipped_old': self.skipped_old, 'can_store': bool(self.protect)}

    def prepare(self, relay_url=''):
        """Step 1: make (or keep) this PC's read key and get the webhook URL to paste into Hiwdo."""
        url = normalize_relay_url(relay_url or self.relay_url or DEFAULT_RELAY_URL)
        if not self.protect:
            raise ValueError('เครื่องนี้เก็บการตั้งค่าแบบเข้ารหัสไม่ได้')
        relay = self.relay_factory(url)
        health = relay.health()
        if health.get('service') != 'bp3-hiwdo-relay':
            raise ValueError('ที่อยู่นี้ไม่ใช่เซิร์ฟเวอร์รับโดเนทของ BP3')
        if int(health.get('api') or 0) != RELAY_API:
            raise ValueError('เซิร์ฟเวอร์รับโดเนทเป็นรุ่นที่โปรแกรมนี้ใช้ไม่ได้')
        with self.lock:
            key = self.read_key if (self.read_key and url == self.relay_url) else secrets.token_urlsafe(32)
        st = relay.status(key)
        path = str(st.get('webhookPath') or '')
        if not re.fullmatch(r'/hiwdo/[0-9a-f]{32}', path):
            raise ValueError('เซิร์ฟเวอร์รับโดเนทตอบกลับไม่ถูกต้อง')
        with self.lock:
            changed = key != self.read_key
            self.relay_url = url; self.read_key = key; self.webhook_url = url + path
            if changed:
                self.secret = ''; self.after = 0
            self.state = 'waiting' if self.secret else 'setup'; self.error = ''; self.generation += 1
            self._store()
        if self.secret:
            self.start(); self.wake.set()
        return self.public()

    def connect(self, secret):
        """Step 2: the secret Hiwdo shows for that webhook URL."""
        secret = str(secret or '').strip()
        if not SECRET_RE.match(secret):
            raise ValueError('ใส่ Secret ของ Hiwdo ที่ขึ้นต้นด้วย hw_')
        with self.lock:
            if not self.read_key:
                raise ValueError('กดสร้างลิงก์ Webhook ก่อน')
            self.secret = secret; self.state = 'waiting'; self.error = ''; self.bad_signatures = 0; self.generation += 1
            self._store()
        self.start(); self.wake.set()
        return self.public()

    def disconnect(self):
        with self.lock:
            self.read_key = ''; self.secret = ''; self.webhook_url = ''; self.state = 'disabled'; self.error = ''
            self.generation += 1; self.after = 0; self.bad_signatures = 0
        for p in (self.path,):
            try:
                p.unlink()
            except OSError:
                pass
        self.wake.set()
        return self.public()

    def send_test(self):
        """Signs a sample donation with this PC's secret and posts it to our own webhook URL on the relay: checks
        the relay, the URL and the secret end to end without Hiwdo. It shows as a normal (test) alert."""
        with self.lock:
            url, key, secret, webhook = self.relay_url, self.read_key, self.secret, self.webhook_url
        if not (url and key and secret and webhook):
            raise ValueError('เชื่อมต่อ Hiwdo ให้ครบก่อน')
        donation = {'ref': secrets.token_hex(16), 'donatorName': 'ทดสอบจาก BP3', 'amount': 100,
                    'message': 'ทดสอบการเชื่อมต่อ', 'paymentMethod': 'other', 'time': int(self.now() * 1000)}
        body = json.dumps({'data': base64.b64encode(json.dumps(donation, ensure_ascii=False).encode('utf-8')).decode('ascii')},
                          separators=(',', ':')).encode('utf-8')
        sig = 'sha256=' + hmac.new(secret.encode('utf-8'), body, hashlib.sha256).hexdigest()
        self.relay_factory(url).post_webhook(webhook[len(url):], body, sig)
        return {'ok': True}

    def start(self):
        with self.lock:
            if self.thread and self.thread.is_alive():
                return
            self.stopped.clear()
            self.thread = threading.Thread(target=self._run, name='Hiwdo-alerts', daemon=True); self.thread.start()

    def stop(self):
        self.stopped.set(); self.wake.set()

    # ---- internals -----------------------------------------------------------------------------------------------
    def _store(self):
        blob = self.protect(json.dumps({'relay_url': self.relay_url, 'read_key': self.read_key, 'secret': self.secret,
                                        'webhook_url': self.webhook_url}, ensure_ascii=False).encode('utf-8'))
        self._write(self.path, blob)

    def _save_seen(self):
        try:
            self._write(self.seen_path, json.dumps({'refs': self.seen[-SEEN_KEEP:], 'last_donation': self.last_donation}).encode('utf-8'))
        except OSError:
            pass

    @staticmethod
    def _write(path, blob):
        path.parent.mkdir(parents=True, exist_ok=True); temp = None
        try:
            with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as f:
                temp = f.name; f.write(blob)
            os.replace(temp, path); temp = None
        finally:
            if temp and os.path.exists(temp):
                os.unlink(temp)

    def handle(self, items):
        """Checks, de-duplicates and publishes pulled items. Returns the alerts published."""
        out = []
        with self.lock:
            secret = self.secret
        for it in items:
            try:
                body = base64.b64decode(str(it.get('body') or ''), validate=False)
            except (ValueError, TypeError):
                continue
            if not verify(body, it.get('signature'), secret):
                with self.lock:
                    self.bad_signatures += 1
                continue
            d = decode(body)
            n = normalize(d) if d else None
            if not n:
                continue
            with self.lock:
                self.bad_signatures = 0
                if n['ref'] in self.seen_set:
                    continue
                self.seen.append(n['ref']); self.seen_set.add(n['ref'])
                while len(self.seen) > SEEN_KEEP:
                    self.seen_set.discard(self.seen.pop(0))
                self.last_donation = self.now()
                if n['time'] and n['time'] < self.now() - STALE_SECONDS:
                    self.skipped_old += 1        # arrived late (the app was closed): not an alert any more
                    continue
            test = n['name'] in TEST_NAMES
            pid = 'hiwdo:' + n['ref']
            # same alert as EasyDonate donations (one design for all donation services); `source` tells them apart
            payload = {'id': pid, 'event': 'donation', 'platform': 'easydonate', 'source': 'hiwdo', 'username': n['name'], 'amount': n['amount'],
                       'amountText': n['amountText'], 'text': n['message'], 'channel': n['method']}
            if test:
                payload['test'] = True
            try:
                self.publish({'event': 'EVENT_ALERT', 'id': pid, 'client': 'hiwdo', 'payload': payload})
            except Exception:
                pass
            out.append(payload)
        self._save_seen()
        return out

    def poll_once(self, wait=PULL_WAIT):
        with self.lock:
            url, key, secret, gen, after = self.relay_url, self.read_key, self.secret, self.generation, self.after
        if not (url and key and secret):
            return None
        try:
            res = self.relay_factory(url).pull(key, after, wait)
        except Exception as e:
            with self.lock:
                if gen == self.generation:
                    self.state = 'error'; self.error = str(e)[:200] or 'ติดต่อเซิร์ฟเวอร์รับโดเนทไม่ได้'
            return False
        items = [x for x in (res.get('items') or []) if isinstance(x, dict)]
        with self.lock:
            if gen != self.generation:
                return True
            self.state = 'connected'; self.error = ''; self.last_ok = self.now()
        self.handle(items)
        ids = [int(x.get('id') or 0) for x in items]
        with self.lock:
            if gen == self.generation and ids:
                self.after = max(self.after, max(ids))   # the next pull tells the relay these are done (it deletes them)
            if self.bad_signatures and gen == self.generation:
                self.state = 'error'; self.error = 'Secret ไม่ตรงกับลิงก์ Webhook นี้ ลองคัดลอก Secret จากหน้า Webhook ของ Hiwdo มาใหม่'
        return True

    def _run(self):
        fails = 0
        while not self.stopped.is_set():
            with self.lock:
                ready = bool(self.relay_url and self.read_key and self.secret)
            if not ready:
                self.wake.wait(30); self.wake.clear(); continue
            started = time.monotonic()
            ok = self.poll_once()
            if ok is False:
                delay = BACKOFF[min(fails, len(BACKOFF) - 1)]; fails += 1
                self.wake.wait(delay); self.wake.clear()
            else:
                fails = 0
                if time.monotonic() - started < 1:   # never spin if something cuts long pulls short
                    self.stopped.wait(1)
