"""EasyDonate -> our own alerts. Read-only: polls the streamer's newest donations with their API key.

EasyDonate has no webhook/websocket for this, so we poll GET /api/v1/donations (rate limit 60/min; we use 6/min).
The first poll after connecting only remembers what already exists, so old donations never pop up.
Each new donation is published as an EVENT_ALERT {platform:'easydonate', event:'donation'}; the main window also
saves it to the donor's User Manager entry. The API key is stored with Windows DPAPI (like the OBS password).
"""
import json
import os
import secrets
import tempfile
import threading
import time
from datetime import datetime
from pathlib import Path

BASE_URL = 'https://api.easydonate.app/api/v1'
POLL_SECONDS = 10
PAGE_SIZE = 20


class _Client:
    def __init__(self, api_key):
        self.headers = {'Authorization': f'Bearer {api_key}', 'Accept': 'application/json'}

    def _get(self, path, params=None):
        import requests
        r = requests.get(BASE_URL + path, headers=self.headers, params=params, timeout=15)
        if r.status_code in (401, 403):
            raise PermissionError('API key ไม่ถูกต้อง หรือไม่มีสิทธิ์ read:donations')
        if r.status_code == 429:
            raise RuntimeError('เรียก EasyDonate ถี่เกินไป')
        if r.status_code != 200:
            raise RuntimeError(f'EasyDonate ตอบกลับ HTTP {r.status_code}')
        body = r.json()
        return body.get('data') if isinstance(body, dict) and 'data' in body else body

    def me(self):
        return self._get('/me')

    def donations(self):
        return self._get('/donations', {'page': 1, 'size': PAGE_SIZE})


def _items(data):
    if isinstance(data, list):
        return data
    if isinstance(data, dict):
        for k in ('histories', 'items', 'data', 'donations', 'results'):
            if isinstance(data.get(k), list):
                return data[k]
    return []


def _ts(value):
    """createdAt as epoch seconds (accepts ISO strings or epoch s/ms)."""
    if value in (None, ''):
        return None
    try:
        v = float(value)
        return v / 1000 if v > 1e11 else v
    except (TypeError, ValueError):
        pass
    try:
        return datetime.fromisoformat(str(value).replace('Z', '+00:00')).timestamp()
    except ValueError:
        return None


def normalize(item):
    if not isinstance(item, dict):
        return None
    name = str(item.get('donatorName') or item.get('donator_name') or item.get('name') or item.get('displayName') or '').strip() or 'ผู้สนับสนุน'
    try:
        amount = float(item.get('amount') or 0)
    except (TypeError, ValueError):
        amount = 0.0
    # documented record (Inbound Donations API): id, referenceNo, donatorName, donateMessage, amount, createdAt
    message = str(item.get('donateMessage') or item.get('message') or item.get('comment') or item.get('text') or '').strip()
    created = item.get('createdAt') or item.get('created_at') or item.get('date')
    ident = item.get('id') or item.get('_id') or item.get('referenceNo') or item.get('donateId') or item.get('transactionId')
    if not ident:
        ident = f'{created}|{name}|{amount}'
    whole = amount == int(amount)
    return {'id': str(ident), 'name': name[:80], 'amount': amount, 'message': message[:500],
            'amountText': f'฿{amount:,.0f}' if whole else f'฿{amount:,.2f}',
            'channel': str(item.get('channelName') or item.get('channel') or ''), 'created': _ts(created)}


class EasyDonateAlerts:
    def __init__(self, path, publish, protect=None, unprotect=None, client_factory=_Client, interval=POLL_SECONDS):
        self.path = Path(path); self.publish = publish; self.client_factory = client_factory; self.interval = interval
        self.lock = threading.RLock(); self.wake = threading.Event(); self.stopped = threading.Event(); self.thread = None
        self.api_key = ''; self.account = ''; self.state = 'disabled'; self.error = ''; self.last_poll = 0
        self.seen = set(); self.seen_order = []; self.baseline = False; self.connected_at = 0; self.generation = 0
        self.fields = []   # field names of the newest donation record (names only, never values)
        if protect is None or unprotect is None:
            try:
                import win32crypt
                protect = lambda data: win32crypt.CryptProtectData(data, 'Broadcast Playroom EasyDonate', None, None, None, 0)
                unprotect = lambda data: win32crypt.CryptUnprotectData(data, None, None, None, 0)[1]
            except Exception:
                protect = unprotect = None
        self.protect = protect; self.unprotect = unprotect
        try:
            if self.path.exists() and self.unprotect:
                value = json.loads(self.unprotect(self.path.read_bytes()).decode('utf-8'))
                self.api_key = str(value.get('api_key') or ''); self.account = str(value.get('account') or '')
                if self.api_key:
                    self.state = 'waiting'; self.connected_at = time.time()
        except Exception:
            self.state = 'error'; self.error = 'อ่านการตั้งค่า EasyDonate ไม่ได้'

    # ---- public ----
    def public(self):
        with self.lock:
            return {'connected': bool(self.api_key), 'state': self.state, 'account': self.account, 'error': self.error,
                    'last_poll': self.last_poll, 'can_store': bool(self.protect), 'fields': list(self.fields)}

    def connect(self, api_key):
        api_key = str(api_key or '').strip()
        if not api_key or len(api_key) > 512 or any(c.isspace() for c in api_key):
            raise ValueError('ใส่ API key ของ EasyDonate')
        if not self.protect:
            raise ValueError('เครื่องนี้เก็บ API key แบบเข้ารหัสไม่ได้')
        client = self.client_factory(api_key)
        try:
            me = client.me()                              # needs read:profile (only used to show the account name)
        except PermissionError:
            client.donations()                            # key without read:profile: read:donations is what matters (raises if missing)
            me = None
        account = ''
        if isinstance(me, dict):
            account = str(me.get('username') or me.get('displayName') or me.get('name') or me.get('id') or '')
        self._store({'api_key': api_key, 'account': account})
        with self.lock:
            self.api_key = api_key; self.account = account; self.state = 'waiting'; self.error = ''
            self.baseline = False; self.seen.clear(); self.seen_order.clear(); self.connected_at = time.time(); self.generation += 1
        self.start(); self.wake.set()
        return self.public()

    def test(self):
        """'Test connection' button. EasyDonate cannot send a test donation, so this asks it right now with the saved key
        and replays the newest real donation (or a sample when there is none) as a one-off test alert on OBS.
        Test alerts are never saved to the User Manager and never change what counts as already alerted."""
        with self.lock:
            key, account = self.api_key, self.account
        if not key:
            raise ValueError('เชื่อมต่อ EasyDonate ก่อน')
        try:
            raw = _items(self.client_factory(key).donations())
        except PermissionError as e:
            raise ValueError(str(e))
        except Exception as e:
            raise ValueError(str(e)[:200] or 'เชื่อมต่อ EasyDonate ไม่ได้')
        items = [x for x in (normalize(i) for i in raw) if x]
        latest = items[0] if items else None          # the API lists newest first
        with self.lock:
            if self.api_key == key:
                self.state = 'connected'; self.error = ''; self.last_poll = time.time()
        d = latest or {'name': 'ทดสอบจาก BP3', 'amount': 100.0, 'amountText': '฿100', 'message': 'ทดสอบการเชื่อมต่อ', 'channel': ''}
        pid = 'easydonate:test:' + secrets.token_hex(8)
        payload = {'id': pid, 'event': 'donation', 'platform': 'easydonate', 'username': d['name'], 'amount': d['amount'],
                   'amountText': d['amountText'], 'text': d['message'], 'channel': d['channel'], 'test': True}
        try:
            self.publish({'event': 'EVENT_ALERT', 'id': pid, 'client': 'easydonate', 'payload': payload})
        except Exception:
            pass
        return {'ok': True, 'account': account, 'count': len(items),
                'latest': {'name': latest['name'], 'amountText': latest['amountText'], 'created': latest['created']} if latest else None}

    def disconnect(self):
        with self.lock:
            self.api_key = ''; self.account = ''; self.state = 'disabled'; self.error = ''; self.generation += 1
            self.baseline = False; self.seen.clear(); self.seen_order.clear()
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
            self.thread = threading.Thread(target=self._run, name='EasyDonate-alerts', daemon=True); self.thread.start()

    def stop(self):
        self.stopped.set(); self.wake.set()

    # ---- internals ----
    def _store(self, value):
        blob = self.protect(json.dumps(value, ensure_ascii=False).encode('utf-8'))
        self.path.parent.mkdir(parents=True, exist_ok=True); temp = None
        try:
            with tempfile.NamedTemporaryFile(dir=self.path.parent, delete=False) as f:
                temp = f.name; f.write(blob)
            os.replace(temp, self.path); temp = None
        finally:
            if temp and os.path.exists(temp):
                os.unlink(temp)

    def _remember(self, ident):
        self.seen.add(ident); self.seen_order.append(ident)
        while len(self.seen_order) > 500:
            self.seen.discard(self.seen_order.pop(0))

    def poll_once(self):
        with self.lock:
            key, gen = self.api_key, self.generation
        if not key:
            return []
        try:
            raw_items = _items(self.client_factory(key).donations())
            if raw_items and isinstance(raw_items[0], dict):
                with self.lock: self.fields = sorted(raw_items[0].keys())[:40]
            items = [x for x in (normalize(i) for i in raw_items) if x]
        except PermissionError as e:
            with self.lock:
                if gen == self.generation: self.state = 'error'; self.error = str(e)
            return []
        except Exception as e:
            with self.lock:
                if gen == self.generation: self.state = 'error'; self.error = str(e)[:200] or 'เชื่อมต่อ EasyDonate ไม่ได้'
            return []
        fresh = []
        with self.lock:
            if gen != self.generation:
                return []
            self.state = 'connected'; self.error = ''; self.last_poll = time.time()
            if not self.baseline:
                # first look after connecting/starting: remember what is already there, alert nothing
                for it in items: self._remember(it['id'])
                self.baseline = True
                return []
            for it in reversed(items):              # API lists newest first -> alert oldest first
                if it['id'] in self.seen:
                    continue
                self._remember(it['id'])
                if it['created'] and it['created'] < self.connected_at - 120:
                    continue                         # an old donation that slid into the page, not a new one
                fresh.append(it)
        for it in fresh:
            payload = {'id': 'easydonate:' + it['id'], 'event': 'donation', 'platform': 'easydonate', 'username': it['name'],
                       'amount': it['amount'], 'amountText': it['amountText'], 'text': it['message'], 'channel': it['channel']}
            try:
                self.publish({'event': 'EVENT_ALERT', 'id': 'easydonate:' + it['id'], 'client': 'easydonate', 'payload': payload})
            except Exception:
                pass
        return fresh

    def _run(self):
        while not self.stopped.is_set():
            if self.api_key:
                self.poll_once()
            self.wake.wait(self.interval); self.wake.clear()
