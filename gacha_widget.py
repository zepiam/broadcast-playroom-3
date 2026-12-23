"""Gacha widget: a viewer types the widget's command in chat, a fortune is drawn here once, and every page showing the widget
plays the same result (event GACHA_PLAY). The pages queue and play them one by one (src/gacha_widget.js, src/gacha.html).
Settings live on the widget itself (gc* keys in the layout); nothing is written to disk."""
import collections, logging, random, re, threading, time

TIERS = 5            # best to worst: very lucky, lucky, normal, unlucky, very unlucky
BUILT_IN = 100       # ready-made fortunes for each tier in gacha.html, chosen by number
MAX_WAIT = 20        # viewers waiting for one widget; more are left out (and may try again)
DEFAULT_CMD = '!gacha'


def _num(v, d, lo, hi):
    try: v = float(v)
    except (TypeError, ValueError): return d
    return min(hi, max(lo, v)) if v == v else d


def _norm(text):
    return ' '.join(str(text or '').split()).casefold()


def commands(widget):
    """The words that start it: one, or several with commas between."""
    raw = widget.get('gcCmd')
    raw = DEFAULT_CMD if raw is None else str(raw)
    return [c for c in (_norm(x)[:60] for x in raw.split(',')) if c]


def matches(text, cmds):
    text = _norm(text)
    return any(text == c or text.startswith(c + ' ') for c in cmds)


class Gacha:
    def __init__(self, get_layout, publish, clock=time.monotonic, rng=None):
        self.get_layout, self.publish, self.clock, self.rng = get_layout, publish, clock, rng or random.SystemRandom()
        self.lock = threading.Lock()
        self._widgets, self._read_at = [], None
        self.seen = collections.deque(maxlen=500)
        self.last = collections.OrderedDict()   # (widget, platform, viewer) -> when they last played
        self.busy = {}                          # widget -> when its queue is expected to be empty
        self.bags = {}                          # (widget, tier, how many) -> fortunes not used yet

    def widgets(self, fresh=False):
        now = self.clock()
        if fresh or self._read_at is None or now - self._read_at >= 1:   # a burst of chat reads the layout once a second
            self._read_at = now
            self._widgets = [w for p in (self.get_layout() or {}).get('pages', []) for w in p.get('widgets', [])
                             if w.get('type') == 'gacha' and not w.get('hidden')]
        return self._widgets

    def command_list(self):
        with self.lock:
            return sorted({c for w in self.widgets(True) for c in commands(w)})

    def draw(self, w):
        wid = str(w.get('id'))
        odds = w.get('gcOdds') if isinstance(w.get('gcOdds'), list) else []
        odds = [_num(odds[i] if i < len(odds) else None, 20, 0, 100) for i in range(TIERS)]
        tier = self.rng.choices(range(TIERS), odds if sum(odds) > 0 else [1] * TIERS)[0]
        pick = lambda key, d: (w.get(key)[tier] if isinstance(w.get(key), list) and tier < len(w[key]) else d)
        texts = pick('gcTexts', None)
        texts = [str(t).strip()[:300] for t in texts if str(t).strip()][:300] if isinstance(texts, list) else []
        size = len(texts) or BUILT_IN
        bag = self.bags.setdefault((wid, tier, size), [])   # none comes twice until all were used
        if not bag:
            bag.extend(range(size)); self.rng.shuffle(bag)
        n = bag.pop()
        return {'tier': tier, 'title': str(pick('gcTitles', '') or '').strip()[:40], 'text': texts[n] if texts else None,
                'seed': n, 'number': self.rng.randint(1, 99)}

    def _play(self, w, name):
        now, wid = self.clock(), str(w.get('id'))
        self.busy[wid] = max(now, self.busy.get(wid, 0)) + 5 + _num(w.get('gcHold'), 5, 1, 30)
        return {'event': 'GACHA_PLAY', 'payload': {'widget': wid, 'name': str(name or '').strip()[:40], **self.draw(w)}}

    def test(self, widget_id, name, settings=None):
        """The Composer's test button: settings = the panel as it is now (it may not be saved yet)."""
        with self.lock:
            w = next((x for x in self.widgets(True) if str(x.get('id')) == str(widget_id)), {'id': widget_id})
            if isinstance(settings, dict):
                w = {**w, **{k: settings.get(k) for k in ('gcOdds', 'gcTitles', 'gcTexts', 'gcHold')}}
            item = self._play(w, name)
        self.publish(item)

    def on_chat(self, item):
        """Called with every chat message shown to viewers. Whatever goes wrong here must never stop chat."""
        try:
            if not isinstance(item, dict) or item.get('event') != 'CHAT_MESSAGE': return
            p = item.get('payload')
            if not isinstance(p, dict) or p.get('demo') or p.get('hide_from_overlay'): return
            text, name = p.get('raw_text') or p.get('text'), str(p.get('username') or '').strip()
            if not text or not name: return
            out = []
            with self.lock:
                hit = [w for w in self.widgets() if matches(text, commands(w))]
                if not hit: return
                key = str(p.get('id') or item.get('id') or '')
                if key:
                    if key in self.seen: return      # the same message sent again after a lost reply
                    self.seen.append(key)
                now = self.clock()
                for w in hit:
                    who = (str(w.get('id')), str(p.get('platform_key') or p.get('platform') or '').lower(), name.casefold())
                    if who in self.last and now - self.last[who] < _num(w.get('gcCool'), 30, 0, 86400): continue
                    length = 5 + _num(w.get('gcHold'), 5, 1, 30)
                    if self.busy.get(who[0], 0) - now > MAX_WAIT * length: continue
                    self.last[who] = now; self.last.move_to_end(who)
                    while len(self.last) > 5000: self.last.popitem(last=False)
                    out.append(self._play(w, name))
            for x in out: self.publish(x)
        except Exception:
            logging.getLogger(__name__).exception('Gacha: could not handle a chat message')
