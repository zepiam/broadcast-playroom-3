"""Game Result widget: wins and losses of the current play session, per role, the latest results, and a log of
past sessions. The streamer presses Win / Lose in the OBS Dock (or the Composer); "เริ่มวันใหม่" moves the
session into the log and starts again from zero.

Kept in game_result.json next to the layout (the owner's own data, never in git). Every change is written at once
(temp file + replace), so a closed app or a power cut loses nothing already pressed."""
import json
import os
import tempfile
import threading
import time
import uuid
from pathlib import Path

ICONS = ('shield', 'sword', 'cross', 'crosshair', 'star', 'heart', 'bolt', 'skull', 'bow', 'wand', 'none')
DEFAULT_ROLES = (('tank', 'TANK', 'shield'), ('dps', 'DPS', 'sword'), ('support', 'SUPPORT', 'cross'))
MAX_ROLES = 8
MAX_HIST = 200      # kept for undo; the widget shows the last 10
MAX_LOG = 2000
MAX_RANK = 400      # steps in the longest rank ladder (src/game_ranks.js holds the ladders)
MAX_RKLOG = 200


def _game_id(v):
    s = str(v or '')[:32]
    return s if s and all(c.isalnum() or c in '-_' for c in s) else ''


def _clean_name(v, fallback=''):
    s = ' '.join(str(v if v is not None else '').split())[:24]
    return s or fallback


class GameResultStore:
    def __init__(self, path_fn=None):
        self.path_fn = path_fn          # a function giving game_result.json
        self.lock = threading.RLock()
        self._d = None

    # ── file ──
    def _path(self):
        try:
            return Path(self.path_fn()) if self.path_fn else None
        except Exception:
            return None

    def _fresh(self):
        return {'wins': 0, 'losses': 0, 'hist': [], 'role': '', 'started': time.time(), 'rev': 0,
                'roles': [{'id': i, 'name': n, 'icon': c, 'w': 0, 'l': 0} for i, n, c in DEFAULT_ROLES], 'log': [],
                'rank': self._rank_fresh()}

    @staticmethod
    def _rank_fresh():
        # one game for the whole session: on / which game, the rank now and at the start ('' = the totals, or a role id),
        # and every rank change with the wins / losses at that moment. The game is set in the Rank section (rank_cfg).
        return {'on': False, 'game': '', 'cur': {}, 'start': {}, 'log': []}

    def _rank_move(self, d, k, cur, to):
        # the rank went up or down (or was fixed by hand); remembered with today's wins / losses at that moment
        rk = d['rank']
        fr = rk['cur'].get(k, -1)
        rk['cur'][k] = to
        if k not in rk['start']:
            rk['start'][k] = fr
        w_, l_ = (cur['w'], cur['l']) if cur else (d['wins'], d['losses'])
        rk['log'].append({'k': k, 'from': fr, 'to': to, 'w': w_, 'l': l_, 't': time.time()})
        rk['log'] = rk['log'][-MAX_RKLOG:]
        # mark the latest result that led to it (of that role) with an up / down arrow
        if fr >= 0 and to >= 0:
            last = next((h for h in reversed(d['hist']) if not k or h['role'] == k), None)
            if last is not None:
                last['rk'] = 1 if to > fr else -1

    @staticmethod
    def _rk(v):
        try:
            n = int(v)
        except (TypeError, ValueError):
            return None
        return n if -1 <= n < MAX_RANK else None

    def _rank_load(self, raw):
        rk = self._rank_fresh()
        if not isinstance(raw, dict):
            return rk
        rk['on'] = bool(raw.get('on'))
        rk['game'] = _game_id(raw.get('game'))
        for key in ('cur', 'start'):
            m = raw.get(key)
            if isinstance(m, dict):
                rk[key] = {str(k)[:40]: self._rk(v) for k, v in list(m.items())[:MAX_ROLES + 1] if self._rk(v) is not None}
        if isinstance(raw.get('log'), list):
            for e in raw['log'][-MAX_RKLOG:]:
                if isinstance(e, dict) and self._rk(e.get('from')) is not None and self._rk(e.get('to')) is not None:
                    rk['log'].append({'k': str(e.get('k') or '')[:40], 'from': self._rk(e['from']), 'to': self._rk(e['to']),
                                      'w': self._int(e.get('w')), 'l': self._int(e.get('l')), 't': e.get('t') or 0})
        if not rk['game']:
            rk['on'] = False
        return rk

    @staticmethod
    def _int(v):
        try:
            n = int(v)
            return n if n > 0 else 0
        except (TypeError, ValueError):
            return 0

    def _load(self):
        if self._d is not None:
            return self._d
        d = self._fresh()
        p = self._path()
        if p and p.is_file():
            try:
                raw = json.loads(p.read_text(encoding='utf-8'))
                if isinstance(raw, dict):
                    d['wins'] = self._int(raw.get('wins'))
                    d['losses'] = self._int(raw.get('losses'))
                    d['rev'] = self._int(raw.get('rev'))
                    try:
                        d['started'] = float(raw.get('started')) or d['started']
                    except (TypeError, ValueError):
                        pass
                    if isinstance(raw.get('roles'), list):
                        roles = []
                        for r in raw['roles'][:MAX_ROLES]:
                            if isinstance(r, dict) and r.get('id'):
                                roles.append({'id': str(r['id'])[:40], 'name': _clean_name(r.get('name'), 'ROLE'),
                                              'icon': r.get('icon') if r.get('icon') in ICONS else 'none',
                                              'w': self._int(r.get('w')), 'l': self._int(r.get('l'))})
                        d['roles'] = roles
                    ids = {r['id'] for r in d['roles']}
                    d['role'] = str(raw.get('role') or '') if str(raw.get('role') or '') in ids else ''
                    if isinstance(raw.get('hist'), list):
                        d['hist'] = [dict({'r': h['r'], 'role': str(h.get('role') or ''), 't': h.get('t') or 0}, **({'rk': 1 if h['rk'] > 0 else -1} if isinstance(h.get('rk'), int) and h['rk'] else {}))
                                     for h in raw['hist'][-MAX_HIST:] if isinstance(h, dict) and h.get('r') in ('W', 'L')]
                    d['rank'] = self._rank_load(raw.get('rank'))
                    if isinstance(raw.get('log'), list):
                        d['log'] = [e for e in raw['log'][-MAX_LOG:] if isinstance(e, dict) and e.get('id')]
            except Exception:
                import logging
                logging.getLogger(__name__).exception('Unable to read game results')
        self._d = d
        return d

    def _save(self):
        p = self._path()
        if not p:
            return
        p.parent.mkdir(parents=True, exist_ok=True)
        fd, tmp = tempfile.mkstemp(prefix='.game_result.', suffix='.tmp', dir=str(p.parent))
        try:
            with os.fdopen(fd, 'w', encoding='utf-8') as stream:
                json.dump(self._d, stream, ensure_ascii=False)
            os.replace(tmp, p)
        except Exception:
            try:
                os.unlink(tmp)
            except OSError:
                pass
            raise

    # ── what the pages see ──
    @staticmethod
    def _rate(w, l):
        return round(w * 100 / (w + l)) if w + l else 0

    def _public(self, d):
        return {'wins': d['wins'], 'losses': d['losses'], 'rate': self._rate(d['wins'], d['losses']),
                'hist': [dict({'r': h['r'], 'role': h['role']}, **({'rk': h['rk']} if h.get('rk') else {})) for h in d['hist'][-10:]],
                'roles': [dict(r, rate=self._rate(r['w'], r['l'])) for r in d['roles']],
                'role': d['role'], 'started': d['started'], 'rev': d['rev'],
                'rank': {'on': d['rank']['on'], 'game': d['rank']['game'], 'cur': dict(d['rank']['cur']),
                         'start': dict(d['rank']['start']), 'log': d['rank']['log'][-30:]}}

    def state(self):
        with self.lock:
            return self._public(self._load())

    def log(self):
        with self.lock:
            d = self._load()
            return {'log': list(reversed(d['log'])), 'current': self._session(d)}

    def _session(self, d):
        rk = d['rank']
        on = rk['on'] and rk['game']
        span = lambda k: {'from': rk['start'].get(k, -1), 'to': rk['cur'].get(k, -1)} if on and (k in rk['cur'] or k in rk['start']) else None
        e = {'id': 'current', 'start': d['started'], 'end': time.time(), 'wins': d['wins'], 'losses': d['losses'],
             'rate': self._rate(d['wins'], d['losses']),
             'roles': [dict({'name': r['name'], 'icon': r['icon'], 'w': r['w'], 'l': r['l'], 'rate': self._rate(r['w'], r['l'])},
                            **({'rank': span(r['id'])} if span(r['id']) else {}))
                       for r in d['roles'] if r['w'] or r['l']]}
        if on:
            e['game'] = rk['game']
            if span(''):
                e['rank'] = span('')
            if rk['log']:
                e['rklog'] = [dict(x, k=next((r['name'] for r in d['roles'] if r['id'] == x['k']), '') if x['k'] else '') for x in rk['log']]
        return e

    # ── changes ──
    def act(self, body):
        """One change from the Dock or the Composer; returns the new state (raises ValueError on a bad request)."""
        if not isinstance(body, dict):
            raise ValueError('bad request')
        a = str(body.get('action') or '')
        with self.lock:
            d = self._load()
            role = lambda rid: next((r for r in d['roles'] if r['id'] == rid), None)
            if a in ('win', 'lose'):
                r = 'W' if a == 'win' else 'L'
                rid = str(body['role']) if body.get('role') is not None else d['role']
                if body.get('role') is not None and rid and role(rid):
                    d['role'] = rid
                cur = role(d['role'])
                if r == 'W':
                    d['wins'] += 1
                else:
                    d['losses'] += 1
                if cur:
                    cur['w' if r == 'W' else 'l'] += 1
                d['hist'].append({'r': r, 'role': cur['id'] if cur else '', 't': time.time()})
                d['hist'] = d['hist'][-MAX_HIST:]
            elif a == 'undo':
                if not d['hist']:
                    return self._public(d)
                h = d['hist'].pop()
                key = 'wins' if h['r'] == 'W' else 'losses'
                d[key] = max(0, d[key] - 1)
                cur = role(h['role'])
                if cur:
                    k = 'w' if h['r'] == 'W' else 'l'
                    cur[k] = max(0, cur[k] - 1)
            elif a == 'reset':
                # a new day: the session goes into the log (only if anything was played), then everything starts at zero
                if d['wins'] or d['losses']:
                    e = self._session(d)
                    e['id'] = uuid.uuid4().hex[:12]
                    d['log'].append(e)
                    d['log'] = d['log'][-MAX_LOG:]
                d['wins'] = d['losses'] = 0
                d['hist'] = []
                for r in d['roles']:
                    r['w'] = r['l'] = 0
                d['started'] = time.time()
                # the rank for the new day: shown or not, which game, and where it starts (the game holds until the next new day)
                rq = body.get('rank')
                rk = d['rank']
                if isinstance(rq, dict):
                    game = _game_id(rq.get('game'))
                    rk['on'] = bool(rq.get('on')) and bool(game)
                    if game and game != rk['game']:
                        rk['cur'] = {}
                    if game:
                        rk['game'] = game
                    if isinstance(rq.get('cur'), dict):
                        ids = {r['id'] for r in d['roles']} | {''}
                        for k, v in list(rq['cur'].items())[:MAX_ROLES + 1]:
                            k = str(k)[:40]
                            if k in ids and self._rk(v) is not None:
                                rk['cur'][k] = self._rk(v)
                rk['start'] = dict(rk['cur'])
                rk['log'] = []
            elif a == 'rank_cfg':
                # the Rank section: show it or not, the game, and the rank now; the day's numbers stay as they are
                rk = d['rank']
                if 'game' in body:
                    game = _game_id(body.get('game'))
                    if not game:
                        raise ValueError('bad game')
                    if game != rk['game']:
                        rk['game'] = game
                        rk['cur'], rk['start'], rk['log'] = {}, {}, []
                        for h in d['hist']:
                            h.pop('rk', None)
                if 'on' in body:
                    rk['on'] = bool(body.get('on')) and bool(rk['game'])
                if isinstance(body.get('cur'), dict):
                    if not rk['game']:
                        raise ValueError('no game')
                    ids = {r['id'] for r in d['roles']} | {''}
                    for k, v in list(body['cur'].items())[:MAX_ROLES + 1]:
                        k, to = str(k)[:40], self._rk(v)
                        if k not in ids or to is None or rk['cur'].get(k, -1) == to:
                            continue
                        cur = role(k) if k else None
                        played = (cur['w'] + cur['l']) if cur else (d['wins'] + d['losses'])
                        if rk['on'] and played:
                            self._rank_move(d, k, cur, to)   # games were played: a real move, kept with the W / L
                        else:
                            rk['cur'][k] = rk['start'][k] = to   # nothing played yet: where today starts
            elif a == 'rank_set':
                # the rank went up or down (or was fixed by hand); remembered with today's wins / losses at that moment
                rk = d['rank']
                if not (rk['on'] and rk['game']):
                    raise ValueError('rank is off')
                k = str(body.get('role') or '')
                cur = role(k) if k else None
                if k and not cur:
                    raise ValueError('role not found')
                to = self._rk(body.get('idx'))
                if to is None:
                    raise ValueError('bad rank')
                if rk['cur'].get(k, -1) == to:
                    return self._public(d)
                self._rank_move(d, k, cur, to)
            elif a == 'set':
                # fix the numbers by hand (Composer settings): today's totals, or one role's
                rid = str(body.get('role') or '')
                w, l = self._int(body.get('w')), self._int(body.get('l'))
                if rid:
                    cur = role(rid)
                    if not cur:
                        raise ValueError('role not found')
                    cur['w'], cur['l'] = w, l
                else:
                    d['wins'], d['losses'] = w, l
                d['hist'] = []
            elif a == 'role':
                rid = str(body.get('role') or '')
                if rid and not role(rid):
                    raise ValueError('role not found')
                d['role'] = rid
            elif a == 'role_add':
                if len(d['roles']) >= MAX_ROLES:
                    raise ValueError('too many roles')
                icon = body.get('icon') if body.get('icon') in ICONS else 'star'
                d['roles'].append({'id': 'r' + uuid.uuid4().hex[:8], 'name': _clean_name(body.get('name'), 'ROLE'), 'icon': icon, 'w': 0, 'l': 0})
            elif a == 'role_edit':
                cur = role(str(body.get('role') or ''))
                if not cur:
                    raise ValueError('role not found')
                if 'name' in body:
                    cur['name'] = _clean_name(body.get('name'), cur['name'])
                if body.get('icon') in ICONS:
                    cur['icon'] = body['icon']
            elif a == 'role_del':
                rid = str(body.get('role') or '')
                if not role(rid):
                    raise ValueError('role not found')
                d['roles'] = [r for r in d['roles'] if r['id'] != rid]
                if d['role'] == rid:
                    d['role'] = ''
                for h in d['hist']:
                    if h['role'] == rid:
                        h['role'] = ''
                for key in ('cur', 'start'):
                    d['rank'][key].pop(rid, None)
            elif a == 'role_move':
                rid, step = str(body.get('role') or ''), -1 if int(body.get('step') or 0) < 0 else 1
                i = next((k for k, r in enumerate(d['roles']) if r['id'] == rid), -1)
                j = i + step
                if i < 0:
                    raise ValueError('role not found')
                if 0 <= j < len(d['roles']):
                    d['roles'][i], d['roles'][j] = d['roles'][j], d['roles'][i]
            elif a == 'log_del':
                lid = str(body.get('id') or '')
                d['log'] = [e for e in d['log'] if e.get('id') != lid]
            else:
                raise ValueError('unknown action')
            d['rev'] += 1
            self._save()
            return self._public(d)


class RankImages:
    """The owner's own rank pictures, one machine each (not in git): <folder>/<game>/<key>.webp.

    key 't<n>' = a whole tier (every division of it), 's<n>' = one step (wins over its tier), 'u0' = Unranked.
    The browser turns the upload into a 250 x 250 WebP; here it is only checked and stored."""
    MAX_BYTES = 400 * 1024

    def __init__(self, dir_fn):
        self.dir_fn = dir_fn
        self._lock = threading.Lock()

    def _dir(self):
        return Path(self.dir_fn())

    @staticmethod
    def _key(k):
        k = str(k or '')
        if len(k) < 2 or k[0] not in 'tsu' or not k[1:].isdigit() or int(k[1:]) >= MAX_RANK or (k[0] == 'u' and int(k[1:]) != 0):
            raise ValueError('bad key')
        return k[0] + str(int(k[1:]))

    def listing(self):
        """{game: {key: version}}; the version changes when a picture is replaced, so pages fetch it again."""
        out, root = {}, self._dir()
        try:
            for gd in root.iterdir():
                if not gd.is_dir() or _game_id(gd.name) != gd.name or not gd.name:
                    continue
                for f in gd.glob('*.webp'):
                    try:
                        k = self._key(f.stem)
                        out.setdefault(gd.name, {})[k] = int(f.stat().st_mtime * 1000) % 100000000
                    except (ValueError, OSError):
                        continue
        except OSError:
            pass
        return out

    def path(self, game, key):
        g = _game_id(game)
        if not g:
            raise ValueError('bad game')
        return self._dir() / g / (self._key(key) + '.webp')

    def save(self, game, key, data):
        if not isinstance(data, (bytes, bytearray)) or not 12 < len(data) <= self.MAX_BYTES or data[:4] != b'RIFF' or data[8:12] != b'WEBP':
            raise ValueError('not a webp picture')
        p = self.path(game, key)
        with self._lock:
            p.parent.mkdir(parents=True, exist_ok=True)
            fd, tmp = tempfile.mkstemp(dir=str(p.parent), suffix='.tmp')
            try:
                with os.fdopen(fd, 'wb') as f:
                    f.write(data)
                os.replace(tmp, p)
            finally:
                if os.path.exists(tmp):
                    os.remove(tmp)
        return self.listing()

    def delete(self, game, key):
        p = self.path(game, key)
        with self._lock:
            try:
                p.unlink()
            except FileNotFoundError:
                pass
        return self.listing()


class CustomGames:
    """Games the owner makes (one machine each, not in git): a name and its ranks, lowest first.

    Each rank: a stable id (its picture is 't<id>' in RankImages, so moving a rank keeps its picture), a name and
    how many divisions it has (0 = none, 2..5 written 1..n). A rank without a picture shows its name only."""
    MAX_GAMES, MAX_RANKS, MAX_DIV = 30, 40, 5

    def __init__(self, dir_fn, images=None):
        self.dir_fn = dir_fn
        self.images = images
        self._lock = threading.Lock()

    def _file(self):
        return Path(self.dir_fn()) / 'custom_games.json'

    def list(self):
        try:
            data = json.loads(self._file().read_text(encoding='utf-8'))
            return [g for g in (self._clean(x) for x in data.get('games', [])) if g] if isinstance(data, dict) else []
        except (OSError, ValueError):
            return []

    @classmethod
    def _clean(cls, g):
        if not isinstance(g, dict):
            return None
        gid = _game_id(g.get('id'))
        if not gid.startswith('cg'):
            return None
        name = _clean_name(g.get('name'))[:32] or 'Custom game'
        ranks, seen, total = [], set(), 0
        for r in (g.get('ranks') or [])[:cls.MAX_RANKS]:
            if not isinstance(r, dict):
                continue
            try:
                rid, div = int(r.get('id')), int(r.get('div') or 0)
            except (TypeError, ValueError):
                continue
            if not 0 <= rid < MAX_RANK or rid in seen:
                continue
            div = div if 2 <= div <= cls.MAX_DIV else 0
            if total + max(1, div) > MAX_RANK:
                break
            seen.add(rid); total += max(1, div)
            ranks.append({'id': rid, 'name': _clean_name(r.get('name'))[:24] or f'Rank {len(ranks) + 1}', 'div': div})
        return {'id': gid, 'name': name, 'ranks': ranks}

    def _write(self, games):
        p = self._file()
        p.parent.mkdir(parents=True, exist_ok=True)
        fd, tmp = tempfile.mkstemp(dir=str(p.parent), suffix='.tmp')
        try:
            with os.fdopen(fd, 'w', encoding='utf-8') as f:
                json.dump({'games': games}, f, ensure_ascii=False, indent=1)
            os.replace(tmp, p)
        finally:
            if os.path.exists(tmp):
                os.remove(tmp)

    def save(self, game):
        """Add or change one game; a game without an id gets a new one. Gives back (all games, the saved game)."""
        if not isinstance(game, dict):
            raise ValueError('bad game')
        with self._lock:
            games = self.list()
            g = dict(game)
            if not g.get('id'):
                if len(games) >= self.MAX_GAMES:
                    raise ValueError('too many games')
                g['id'] = 'cg' + uuid.uuid4().hex[:10]
            g = self._clean(g)
            if not g:
                raise ValueError('bad game')
            i = next((n for n, x in enumerate(games) if x['id'] == g['id']), -1)
            if i < 0:
                if len(games) >= self.MAX_GAMES:
                    raise ValueError('too many games')
                games.append(g)
            else:
                games[i] = g
            self._write(games)
        return games, g

    def delete(self, gid):
        gid = _game_id(gid)
        with self._lock:
            games = [g for g in self.list() if g['id'] != gid]
            self._write(games)
        if gid.startswith('cg'):
            import shutil
            shutil.rmtree(Path(self.dir_fn()) / gid, ignore_errors=True)   # its pictures go with it
        return games
