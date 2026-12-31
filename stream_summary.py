"""Stream summary: counts one round of a live stream, from the moment OBS starts sending until it stops.

Where the start and stop come from
- the OBS WebSocket connection the app already has (obs_poll). While it answers, it decides alone.
- the Overlay page inside OBS (page_signal): OBS tells its own browser pages when a stream starts and stops.
A chat that goes quiet or drops never ends a round.

A stop only makes the round wait for the owner's answer: "yes" saves it, "no" throws it away.
Files (private, never in git): <data>/live_summaries/<id>.json with the numbers, <id>.png with the picture,
_current.json with the round being counted (so a restart of the app in the middle of a stream loses nothing).
"""
import json, logging, os, re, tempfile, threading, time
from pathlib import Path

LOG = logging.getLogger(__name__)
ID_RE = re.compile(r'^\d{4}-\d{2}-\d{2}_\d{2}-\d{2}-\d{2}$')
KNOWN_BOTS = {'nightbot', 'streamelements', 'streamlabs', 'moobot', 'fossabot', 'wizebot', 'botrix', 'kickbot', 'sery_bot'}
MIN_SECONDS = 60          # a stream shorter than this is a test press: nothing to sum up
OBS_LOST_SECONDS = 60     # OBS closed or crashed: wait this long before the round counts as stopped
PAGE_ALIVE_SECONDS = 90   # the Overlay page says "still streaming" every 30 s
RESUME_SECONDS = 600      # app restarted during a stream, no exact time from OBS: the same round when the gap is shorter
ASK_LATE_SECONDS = 6 * 3600   # stream ended while the app was closed: still ask within this time
SAVE_EVERY = 15
MAX_PEOPLE = 20000


def _num(value):
    try:
        n = float(value)
        return n if n == n and abs(n) < 1e12 else 0.0
    except (TypeError, ValueError):
        return 0.0


def _write(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix='.summary.', suffix='.tmp', dir=str(path.parent))
    try:
        with os.fdopen(fd, 'wb') as out: out.write(data)
        os.replace(tmp, path)
    except Exception:
        try: os.unlink(tmp)
        except OSError: pass
        raise


class StreamSummary:
    def __init__(self, folder, known_viewers=None, channel=None, notify=None, clock=time.time):
        """folder: function giving the data folder. known_viewers: function giving {'platform:name'} of everyone seen before.
        channel: function giving ({platform: own channel name}). notify: called after a change the windows must show."""
        self.folder = folder; self.known_viewers = known_viewers or (lambda: set()); self.channel = channel or (lambda: {})
        self.notify = notify or (lambda: None); self.clock = clock
        self.lock = threading.RLock()
        self.live = None; self.pending = None; self.ask = True; self.hide_money = False
        self.known = None; self.combo = {}
        self.obs = None; self.obs_seen = 0; self.obs_lost = 0      # last answer of the WebSocket, and since when it is gone
        self.page = None; self.page_seen = 0
        self.dirty = False; self.saved_at = 0; self.loaded = False; self.resume = None

    # ── files ────────────────────────────────────────────────────────────────────────────────────────
    def _file(self, name): return Path(self.folder()) / name

    def _load(self):
        if self.loaded: return
        self.loaded = True
        try:
            raw = json.loads(self._file('_current.json').read_text(encoding='utf-8'))
            self.ask = raw.get('ask') is not False; self.hide_money = raw.get('hide_money') is True
            if isinstance(raw.get('pending'), dict) and ID_RE.match(str(raw['pending'].get('id'))): self.pending = raw['pending']
            old = raw.get('live')
            if self.ask and isinstance(old, dict) and ID_RE.match(str(old.get('id'))) and self.clock() - old.get('saved', 0) < ASK_LATE_SECONDS:
                self.resume = old         # decided at the first word from OBS: the same stream still running, or over
        except FileNotFoundError: pass
        except Exception: LOG.exception('Unable to read the stream summary in progress')

    def _save(self, force=False):
        now = self.clock()
        if not force and (not self.dirty or now - self.saved_at < SAVE_EVERY): return
        self.dirty = False; self.saved_at = now
        live = self.live or self.resume
        if self.live: self.live['saved'] = now
        try: _write(self._file('_current.json'), json.dumps({'ask': self.ask, 'hide_money': self.hide_money, 'pending': self.pending, 'live': live}, ensure_ascii=False).encode('utf-8'))
        except Exception: LOG.exception('Unable to save the stream summary in progress')

    # ── start and stop ───────────────────────────────────────────────────────────────────────────────
    def obs_poll(self, connected, active=False, duration_ms=0):
        """Every look at OBS through its WebSocket (about every 1.5 s)."""
        with self.lock:
            now = self.clock(); self._load()
            if connected:
                self.obs = bool(active); self.obs_seen = now; self.obs_lost = 0
                changed = self._set(self.obs, now - duration_ms / 1000 if active and duration_ms else None)
            else:
                if self.obs is not None and not self.obs_lost: self.obs_lost = now
                changed = False
                if self.obs_lost and now - self.obs_lost >= OBS_LOST_SECONDS:
                    was = self.obs; self.obs = None; self.obs_lost = 0
                    # a page inside OBS that still reports "streaming" means only the WebSocket was switched off
                    if was and not (self.page and now - self.page_seen < PAGE_ALIVE_SECONDS):
                        self.page = None; changed = self._set(False, ended=now - OBS_LOST_SECONDS)
            self._save()
        if changed: self._tell()

    def page_signal(self, streaming):
        """The Overlay page inside OBS: OBS itself told it that the stream runs or not."""
        with self.lock:
            self._load(); self.page = bool(streaming); self.page_seen = self.clock()
            changed = False if self.obs is not None else self._set(self.page)   # the WebSocket, when it answers, decides alone
            self._save()
        if changed: self._tell()

    def _set(self, active, started=None, ended=None):
        now = self.clock()
        if self.resume:
            old, self.resume = self.resume, None
            if active and (abs(started - old['started']) < 120 if started else now - old.get('saved', 0) < RESUME_SECONDS):
                self.live = old; self.known = self._known(); self.dirty = True
                self.live['seen_at'] = now          # nobody was counted while the app was closed
                return True
            self._finish(old, old.get('saved') or now); self.dirty = True; self._save(True)
            if not active: return True
        if active and not self.live:
            if not self.ask: return False
            begin = min(started or now, now)
            self.live = {'id': time.strftime('%Y-%m-%d_%H-%M-%S', time.localtime(begin)), 'started': begin, 'people': {}, 'minutes': {},
                         'messages': 0, 'peak': 0, 'view_sum': 0.0, 'view_time': 0.0, 'views': None, 'seen_at': now,
                         'money': {}, 'donations': 0, 'donors': {}, 'followers': [], 'subs': 0, 'gifts': 0, 'bits': 0, 'channel': ''}
            self.known = self._known(); self.combo = {}; self._save(True)
            return True
        if not active and self.live:
            self._views(None, ended or now)
            live, self.live = self.live, None
            self._finish(live, ended or now); self._save(True)
            return True
        return False

    def _known(self):
        try: return set(self.known_viewers())
        except Exception: LOG.exception('Unable to read the viewer list for the stream summary'); return set()

    def _finish(self, live, ended):
        if ended - live['started'] < MIN_SECONDS: return
        self.pending = self._sum_up(live, ended)

    def _sum_up(self, live, ended):
        """The numbers the picture shows; the full list of names is not kept."""
        people = sorted(live['people'].values(), key=lambda p: (-p['n'], p['at']))
        platforms = {}
        for p in people: platforms[p['p']] = platforms.get(p['p'], 0) + 1
        new = sorted((p for p in people if p.get('new')), key=lambda p: p['at'])
        top = max(live['donors'].values(), key=lambda d: d['sum'], default=None)
        channel = live.get('channel') or self._channel_name()
        return {'id': live['id'], 'started': live['started'], 'ended': ended, 'channel': channel,
                'chatters': len(people), 'messages': live['messages'], 'peak': live['peak'],
                'average': round(live['view_sum'] / live['view_time']) if live['view_time'] else 0,
                'minutes': live['minutes'], 'top': [{'name': p['u'], 'platform': p['p'], 'count': p['n']} for p in people[:5]],
                'platforms': sorted(([k, v] for k, v in platforms.items()), key=lambda r: -r[1]),
                'known': bool(live.get('known')), 'new_count': len(new), 'new_names': [p['u'] for p in new[:5]],
                'money': {k: round(v, 2) for k, v in live['money'].items()}, 'donations': live['donations'], 'top_donor': top,
                'followers': len(live['followers']), 'subs': live['subs'], 'gifts': live['gifts'], 'bits': live['bits'], 'hide_money': self.hide_money}

    def _channels(self):
        try: return {str(k).lower(): str(v or '').strip().lstrip('@') for k, v in (self.channel() or {}).items()}
        except Exception: return {}

    def _channel_name(self):
        names = self._channels()
        return next((names[p] for p in ('twitch', 'kick', 'tiktok', 'mylive', 'soop', 'youtube') if names.get(p) and '/' not in names[p] and '.' not in names[p]), '')

    # ── counting ─────────────────────────────────────────────────────────────────────────────────────
    def on_event(self, event, payload):
        """Every event that passes the app's relay. A problem here must never stop chat or alerts."""
        if self.live is None or event not in ('CHAT_MESSAGE', 'EVENT_ALERT', 'VIEWERS_UPDATE'): return
        with self.lock:
            if self.live is None: return
            if event == 'VIEWERS_UPDATE': self._views(int(_num(payload.get('total'))) if payload.get('connected') else None)
            elif any(payload.get(k) for k in ('demo', 'test', 'is_test', 'is_demo', 'mock', 'is_mock', 'simulated', 'is_simulated', 'sample', 'preview')): return
            elif event == 'CHAT_MESSAGE': self._chat(payload)
            else: self._alert(payload)
            self.dirty = True; self._save()

    def _views(self, total, now=None):
        live = self.live; now = now or self.clock()
        if live['views'] is not None and now > live['seen_at']:
            live['view_sum'] += live['views'] * (now - live['seen_at']); live['view_time'] += now - live['seen_at']
        live['views'] = total; live['seen_at'] = now
        if total and total > live['peak']: live['peak'] = total

    def _chat(self, m):
        live = self.live; platform = str(m.get('platform_key') or m.get('platform') or '').lower()[:20]; name = str(m.get('username') or '').strip()[:80]
        kind = str(m.get('event') or 'message').lower()
        if not name: return
        if kind != 'message':
            if platform in ('tiktok', 'mylive'): self._chat_event(kind, platform, name, m)   # the other platforms arrive as alerts
            return
        if m.get('own_message') or m.get('sent_from_program') or m.get('is_self') or m.get('from_bot') or name.lower() in KNOWN_BOTS: return
        if name.lower() == self._channels().get(platform, '').lower(): return   # the streamer
        now = self.clock(); live['messages'] += 1
        minute = str(max(0, int((now - live['started']) // 60))); live['minutes'][minute] = live['minutes'].get(minute, 0) + 1
        key = platform + ':' + name.lower(); person = live['people'].get(key)
        if person: person['n'] += 1
        elif len(live['people']) < MAX_PEOPLE:
            live['people'][key] = {'u': name, 'p': platform, 'n': 1, 'at': now, 'new': bool(self.known) and key not in self.known}
        if self.known: live['known'] = True      # without an older viewer list everyone would look new

    def _chat_event(self, kind, platform, name, m):
        live = self.live
        if kind == 'follow': self._follow(platform, name)
        elif kind in ('sub', 'subscribe', 'member', 'membership', 'resub'): live['subs'] += 1
        elif kind == 'gift':
            # one combo arrives many times with a growing number: only what was added since counts
            extra = m.get('extra') if isinstance(m.get('extra'), dict) else {}
            count = max(1, int(_num(extra.get('repeat_count') or 1))); key = (platform, name.lower(), str(extra.get('gift_id') or m.get('gift_name') or ''))
            now = self.clock(); last, at = self.combo.get(key, (0, 0))
            live['gifts'] += count - last if now - at < 20 and count >= last else count
            self.combo[key] = (count, now)
            if len(self.combo) > 2000: self.combo = {k: v for k, v in self.combo.items() if now - v[1] < 20}

    def _follow(self, platform, name):
        key = platform + ':' + name.lower()
        if key not in self.live['followers'] and len(self.live['followers']) < MAX_PEOPLE: self.live['followers'].append(key)

    def _alert(self, p):
        live = self.live; kind = str(p.get('event') or ''); platform = str(p.get('platform') or '').lower()[:20]; name = str(p.get('username') or '').strip()[:80]
        if kind in ('donation', 'superchat'):
            amount = _num(p.get('amount')); text = str(p.get('amountText') or '')
            currency = str(p.get('currency') or '').strip().upper()[:6]
            if not currency or currency == '฿': currency = 'THB' if platform == 'easydonate' or not text or '฿' in text or 'THB' in text.upper() else ''
            live['donations'] += 1
            if amount > 0 and currency:
                live['money'][currency] = live['money'].get(currency, 0) + amount
                if currency == 'THB' and name:
                    d = live['donors'].setdefault(name.lower(), {'name': name, 'sum': 0}); d['sum'] = round(d['sum'] + amount, 2)
        elif kind == 'follow': self._follow(platform, name)
        elif kind == 'sub': live['subs'] += 1
        elif kind == 'giftsub': live['subs'] += max(1, int(_num(p.get('count'))))
        elif kind == 'bits': live['bits'] += int(_num(p.get('amount')))
        elif kind in ('balloon', 'adballoon'): live['gifts'] += max(1, int(_num(p.get('count'))))

    # ── what the windows ask for ─────────────────────────────────────────────────────────────────────
    def _tell(self):
        try: self.notify()
        except Exception: LOG.exception('Unable to announce the stream summary')

    def state(self):
        with self.lock:
            self._load(); now = self.clock()
            return {'ask': self.ask, 'hide_money': self.hide_money, 'live': {'started': self.live['started']} if self.live else None,
                    'pending': {k: self.pending[k] for k in ('id', 'started', 'ended')} if self.pending and self.ask else None,
                    'hears_obs': self.obs is not None or bool(self.page_seen and now - self.page_seen < 12 * 3600)}

    def list(self):
        with self.lock:
            out = []
            for f in sorted(Path(self.folder()).glob('*.json'), reverse=True):
                if not ID_RE.match(f.stem): continue
                try: d = json.loads(f.read_text(encoding='utf-8'))
                except Exception: continue
                out.append({k: d.get(k) for k in ('id', 'started', 'ended', 'chatters', 'messages')})
            return out

    def _path(self, ident, suffix):
        if not ID_RE.match(str(ident or '')): raise ValueError('bad id')
        return self._file(str(ident) + suffix)

    def get(self, ident):
        with self.lock:
            d = json.loads(self._path(ident, '.json').read_text(encoding='utf-8')); d['has_image'] = self._path(ident, '.png').is_file()
            return d

    def answer(self, yes):
        """The question after a stop. Returns the id of the saved summary, or None."""
        with self.lock:
            self._load(); p, self.pending = self.pending, None
            if p and yes: _write(self._path(p['id'], '.json'), json.dumps(p, ensure_ascii=False).encode('utf-8'))
            self._save(True)
        self._tell()
        return p['id'] if p and yes else None

    def set_ask(self, on):
        with self.lock:
            self._load(); self.ask = bool(on)
            if not self.ask: self.live = None; self.resume = None; self.pending = None    # switched off = nothing is counted
            elif not self.live: self._set(self.obs if self.obs is not None else bool(self.page and self.clock() - self.page_seen < PAGE_ALIVE_SECONDS))
            self._save(True)
        self._tell()

    def set_hide_money(self, ident, on):
        with self.lock:
            d = self.get(ident); d.pop('has_image'); d['hide_money'] = bool(on); self.hide_money = bool(on)   # also the choice for the next one
            _write(self._path(ident, '.json'), json.dumps(d, ensure_ascii=False).encode('utf-8')); self._save(True)
            return d

    def save_image(self, ident, data):
        with self.lock:
            if not self._path(ident, '.json').is_file(): raise ValueError('bad id')
            if not data.startswith(b'\x89PNG\r\n\x1a\n'): raise ValueError('not a picture')
            _write(self._path(ident, '.png'), data)

    def delete(self, ident):
        with self.lock:
            for suffix in ('.png', '.json'):
                try: self._path(ident, suffix).unlink()
                except FileNotFoundError: pass

    def stop(self):
        with self.lock:
            if self.loaded: self._save(True)
