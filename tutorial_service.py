"""Tutorial window: the pages the owner writes on men9ch.com, read-only.

GET https://www.men9ch.com/api/bp3/tutorial gives the published text (JSON); pictures and clips are separate files named
by their SHA-256. Both are kept in the data folder, so whatever was read once also opens without internet.
Nothing about the user is sent. The site's answer is checked and rebuilt here: unknown fields are dropped, text stays
plain text, and a file is stored only when its address, size and SHA-256 are right.
"""
import hashlib
import json
import os
import re
import threading
import time
from pathlib import Path

BASE_URL = 'https://www.men9ch.com'
DOC_PATH = '/api/bp3/tutorial'
MEDIA_PATH = '/api/bp3/tutorial-media/'
MIME = {'png': 'image/png', 'jpg': 'image/jpeg', 'jpeg': 'image/jpeg', 'webp': 'image/webp', 'gif': 'image/gif', 'webm': 'video/webm'}
MAX_DOC, MAX_IMAGE, MAX_VIDEO = 4 * 1024 * 1024, 5 * 1024 * 1024, 20 * 1024 * 1024
ASK_AGAIN = 20      # seconds between two questions to the site, however often the window is opened
_NAME = re.compile(r'([0-9a-f]{64})\.([a-z0-9]{3,4})')
_GLYPH = re.compile(r'(?:lucide|bp3):[a-z0-9-]{1,60}')
_SHAPES = {'path', 'circle', 'rect', 'line', 'polyline', 'polygon', 'ellipse'}
_ATTRS = {'d', 'x', 'y', 'width', 'height', 'rx', 'ry', 'cx', 'cy', 'r', 'x1', 'y1', 'x2', 'y2', 'points'}
_NUMBERS = re.compile(r'[MmLlHhVvCcSsQqTtAaZz0-9eE\s.,+-]{1,4000}')
_ID = re.compile(r'[A-Za-z0-9_-]{1,40}')
_SPOT = re.compile(r'[a-z0-9_.-]{1,60}')
_LINK = re.compile(r'[A-Za-z0-9_-]{1,60}/[A-Za-z0-9_-]{1,60}')


def _base_url():
    # test runs only (BP3_TEST_ISOLATE=1): a fake site on this PC; a normal run always talks to men9ch.com
    fake = os.environ.get('BP3_MEN9CH_URL', '')
    return fake if os.environ.get('BP3_TEST_ISOLATE') == '1' and fake.startswith('http://127.0.0.1:') else BASE_URL


def _words(value, limit):
    value = value if isinstance(value, dict) else {}
    return {lang: str(value.get(lang) or '').replace('\r\n', '\n').strip()[:limit] if isinstance(value.get(lang), str) else '' for lang in ('th', 'en')}


def _size(value):
    return value if isinstance(value, int) and not isinstance(value, bool) and 0 < value <= 10000 else 0


def _file(value, base, poster=False):
    if not isinstance(value, dict) or value.get('type') not in (('image',) if poster else ('image', 'video')):
        return None
    url, digest, size = value.get('url'), value.get('sha256'), value.get('bytes')
    prefix = base + MEDIA_PATH
    if not isinstance(url, str) or not url.startswith(prefix):
        return None
    match = _NAME.fullmatch(url[len(prefix):])
    kind = value['type']
    if not match or match[1] != digest or MIME.get(match[2], '').split('/')[0] != kind:
        return None
    if not isinstance(size, int) or isinstance(size, bool) or not 0 < size <= (MAX_VIDEO if kind == 'video' else MAX_IMAGE):
        return None
    out = {'type': kind, 'file': match[0], 'bytes': size, 'width': _size(value.get('width')), 'height': _size(value.get('height'))}
    if kind == 'video':
        out['poster'] = _file(value.get('poster'), base, True)
    return out


def _icons(value, base):
    """Pictures the owner put inside a sentence: {sha256: file}."""
    out = {}
    for key, item in list(value.items())[:120] if isinstance(value, dict) else []:
        f = _file(item, base, True)
        if f and f['file'].startswith(f'{key}.'):
            out[key] = f
    return out


def _glyphs(value):
    """Line icons as shapes, {'lucide:settings': [['path', {'d': '...'}], ...]}: only plain shapes, never markup."""
    out = {}
    for key, nodes in list(value.items())[:120] if isinstance(value, dict) else []:
        if not _GLYPH.fullmatch(key) or not isinstance(nodes, list) or not 0 < len(nodes) <= 40:
            continue
        shapes = []
        for node in nodes:
            if not (isinstance(node, list) and len(node) == 2 and node[0] in _SHAPES and isinstance(node[1], dict)):
                break
            attrs = {k: str(v) for k, v in node[1].items() if k in _ATTRS and _NUMBERS.fullmatch(str(v))}
            if node[1].get('fill') == 'currentColor':
                attrs['fill'] = 'currentColor'
            shapes.append([node[0], attrs])
        else:
            out[key] = shapes
    return out


def _runs(value, limit):
    """The same words cut into styled pieces (bold, italic, highlight, size). A language without usable pieces is left out: its plain text is shown."""
    out = {}
    for lang in ('th', 'en'):
        pieces, room = [], limit
        items = value.get(lang) if isinstance(value, dict) else None
        for r in _list(items, 2000):
            text = r['t'].replace('\r\n', '\n')[:room] if isinstance(r.get('t'), str) else ''
            if not text:
                continue
            room -= len(text)
            piece = {'t': text, **{k: 1 for k in ('b', 'i', 'e') if r.get(k) in (1, True)}}
            if r.get('size') in ('s', 'l', 'x'):
                piece['size'] = r['size']
            pieces.append(piece)
        if any(p['t'].strip() for p in pieces):
            out[lang] = pieces
    return out


def _blocks(value, base):
    """Text and media of one page, top to bottom; empty blocks and kinds this version does not know are left out."""
    out = []
    for b in _list(value, 30):
        if b.get('type') == 'text':
            text = _words(b.get('text'), 12000)   # icon marks make it longer than the 4000 letters the editor allows
            if any(text.values()):
                block = {'type': 'text', 'text': text, 'icons': _icons(b.get('icons'), base), 'glyphs': _glyphs(b.get('glyphs'))}
                runs = {lang: r for lang, r in _runs(b.get('runs'), 12000).items() if text[lang]}
                if runs:
                    block['runs'] = runs
                out.append(block)
        elif b.get('type') == 'media':
            media = b.get('media') if isinstance(b.get('media'), dict) else {}
            media = {lang: _file(media.get(lang), base) for lang in ('th', 'en')}
            if any(media.values()):
                out.append({'type': 'media', 'media': media})
        elif b.get('type') == 'link':   # a button to another page of the tutorial
            text, to = _words(b.get('text'), 120), b.get('to')
            if any(text.values()) and isinstance(to, str) and _LINK.fullmatch(to):
                out.append({'type': 'link', 'to': to, 'text': text})
    return out


def _list(value, limit):
    return [x for x in value if isinstance(x, dict)][:limit] if isinstance(value, list) else []


def clean(raw, base=BASE_URL):
    """The site's JSON as the window uses it; raises ValueError when it is not a tutorial at all."""
    if not isinstance(raw, dict) or raw.get('schema') != 1 or not isinstance(raw.get('sections'), list):
        raise ValueError('not a tutorial')
    seen = set()

    def ident(item):
        value = item.get('id')
        if not isinstance(value, str) or not _ID.fullmatch(value) or value in seen:
            return None
        seen.add(value)
        return value
    sections = []
    for s in _list(raw['sections'], 60):
        sid = ident(s)
        topics = []
        for t in _list(s.get('topics'), 200) if sid else []:
            tid = ident(t)
            pages = []
            for p in _list(t.get('pages'), 60) if tid else []:
                pid = ident(p)
                blocks = _blocks(p.get('blocks'), base) if pid else []
                if blocks:
                    spots = p.get('spots') if isinstance(p.get('spots'), list) else []
                    pages.append({'id': pid, 'title': _words(p.get('title'), 120), 'blocks': blocks, 'spots': [x for x in spots[:60] if isinstance(x, str) and _SPOT.fullmatch(x)]})
            if pages:
                topics.append({'id': tid, 'title': _words(t.get('title'), 120), 'pages': pages})
        if topics:
            sections.append({'id': sid, 'title': _words(s.get('title'), 120), 'topics': topics})
    revision = raw.get('revision')
    return {'revision': revision if isinstance(revision, int) else 0, 'sections': sections}


class Tutorial:
    def __init__(self, folder, version, base_url=None):
        self.folder = Path(folder)
        self.media_dir = self.folder / 'media'
        self.base = (base_url or _base_url()).rstrip('/')
        self.headers = {'User-Agent': f'BroadcastPlayroom3/{version}'}
        self.lock = threading.Lock()
        self.asking = threading.Lock()
        self.file_locks = {}
        self.asked = None
        self.doc, self.etag, self.online = None, '', None
        try:
            saved = json.loads((self.folder / 'tutorial.json').read_text(encoding='utf-8'))
            self.doc, self.etag = clean(saved['raw'], self.base), str(saved.get('etag') or '')
        except Exception:
            pass   # first run, or a damaged copy: the site is asked again without an ETag

    def public(self):
        with self.lock:
            return {'doc': self.doc, 'online': self.online}

    def refresh(self):
        """Ask the site for a newer version; the saved copy stays in use when that fails."""
        with self.asking:
            if self.asked is not None and time.monotonic() - self.asked < ASK_AGAIN:
                return self.public()
            online = False
            try:
                import requests
                headers = dict(self.headers, Accept='application/json')
                if self.etag and self.doc is not None:
                    headers['If-None-Match'] = self.etag
                with requests.get(self.base + DOC_PATH, headers=headers, timeout=(6, 15), stream=True, allow_redirects=False) as r:
                    if r.status_code == 304:
                        online = True
                    elif r.status_code == 200:
                        raw = json.loads(self._read(r, MAX_DOC).decode('utf-8'))
                        doc = clean(raw, self.base)
                        etag = r.headers.get('ETag', '')
                        self._save(self.folder / 'tutorial.json', json.dumps({'etag': etag, 'raw': raw}, ensure_ascii=False).encode('utf-8'))
                        with self.lock:
                            self.doc, self.etag = doc, etag
                        online = True
                        self._tidy()
            except Exception as error:
                print(f'[TUTORIAL] site not read: {type(error).__name__}')
            with self.lock:
                self.online = online
            self.asked = time.monotonic()
            return self.public()

    @staticmethod
    def _read(response, limit):
        data = bytearray()
        for part in response.iter_content(65536):
            data += part
            if len(data) > limit:
                raise ValueError('too large')
        return bytes(data)

    @staticmethod
    def _save(path, data):
        path.parent.mkdir(parents=True, exist_ok=True)
        temp = path.with_name(f'{path.name}.{threading.get_ident()}.part')
        try:
            temp.write_bytes(data)
            os.replace(temp, path)
        finally:
            if temp.exists():
                temp.unlink()

    def _files(self):
        out = {}
        for s in (self.doc or {}).get('sections', []):
            for t in s['topics']:
                for p in t['pages']:
                    for f in (f for b in p['blocks'] for f in (b['media'] if b['type'] == 'media' else b.get('icons', {})).values()):
                        for x in (f, (f or {}).get('poster')):
                            if x:
                                out[x['file']] = x
        return out

    def _tidy(self):
        """Files no page uses any more leave the disk."""
        keep = self._files()
        for path in self.media_dir.glob('*') if self.media_dir.is_dir() else []:
            if path.name not in keep and _NAME.fullmatch(path.name):
                try:
                    path.unlink()
                except OSError:
                    pass   # being shown right now: next time

    def media(self, name):
        """(path, mime) of one file of the current tutorial, fetched once; None when it cannot be had."""
        with self.lock:
            entry = self._files().get(name)
            guard = self.file_locks.setdefault(name, threading.Lock()) if entry else None
        if not entry:
            return None
        path, mime = self.media_dir / name, MIME[name.rsplit('.', 1)[1]]
        with guard:
            if path.is_file() and path.stat().st_size == entry['bytes']:
                return path, mime
            try:
                import requests
                with requests.get(self.base + MEDIA_PATH + name, headers=self.headers, timeout=(6, 20), stream=True, allow_redirects=False) as r:
                    if r.status_code != 200:
                        return None
                    data = self._read(r, entry['bytes'])
                if len(data) != entry['bytes'] or hashlib.sha256(data).hexdigest() != name[:64]:
                    print('[TUTORIAL] a file did not match its checksum, not kept')
                    return None
                self._save(path, data)
                return path, mime
            except Exception as error:
                print(f'[TUTORIAL] file not read: {type(error).__name__}')
                return None
