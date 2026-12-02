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
    allowed = {'UI_LANG', 'ASK_UPDATE', 'GIVEAWAY_UPDATE', 'CHAT_MESSAGE', 'CHAT_CLEAR', 'CHAT_DELETE',
               'RANDOMIZER_SPIN', 'REPLIE_ACTION', 'REPLIE_DISMISS',
               'DESKTOP_CHAT_MESSAGE','DESKTOP_CHAT_CLEAR','DESKTOP_OVERLAY_STATE','DESKTOP_OVERLAY_SETTINGS', 'PLAYROOM_PLAY_CLIP', 'AVATAR_STATE', 'VIEWERS_UPDATE', 'DOCK_CONTROL', 'CANVAS_LAYOUT_SAVED', 'EVENT_ALERT', 'EVENT_ALERT_CONFIG', 'EVENT_ALERT_SPEAK', 'EVENT_ALERT_START', 'EVENT_ALERT_SPOKEN'}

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
                return self.sequence
            self.seen.append(event_id)
            self.sequence += 1
            entry = {'seq': self.sequence, 'id': event_id, 'event': event,
                     'payload': item.get('payload'), 'client': item.get('client'),
                     'time': time.time()}
            self.events.append(entry)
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
            elif event in ('REPLIE_ACTION', 'PLAYROOM_PLAY_CLIP'):
                self.states[event] = entry
            return self.sequence

    def read(self, after=None, epoch=None):
        with self.lock:
            reset = bool(after is None or epoch != self.epoch or after > self.sequence or (self.events and after < self.events[0]['seq'] - 1))
            if reset:
                now = time.time()
                events = list(self.chat)
                for event, entry in self.states.items():
                    if event in ('REPLIE_ACTION', 'PLAYROOM_PLAY_CLIP'):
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
