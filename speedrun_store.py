"""Speedrun timer widget: one clock from the start of a game to its end, a list of points to pass with the time each
should be reached, the best run so far, and keyboard shortcuts that work while a game is in front.

Kept in speedrun.json next to the layout (the owner's own data, never in git). Every press is written at once
(temp file + replace); while the clock runs its time is also written every few seconds, so a closed app or a power
cut loses a few seconds at most. All times are whole milliseconds from the start of the run."""
import json
import logging
import os
import tempfile
import threading
import time
import uuid
from pathlib import Path

MAX_GAMES = 30
MAX_SPLITS = 60
MAX_MS = 1000 * 3600 * 1000 - 1      # 999:59:59.999
DOUBLE_TAP = 0.3                     # a second "passed" this soon is a bounced key
RESET_WINDOW = 2.0                   # the reset shortcut needs a second press within this time while a run is unfinished
RESUME_GAP = 300                     # app back within 5 minutes: the clock never stopped; later: paused where it was
BEAT = 5                             # seconds between writes while running
KEY_ACTIONS = ('split', 'undo', 'skip', 'pause', 'reset')
DEFAULT_KEYS = {'split': 'num1', 'undo': 'num8', 'skip': 'num2', 'pause': 'num5', 'reset': 'num3'}
log = logging.getLogger(__name__)


def _name(v, n, fallback=''):
    return ' '.join(str(v if v is not None else '').split())[:n] or fallback


def _ms(v):
    """a time in ms, or None"""
    if v is None or isinstance(v, bool):
        return None
    try:
        n = int(v)
    except (TypeError, ValueError, OverflowError):
        return None
    return n if 0 < n <= MAX_MS else None


def _id():
    return uuid.uuid4().hex[:10]


def _run():
    return {'state': 'idle', 'acc': 0, 'i': 0, 'times': {}}


def _game(name, cat=''):
    return {'id': _id(), 'name': name, 'cat': cat, 'splits': [], 'pb': {}, 'pbTotal': None, 'gold': {}, 'tries': 0,
            'done': 0, 'run': _run()}


class SpeedrunStore:
    def __init__(self, path_fn=None, clock=time.monotonic, wall=time.time):
        self.path_fn = path_fn
        self.clock, self.wall = clock, wall
        self.lock = threading.RLock()
        self.on_change = None        # called after a change made by a shortcut
        self._d = None
        self._t0 = None              # clock() when the running game last started or went on
        self._last_split = -1e9
        self._reset_at = -1e9
        self._done_at = None         # clock() at the finish, so taking it back loses no time
        self._beat = None

    # ── file ──
    def _path(self):
        try:
            return Path(self.path_fn()) if self.path_fn else None
        except Exception:
            return None

    def _fresh(self):
        g = _game('')
        return {'rev': 0, 'cur': g['id'], 'cmp': 'goal', 'games': [g], 'keys': dict(DEFAULT_KEYS), 'keysOn': True, 'saved': 0}

    def _load_game(self, raw):
        g = _game(_name(raw.get('name'), 60), _name(raw.get('cat'), 60))
        g['id'] = str(raw.get('id') or g['id'])[:40]
        seen = set()
        for s in (raw.get('splits') if isinstance(raw.get('splits'), list) else [])[:MAX_SPLITS]:
            if isinstance(s, dict) and s.get('id') and str(s['id'])[:40] not in seen:
                seen.add(str(s['id'])[:40])
                g['splits'].append({'id': str(s['id'])[:40], 'name': _name(s.get('name'), 40), 'goal': _ms(s.get('goal'))})
        for key in ('pb', 'gold'):
            m = raw.get(key)
            if isinstance(m, dict):
                g[key] = {k: _ms(v) for k, v in m.items() if k in seen and _ms(v)}
        g['pbTotal'] = _ms(raw.get('pbTotal'))
        for key in ('tries', 'done'):
            g[key] = _ms(raw.get(key)) or 0
        r = raw.get('run')
        if isinstance(r, dict) and r.get('state') in ('run', 'pause', 'done'):
            run = g['run']
            run['state'] = r['state']
            run['acc'] = _ms(r.get('acc')) or 0
            try:
                run['i'] = max(0, min(len(g['splits']), int(r.get('i') or 0)))
            except (TypeError, ValueError):
                run['i'] = 0
            done = [s['id'] for s in g['splits'][:run['i']]]
            t = r.get('times') if isinstance(r.get('times'), dict) else {}
            run['times'] = {k: _ms(t.get(k)) for k in done}
        return g

    def _load(self):
        if self._d is not None:
            return self._d
        d = self._fresh()
        p = self._path()
        if p and p.is_file():
            try:
                raw = json.loads(p.read_text(encoding='utf-8'))
                games = [self._load_game(g) for g in raw.get('games', [])[:MAX_GAMES] if isinstance(g, dict)]
                if games:
                    d['games'] = games
                    d['cur'] = raw.get('cur') if any(g['id'] == raw.get('cur') for g in games) else games[0]['id']
                d['cmp'] = 'pb' if raw.get('cmp') == 'pb' else 'goal'
                d['rev'] = _ms(raw.get('rev')) or 0
                d['keysOn'] = raw.get('keysOn') is not False
                if isinstance(raw.get('keys'), dict):
                    d['keys'] = {a: str(raw['keys'].get(a) or '')[:40] for a in KEY_ACTIONS}
                gap = self.wall() - float(raw.get('saved') or 0)
                for g in d['games']:
                    if g['run']['state'] == 'run':
                        if g['id'] == d['cur'] and 0 <= gap <= RESUME_GAP:
                            g['run']['acc'] = min(MAX_MS, g['run']['acc'] + int(gap * 1000))
                            self._t0 = self.clock()
                        else:
                            g['run']['state'] = 'pause'
            except Exception:
                log.exception('Unable to read the speedrun timer data')
                d = self._fresh()
                self._t0 = None
                try:      # keep the unreadable file for a look; never write over it
                    os.replace(p, p.with_suffix('.broken.json'))
                except OSError:
                    pass
        self._d = d
        if self._t0 is not None:
            self._start_beat()
        return d

    def _save(self):
        p = self._path()
        if not p:
            return
        d = self._d
        d['saved'] = self.wall()
        out = {**d, 'games': [{**g, 'run': {**g['run'], 'acc': self._elapsed(g)}} for g in d['games']]}
        p.parent.mkdir(parents=True, exist_ok=True)
        fd, tmp = tempfile.mkstemp(prefix='.speedrun.', suffix='.tmp', dir=str(p.parent))
        try:
            with os.fdopen(fd, 'w', encoding='utf-8') as stream:
                json.dump(out, stream, ensure_ascii=False)
            os.replace(tmp, p)
        except Exception:
            try:
                os.unlink(tmp)
            except OSError:
                pass
            raise

    def _start_beat(self):
        if self._beat and self._beat.is_alive():
            return

        def loop():
            while True:
                time.sleep(BEAT)
                with self.lock:
                    if self._t0 is None:
                        self._beat = None
                        return
                    try:
                        self._save()
                    except Exception:
                        log.warning('Speedrun timer could not be saved', exc_info=True)
        self._beat = threading.Thread(target=loop, daemon=True, name='speedrun-save')
        self._beat.start()

    # ── clock ──
    def _cur(self):
        d = self._d
        return next(g for g in d['games'] if g['id'] == d['cur'])

    def _elapsed(self, g, now=None):
        run = g['run']
        if run['state'] == 'run' and self._t0 is not None and g['id'] == self._d['cur']:
            return min(MAX_MS, run['acc'] + int(((self.clock() if now is None else now) - self._t0) * 1000))
        return run['acc']

    def _stop(self, g, state, now=None):
        g['run']['acc'] = self._elapsed(g, now)
        g['run']['state'] = state
        self._t0 = None

    def _go(self, g, now):
        g['run']['state'] = 'run'
        self._t0 = now
        self._start_beat()

    def _file_run(self, g):
        """put a run that is being left into the best times"""
        run, prev = g['run'], 0
        if run['state'] == 'idle':
            return
        g['tries'] += 1
        for s in g['splits'][:run['i']]:
            t = run['times'].get(s['id'])
            if t and prev is not None and t > prev:
                seg = t - prev
                if not g['gold'].get(s['id']) or seg < g['gold'][s['id']]:
                    g['gold'][s['id']] = seg
            prev = t          # after a skipped point the next segment is not known
        if run['state'] == 'done':
            g['done'] += 1
            if run['acc'] and (not g['pbTotal'] or run['acc'] < g['pbTotal']):
                g['pbTotal'] = run['acc']
                g['pb'] = {k: v for k, v in run['times'].items() if v}

    # ── what the pages see ──
    def state(self):
        with self.lock:
            d = self._load()
            g = self._cur()
            return {'rev': d['rev'], 'cmp': d['cmp'], 'cur': d['cur'],
                    'games': [{'id': x['id'], 'name': x['name'], 'cat': x['cat'], 'state': x['run']['state']} for x in d['games']],
                    'game': {**{k: g[k] for k in ('id', 'name', 'cat', 'splits', 'pb', 'pbTotal', 'gold', 'tries', 'done')},
                             'run': {'state': g['run']['state'], 'i': g['run']['i'], 'times': dict(g['run']['times']), 'el': self._elapsed(g)}},
                    'keys': dict(d['keys']), 'keysOn': d['keysOn']}

    # ── actions ──
    def act(self, body, at=None):
        if not isinstance(body, dict):
            raise ValueError('bad request')
        with self.lock:
            d = self._load()
            g = self._cur()
            now = self.clock() if at is None else at
            fn = getattr(self, '_a_' + str(body.get('action')), None)
            if fn is None:
                raise ValueError('unknown action')
            if fn(d, g, body, now) is not False:       # False = nothing changed
                d['rev'] += 1
                self._save()
            return self.state()

    def key(self, action, at=None):
        """a keyboard shortcut; reset asks for a second press while a run is unfinished"""
        now = self.clock() if at is None else at
        with self.lock:
            self._load()
            if action == 'reset' and self._cur()['run']['state'] in ('run', 'pause') and now - self._reset_at > RESET_WINDOW:
                self._reset_at = now
                return self.state()
            self._reset_at = -1e9
            st = self.act({'action': action}, now)
        if self.on_change:
            self.on_change(st)
        return st

    def _a_split(self, d, g, body, now):
        run = g['run']
        if run['state'] == 'done' or now - self._last_split < DOUBLE_TAP:
            return False
        self._last_split = now
        if run['state'] in ('idle', 'pause'):
            self._go(g, now)
            return
        n = len(g['splits'])
        if run['i'] < n:
            run['times'][g['splits'][run['i']]['id']] = max(1, self._elapsed(g, now))
            run['i'] += 1
        if run['i'] >= n:
            self._stop(g, 'done', now)
            self._done_at = now

    def _a_skip(self, d, g, body, now):
        run = g['run']
        if run['state'] not in ('run', 'pause') or run['i'] >= len(g['splits']) - 1:     # the last point ends the run: it can't be skipped
            return False
        run['times'][g['splits'][run['i']]['id']] = None
        run['i'] += 1

    def _a_undo(self, d, g, body, now):
        run = g['run']
        if run['state'] == 'idle' or run['i'] < 1:
            return False
        run['i'] -= 1
        run['times'].pop(g['splits'][run['i']]['id'], None)
        self._last_split = -1e9
        if run['state'] == 'done':          # the finish was a slip: the clock goes on as if it never stopped
            self._go(g, self._done_at if self._done_at is not None else now)

    def _a_pause(self, d, g, body, now):
        run = g['run']
        if run['state'] == 'run':
            self._stop(g, 'pause', now)
        elif run['state'] == 'pause':
            self._go(g, now)
        else:
            return False

    def _a_reset(self, d, g, body, now):
        if g['run']['state'] == 'idle':
            return False
        if g['run']['state'] == 'run':
            self._stop(g, 'pause', now)
        if body.get('keep') is not False:
            self._file_run(g)
        g['run'] = _run()
        self._t0 = self._done_at = None
        self._last_split = -1e9

    def _leave(self, g):
        if g['run']['state'] == 'run':
            self._stop(g, 'pause')
        self._done_at = None
        self._last_split = -1e9

    def _a_game_add(self, d, g, body, now):
        if len(d['games']) >= MAX_GAMES:
            raise ValueError('too many games')
        new = _game(_name(body.get('name'), 60))
        d['games'].append(new)
        if body.get('copy'):                 # "save as a new preset": the same points and times under a new name
            new['cat'] = g['cat']
            new['splits'] = [{'id': _id(), 'name': s['name'], 'goal': s['goal']} for s in g['splits']]
            if g['run']['state'] in ('run', 'pause'):
                return                       # saved on the side: the run on screen goes on
        self._leave(g)
        d['cur'] = new['id']

    def _a_game_sel(self, d, g, body, now):
        if body.get('id') == d['cur']:
            return False
        if not any(x['id'] == body.get('id') for x in d['games']):
            raise ValueError('no such game')
        self._leave(g)
        d['cur'] = body['id']

    def _a_game_edit(self, d, g, body, now):
        for key in ('name', 'cat'):
            if key in body:
                g[key] = _name(body[key], 60)

    def _a_game_del(self, d, g, body, now):
        if body.get('id') != g['id']:        # only the game on screen, so a stale window can't delete another one
            raise ValueError('no such game')
        self._t0 = self._done_at = None
        self._last_split = -1e9
        at = d['games'].index(g)
        d['games'].remove(g)
        if not d['games']:
            d['games'].append(_game(''))
        d['cur'] = d['games'][min(at, len(d['games']) - 1)]['id']

    def _a_splits(self, d, g, body, now):
        lst = body.get('list')
        if body.get('game') != g['id'] or not isinstance(lst, list) or len(lst) > MAX_SPLITS:
            raise ValueError('bad list')
        have, new, seen = {s['id'] for s in g['splits']}, [], set()
        for s in lst:
            if not isinstance(s, dict):
                raise ValueError('bad list')
            sid = s.get('id') if s.get('id') in have and s.get('id') not in seen else _id()
            seen.add(sid)
            new.append({'id': sid, 'name': _name(s.get('name'), 40), 'goal': _ms(s.get('goal'))})
        run = g['run']
        if run['state'] != 'idle':
            i = run['i']
            if [s['id'] for s in new[:i]] != [s['id'] for s in g['splits'][:i]] or (run['state'] != 'done' and i and len(new) <= i) \
                    or (run['state'] == 'done' and len(new) != len(g['splits'])):
                raise ValueError('passed points are locked')
        moved = [s['id'] for s in new if s['id'] in have] != [s['id'] for s in g['splits'] if s['id'] in seen]
        gone = have - seen
        added = len(new) > len(have - gone)
        if moved or gone or added:           # segments changed: their best times no longer mean the same stretch
            old = {s['id']: (g['splits'][k - 1]['id'] if k else '') for k, s in enumerate(g['splits'])}
            now_ = {s['id']: (new[k - 1]['id'] if k else '') for k, s in enumerate(new)}
            g['gold'] = {k: v for k, v in g['gold'].items() if k in now_ and old.get(k) == now_[k]}
            g['pb'] = {} if moved else {k: v for k, v in g['pb'].items() if k in seen}
        g['splits'] = new

    def _a_best_clear(self, d, g, body, now):
        g.update(pb={}, pbTotal=None, gold={}, tries=0, done=0)

    def _a_cmp(self, d, g, body, now):
        if body.get('cmp') not in ('goal', 'pb'):
            raise ValueError('bad choice')
        d['cmp'] = body['cmp']

    # shortcuts: the chord itself is checked by SpeedrunKeys, which knows what Windows accepts
    def set_key(self, action, chord):
        with self.lock:
            d = self._load()
            if action not in KEY_ACTIONS:
                raise ValueError('unknown action')
            if chord:
                for a in KEY_ACTIONS:        # one key does one thing
                    if a != action and d['keys'].get(a) == chord:
                        d['keys'][a] = ''
            d['keys'][action] = chord
            d['rev'] += 1
            self._save()

    def set_keys_on(self, on):
        with self.lock:
            self._load()['keysOn'] = bool(on)
            self._d['rev'] += 1
            self._save()


class SpeedrunKeys:
    """Registers the timer's shortcuts with Windows. They are only held while a timer widget is on an Overlay page
    and the switch is on, so the keys stay free for everything else."""

    def __init__(self, store, wanted, make=None):
        self.store, self.wanted, self.make = store, wanted, make
        self.lock = threading.RLock()
        self.live = {}               # action -> (chord, handle)
        self.errors = {}             # action -> why it could not be used
        self.hold_until = 0
        self._thread = None
        self._stop = threading.Event()

    def _make(self, chord, action):
        if self.make:
            return self.make(chord, action)
        from desktop_hotkeys import DesktopHotkey
        return DesktopHotkey(chord, lambda: self.store.key(action), direct=True)

    def sync(self):
        with self.lock:
            st = self.store.state()
            on = st['keysOn'] and not self._stop.is_set() and time.monotonic() >= self.hold_until and self.wanted()
            want = {a: c for a, c in st['keys'].items() if c} if on else {}
            for a in list(self.live):
                if want.get(a) != self.live[a][0]:
                    try:
                        self.live.pop(a)[1].close()
                    except Exception:
                        log.warning('A timer shortcut could not be released', exc_info=True)
            for a in list(self.errors):
                if a not in want:
                    self.errors.pop(a)
            for a, c in want.items():
                if a in self.live:
                    continue
                try:
                    self.live[a] = (c, self._make(c, a))
                    self.errors.pop(a, None)
                except Exception as error:
                    self.errors[a] = c
                    log.info('Timer shortcut %s not available: %s', c, error)

    def hold(self, on):
        """let go of the keys while the user is choosing a new one (a held key never reaches the page)"""
        with self.lock:
            self.hold_until = time.monotonic() + 15 if on else 0
            self.sync()

    def public(self):
        with self.lock:
            return {'live': sorted(self.live), 'busy': sorted(self.errors)}

    def start(self):
        def loop():
            while not self._stop.wait(2):
                try:
                    self.sync()
                except Exception:
                    log.exception('Timer shortcuts could not be updated')
        self._thread = threading.Thread(target=loop, daemon=True, name='speedrun-keys')
        self._thread.start()

    def stop(self):
        self._stop.set()
        self.sync()
