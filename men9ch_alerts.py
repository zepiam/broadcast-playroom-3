"""men9ch.com -> our own alerts and the Goal bar. The owner's own site, so this is hidden on every other PC.

Shown only when the data folder holds a file named men9ch.enable (made once on the owner's PC, never shipped).
Read-only: polls GET https://men9ch.com/api/bp3/donations with a secret the owner pastes (kept with Windows DPAPI).
Nothing is ever sent back to the site; the site keeps showing only its own total.

- The first call after connecting or starting asks without a cursor: it only learns the goal and where "now" is,
  so old donations never pop up (also after a restart).
- TrueMoney: counted when redeemed; the donor fills in name and message a few seconds later, so we wait for
  completed_at up to NAME_WAIT seconds before the alert.
- Slip transfers ("แจ้งโอน"): alert at once while still pending (the owner's choice); the amount shows grey on the
  Goal bar until the owner approves it on the site. Approving or rejecting never alerts again.
- Alerts go out as the donation alert (platform easydonate, source men9ch). They never add to BP3's own goal
  totals: the site's goal already counts them, and the Goal bar adds the site's latest total itself.
"""
import json
import os
import secrets
import tempfile
import threading
import time
from pathlib import Path

BASE_URL = 'https://www.men9ch.com'
FEED_PATH = '/api/bp3/donations'
POLL_SECONDS = 7
NAME_WAIT = 60
RETRY_FIRST, RETRY_MAX, RATE_WAIT = 5, 60, 60   # site down or restarting: 5 s, doubling to 60 s, never giving up
CATCH_UP = 600   # after BP3 itself restarts: donations from the last 10 minutes still alert, older ones only count
UNLOCK_NAME = 'men9ch.enable'


def _base_url():
    # test runs only (BP3_TEST_ISOLATE=1): a fake site on this PC; a normal run always talks to men9ch.com
    if os.environ.get('BP3_TEST_ISOLATE') == '1' and os.environ.get('BP3_MEN9CH_URL', '').startswith('http://127.0.0.1:'):
        return os.environ['BP3_MEN9CH_URL']
    return BASE_URL


class RateLimited(RuntimeError):
    pass


class BadCursor(RuntimeError):
    pass


class _Client:
    def __init__(self, secret, base_url=None):
        base_url = base_url or _base_url()
        self.headers = {'Authorization': f'Bearer {secret}', 'Accept': 'application/json', 'User-Agent': 'BroadcastPlayroom3'}
        self.url = base_url.rstrip('/') + FEED_PATH

    def feed(self, since=None):
        import requests
        r = requests.get(self.url, headers=self.headers, params={'since': since} if since else None, timeout=15)
        if r.status_code in (401, 403):
            raise PermissionError('รหัสลับใช้ไม่ได้แล้ว กดตัดการเชื่อมต่อ แล้ววางรหัสใหม่จากหน้า Donate Goal ของเว็บ')
        if r.status_code == 429:
            raise RateLimited('men9ch ขอให้รอสักครู่ จะลองใหม่เองใน 1 นาที')
        if r.status_code == 400 and since:
            raise BadCursor('bad cursor')
        if r.status_code != 200:
            raise RuntimeError(f'men9ch ตอบกลับ HTTP {r.status_code} จะลองใหม่เอง')
        body = r.json()
        if not isinstance(body, dict) or not body.get('ok'):
            raise RuntimeError('men9ch ตอบกลับข้อมูลไม่ถูกต้อง')
        return body


def _num(value):
    try:
        n = float(value)
        return n if n == n and abs(n) < 1e12 else 0.0
    except (TypeError, ValueError):
        return 0.0


def _goal(raw):
    if not isinstance(raw, dict):
        return None
    target = _num(raw.get('target'))
    if target <= 0:
        return None
    return {'id': str(raw.get('id') or '')[:64], 'title': str(raw.get('title') or '')[:80],
            'target': round(target, 2), 'raised': round(max(0.0, _num(raw.get('raised'))), 2)}


def _iso(value):
    try:
        from datetime import datetime
        return datetime.fromisoformat(str(value).replace('Z', '+00:00')).timestamp() if value else 0
    except ValueError:
        return 0


def _item(raw):
    if not isinstance(raw, dict) or not raw.get('id'):
        return None
    amount = max(0.0, _num(raw.get('amount')))
    when = max((_iso(raw.get(k)) for k in ('submitted_at', 'approved_at', 'completed_at')), default=0)
    return {'id': str(raw['id'])[:80], 'status': str(raw.get('status') or ''), 'name': str(raw.get('name') or '').strip()[:80], 'when': when,
            'amount': amount, 'message': str(raw.get('message') or '').strip()[:500],
            'channel': str(raw.get('channel') or ''), 'completed': bool(raw.get('completed_at'))}


class Men9chAlerts:
    def __init__(self, path, publish, protect=None, unprotect=None, client_factory=_Client, interval=POLL_SECONDS,
                 name_wait=NAME_WAIT):
        self.path = Path(path); self.unlock = self.path.parent / UNLOCK_NAME
        self.publish = publish; self.client_factory = client_factory; self.interval = interval; self.name_wait = name_wait
        self.lock = threading.RLock(); self.wake = threading.Event(); self.stopped = threading.Event(); self.thread = None
        self.secret = ''; self.state = 'disabled'; self.error = ''; self.last_poll = 0; self.generation = 0
        self.cursor = None; self.goal = None; self.pending = 0.0; self.has_goal_info = False
        self.alerted = set(); self.alerted_order = []; self.waiting = {}
        self.catch_up = False; self.auth_failed = False; self.retry = 0; self.saved_cursor = None
        if protect is None or unprotect is None:
            try:
                import win32crypt
                protect = lambda data: win32crypt.CryptProtectData(data, 'Broadcast Playroom men9ch', None, None, None, 0)
                unprotect = lambda data: win32crypt.CryptUnprotectData(data, None, None, None, 0)[1]
            except Exception:
                protect = unprotect = None
        self.protect = protect; self.unprotect = unprotect
        try:
            if self.enabled() and self.path.exists() and self.unprotect:
                value = json.loads(self.unprotect(self.path.read_bytes()).decode('utf-8'))
                self.secret = str(value.get('secret') or '')
                self.cursor = str(value.get('cursor') or '') or None   # picks up where it left off (see CATCH_UP)
                self.catch_up = self.cursor is not None
                if self.secret:
                    self.state = 'waiting'
        except Exception:
            self.state = 'error'; self.error = 'อ่านการตั้งค่า men9ch ไม่ได้'

    # ---- public ----
    def enabled(self):
        try:
            return self.unlock.is_file()
        except OSError:
            return False

    def public(self):
        if not self.enabled():
            return {'enabled': False, 'connected': False, 'state': 'disabled'}
        with self.lock:
            g = dict(self.goal) if self.goal else None
            return {'enabled': True, 'connected': bool(self.secret), 'state': self.state, 'error': self.error,
                    'account': (g['title'] if g else ''), 'last_poll': self.last_poll, 'can_store': bool(self.protect),
                    'goal': g, 'pending': self.pending, 'has_goal_info': self.has_goal_info}

    def goal_numbers(self):
        """For /api/goal-counts: the site's goal as plain numbers (an empty dict on PCs without men9ch.enable)."""
        if not self.enabled():
            return {}
        with self.lock:
            if not self.secret or not self.has_goal_info:
                return {'men9ch_on': 1}                 # the Goal settings offer men9ch, and say to connect first
            g = self.goal
            return {'men9ch_on': 1, 'men9ch_goal': 1 if g else 0, 'men9ch_raised': g['raised'] if g else 0,
                    'men9ch_target': g['target'] if g else 0, 'men9ch_pending': self.pending}

    def connect(self, secret):
        if not self.enabled():
            raise ValueError('ปิดอยู่บนเครื่องนี้')
        secret = str(secret or '').strip()
        if not secret or len(secret) > 512 or any(c.isspace() for c in secret):
            raise ValueError('ใส่รหัสลับจาก men9ch')
        if not self.protect:
            raise ValueError('เครื่องนี้เก็บรหัสแบบเข้ารหัสไม่ได้')
        body = self.client_factory(secret).feed()          # raises on a wrong secret
        with self.lock:
            self.secret = secret; self.generation += 1; self._reset(); self.auth_failed = False; self.retry = 0
            self._take(body, baseline=True)
            self._store({'secret': secret, 'cursor': self.cursor or ''}); self.saved_cursor = self.cursor
        self.start(); self.wake.set()
        return self.public()

    def refresh(self):
        """'รีเฟรชหาเป้าหมาย': ask the site again now (after the owner made a goal there)."""
        with self.lock:
            if not self.secret:
                raise ValueError('เชื่อมต่อ men9ch ก่อน')
        self.poll_once()
        return self.public()

    def test(self):
        with self.lock:
            secret = self.secret
        if not secret:
            raise ValueError('เชื่อมต่อ men9ch ก่อน')
        try:
            self.client_factory(secret).feed()
        except PermissionError as e:
            raise ValueError(str(e))
        except Exception as e:
            raise ValueError(str(e)[:200] or 'เชื่อมต่อ men9ch ไม่ได้')
        pid = 'men9ch:test:' + secrets.token_hex(8)
        payload = {'id': pid, 'event': 'donation', 'platform': 'easydonate', 'source': 'men9ch', 'username': 'ทดสอบจาก BP3',
                   'amount': 100.0, 'amountText': '฿100', 'text': 'ทดสอบแจ้งเตือน', 'channel': '', 'test': True}
        try:
            self.publish({'event': 'EVENT_ALERT', 'id': pid, 'client': 'men9ch', 'payload': payload})
        except Exception:
            pass
        return {'ok': True}

    def disconnect(self):
        with self.lock:
            self.secret = ''; self.state = 'disabled'; self.error = ''; self.generation += 1; self._reset(); self.auth_failed = False
        try:
            if self.path.exists():
                self.path.unlink()
        except OSError:
            pass
        self._goal_changed()
        return self.public()

    def start(self):
        if not self.enabled():
            return
        with self.lock:
            if self.thread and self.thread.is_alive():
                return
            self.stopped.clear()
            self.thread = threading.Thread(target=self._run, name='men9ch-alerts', daemon=True); self.thread.start()

    def stop(self):
        self.stopped.set(); self.wake.set()

    # ---- internals ----
    def _save_locked(self):
        if self.secret and self.protect:
            try:
                self._store({'secret': self.secret, 'cursor': self.cursor or ''}); self.saved_cursor = self.cursor
            except Exception:
                pass

    def _reset(self):
        self.catch_up = False; self.saved_cursor = None
        self.cursor = None; self.goal = None; self.pending = 0.0; self.has_goal_info = False; self.waiting.clear()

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
        self.alerted.add(ident); self.alerted_order.append(ident)
        while len(self.alerted_order) > 1000:
            self.alerted.discard(self.alerted_order.pop(0))

    def _take(self, body, baseline=False):
        """Read one answer (lock held). Returns the donations to alert now."""
        self.state = 'connected'; self.error = ''; self.last_poll = time.time()
        cur = body.get('cursor')
        if cur not in (None, ''):
            self.cursor = str(cur)[:200]
        self.goal = _goal(body.get('goal')); self.pending = round(max(0.0, _num(body.get('pending_total'))), 2)
        self.has_goal_info = True
        if baseline:
            return []
        now, out = time.time(), []
        server_now = _iso(body.get('server_time')) or now
        old = self.catch_up                      # first answer after BP3 started again with a saved cursor
        self.catch_up = False
        for raw in body.get('items') or []:
            it = _item(raw)
            if not it or it['id'] in self.alerted or it['amount'] <= 0:
                continue
            if old and it['when'] and server_now - it['when'] > CATCH_UP:
                self._remember(it['id']); continue   # came while BP3 was closed long ago: the bar counts it, no alert
            if it['status'] == 'rejected':
                self.waiting.pop(it['id'], None); continue
            if it['status'] == 'approved' and it['channel'] == 'truemoney' and not it['completed']:
                if it['id'] not in self.waiting:
                    self.waiting[it['id']] = (it, now)
                continue
            if it['status'] in ('approved', 'pending'):
                self.waiting.pop(it['id'], None); self._remember(it['id']); out.append(it)
        for ident, (it, since) in list(self.waiting.items()):
            if now - since >= self.name_wait:      # the donor never filled in a name: alert anyway
                self.waiting.pop(ident, None); self._remember(ident); out.append(it)
        return out

    def _alert(self, it):
        amount = it['amount']; whole = amount == int(amount)
        pid = 'men9ch:' + it['id']
        payload = {'id': pid, 'event': 'donation', 'platform': 'easydonate', 'source': 'men9ch',
                   'username': it['name'] or 'ผู้สนับสนุน', 'amount': amount,
                   'amountText': f'฿{amount:,.0f}' if whole else f'฿{amount:,.2f}', 'text': it['message'], 'channel': ''}
        try:
            self.publish({'event': 'EVENT_ALERT', 'id': pid, 'client': 'men9ch', 'payload': payload})
        except Exception:
            pass

    def _goal_changed(self):
        try:
            self.publish({'event': 'GOAL_UPDATE', 'payload': {'source': 'men9ch'}})
        except Exception:
            pass

    def poll_once(self):
        """One look at the site (plus follow-up pages while it says there is more). Returns the donations alerted."""
        if not self.enabled() or self.auth_failed:
            return []                             # a wrong key: nothing more until the owner connects again
        fresh_all = []
        for _ in range(10):
            with self.lock:
                secret, gen, cursor = self.secret, self.generation, self.cursor
                before = (self.goal, self.pending, self.has_goal_info)
            if not secret:
                return fresh_all
            try:
                body = self.client_factory(secret).feed(cursor)
            except PermissionError as e:
                with self.lock:
                    if gen == self.generation: self.state = 'error'; self.error = str(e); self.auth_failed = True
                return fresh_all                 # a wrong key stops polling (the site blocks after many tries)
            except BadCursor:
                with self.lock:
                    if gen == self.generation: self.cursor = None; self.catch_up = False
                continue                          # start again from "now"
            except Exception as e:
                with self.lock:
                    if gen == self.generation:
                        self.state = 'error'; self.error = str(e)[:200] or 'เชื่อมต่อ men9ch ไม่ได้ จะลองใหม่เอง'
                        self.retry = -1 if isinstance(e, RateLimited) else self.retry + 1
                return fresh_all
            with self.lock:
                if gen != self.generation:
                    return fresh_all
                self.retry = 0
                fresh = self._take(body, baseline=cursor is None)
                changed = before != (self.goal, self.pending, self.has_goal_info)
                if self.cursor != self.saved_cursor:
                    self._save_locked()
            for it in fresh:
                self._alert(it)
            if changed and not fresh:
                self._goal_changed()            # an alert already makes the Goal bar look again
            fresh_all += fresh
            if not body.get('more'):
                break
        return fresh_all

    def _wait_time(self):
        with self.lock:
            r = self.retry
        if r == -1:
            return RATE_WAIT
        if r > 0:
            return min(RETRY_MAX, RETRY_FIRST * (2 ** (r - 1)))
        return self.interval

    def _run(self):
        while not self.stopped.is_set():
            if self.secret and self.enabled() and not self.auth_failed:
                try:
                    self.poll_once()
                except Exception:
                    pass
            self.wake.wait(self._wait_time()); self.wake.clear()
