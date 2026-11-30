"""Run every Event Alert check (alerts, settings window, User Manager records, EasyDonate, Streamlabs, defaults, safety).

Each suite in tests/event_alerts/ starts its own local server with a temp layout and a temp viewer list, uses fake
EasyDonate / Streamlabs services, and checks at the end that the real viewer list files did not change.
Usage: python tests/verify_event_alerts.py   (needs Playwright + Microsoft Edge; about 6 minutes)
"""
import os
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SUITES = ['alert_studio_test', 'roster_events_test', 'ezd_test', 'sl_test', 'defaults_test', 'gaps_test', 'zoom_test', 'chroma_test', 'soop_test', 'tts_test', 'popout_tts_test']


def main():
    out = tempfile.mkdtemp(prefix='bp3_event_alerts_')
    env = dict(os.environ, PYTHONIOENCODING='utf-8')
    failed = []
    for name in SUITES:
        try:
            proc = subprocess.run([sys.executable, '-B', str(ROOT / 'tests' / 'event_alerts' / f'{name}.py'), str(ROOT), out],
                                  cwd=str(ROOT), env=env, capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=900)
        except subprocess.TimeoutExpired as e:   # a hung suite still reports what it printed
            dec = lambda b: (b.decode('utf-8', 'replace') if isinstance(b, bytes) else (b or ''))
            proc = subprocess.CompletedProcess(e.cmd, 'timeout after 900 s', dec(e.stdout), dec(e.stderr))
        lines = [l for l in proc.stdout.splitlines() if l.startswith(('PASS', 'FAIL', 'ALL PASS', 'SOME FAILED'))]
        ok = 'ALL PASS' in proc.stdout
        print(f"{'PASS' if ok else 'FAIL'} {name} ({sum(l.startswith('PASS') for l in lines)} checks)")
        if not ok:
            failed.append(name)
            for l in lines:
                if l.startswith('FAIL'):
                    print('   ' + l)
            # a suite that stops partway (no FAIL line) must still say where: exit code, last lines, errors
            print(f'   exit code {proc.returncode}; stopped after: ' + (lines[-1] if lines else '(no check ran)'))
            for label, text in (('stdout', proc.stdout), ('stderr', proc.stderr)):
                tail = [l for l in text.splitlines() if l.strip()][-15:]
                if tail:
                    print(f'   --- {label} (last {len(tail)} lines) ---')
                    for l in tail: print('   ' + l[:300])
    try:
        subprocess.run(['git', 'checkout', '--', 'composer_layout.json'], cwd=str(ROOT), capture_output=True)
    except OSError:
        pass
    print('ALL EVENT ALERT SUITES PASSED' if not failed else f'FAILED: {", ".join(failed)}')
    return 1 if failed else 0


if __name__ == '__main__':
    sys.exit(main())
