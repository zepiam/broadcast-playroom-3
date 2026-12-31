import json
import threading
import time
import uuid
import logging
import os
import tempfile
from datetime import datetime, timedelta
from pathlib import Path
from collections import deque


class OverlayEvents:
    """Process-local event relay shared by the desktop app and OBS browser."""
    allowed = {'UI_LANG', 'STREAM_SUMMARY', 'GAME_RESULT_UPDATE', 'SPEEDRUN_UPDATE', 'GACHA_PLAY', 'RANK_IMG_UPDATE', 'ASK_UPDATE', 'GIVEAWAY_UPDATE', 'CHAT_MESSAGE', 'CHAT_CLEAR', 'CHAT_DELETE',
               'RANDOMIZER_SPIN', 'REPLIE_ACTION', 'REPLIE_DISMISS',
               'DESKTOP_CHAT_MESSAGE','DESKTOP_CHAT_CLEAR','DESKTOP_OVERLAY_STATE','DESKTOP_OVERLAY_SETTINGS', 'AVATAR_STATE', 'VIEWERS_UPDATE', 'DOCK_CONTROL', 'CANVAS_LAYOUT_SAVED', 'EVENT_ALERT', 'EVENT_ALERT_CONFIG', 'EVENT_ALERT_SPEAK', 'EVENT_ALERT_START', 'EVENT_ALERT_SPOKEN', 'EVENT_LIST_UPDATE', 'POPUP_INFO', 'GOAL_UPDATE'}

    def __init__(self):
        self.chat_log_path = None   # the old single log.txt (still used when no folder is set, e.g. some tests)
        self.chat_log_dir = None    # data/log/chat: one file per day, YYYY-MM-DD.txt
        self._last_log_cleanup = 0
        self.lock = threading.Lock()
        self.epoch = uuid.uuid4().hex
        self.sequence = 0
        self.events = deque(maxlen=1000)
        self.seen = deque(maxlen=1000)
        self.states = {}
        self.chat = deque(maxlen=100)
        self.event_list_path = None   # set by the app: a function giving event_list.json (the Event List widget's names)
        self._el = None
        self.goal_counts_path = None  # set by the app: a function giving goal_counts.json (the Goal widget's running totals)
        self._goal = None
        self.on_event = None          # set by the app: the stream summary counts what passes here

    KEEP_DAYS = 7
    _DAY_FILE = __import__('re').compile(r'^(\d{4}-\d{2}-\d{2})\.txt$')

    def _day_file(self, when=None):
        return Path(self.chat_log_dir()) / (time.strftime('%Y-%m-%d', time.localtime(when)) + '.txt')

    def migrate_chat_log(self):
        """Move the old single log.txt into the daily files (each line to the day it was written; a line with no
        date stays with the line before it). Runs once; the old file is removed after the move."""
        if not (self.chat_log_dir and self.chat_log_path):
            return 0
        with self.lock:
            old = Path(self.chat_log_path())
            if not old.is_file():
                return 0
            folder = Path(self.chat_log_dir()); folder.mkdir(parents=True, exist_ok=True)
            days, day, moved = {}, None, 0
            with old.open('r', encoding='utf-8', errors='replace', newline='') as source:
                for line in source:
                    if line.startswith('[') and line[20:21] == ']':
                        try:
                            datetime.strptime(line[1:20], '%Y-%m-%d %H:%M:%S'); day = line[1:11]
                        except ValueError:
                            pass
                    days.setdefault(day or time.strftime('%Y-%m-%d'), []).append(line if line.endswith('\n') else line + '\n')
                    moved += 1
            for d, lines in sorted(days.items()):
                with (folder / (d + '.txt')).open('a', encoding='utf-8', newline='') as target:
                    target.writelines(lines)
            try: old.unlink()
            except OSError: logging.getLogger(__name__).exception('Unable to remove the old chat log after moving it')
            return moved

    def prune_chat_log(self, now=None):
        """Remove chat older than seven days. Daily files: whole files of older days are deleted.
        The old single file: only dated lines older than seven days are removed; unknown lines are kept."""
        now = time.time() if now is None else now
        if self.chat_log_dir:
            try: self.migrate_chat_log()
            except Exception: logging.getLogger(__name__).exception('Unable to move the old chat log')
            with self.lock:
                self._last_log_cleanup = now
                folder = Path(self.chat_log_dir())
                if not folder.is_dir():
                    return 0
                first_kept = (datetime.fromtimestamp(now) - timedelta(days=self.KEEP_DAYS)).strftime('%Y-%m-%d')
                removed = 0
                for f in folder.iterdir():
                    m = self._DAY_FILE.match(f.name)
                    if m and m.group(1) < first_kept and f.is_file():
                        try: f.unlink(); removed += 1
                        except OSError: logging.getLogger(__name__).exception('Unable to remove old chat log %s', f.name)
                return removed
        with self.lock:
            self._last_log_cleanup = now
            if not self.chat_log_path:
                return 0
            path = Path(self.chat_log_path())
            if not path.is_file():
                return 0
            cutoff = datetime.fromtimestamp(now) - timedelta(days=7)
            temporary = None
            removed = 0
            try:
                with path.open('r', encoding='utf-8', newline='') as source, tempfile.NamedTemporaryFile(mode='w', encoding='utf-8', newline='', dir=path.parent, prefix='.chat-retention-', suffix='.tmp', delete=False) as target:
                    temporary = target.name
                    for line in source:
                        try:
                            stamp = datetime.strptime(line[1:20], '%Y-%m-%d %H:%M:%S') if line.startswith('[') and line[20:21] == ']' else None
                        except ValueError:
                            stamp = None
                        if stamp is not None and stamp < cutoff:
                            removed += 1
                        else:
                            target.write(line)
                if removed:
                    os.replace(temporary, path)
                    temporary = None
                return removed
            finally:
                if temporary:
                    try: os.unlink(temporary)
                    except OSError: pass

    def publish(self, item):
        sequence, fresh = self._publish(item)
        if fresh and self.on_event:      # outside the lock; whatever goes wrong there must never stop chat or alerts
            try: self.on_event(item.get('event'), item.get('payload'))
            except Exception: logging.getLogger(__name__).exception('Event listener failed')
        return sequence

    def _publish(self, item):
        event = item.get('event')
        if event == 'CHAT_MESSAGE' and time.time() - self._last_log_cleanup >= 3600:
            # the log is a side job: whatever goes wrong there must never stop chat reaching OBS
            self._last_log_cleanup = time.time()
            try: self.prune_chat_log()
            except Exception: logging.getLogger(__name__).exception('Unable to prune chat log')
        if event not in self.allowed:
            raise ValueError('Unsupported overlay event')
        with self.lock:
            payload = item.get('payload')
            if not isinstance(payload, dict):
                raise ValueError('Event payload must be an object')
            event_id = ('chat:' + str(payload['id'])) if event == 'CHAT_MESSAGE' and isinstance(payload.get('id'), int) else str(item.get('id') or uuid.uuid4().hex)
            if event_id in self.seen:
                return self.sequence, False
            self.seen.append(event_id)
            self.sequence += 1
            entry = {'seq': self.sequence, 'id': event_id, 'event': event,
                     'payload': item.get('payload'), 'client': item.get('client'),
                     'time': time.time()}
            self.events.append(entry)
            if event == 'EVENT_ALERT':
                # the Event List widget keeps its own copy; a problem there must never stop the alert itself
                try: self._el_record(payload)
                except Exception: logging.getLogger(__name__).exception('Unable to record event list')
                try: self._goal_record(payload)
                except Exception: logging.getLogger(__name__).exception('Unable to record goal totals')
            if event == 'AVATAR_STATE':
                self.states[event+':'+str(payload.get('widget_id') or '*')] = entry
            elif event in ('ASK_UPDATE', 'GIVEAWAY_UPDATE', 'VIEWERS_UPDATE', 'AVATAR_STATE', 'UI_LANG'):
                self.states[event] = entry
            elif event == 'CHAT_MESSAGE':
                self.chat.append(entry)
                if self.chat_log_dir or self.chat_log_path:
                    try:
                        if self.chat_log_dir:
                            path=self._day_file(); path.parent.mkdir(parents=True, exist_ok=True)
                        else:
                            path=Path(self.chat_log_path())
                        def plain(value):
                            return str(value or '').replace('\r','\\r').replace('\n','\\n')
                        line=f"[{time.strftime('%Y-%m-%d %H:%M:%S')}] [{plain(payload.get('platform'))}] {plain(payload.get('username'))}: {plain(payload.get('raw_text') or payload.get('text'))}\n"
                        with path.open('a',encoding='utf-8') as stream:stream.write(line)
                    except Exception:
                        logging.getLogger(__name__).exception('Unable to append chat log')
            elif event == 'CHAT_DELETE':
                target=str(payload.get('id',''))
                self.chat=deque([row for row in self.chat if str(row['payload'].get('id',row['id']))!=target],maxlen=100)
            elif event == 'CHAT_CLEAR':
                self.chat.clear()
            elif event == 'REPLIE_DISMISS':
                self.states.pop('REPLIE_ACTION', None)
            elif event == 'REPLIE_ACTION':
                self.states[event] = entry
            return self.sequence, True

    # ── Event List widget: latest supporters and running totals per viewer ─────────────────────────────
    # Kept apart from the home page's activity list (clearing that does not clear this). Newest first.
    EL_KEEP = 100          # latest events kept
    EL_MAX_PEOPLE = 3000   # running totals kept (the least recent are dropped first)
    EL_TYPES = {'donation', 'superchat', 'sub', 'giftsub', 'bits', 'balloon', 'adballoon', 'raid', 'follow'}

    def _el_file(self):
        try: return Path(self.event_list_path()) if self.event_list_path else None
        except Exception: return None

    def _el_load(self):
        if self._el is None:
            data = {'recent': [], 'totals': {}}
            path = self._el_file()
            if path and path.is_file():
                try:
                    raw = json.loads(path.read_text(encoding='utf-8'))
                    if isinstance(raw.get('recent'), list): data['recent'] = [r for r in raw['recent'] if isinstance(r, dict)][:self.EL_KEEP]
                    if isinstance(raw.get('totals'), dict): data['totals'] = {k: v for k, v in raw['totals'].items() if isinstance(v, dict)}
                except Exception:
                    logging.getLogger(__name__).exception('Unable to read event list')
            self._el = data
        return self._el

    def _el_save(self):
        path = self._el_file()
        if not path: return
        path.parent.mkdir(parents=True, exist_ok=True)
        fd, tmp = tempfile.mkstemp(prefix='.event_list.', suffix='.tmp', dir=str(path.parent))
        try:
            with os.fdopen(fd, 'w', encoding='utf-8') as stream: json.dump(self._el, stream, ensure_ascii=False)
            os.replace(tmp, path)
        except Exception:
            try: os.unlink(tmp)
            except OSError: pass
            raise

    @staticmethod
    def _el_num(value):
        try:
            n = float(value)
            return n if n == n and abs(n) < 1e12 else 0.0
        except (TypeError, ValueError):
            return 0.0

    def _el_add(self, payload, sample=False):
        """Add one event to the list and the totals (call with the lock held). Returns True when it was new."""
        ev = str(payload.get('event') or '')
        name = str(payload.get('username') or '').strip()[:80]
        if ev not in self.EL_TYPES or not name:
            return False
        data = self._el_load()
        ident = str(payload.get('id') or uuid.uuid4().hex)[:200]
        if any(r.get('id') == ident for r in data['recent']):
            return False
        platform = str(payload.get('platform') or '')[:20]
        num = self._el_num
        item = {'id': ident, 'event': ev, 'platform': platform, 'source': str(payload.get('source') or '')[:20], 'username': name,
                'amount': num(payload.get('amount')), 'amountText': str(payload.get('amountText') or '')[:40],
                'count': int(num(payload.get('count'))), 'months': int(num(payload.get('months'))), 'viewers': int(num(payload.get('viewers'))),
                'text': str(payload.get('text') or '')[:300], 'time': time.time()}
        if sample: item['sample'] = True
        data['recent'].insert(0, item)
        del data['recent'][self.EL_KEEP:]
        key = ('sample|' if sample else '') + platform + '|' + name.lower()
        t = data['totals'].setdefault(key, {'name': name, 'platform': platform, 'donate': 0, 'gift': 0, 'subs': 0, 'bits': 0, 'balloon': 0, 'times': 0, 'last': 0})
        if sample: t['sample'] = True
        t['name'] = name; t['times'] = t.get('times', 0) + 1; t['last'] = item['time']
        if ev in ('donation', 'superchat'): t['donate'] = round(t.get('donate', 0) + item['amount'], 2)
        elif ev == 'giftsub': t['gift'] = t.get('gift', 0) + max(1, item['count'])
        elif ev == 'sub': t['subs'] = t.get('subs', 0) + 1
        elif ev == 'bits': t['bits'] = t.get('bits', 0) + int(item['amount'])
        elif ev in ('balloon', 'adballoon'): t['balloon'] = t.get('balloon', 0) + max(1, item['count'])
        if len(data['totals']) > self.EL_MAX_PEOPLE:
            for k, _ in sorted(data['totals'].items(), key=lambda kv: kv[1].get('last', 0))[:len(data['totals']) - self.EL_MAX_PEOPLE]:
                data['totals'].pop(k, None)
        return True

    def _el_record(self, payload):
        # real events only: alert tests and demos never enter the list
        if not self.event_list_path or payload.get('demo') or payload.get('test'):
            return
        if self._el_add(payload):
            self._el_save()

    # ── Goal widget: running totals per source, only ever counting up ──────────────────────────────────
    # Each Goal widget remembers the totals at the moment its goal started (its own starting point), so a goal
    # counts what came in since then, even while OBS or the Composer was closed. Tests and demos never count.
    GOAL_KEYS = ('easydonate', 'hiwdo', 'twitch_sub', 'twitch_gift', 'kick_sub', 'kick_gift', 'youtube_sub', 'youtube_gift')

    def _goal_file(self):
        try: return Path(self.goal_counts_path()) if self.goal_counts_path else None
        except Exception: return None

    def _goal_load(self):
        if self._goal is None:
            data = {k: 0 for k in self.GOAL_KEYS}
            path = self._goal_file()
            if path and path.is_file():
                try:
                    raw = json.loads(path.read_text(encoding='utf-8'))
                    for k in self.GOAL_KEYS:
                        n = self._el_num(raw.get(k)) if isinstance(raw, dict) else 0
                        data[k] = n if n > 0 else 0
                except Exception:
                    logging.getLogger(__name__).exception('Unable to read goal totals')
            self._goal = data
        return self._goal

    def _goal_record(self, payload):
        if not self.goal_counts_path or payload.get('demo') or payload.get('test'):
            return
        ev, plat = str(payload.get('event') or ''), str(payload.get('platform') or '')
        key, add = None, 0
        if ev == 'donation' and plat == 'easydonate':
            if payload.get('source') == 'men9ch':
                return          # the site's own goal counts these; the Goal bar adds the site's total itself
            key = 'hiwdo' if payload.get('source') == 'hiwdo' else 'easydonate'
            add = self._el_num(payload.get('amount'))
        elif ev in ('sub', 'giftsub') and plat in ('twitch', 'kick', 'youtube'):
            key = plat + ('_sub' if ev == 'sub' else '_gift')
            add = 1 if ev == 'sub' else max(1, int(self._el_num(payload.get('count'))))
        if not key or add <= 0:
            return
        data = self._goal_load()
        data[key] = round(data.get(key, 0) + add, 2)
        path = self._goal_file()
        path.parent.mkdir(parents=True, exist_ok=True)
        fd, tmp = tempfile.mkstemp(prefix='.goal_counts.', suffix='.tmp', dir=str(path.parent))
        try:
            with os.fdopen(fd, 'w', encoding='utf-8') as stream: json.dump(data, stream)
            os.replace(tmp, path)
        except Exception:
            try: os.unlink(tmp)
            except OSError: pass
            raise

    def goal_counts(self):
        with self.lock:
            return dict(self._goal_load())

    def event_list(self):
        with self.lock:
            data = self._el_load()
            return {'recent': [dict(r) for r in data['recent']], 'totals': [dict(v) for v in data['totals'].values()]}

    def event_list_change(self, action):
        """'clear' = forget everything, 'clear-samples' = only the sample names, 'samples' = add sample names to try the widget."""
        with self.lock:
            data = self._el_load()
            if action == 'clear':
                data['recent'] = []; data['totals'] = {}
            elif action == 'clear-samples':
                data['recent'] = [r for r in data['recent'] if not r.get('sample')]
                data['totals'] = {k: v for k, v in data['totals'].items() if not v.get('sample')}
            elif action == 'samples':
                stamp = uuid.uuid4().hex[:8]
                rows = [('follow', 'twitch', 'ผู้ชมใหม่', {}), ('bits', 'twitch', 'สายเชียร์', {'amount': 500}),
                        ('giftsub', 'twitch', 'สายเปย์', {'count': 5}), ('sub', 'youtube', 'แฟนคลับ', {'months': 6}),
                        ('superchat', 'youtube', 'คุณมะลิ', {'amount': 300, 'amountText': '฿300.00', 'text': 'เป็นกำลังใจให้ครับ'}),
                        ('donation', 'easydonate', 'พี่ใจดี', {'amount': 1000, 'text': 'ไลฟ์สนุกมากครับ'})]
                for i, (ev, plat, name, extra) in enumerate(rows):
                    self._el_add({'id': f'sample-{stamp}-{i}', 'event': ev, 'platform': plat, 'username': name, **extra}, sample=True)
            else:
                raise ValueError('Unknown action')
            self._el_save()
        self.publish({'event': 'EVENT_LIST_UPDATE', 'payload': {'action': action}})
        return self.event_list()

    def read(self, after=None, epoch=None):
        with self.lock:
            reset = bool(after is None or epoch != self.epoch or after > self.sequence or (self.events and after < self.events[0]['seq'] - 1))
            if reset:
                now = time.time()
                events = list(self.chat)
                for event, entry in self.states.items():
                    if event == 'REPLIE_ACTION':
                        duration = float((entry['payload'] or {}).get('duration') or 5)
                        if not (entry['payload'] or {}).get('isLoop') and now - entry['time'] >= duration:
                            continue
                        entry = dict(entry, payload=dict(entry['payload'], duration=duration - (now-entry['time'])))
                    events.append(entry)
                events.sort(key=lambda e: e['seq'])
            else:
                events = [entry for entry in self.events if entry['seq'] > after]
            return {'epoch': self.epoch, 'cursor': self.sequence, 'events': events, 'reset': reset}


overlay_events = OverlayEvents()
