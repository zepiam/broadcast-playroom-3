"""Event alert settings (per platform + event): media, text, animation, sound and position on the 1920x1080 overlay.

Stored as event_alerts.json next to composer_layout.json. Values are validated/clamped here so a broken
file or a bad POST can never break the overlay page.
"""
import json
import os
import re
import tempfile
import threading

PLATFORMS = ('twitch', 'youtube', 'kick', 'soop', 'easydonate')
EVENTS = {
    'twitch': ('sub', 'giftsub', 'bits', 'raid', 'follow'),
    'youtube': ('sub', 'giftsub', 'superchat', 'follow'),
    'kick': ('sub', 'giftsub', 'bits', 'follow'),
    'soop': ('balloon', 'adballoon'),
    'easydonate': ('donation',),   # all donation services (EasyDonate, Hiwdo) share this one alert
}
LAYOUTS = ('left', 'right', 'top', 'over')
CARD_STYLES = ('none', 'trophy', 'unlock', 'gold', 'neon', 'ribbon', 'cyber', 'pixel', 'carbon', 'fire', 'galaxy', 'aurora', 'minimal', 'pastel', 'sakura', 'candy', 'bubble', 'comic',
               'royal', 'ocean', 'forest', 'sunset', 'ice', 'glass', 'chrome', 'esports', 'hud', 'terminal', 'vaporwave', 'paper', 'chalk', 'wood', 'halloween', 'christmas', 'thai', 'love',
               'arcade', 'rpg', 'scifi', 'circuit', 'blueprint', 'lcd', 'lava', 'rain', 'thunder', 'snow', 'desert', 'moon', 'cookie', 'mint', 'lemon', 'peach', 'grape', 'cloud', 'marble', 'platinum', 'ruby', 'emerald', 'sapphire', 'rosegold', 'newspaper', 'photo', 'sticker', 'denim', 'graffiti', 'ticket',
               'vinyl', 'cassette', 'film', 'chess', 'honey', 'matcha', 'boba', 'tropical', 'loykrathong', 'muaythai', 'artdeco', 'western', 'pirate', 'toxic', 'amethyst', 'airmail', 'notebook', 'scoreboard', 'tartan', 'circus')
TEXT_ANIMS = ('none', 'wave', 'bounce', 'shake', 'float', 'pulse', 'wiggle')
KEY_MODES = ('none', 'green', 'blue', 'black', 'custom')
EXIT_ANIMS = ('fade', 'shrink', 'slide-up', 'slide-down', 'slide-left', 'slide-right')
ANIM_TARGETS = ('highlight', 'title', 'text')
ENTER_ANIMS = ('fade', 'pop', 'slide-up', 'slide-down', 'slide-left', 'slide-right')
FONT_WEIGHTS = (400, 500, 600, 700, 800)
FONT_FAMILIES = ('', 'leelawadee', 'tahoma', 'angsana', 'cordia', 'browallia')   # '' = the bundled Noto Sans Thai
_COLOR = re.compile(r'^#[0-9a-fA-F]{6}$')
_lock = threading.Lock()

ALERT_FIELDS = {
    # key: (type, default, extra)
    'enabled': ('bool', True, None),
    'x': ('int', 480, (0, 1920)), 'y': ('int', 60, (0, 1080)),
    'w': ('int', 960, (120, 1920)), 'h': ('int', 220, (60, 1080)),
    'mediaUrl': ('url', '', None), 'mediaType': ('choice', 'image', ('image', 'video')),
    'mediaSize': ('int', 100, (20, 100)), 'videoVolume': ('int', 0, (0, 100)),
    'keyMode': ('choice', 'none', KEY_MODES), 'keyColor': ('color', '#00ff00', None),
    'keySimilarity': ('int', 40, (0, 100)), 'keySmoothness': ('int', 10, (0, 100)), 'keySpill': ('int', 50, (0, 100)),
    'layout': ('choice', 'left', LAYOUTS), 'cardStyle': ('choice', 'none', CARD_STYLES),
    'title': ('text', '', 160), 'subtitle': ('text', '', 160),
    'showMessage': ('bool', True, None),
    'fontSize': ('int', 40, (14, 120)), 'fontWeight': ('choice', 700, FONT_WEIGHTS),
    'textColor': ('color', '#ffffff', None), 'highlightColor': ('color', '', None),
    # per-line colours; '' = the theme's colour (for the no-frame theme: textColor / highlightColor above)
    'titleColor': ('color', '', None), 'nameColor': ('color', '', None), 'subtitleColor': ('color', '', None), 'messageColor': ('color', '', None),
    'fontFamily': ('choice', '', FONT_FAMILIES),
    'textAnim': ('choice', 'wave', TEXT_ANIMS), 'enterAnim': ('choice', 'pop', ENTER_ANIMS),
    'animTarget': ('choice', 'highlight', ANIM_TARGETS), 'exitAnim': ('choice', 'fade', EXIT_ANIMS),
    'subtitleSize': ('int', 26, (10, 120)), 'messageSize': ('int', 24, (10, 120)),
    'soundUrl': ('url', '', None), 'soundName': ('text', '', 120), 'volume': ('int', 70, (0, 100)),
    'ttsOn': ('bool', False, None), 'ttsText': ('text', '', 300), 'ttsMin': ('int', 0, (0, 1000000)), 'ttsVolume': ('int', 100, (0, 100)),
    'duration': ('int', 6, (2, 30)), 'minAmount': ('int', 0, (0, 1000000)),
}
GLOBAL_FIELDS = {
    'gap': ('int', 1, (0, 10)),
}


def _clean(spec, value):
    kind, default, extra = spec
    try:
        if kind == 'bool':
            return bool(value) if isinstance(value, (bool, int)) else default
        if kind == 'int':
            lo, hi = extra
            return max(lo, min(hi, int(float(value))))
        if kind == 'choice':
            return value if value in extra else (int(value) if isinstance(default, int) and int(value) in extra else default)
        if kind == 'color':
            return value if isinstance(value, str) and (_COLOR.match(value) or value == '') else default
        if kind == 'text':
            return str(value)[:extra] if value is not None else default
        if kind == 'url':
            v = str(value or '').strip()[:2000]
            return v if (v == '' or v.startswith(('/playroom-media/', '/assets/alerts/', 'http://', 'https://'))) else default
    except (TypeError, ValueError):
        return default
    return default


# Default media shipped with the program (src/assets/alerts); users can replace or clear them per alert.
DEFAULT_MEDIA = {'follow': 'follow.gif', 'sub': 'sub.gif', 'giftsub': 'sub.gif', 'bits': 'bits.gif',
                 'superchat': 'donate.gif', 'donation': 'donate.gif', 'raid': 'raid.gif'}
DEFAULT_SOUND = '/assets/alerts/alert.mp3'


def default_alert(platform, event):
    a = {k: spec[1] for k, spec in ALERT_FIELDS.items()}
    a.update(mediaUrl='/assets/alerts/' + DEFAULT_MEDIA.get(event, 'default.gif'), mediaType='image', soundUrl=DEFAULT_SOUND)
    # stagger default boxes so a fresh setup shows each event in a sensible place
    if event == 'raid':
        a.update(y=820)
    elif event in ('bits', 'superchat', 'donation'):
        a.update(y=600)
    return a


def _alerts(src):
    src = src if isinstance(src, dict) else {}
    alerts = {}
    for plat in PLATFORMS:
        for ev in EVENTS[plat]:
            key = f'{plat}:{ev}'
            raw = src.get(key) if isinstance(src.get(key), dict) else {}
            base = default_alert(plat, ev)
            alerts[key] = {k: (_clean(ALERT_FIELDS[k], raw[k]) if k in raw else base[k]) for k in ALERT_FIELDS}
    return alerts


# Alert pages (v3.148): page 1 stays in 'alerts' (older files and versions keep working); more pages go in
# 'extraPages', each with its own id, name and full alert set. An alert widget picks its page by id ('' = page 1).
MAX_EXTRA_PAGES = 9
_PAGE_ID = re.compile(r'^[a-z0-9-]{1,24}$')


def _name(value):
    return re.sub(r'\s+', ' ', str(value or '')).strip()[:40]


def normalize(data):
    data = data if isinstance(data, dict) else {}
    alerts = _alerts(data.get('alerts'))
    g = data.get('global') if isinstance(data.get('global'), dict) else {}
    glob = {k: (_clean(spec, g[k]) if k in g else spec[1]) for k, spec in GLOBAL_FIELDS.items()}
    try:
        rev = int(data.get('rev') or 0)
    except (TypeError, ValueError):
        rev = 0
    extra, ids = [], set()
    for pg in data.get('extraPages') if isinstance(data.get('extraPages'), list) else []:
        if not isinstance(pg, dict) or len(extra) >= MAX_EXTRA_PAGES:
            continue
        pid = str(pg.get('id') or '')
        if not _PAGE_ID.match(pid) or pid in ids or pid == 'main':
            continue
        ids.add(pid)
        extra.append({'id': pid, 'name': _name(pg.get('name')), 'alerts': _alerts(pg.get('alerts'))})
    return {'version': 1, 'rev': rev, 'global': glob, 'alerts': alerts, 'mainName': _name(data.get('mainName')), 'extraPages': extra}


def path_for(layout_file):
    return os.path.join(os.path.dirname(os.path.abspath(layout_file)), 'event_alerts.json')


def load(layout_file):
    p = path_for(layout_file)
    try:
        with open(p, encoding='utf-8') as f:
            return normalize(json.load(f))
    except (OSError, ValueError):
        return normalize({})


def save(layout_file, data):
    with _lock:
        current = load(layout_file)
        out = normalize(data)
        out['rev'] = current['rev'] + 1
        p = path_for(layout_file)
        os.makedirs(os.path.dirname(p), exist_ok=True)
        fd, tmp = tempfile.mkstemp(prefix='.event_alerts-', dir=os.path.dirname(p))
        try:
            with os.fdopen(fd, 'w', encoding='utf-8') as f:
                json.dump(out, f, ensure_ascii=False, indent=1)
            os.replace(tmp, p)
        finally:
            if os.path.exists(tmp):
                os.unlink(tmp)
        return out
