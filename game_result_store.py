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
                'roles': [{'id': i, 'name': n, 'icon': c, 'w': 0, 'l': 0} for i, n, c in DEFAULT_ROLES], 'log': []}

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
                        d['hist'] = [{'r': h['r'], 'role': str(h.get('role') or ''), 't': h.get('t') or 0}
                                     for h in raw['hist'][-MAX_HIST:] if isinstance(h, dict) and h.get('r') in ('W', 'L')]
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
                'hist': [{'r': h['r'], 'role': h['role']} for h in d['hist'][-10:]],
                'roles': [dict(r, rate=self._rate(r['w'], r['l'])) for r in d['roles']],
                'role': d['role'], 'started': d['started'], 'rev': d['rev']}

    def state(self):
        with self.lock:
            return self._public(self._load())

    def log(self):
        with self.lock:
            d = self._load()
            return {'log': list(reversed(d['log'])), 'current': self._session(d)}

    def _session(self, d):
        return {'id': 'current', 'start': d['started'], 'end': time.time(), 'wins': d['wins'], 'losses': d['losses'],
                'rate': self._rate(d['wins'], d['losses']),
                'roles': [{'name': r['name'], 'icon': r['icon'], 'w': r['w'], 'l': r['l'], 'rate': self._rate(r['w'], r['l'])}
                          for r in d['roles'] if r['w'] or r['l']]}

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
