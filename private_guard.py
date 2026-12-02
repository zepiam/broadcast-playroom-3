"""Hard stop: the owner's private files never go into git (and so never reach GitHub).

Runs as the git pre-commit hook (githooks/pre-commit, enabled with `git config core.hooksPath githooks`) and from
every publish script before its commit. It blocks the commit when a staged file is private by its path (chat logs,
viewer lists, saved connections and keys, browser profile, uploads, the owner's live Composer layout) or when a staged
added line looks like a real key or token.

    python private_guard.py --staged      check what `git commit` is about to record (exit 1 = blocked)
    python private_guard.py PATH...       check the given repo-relative paths

There is no override flag on purpose. If a file is truly safe and needed in git, the owner says so and the rule here
is changed in its own reviewed commit. Never get around it with --no-verify.
Added 2026-12-03, after the v3.110 release script's `git add -A` almost committed log/chat/*.txt (the owner's chat logs).
"""
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent

# folders that only ever hold the owner's own data (any depth)
PRIVATE_DIRS = {'log', 'logs', 'data', 'userdata', 'browser_profile', 'playroom_uploads', 'settings_backup',
                'rvc_models', 'voice_cache', 'tts_cache', 'avatar_cache'}
# exact file names (any folder)
PRIVATE_NAMES = {
    'bot_accounts.dat', 'obs_connection.dat', 'easydonate_alerts.dat', 'streamlabs_alerts.dat', 'hiwdo_alerts.dat',
    'hiwdo_seen.json', 'event_alerts.json', 'user_roster.json', 'platform_settings.json', 'dns_settings.json',
    'clip_hotkey.json', 'clip_markers.txt', 'rvc_settings.json', 'log.txt', 'update_failure.txt',
    'composer_layout.release-keep.json', '.env', '.env.local', '.env.production', 'token', 'cookies.json',
}
# the owner's live Composer layout (dev runs save here). The committed default is never updated from it.
PRIVATE_ROOT_FILES = {'composer_layout.json'}
PRIVATE_SUFFIXES = ('.dat', '.pem', '.pfx', '.p12', '.key', '.sqlite', '.db', '.har')
# chat log file names: daily files like 2026-11-27.txt
CHAT_LOG_RE = re.compile(r'^\d{4}-\d{2}-\d{2}\.(txt|log|json)$')

# real-looking secrets in added lines
SECRET_RES = [
    ('EasyDonate API key', re.compile(r'ezdn_v1_[A-Za-z0-9_\-]{20,}')),
    ('Hiwdo secret', re.compile(r'hw_[A-Za-z0-9]{32,}')),
    ('Hugging Face token', re.compile(r'\bhf_[A-Za-z0-9]{30,}')),
    ('GitHub token', re.compile(r'\b(ghp|gho|ghu|ghs|github_pat)_[A-Za-z0-9_]{30,}')),
    ('Twitch OAuth token', re.compile(r'oauth:[a-z0-9]{30}\b')),
    ('Streamlabs / bearer token', re.compile(r'Bearer\s+[A-Za-z0-9\-_.]{40,}')),
    ('private key block', re.compile(r'-----BEGIN [A-Z ]*PRIVATE KEY-----')),
]
# published samples that only look like secrets (Hiwdo's own documentation example)
SECRET_ALLOW = {'hw_3f9c2a7e1b4d8f6a0c5e9b2d7f1a4c8e6b0d3f9a2c7e5b1d'}


def path_reason(rel):
    p = rel.replace('\\', '/').strip('/')
    parts = p.split('/')
    name = parts[-1].lower()
    if p in PRIVATE_ROOT_FILES:
        return "the owner's live Composer layout"
    for d in parts[:-1]:
        if d.lower() in PRIVATE_DIRS:
            return f'inside private folder {d}/'
    if name in PRIVATE_NAMES:
        return 'private file name'
    if name.endswith(PRIVATE_SUFFIXES):
        return 'private file type'
    if CHAT_LOG_RE.match(name):
        return 'looks like a daily chat log'
    return ''


def _git(*args):
    return subprocess.run(['git', *args], cwd=ROOT, capture_output=True, text=True, encoding='utf-8', errors='replace').stdout


def staged_paths():
    return [l for l in _git('diff', '--cached', '--name-only', '--diff-filter=ACMR').splitlines() if l.strip()]


def staged_secret_hits():
    hits, current = [], ''
    for line in _git('diff', '--cached', '-U0', '--diff-filter=ACMR', '--no-color').splitlines():
        if line.startswith('+++ b/'):
            current = line[6:]
        elif line.startswith('+') and not line.startswith('+++'):
            for label, rx in SECRET_RES:
                for m in rx.finditer(line):
                    if m.group(0) not in SECRET_ALLOW and current != 'private_guard.py':
                        hits.append((current, label))
    return sorted(set(hits))


def check(paths, secrets=()):
    bad = [(p, path_reason(p)) for p in paths if path_reason(p)]
    if not bad and not secrets:
        return 0
    print('\n[PRIVATE GUARD] COMMIT BLOCKED: the owner\'s private data must never go into git.', file=sys.stderr)
    for p, why in bad:
        print(f'  - {p}   ({why})', file=sys.stderr)
    for p, label in secrets:
        print(f'  - {p}   (contains what looks like a real {label})', file=sys.stderr)
    print('Unstage them (git reset -q -- <file>) and add the folder or name to .gitignore. Do not use --no-verify.', file=sys.stderr)
    return 1


def main(argv):
    if argv[:1] == ['--staged']:
        return check(staged_paths(), staged_secret_hits())
    return check(argv)


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
