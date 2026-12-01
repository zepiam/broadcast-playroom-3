"""Collect Thai text from Python string literals that can reach the screen (status lines, errors, chat events).
f-string parts {expr} become {0}, {1} ... Skips comments, docstring-only lines and print/log calls. Dev tool, not shipped.
usage: python tools_i18n_extract_py.py out.json file1.py file2.py ..."""
import io, json, re, sys, tokenize

TH = re.compile(r'[฀-๿]')
SKIP_CALL = re.compile(r'\b(print|log|logger\.\w+|logging\.\w+|_log|debug)\s*\($')
found = {}


def add(s, where):
    s = re.sub(r'\s+', ' ', s).strip()
    if not s or not TH.search(s) or len(s) > 300:
        return
    m = re.match(r'^([^฀-๿A-Za-z0-9"\'(«{]*)([\s\S]*?)([\s.:…!?*]*)$', s)
    core = m.group(2) if m and m.group(2) and TH.search(m.group(2)) else s
    n = [0]
    def ph(_):
        n[0] += 1
        return '{%d}' % (n[0] - 1)
    core = re.sub(r'\{[^{}]*\}', ph, core)
    found.setdefault(core, set()).add(where)


for f in sys.argv[2:]:
    src = open(f, encoding='utf-8', errors='ignore').read()
    try:
        toks = list(tokenize.generate_tokens(io.StringIO(src).readline))
    except Exception:
        continue
    prev = []
    for t in toks:
        if t.type == tokenize.STRING and TH.search(t.string):
            line = src.splitlines()[t.start[0] - 1] if t.start[0] - 1 < len(src.splitlines()) else ''
            if SKIP_CALL.search(line[:t.start[1]].rstrip()):
                continue
            if line.strip().startswith(('"""', "'''")):
                continue   # docstrings
            body = re.sub(r'^[rbfuRBFU]*', '', t.string)
            q = body[:3] if body[:3] in ('"""', "'''") else body[0]
            add(body[len(q):-len(q)].encode('utf-8').decode('unicode_escape', errors='ignore').encode('latin-1', errors='ignore').decode('utf-8', errors='ignore') if '\\' in body else body[len(q):-len(q)], f.split('/')[-1])
json.dump({k: sorted(v) for k, v in found.items()}, open(sys.argv[1], 'w', encoding='utf-8'), ensure_ascii=False, indent=0)
print(len(found), 'strings')
