"""Collect the Thai text the app can show, for the English dictionary (src/i18n_en.js).
Reads HTML text and labels, and string literals in scripts (template ${...} parts become {0}, {1} ...).
usage: python tools_i18n_extract.py out.json file1 file2 ...   (dev tool, not shipped)"""
import json, re, sys
from html.parser import HTMLParser

TH = re.compile(r'[฀-๿]')
ATTRS = {'title', 'placeholder', 'aria-label', 'alt', 'data-tooltip', 'data-title', 'value'}
found = {}


def add(s, where):
    if not s or not TH.search(s):
        return
    s = re.sub(r'\s+', ' ', s).strip()
    if not s or len(s) > 400:
        return
    # same prefix/suffix handling as the runtime: dictionary keys are the core text
    m = re.match(r'^([^฀-๿A-Za-z0-9"\'(«{]*)([\s\S]*?)([\s.:…!?*]*)$', s)
    core = m.group(2) if m and m.group(2) and TH.search(m.group(2)) else s
    found.setdefault(core, set()).add(where)


class P(HTMLParser):
    def __init__(self, where, script_cb):
        super().__init__(convert_charrefs=True)
        self.where, self.cb, self.stack = where, script_cb, []

    def handle_starttag(self, tag, attrs):
        self.stack.append(tag)
        for k, v in attrs:
            if k in ATTRS and v:
                add(v, self.where)

    def handle_endtag(self, tag):
        while self.stack:
            if self.stack.pop() == tag:
                break

    def handle_data(self, data):
        cur = self.stack[-1] if self.stack else ''
        if cur in ('script',):
            self.cb(data)
        elif cur in ('style',):
            return
        else:
            add(data, self.where)


def html_fragment(text, where):
    p = P(where, lambda d: None)
    try:
        p.feed(text)
    except Exception:
        add(re.sub(r'<[^>]+>', ' ', text), where)


LIT = re.compile(r"'((?:[^'\\\n]|\\.)*)'|\"((?:[^\"\\\n]|\\.)*)\"|`((?:[^`\\]|\\.)*)`", re.S)
SKIP_LINE = re.compile(r'console\.(log|warn|error|debug|info)\(')


def unescape(s):
    return s.replace("\\'", "'").replace('\\"', '"').replace('\\n', '\n').replace('\\`', '`')


def js(text, where):
    # drop console messages and line comments
    lines = []
    for line in text.split('\n'):
        if SKIP_LINE.search(line):
            continue
        st = line.lstrip()
        if st.startswith('//') or st.startswith('/*') or st.startswith('*'):
            continue
        lines.append(line)
    text = '\n'.join(lines)
    for m in LIT.finditer(text):
        s = m.group(1) if m.group(1) is not None else (m.group(2) if m.group(2) is not None else m.group(3))
        if s is None or not TH.search(s):
            continue
        s = unescape(s)
        if m.group(3) is not None:
            # template: inner ${...} literals are scanned separately; the rest becomes {n}
            inner = []
            def sub(mm, c=[0]):
                inner.append(mm.group(1))
                c[0] += 1
                return '{%d}' % (c[0] - 1)
            depth_s = re.sub(r'\$\{((?:[^{}]|\{[^{}]*\})*)\}', sub, s)
            for e in inner:
                js(e, where)
            # renumber placeholders per text piece later; keep as is
            s = depth_s
        if '<' in s and '>' in s:
            html_fragment(s, where)
        else:
            for line in s.split('\n'):
                add(line, where)


def renumber(k):
    n = [0]
    def r(m):
        n[0] += 1
        return '{%d}' % (n[0] - 1)
    return re.sub(r'\{\d+\}', r, k)


out = sys.argv[1]
for f in sys.argv[2:]:
    src = open(f, encoding='utf-8', errors='ignore').read()
    name = f.replace('\\', '/').split('/')[-1]
    if f.endswith('.html'):
        P(name, lambda d, n=name: js(d, n)).feed(src)
    else:
        js(src, name)
res = {}
for k, v in found.items():
    k2 = renumber(k)
    res.setdefault(k2, sorted(v))
json.dump(res, open(out, 'w', encoding='utf-8'), ensure_ascii=False, indent=0)
print(len(res), 'strings')
